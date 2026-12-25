from array import array
from collections.abc import Iterable, Sequence
import ctypes
from dataclasses import dataclass
from decimal import (
    Decimal,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
)
from typing import Self

from fixedpy._bindings import I64Ptr, U32Ptr, U64Ptr, U8Ptr, get_lib
from fixedpy.enums import ErrorCode, Rounding, check_status

MAX_SCALE = 18
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
ScalarLike = int | str | Decimal

_DECIMAL_ROUNDING_MAP: dict[Rounding, str] = {
    Rounding.HALF_UP: ROUND_HALF_UP,
    Rounding.HALF_EVEN: ROUND_HALF_EVEN,
    Rounding.DOWN: ROUND_DOWN,
    Rounding.FLOOR: ROUND_FLOOR,
    Rounding.CEIL: ROUND_CEILING,
}


def _i64_ptr(buf: array) -> ctypes.POINTER(ctypes.c_int64):
    return ctypes.cast(buf.buffer_info()[0], I64Ptr)


def _u32_ptr(buf: array) -> ctypes.POINTER(ctypes.c_uint32):
    return ctypes.cast(buf.buffer_info()[0], U32Ptr)


def _u64_ptr(buf: array) -> ctypes.POINTER(ctypes.c_uint64):
    return ctypes.cast(buf.buffer_info()[0], U64Ptr)


def _check_i64(raw: int) -> int:
    """Reject values ctypes would otherwise silently wrap to 64 bits."""
    if not (I64_MIN <= raw <= I64_MAX):
        raise OverflowError("scalar does not fit in fixed-point i64")
    return raw


def _parse_scalar(value: ScalarLike) -> tuple[int, int]:
    """Convert an int, str, or Decimal into an exact (raw, scale) pair.

    Floats and booleans are rejected to prevent silent binary floating-point error.
    ``scale`` is the smallest that represents the value exactly. ``raw`` is
    not range-checked; pass it through ``_check_i64`` before calling Odin.
    """
    if isinstance(value, (bool, float)):
        raise TypeError(
            f"Unsupported scalar type {type(value).__name__!r}; "
            "use int, str, or Decimal for exact fixed-point math"
        )
    if isinstance(value, int):
        return value, 0
    if not isinstance(value, (str, Decimal)):
        raise TypeError(
            f"Unsupported scalar type {type(value).__name__!r}; "
            "use int, str, or Decimal"
        )

    dec = value if isinstance(value, Decimal) else Decimal(value.strip())
    tup = dec.as_tuple()
    if not isinstance(tup.exponent, int):
        raise ValueError(f"Non-finite decimal is not supported: {value!r}")

    digits = tup.digits
    exp = tup.exponent
    end = len(digits)
    while end > 0 and digits[end - 1] == 0:
        end -= 1
        exp += 1
    if end == 0:
        return 0, 0

    scale = max(0, -exp)
    if scale > MAX_SCALE:
        raise ValueError(f"Scalar scale {scale} exceeds MAX_SCALE ({MAX_SCALE})")
    if exp > 0 and end + exp > 20:
        raise OverflowError("scalar does not fit in fixed-point i64")

    raw = 0
    for d in digits[:end]:
        raw = raw * 10 + d
    if exp > 0:
        raw *= 10**exp
    if tup.sign:
        raw = -raw
    return raw, scale


def _ensure_u32_array(group_ids: array | Sequence[int]) -> array:
    if isinstance(group_ids, array) and group_ids.typecode == "I":
        return group_ids
    return array("I", group_ids)


@dataclass(frozen=True, slots=True)
class GroupSumResult:
    """Result of a grouped sum operation."""

    sums: "FixedArray"
    counts: array


@dataclass(frozen=True, slots=True)
class GroupMinMaxResult:
    """Result of a grouped min/max operation."""

    mins: "FixedArray"
    maxs: "FixedArray"
    counts: array


class FixedArray:
    """Contiguous fixed-point array backed by an Odin i64/i128 engine.

    Each element is stored as a signed 64-bit integer scaled by ``10**scale``.
    All arithmetic uses 128-bit intermediates with explicit rounding and
    overflow checks.
    """

    __slots__ = ("_data", "_scale")

    def __init__(self, raw: array, scale: int = 4) -> None:
        if not isinstance(raw, array) or raw.typecode != "q":
            raise TypeError("raw must be an array('q') of signed 64-bit integers")
        if not (0 <= scale <= MAX_SCALE):
            raise ValueError(f"scale must be between 0 and {MAX_SCALE}, got {scale}")
        self._data: array = raw
        self._scale: int = scale

    # --- Constructors -----------------------------------------------------

    @classmethod
    def zeros(cls, length: int, scale: int = 4) -> Self:
        """Create a FixedArray filled with zeros."""
        if length < 0:
            raise ValueError("length must be non-negative")
        return cls(array("q", [0]) * length, scale=scale)

    @classmethod
    def from_raw(
        cls,
        values: array | Iterable[int],
        scale: int = 4,
        *,
        copy: bool = True,
    ) -> Self:
        """Create a FixedArray from already-scaled integer values.

        Copies ``values`` by default so later edits to a caller's ``array('q')``
        do not mutate this FixedArray. Pass ``copy=False`` to share the buffer.
        """
        if not copy and isinstance(values, array) and values.typecode == "q":
            return cls(values, scale=scale)
        return cls(array("q", values), scale=scale)

    @classmethod
    def from_strings(
        cls,
        values: Sequence[str],
        scale: int = 4,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        """Parse decimal strings directly in Odin (zero per-item Decimal overhead)."""
        n = len(values)
        if n == 0:
            return cls.zeros(0, scale=scale)

        payload = "\n".join(values).encode("ascii")
        buf = (ctypes.c_uint8 * len(payload)).from_buffer_copy(payload)
        out = array("q", [0]) * n
        parsed = ctypes.c_int64(0)

        rc = get_lib().fixedpy_parse_delimited(
            ctypes.cast(buf, U8Ptr),
            len(payload),
            ord("\n"),
            scale,
            int(rounding),
            _i64_ptr(out),
            n,
            ctypes.byref(parsed),
        )
        check_status(rc, "from_strings")
        if parsed.value != n:  # e.g. [""] joins to an empty payload
            check_status(ErrorCode.PARSE_ERROR, "from_strings")
        return cls(out, scale=scale)

    @classmethod
    def from_bytes(
        cls,
        payload: bytes | bytearray,
        count: int | None = None,
        *,
        delim: bytes = b"\n",
        scale: int = 4,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        """Parse a pre-delimited ASCII byte buffer directly in Odin.

        A single trailing delimiter (e.g. a file's final newline) is ignored.
        """
        if len(delim) != 1:
            raise ValueError("delim must be a single byte")
        if payload.endswith(delim):
            payload = payload[:-1]
        if len(payload) == 0:
            if count is not None and count != 0:
                check_status(ErrorCode.PARSE_ERROR, "from_bytes")
            return cls.zeros(0, scale=scale)

        cap = payload.count(delim) + 1 if count is None else count
        if cap == 0:
            return cls.zeros(0, scale=scale)

        buf = (ctypes.c_uint8 * len(payload)).from_buffer_copy(payload)
        out = array("q", [0]) * cap
        parsed = ctypes.c_int64(0)

        rc = get_lib().fixedpy_parse_delimited(
            ctypes.cast(buf, U8Ptr),
            len(payload),
            delim[0],
            scale,
            int(rounding),
            _i64_ptr(out),
            cap,
            ctypes.byref(parsed),
        )
        check_status(rc, "from_bytes")
        if parsed.value != cap:
            out = out[: parsed.value]
        return cls(out, scale=scale)

    @classmethod
    def from_decimals(
        cls,
        values: Iterable[Decimal],
        scale: int = 4,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        """Convert an iterable of Python Decimal objects into a FixedArray."""
        quant = Decimal(1).scaleb(-scale)
        factor = 10**scale
        py_round = _DECIMAL_ROUNDING_MAP[rounding]
        raw = array(
            "q",
            (int(v.quantize(quant, rounding=py_round) * factor) for v in values),
        )
        return cls(raw, scale=scale)

    # --- Properties & conversions -----------------------------------------

    @property
    def scale(self) -> int:
        return self._scale

    @property
    def raw(self) -> array:
        """Underlying contiguous ``array('q')`` buffer."""
        return self._data

    def _raw_to_decimal(self, value: int) -> Decimal:
        return Decimal(value).scaleb(-self._scale)

    def to_decimals(self) -> list[Decimal]:
        """Materialize all elements as Python ``Decimal`` objects."""
        scale = -self._scale
        return [Decimal(v).scaleb(scale) for v in self._data]

    def to_strings(self) -> list[str]:
        """Materialize all elements as formatted decimal strings."""
        return [format(d, "f") for d in self.to_decimals()]

    def __len__(self) -> int:
        return len(self._data)

    def __getitem__(self, index: int | slice) -> Decimal | Self:
        if isinstance(index, slice):
            return type(self)(self._data[index], scale=self._scale)
        return self._raw_to_decimal(self._data[index])

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, FixedArray):
            return NotImplemented
        return self._scale == other._scale and self._data == other._data

    def __repr__(self) -> str:
        n = len(self._data)
        preview = [str(self._raw_to_decimal(v)) for v in self._data[:6]]
        if n > 6:
            preview.append("...")
        return f"FixedArray([{', '.join(preview)}], len={n}, scale={self._scale})"

    # --- Scale alignment & rounding ---------------------------------------

    def quantize(
        self,
        new_scale: int,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        """Rescale all elements to ``new_scale`` using the given rounding mode."""
        out = array("q", [0]) * len(self._data)
        rc = get_lib().fixedpy_quantize(
            len(self._data),
            _i64_ptr(self._data),
            self._scale,
            _i64_ptr(out),
            new_scale,
            int(rounding),
        )
        check_status(rc, "quantize")
        return type(self)(out, scale=new_scale)

    def _align_pair(self, other: "FixedArray") -> tuple["FixedArray", "FixedArray"]:
        if len(self) != len(other):
            raise ValueError(f"Length mismatch: {len(self)} != {len(other)}")
        if self._scale == other._scale:
            return self, other
        target = max(self._scale, other._scale)
        lhs = self if self._scale == target else self.quantize(target)
        rhs = other if other._scale == target else other.quantize(target)
        return lhs, rhs

    def _add_scalar(self, value: ScalarLike, sign: int, context: str) -> Self:
        """Add ``sign * value`` exactly, widening the scale only if needed."""
        raw_s, scale_s = _parse_scalar(value)
        lhs = self if scale_s <= self._scale else self.quantize(scale_s)
        raw_s = _check_i64(sign * raw_s * 10 ** (lhs._scale - scale_s))
        out = array("q", [0]) * len(lhs)
        rc = get_lib().fixedpy_add_scalar(
            len(lhs), _i64_ptr(lhs._data), raw_s, _i64_ptr(out),
        )
        check_status(rc, context)
        return type(self)(out, scale=lhs._scale)

    # --- Elementwise & scalar arithmetic ----------------------------------

    def add(self, other: "FixedArray | ScalarLike") -> Self:
        if isinstance(other, FixedArray):
            lhs, rhs = self._align_pair(other)
            out = array("q", [0]) * len(lhs)
            rc = get_lib().fixedpy_add(
                len(lhs), _i64_ptr(lhs._data), _i64_ptr(rhs._data), _i64_ptr(out),
            )
            check_status(rc, "add")
            return type(self)(out, scale=lhs._scale)

        return self._add_scalar(other, 1, "add_scalar")

    def sub(self, other: "FixedArray | ScalarLike") -> Self:
        if isinstance(other, FixedArray):
            lhs, rhs = self._align_pair(other)
            out = array("q", [0]) * len(lhs)
            rc = get_lib().fixedpy_sub(
                len(lhs), _i64_ptr(lhs._data), _i64_ptr(rhs._data), _i64_ptr(out),
            )
            check_status(rc, "sub")
            return type(self)(out, scale=lhs._scale)

        return self._add_scalar(other, -1, "sub_scalar")

    def mul(
        self,
        other: "FixedArray | ScalarLike",
        *,
        out_scale: int | None = None,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        target_scale = self._scale if out_scale is None else out_scale
        out = array("q", [0]) * len(self)

        if isinstance(other, FixedArray):
            if len(self) != len(other):
                raise ValueError(f"Length mismatch: {len(self)} != {len(other)}")
            rc = get_lib().fixedpy_mul(
                len(self),
                _i64_ptr(self._data), self._scale,
                _i64_ptr(other._data), other._scale,
                _i64_ptr(out), target_scale,
                int(rounding),
            )
            check_status(rc, "mul")
            return type(self)(out, scale=target_scale)

        raw_s, scale_s = _parse_scalar(other)
        _check_i64(raw_s)
        rc = get_lib().fixedpy_mul_scalar(
            len(self),
            _i64_ptr(self._data), self._scale,
            raw_s, scale_s,
            _i64_ptr(out), target_scale,
            int(rounding),
        )
        check_status(rc, "mul_scalar")
        return type(self)(out, scale=target_scale)

    def div(
        self,
        other: "FixedArray | ScalarLike",
        *,
        out_scale: int | None = None,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        target_scale = self._scale if out_scale is None else out_scale
        out = array("q", [0]) * len(self)

        if isinstance(other, FixedArray):
            if len(self) != len(other):
                raise ValueError(f"Length mismatch: {len(self)} != {len(other)}")
            rc = get_lib().fixedpy_div(
                len(self),
                _i64_ptr(self._data), self._scale,
                _i64_ptr(other._data), other._scale,
                _i64_ptr(out), target_scale,
                int(rounding),
            )
            check_status(rc, "div")
            return type(self)(out, scale=target_scale)

        raw_s, scale_s = _parse_scalar(other)
        _check_i64(raw_s)
        rc = get_lib().fixedpy_div_scalar(
            len(self),
            _i64_ptr(self._data), self._scale,
            raw_s, scale_s,
            _i64_ptr(out), target_scale,
            int(rounding),
        )
        check_status(rc, "div_scalar")
        return type(self)(out, scale=target_scale)

    def rsub(self, scalar: ScalarLike) -> Self:
        """Compute ``scalar - self`` exactly, widening the scale only if needed."""
        raw_s, scale_s = _parse_scalar(scalar)
        rhs = self if scale_s <= self._scale else self.quantize(scale_s)
        raw_s = _check_i64(raw_s * 10 ** (rhs._scale - scale_s))
        out = array("q", [0]) * len(rhs)
        rc = get_lib().fixedpy_sub_from_scalar(
            len(rhs), raw_s, _i64_ptr(rhs._data), _i64_ptr(out),
        )
        check_status(rc, "rsub")
        return type(self)(out, scale=rhs._scale)

    def rdiv(
        self,
        scalar: ScalarLike,
        *,
        out_scale: int | None = None,
        rounding: Rounding = Rounding.HALF_UP,
    ) -> Self:
        """Compute ``scalar / self`` with exact ``i128`` rounding."""
        target_scale = self._scale if out_scale is None else out_scale
        raw_s, scale_s = _parse_scalar(scalar)
        _check_i64(raw_s)
        out = array("q", [0]) * len(self)
        rc = get_lib().fixedpy_div_from_scalar(
            len(self),
            raw_s, scale_s,
            _i64_ptr(self._data), self._scale,
            _i64_ptr(out), target_scale,
            int(rounding),
        )
        check_status(rc, "rdiv")
        return type(self)(out, scale=target_scale)

    def __add__(self, other: "FixedArray | ScalarLike") -> Self:
        return self.add(other)

    def __radd__(self, other: ScalarLike) -> Self:
        return self.add(other)

    def __sub__(self, other: "FixedArray | ScalarLike") -> Self:
        return self.sub(other)

    def __rsub__(self, other: ScalarLike) -> Self:
        return self.rsub(other)

    def __mul__(self, other: "FixedArray | ScalarLike") -> Self:
        return self.mul(other)

    def __rmul__(self, other: ScalarLike) -> Self:
        return self.mul(other)

    def __truediv__(self, other: "FixedArray | ScalarLike") -> Self:
        return self.div(other)

    def __rtruediv__(self, other: ScalarLike) -> Self:
        return self.rdiv(other)

    def __neg__(self) -> Self:
        out = array("q", [0]) * len(self)
        rc = get_lib().fixedpy_neg(len(self), _i64_ptr(self._data), _i64_ptr(out))
        check_status(rc, "neg")
        return type(self)(out, scale=self._scale)

    def __abs__(self) -> Self:
        out = array("q", [0]) * len(self)
        rc = get_lib().fixedpy_abs(len(self), _i64_ptr(self._data), _i64_ptr(out))
        check_status(rc, "abs")
        return type(self)(out, scale=self._scale)

    # --- Aggregations -----------------------------------------------------

    def sum(self) -> Decimal:
        """Exact sum computed in 128-bit integer arithmetic (never overflows i64)."""
        lo = ctypes.c_uint64(0)
        hi = ctypes.c_int64(0)
        rc = get_lib().fixedpy_sum(
            len(self), _i64_ptr(self._data), ctypes.byref(lo), ctypes.byref(hi),
        )
        check_status(rc, "sum")
        total_i128 = (hi.value << 64) | lo.value
        return self._raw_to_decimal(total_i128)

    def min(self) -> Decimal:
        out = ctypes.c_int64(0)
        rc = get_lib().fixedpy_min(len(self), _i64_ptr(self._data), ctypes.byref(out))
        check_status(rc, "min")
        return self._raw_to_decimal(out.value)

    def max(self) -> Decimal:
        out = ctypes.c_int64(0)
        rc = get_lib().fixedpy_max(len(self), _i64_ptr(self._data), ctypes.byref(out))
        check_status(rc, "max")
        return self._raw_to_decimal(out.value)

    def mean(self, rounding: Rounding = Rounding.HALF_UP) -> Decimal:
        out = ctypes.c_int64(0)
        rc = get_lib().fixedpy_mean(
            len(self), _i64_ptr(self._data), int(rounding), ctypes.byref(out),
        )
        check_status(rc, "mean")
        return self._raw_to_decimal(out.value)

    def cumsum(self) -> Self:
        """Overflow-checked running cumulative sum."""
        out = array("q", [0]) * len(self)
        rc = get_lib().fixedpy_cumsum(len(self), _i64_ptr(self._data), _i64_ptr(out))
        check_status(rc, "cumsum")
        return type(self)(out, scale=self._scale)

    # --- Group-by ---------------------------------------------------------

    def group_sum(
        self,
        group_ids: array | Sequence[int],
        num_groups: int,
    ) -> GroupSumResult:
        """Sum values by integer group_id in ``[0, num_groups)``."""
        if num_groups < 0:
            raise ValueError("num_groups must be non-negative")
        gids = _ensure_u32_array(group_ids)
        if len(gids) != len(self):
            raise ValueError(f"Length mismatch: {len(gids)} != {len(self)}")

        out_sums = array("q", [0]) * num_groups
        out_counts = array("Q", [0]) * num_groups
        rc = get_lib().fixedpy_group_sum(
            len(self),
            _i64_ptr(self._data),
            _u32_ptr(gids),
            num_groups,
            _i64_ptr(out_sums),
            _u64_ptr(out_counts),
        )
        check_status(rc, "group_sum")
        return GroupSumResult(
            sums=type(self)(out_sums, scale=self._scale),
            counts=out_counts,
        )

    def group_min_max(
        self,
        group_ids: array | Sequence[int],
        num_groups: int,
    ) -> GroupMinMaxResult:
        """Compute per-group min, max, and count in a single pass."""
        if num_groups < 0:
            raise ValueError("num_groups must be non-negative")
        gids = _ensure_u32_array(group_ids)
        if len(gids) != len(self):
            raise ValueError(f"Length mismatch: {len(gids)} != {len(self)}")

        out_mins = array("q", [0]) * num_groups
        out_maxs = array("q", [0]) * num_groups
        out_counts = array("Q", [0]) * num_groups
        rc = get_lib().fixedpy_group_min_max(
            len(self),
            _i64_ptr(self._data),
            _u32_ptr(gids),
            num_groups,
            _i64_ptr(out_mins),
            _i64_ptr(out_maxs),
            _u64_ptr(out_counts),
        )
        check_status(rc, "group_min_max")
        return GroupMinMaxResult(
            mins=type(self)(out_mins, scale=self._scale),
            maxs=type(self)(out_maxs, scale=self._scale),
            counts=out_counts,
        )
