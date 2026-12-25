from decimal import (
    Decimal,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
)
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
