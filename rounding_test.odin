package fixedpy

import "core:testing"

@(test)
test_div_round_half_up :: proc(t: ^testing.T) {
	q, err := div_round_i128(5, 2, .Half_Up)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, q, i128(3))

	q, err = div_round_i128(-5, 2, .Half_Up)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, q, i128(-3))

	q, err = div_round_i128(2499, 1000, .Half_Up)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, q, i128(2))

	q, err = div_round_i128(2500, 1000, .Half_Up)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, q, i128(3))
}

@(test)
test_div_round_half_even :: proc(t: ^testing.T) {
	// 2.5 -> 2 (even), 3.5 -> 4 (even), -2.5 -> -2, -3.5 -> -4
	q, _ := div_round_i128(5, 2, .Half_Even)
	testing.expect_value(t, q, i128(2))

	q, _ = div_round_i128(7, 2, .Half_Even)
	testing.expect_value(t, q, i128(4))

	q, _ = div_round_i128(-5, 2, .Half_Even)
	testing.expect_value(t, q, i128(-2))

	q, _ = div_round_i128(-7, 2, .Half_Even)
	testing.expect_value(t, q, i128(-4))
}

@(test)
test_div_round_down_floor_ceil :: proc(t: ^testing.T) {
	q, _ := div_round_i128(21, 10, .Down)
	testing.expect_value(t, q, i128(2))
	q, _ = div_round_i128(-21, 10, .Down)
	testing.expect_value(t, q, i128(-2))

	q, _ = div_round_i128(21, 10, .Floor)
	testing.expect_value(t, q, i128(2))
	q, _ = div_round_i128(-21, 10, .Floor)
	testing.expect_value(t, q, i128(-3))

	q, _ = div_round_i128(21, 10, .Ceil)
	testing.expect_value(t, q, i128(3))
	q, _ = div_round_i128(-21, 10, .Ceil)
	testing.expect_value(t, q, i128(-2))

	_, err := div_round_i128(10, 0, .Half_Up)
	testing.expect_value(t, err, Error_Code.Division_By_Zero)
}
