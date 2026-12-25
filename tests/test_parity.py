from array import array
from decimal import (
    Decimal,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
)
from fractions import Fraction
import itertools
import random

import pytest

from fixedpy import FixedArray, Rounding

PY_ROUNDING = {
    Rounding.HALF_UP: ROUND_HALF_UP,
    Rounding.HALF_EVEN: ROUND_HALF_EVEN,
    Rounding.DOWN: ROUND_DOWN,
    Rounding.FLOOR: ROUND_FLOOR,
    Rounding.CEIL: ROUND_CEILING,
}


@pytest.mark.parametrize("mode", list(Rounding))
def test_from_strings_and_quantize_parity(mode: Rounding) -> None:
    samples = [
        "0",
        "0.005",
        "0.015",
        "-0.005",
        "-0.015",
        "123.4567",
        "-123.4567",
        "999999.995",
        "-999999.995",
        "  +42.100  ",
        ".505",
    ]
    py_mode = PY_ROUNDING[mode]
    q2 = Decimal("0.01")

    arr = FixedArray.from_strings(samples, scale=2, rounding=mode)
    expected = [Decimal(s.strip()).quantize(q2, rounding=py_mode) for s in samples]
    assert arr.to_decimals() == expected

    # Parse at scale 4, then quantize down to scale 2
    arr4 = FixedArray.from_strings(samples, scale=4, rounding=mode)
    q_arr = arr4.quantize(2, rounding=mode)
    expected_q = [d.quantize(q2, rounding=py_mode) for d in arr4.to_decimals()]
    assert q_arr.to_decimals() == expected_q


@pytest.mark.parametrize("mode", list(Rounding))
def test_mul_and_div_parity_randomized(mode: Rounding) -> None:
    rng = random.Random(12345)
    py_mode = PY_ROUNDING[mode]
    q4 = Decimal("0.0001")

    n = 500
    a_strs = [f"{rng.randint(-100_000, 100_000)}.{rng.randint(0, 9999):04d}" for _ in range(n)]
    b_strs = [f"{rng.choice([-1, 1]) * rng.randint(1, 500)}.{rng.randint(1, 9999):04d}" for _ in range(n)]

    a_fp = FixedArray.from_strings(a_strs, scale=4)
    b_fp = FixedArray.from_strings(b_strs, scale=4)
    a_dec = [Decimal(s) for s in a_strs]
    b_dec = [Decimal(s) for s in b_strs]

    # Elementwise multiply
    mul_fp = a_fp.mul(b_fp, out_scale=4, rounding=mode)
    mul_dec = [(x * y).quantize(q4, rounding=py_mode) for x, y in zip(a_dec, b_dec)]
    assert mul_fp.to_decimals() == mul_dec

    # Scalar multiply
    rate = Decimal("0.025")
    ms_fp = a_fp.mul(rate, out_scale=4, rounding=mode)
    ms_dec = [(x * rate).quantize(q4, rounding=py_mode) for x in a_dec]
    assert ms_fp.to_decimals() == ms_dec

    # Elementwise divide
    div_fp = a_fp.div(b_fp, out_scale=4, rounding=mode)
    div_dec = [(x / y).quantize(q4, rounding=py_mode) for x, y in zip(a_dec, b_dec)]
    assert div_fp.to_decimals() == div_dec

    # Scalar divide
    divisor = Decimal("3.5")
    ds_fp = a_fp.div(divisor, out_scale=4, rounding=mode)
    ds_dec = [(x / divisor).quantize(q4, rounding=py_mode) for x in a_dec]
    assert ds_fp.to_decimals() == ds_dec


def test_add_sub_neg_abs_and_scale_alignment() -> None:
    a = FixedArray.from_strings(["10.50", "-3.25", "0.00"], scale=2)
    b = FixedArray.from_strings(["1.0050", "3.2500", "-0.0005"], scale=4)

    # Auto-aligns scale 2 + scale 4 -> scale 4
    added = a + b
    assert added.scale == 4
    assert added.to_decimals() == [Decimal("11.5050"), Decimal("0.0000"), Decimal("-0.0005")]

    subbed = a - b
    assert subbed.scale == 4
    assert subbed.to_decimals() == [Decimal("9.4950"), Decimal("-6.5000"), Decimal("0.0005")]

    assert (-a).to_decimals() == [Decimal("-10.50"), Decimal("3.25"), Decimal("0.00")]
    assert abs(a).to_decimals() == [Decimal("10.50"), Decimal("3.25"), Decimal("0.00")]
    assert (a + "1.50").to_decimals() == [Decimal("12.00"), Decimal("-1.75"), Decimal("1.50")]
    assert (a - "0.50").to_decimals() == [Decimal("10.00"), Decimal("-3.75"), Decimal("-0.50")]


def test_aggregations_and_i128_sum() -> None:
    vals = ["100.25", "-40.50", "20.75", "19.50"]
    arr = FixedArray.from_strings(vals, scale=2)
    decs = [Decimal(v) for v in vals]

    assert arr.sum() == sum(decs)
    assert arr.min() == min(decs)
    assert arr.max() == max(decs)
    assert arr.mean(Rounding.HALF_UP) == Decimal("25.00")
    assert arr.cumsum().to_decimals() == list(itertools.accumulate(decs))

    # Sum that exceeds i64 max must still succeed exactly via i128
    huge = (1 << 62)
    big_arr = FixedArray.from_raw([huge, huge, huge, huge], scale=2)
    assert big_arr.sum() == Decimal(huge * 4).scaleb(-2)


def test_groupby_parity() -> None:
    vals = ["100.00", "250.50", "-50.00", "10.25", "75.00"]
    gids = [0, 2, 0, 2, 1]
    arr = FixedArray.from_strings(vals, scale=2)

    res = arr.group_sum(gids, num_groups=4)
    assert res.sums.to_decimals() == [
        Decimal("50.00"),
        Decimal("75.00"),
        Decimal("260.75"),
        Decimal("0.00"),
    ]
    assert list(res.counts) == [2, 1, 2, 0]

    mm = arr.group_min_max(gids, num_groups=4)
    assert mm.mins.to_decimals() == [Decimal("-50.00"), Decimal("75.00"), Decimal("10.25"), Decimal("0.00")]
    assert mm.maxs.to_decimals() == [Decimal("100.00"), Decimal("75.00"), Decimal("250.50"), Decimal("0.00")]
    assert list(mm.counts) == [2, 1, 2, 0]


def test_error_handling() -> None:
    # Overflow
    max_i64 = (1 << 63) - 1
    with pytest.raises(OverflowError):
        _ = FixedArray.from_raw([max_i64], scale=2) + FixedArray.from_raw([1], scale=2)

    # Division by zero
    a = FixedArray.from_strings(["10.00"], scale=2)
    with pytest.raises(ZeroDivisionError):
        _ = a / 0

    # Empty array aggregations
    empty = FixedArray.zeros(0, scale=2)
    assert empty.sum() == Decimal("0.00")
    with pytest.raises(ValueError):
        empty.min()

    # Invalid string
    with pytest.raises(ValueError):
        FixedArray.from_strings(["12.34", "not-a-number"], scale=2)

    # Group out of range
    with pytest.raises(IndexError):
        a.group_sum([5], num_groups=3)


@pytest.mark.parametrize("scalar", [2**63, 2**64, 2**64 + 3, -(2**63) - 1, str(2**64), Decimal(2**64)])
def test_out_of_range_scalars_raise(scalar) -> None:
    a = FixedArray.from_strings(["1.00"], scale=2)
    for op in (a.add, a.sub, a.mul, a.div):
        with pytest.raises(OverflowError):
            op(scalar)


def test_sub_scalar_i64_min_raises() -> None:
    # -(-2**63) does not fit in i64
    with pytest.raises(OverflowError):
        FixedArray.from_raw([0], scale=0).sub(-(2**63))


@pytest.mark.parametrize("op", ["mul", "div"])
@pytest.mark.parametrize("use_scalar", [False, True])
def test_extreme_values_are_exact_or_raise(op: str, use_scalar: bool) -> None:
    """Across all scales and magnitudes: the exact answer or OverflowError, never a wrap."""
    rng = random.Random(987)
    outcomes = {"ok": 0, "overflow": 0}
    for _ in range(5_000):
        sa, sb, so = (rng.randint(0, 18) for _ in range(3))
        # Mix in powers of 2 and 10: those are what wrap i128 back into i64 range.
        a, b = (
            rng.choice([-1, 1])
            * rng.choice([rng.randint(1, 2 ** rng.randint(1, 63) - 1), 2 ** rng.randint(0, 62), 10 ** rng.randint(0, 18)])
            for _ in range(2)
        )
        x, y = Fraction(a, 10**sa), Fraction(b, 10**sb)
        exact = (x * y if op == "mul" else x / y) * 10**so
        expected = int(exact)  # truncates toward zero, like Rounding.DOWN

        rhs = Decimal(b).scaleb(-sb) if use_scalar else FixedArray.from_raw([b], scale=sb)
        call = getattr(FixedArray.from_raw([a], scale=sa), op)
        if -(2**63) <= expected < 2**63:
            assert call(rhs, out_scale=so, rounding=Rounding.DOWN).raw[0] == expected
            outcomes["ok"] += 1
        else:
            with pytest.raises(OverflowError):
                call(rhs, out_scale=so, rounding=Rounding.DOWN)
            outcomes["overflow"] += 1
    assert min(outcomes.values()) > 100


@pytest.mark.parametrize("values", [[""], ["", ""], ["1.00", ""], [" "]])
def test_empty_strings_raise(values: list[str]) -> None:
    with pytest.raises(ValueError):
        FixedArray.from_strings(values, scale=2)


def test_add_sub_scalar_is_exact() -> None:
    a = FixedArray.from_strings(["1.00"], scale=2)

    # Widens to the scalar's scale instead of rounding, like FixedArray + FixedArray
    assert (a + "0.005") == FixedArray.from_strings(["1.005"], scale=3)
    assert (a - Decimal("0.005")) == FixedArray.from_strings(["0.995"], scale=3)

    # Keeps the array's scale when the scalar already fits it exactly
    assert (a + "0.5000") == FixedArray.from_strings(["1.50"], scale=2)
    assert (a + 1) == FixedArray.from_strings(["2.00"], scale=2)

    with pytest.raises(ValueError):
        a + "0.0000000000000000001"  # needs scale 19


def test_reverse_sub_and_div() -> None:
    a = FixedArray.from_strings(["25.00", "-50.00", "3.00"], scale=2)

    # 100 - arr
    rsub = 100 - a
    assert rsub.scale == 2
    assert rsub.to_decimals() == [Decimal("75.00"), Decimal("150.00"), Decimal("97.00")]

    # Widens scale when left scalar has higher precision
    rsub_wide = "100.005" - a
    assert rsub_wide.scale == 3
    assert rsub_wide.to_decimals() == [Decimal("75.005"), Decimal("150.005"), Decimal("97.005")]

    # 100 / arr (ROUND_HALF_UP at scale 2: 100 / 3 = 33.33)
    rdiv = 100 / a
    assert rdiv.scale == 2
    assert rdiv.to_decimals() == [Decimal("4.00"), Decimal("-2.00"), Decimal("33.33")]

    # Explicit rounding on rdiv
    assert a.rdiv(100, out_scale=2, rounding=Rounding.CEIL).to_decimals() == [
        Decimal("4.00"),
        Decimal("-2.00"),
        Decimal("33.34"),
    ]

    # Division by zero
    with pytest.raises(ZeroDivisionError):
        _ = 100 / FixedArray.from_strings(["1.00", "0.00"], scale=2)


@pytest.mark.parametrize("bad", [0.1, 1.5, True, False])
def test_float_and_bool_scalars_rejected(bad) -> None:
    a = FixedArray.from_strings(["10.00"], scale=2)
    for fn in (
        lambda: a + bad,
        lambda: bad + a,
        lambda: a - bad,
        lambda: bad - a,
        lambda: a * bad,
        lambda: bad * a,
        lambda: a / bad,
        lambda: bad / a,
    ):
        with pytest.raises(TypeError):
            fn()


def test_extreme_decimal_exponents_do_not_hang() -> None:
    a = FixedArray.from_strings(["1.00"], scale=2)
    with pytest.raises(ValueError):
        _ = a + Decimal("1E-1000000")
    with pytest.raises(OverflowError):
        _ = a + Decimal("1E+1000000")


def test_from_raw_copy_semantics() -> None:
    buf = array("q", [100, 200])
    copied = FixedArray.from_raw(buf, scale=2)
    shared = FixedArray.from_raw(buf, scale=2, copy=False)

    buf[0] = 999
    assert copied.to_decimals() == [Decimal("1.00"), Decimal("2.00")]
    assert shared.to_decimals() == [Decimal("9.99"), Decimal("2.00")]


def test_from_bytes_trailing_newline() -> None:
    arr1 = FixedArray.from_bytes(b"10.00\n20.50\n", scale=2)
    assert arr1.to_decimals() == [Decimal("10.00"), Decimal("20.50")]

    arr2 = FixedArray.from_bytes(b"10.00\r\n-5.25\r\n", count=2, scale=2)
    assert arr2.to_decimals() == [Decimal("10.00"), Decimal("-5.25")]

    empty = FixedArray.from_bytes(b"", scale=2)
    assert len(empty) == 0
