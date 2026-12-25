from enum import IntEnum


class Rounding(IntEnum):
    """Rounding modes matching Python's stdlib ``decimal`` module."""

    HALF_UP = 0    # Away from zero on .5 ties (decimal.ROUND_HALF_UP)
    HALF_EVEN = 1  # Banker's rounding (decimal.ROUND_HALF_EVEN)
    DOWN = 2       # Truncate toward zero (decimal.ROUND_DOWN)
    FLOOR = 3      # Toward -infinity (decimal.ROUND_FLOOR)
    CEIL = 4       # Toward +infinity (decimal.ROUND_CEIL)


class ErrorCode(IntEnum):
    """Status codes returned across the Odin C ABI."""

    OK = 0
    INVALID_ARG = 1
    INVALID_SCALE = 2
    OVERFLOW = 3
    DIVISION_BY_ZERO = 4
    PARSE_ERROR = 5
    EMPTY_ARRAY = 6
    GROUP_OUT_OF_RANGE = 7


def check_status(code: int, context: str = "fixedpy") -> None:
    """Translate an Odin ErrorCode into the appropriate Python exception."""
    match ErrorCode(code):
        case ErrorCode.OK:
            return
        case ErrorCode.OVERFLOW:
            raise OverflowError(f"{context}: fixed-point i64 overflow")
        case ErrorCode.DIVISION_BY_ZERO:
            raise ZeroDivisionError(f"{context}: division by zero")
        case ErrorCode.INVALID_SCALE:
            raise ValueError(f"{context}: scale must be between 0 and 18")
        case ErrorCode.PARSE_ERROR:
            raise ValueError(f"{context}: failed to parse decimal string")
        case ErrorCode.EMPTY_ARRAY:
            raise ValueError(f"{context}: operation requires a non-empty array")
        case ErrorCode.GROUP_OUT_OF_RANGE:
            raise IndexError(f"{context}: group_id out of range [0, num_groups)")
        case ErrorCode.INVALID_ARG:
            raise ValueError(f"{context}: invalid argument or mismatched lengths")
