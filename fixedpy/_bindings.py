import ctypes
import platform
from functools import lru_cache
from pathlib import Path

I64Ptr = ctypes.POINTER(ctypes.c_int64)
U32Ptr = ctypes.POINTER(ctypes.c_uint32)
U64Ptr = ctypes.POINTER(ctypes.c_uint64)
U8Ptr = ctypes.POINTER(ctypes.c_uint8)


def _native_lib_path() -> Path:
    system = platform.system()
    if system == "Darwin":
        filename = "libfixedpy.dylib"
    elif system == "Windows":
        filename = "fixedpy.dll"
    else:
        filename = "libfixedpy.so"
    return Path(__file__).resolve().parent / "_native" / filename


@lru_cache(maxsize=1)
def get_lib() -> ctypes.CDLL:
    """Load the compiled Odin shared library once and bind all C signatures."""
    lib_path = _native_lib_path()
    if not lib_path.exists():
        raise FileNotFoundError(
            f"Native Odin library not found at {lib_path}. "
            "Run `make build` in the project root to compile it."
        )

    lib = ctypes.CDLL(str(lib_path))

    # Elementwise arithmetic
    lib.fixedpy_add.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr, I64Ptr]
    lib.fixedpy_add.restype = ctypes.c_int32

    lib.fixedpy_sub.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr, I64Ptr]
    lib.fixedpy_sub.restype = ctypes.c_int32

    lib.fixedpy_add_scalar.argtypes = [ctypes.c_int64, I64Ptr, ctypes.c_int64, I64Ptr]
    lib.fixedpy_add_scalar.restype = ctypes.c_int32

    lib.fixedpy_sub_from_scalar.argtypes = [ctypes.c_int64, ctypes.c_int64, I64Ptr, I64Ptr]
    lib.fixedpy_sub_from_scalar.restype = ctypes.c_int32

    lib.fixedpy_neg.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr]
    lib.fixedpy_neg.restype = ctypes.c_int32

    lib.fixedpy_abs.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr]
    lib.fixedpy_abs.restype = ctypes.c_int32

    lib.fixedpy_quantize.argtypes = [
        ctypes.c_int64, I64Ptr, ctypes.c_int32, I64Ptr, ctypes.c_int32, ctypes.c_int32,
    ]
    lib.fixedpy_quantize.restype = ctypes.c_int32

    lib.fixedpy_mul.argtypes = [
        ctypes.c_int64,
        I64Ptr, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int32,
    ]
    lib.fixedpy_mul.restype = ctypes.c_int32

    lib.fixedpy_mul_scalar.argtypes = [
        ctypes.c_int64,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int64, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int32,
    ]
    lib.fixedpy_mul_scalar.restype = ctypes.c_int32

    lib.fixedpy_div.argtypes = [
        ctypes.c_int64,
        I64Ptr, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int32,
    ]
    lib.fixedpy_div.restype = ctypes.c_int32

    lib.fixedpy_div_scalar.argtypes = [
        ctypes.c_int64,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int64, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int32,
    ]
    lib.fixedpy_div_scalar.restype = ctypes.c_int32

    lib.fixedpy_div_from_scalar.argtypes = [
        ctypes.c_int64,
        ctypes.c_int64, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        I64Ptr, ctypes.c_int32,
        ctypes.c_int32,
    ]
    lib.fixedpy_div_from_scalar.restype = ctypes.c_int32

    # Aggregations
    lib.fixedpy_sum.argtypes = [
        ctypes.c_int64, I64Ptr, ctypes.POINTER(ctypes.c_uint64), I64Ptr,
    ]
    lib.fixedpy_sum.restype = ctypes.c_int32

    lib.fixedpy_min.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr]
    lib.fixedpy_min.restype = ctypes.c_int32

    lib.fixedpy_max.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr]
    lib.fixedpy_max.restype = ctypes.c_int32

    lib.fixedpy_mean.argtypes = [ctypes.c_int64, I64Ptr, ctypes.c_int32, I64Ptr]
    lib.fixedpy_mean.restype = ctypes.c_int32

    lib.fixedpy_cumsum.argtypes = [ctypes.c_int64, I64Ptr, I64Ptr]
    lib.fixedpy_cumsum.restype = ctypes.c_int32

    # Group-by
    lib.fixedpy_group_sum.argtypes = [
        ctypes.c_int64, I64Ptr, U32Ptr, ctypes.c_uint32, I64Ptr, U64Ptr,
    ]
    lib.fixedpy_group_sum.restype = ctypes.c_int32

    lib.fixedpy_group_min_max.argtypes = [
        ctypes.c_int64, I64Ptr, U32Ptr, ctypes.c_uint32, I64Ptr, I64Ptr, U64Ptr,
    ]
    lib.fixedpy_group_min_max.restype = ctypes.c_int32

    # Parsing
    lib.fixedpy_parse_delimited.argtypes = [
        U8Ptr,
        ctypes.c_int64,
        ctypes.c_uint8,
        ctypes.c_int32,
        ctypes.c_int32,
        I64Ptr,
        ctypes.c_int64,
        I64Ptr,
    ]
    lib.fixedpy_parse_delimited.restype = ctypes.c_int32

    return lib
