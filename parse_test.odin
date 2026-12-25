package fixedpy

import "core:testing"

@(test)
test_parse_fixed_bytes :: proc(t: ^testing.T) {
	v, err := parse_fixed_bytes(transmute([]u8)string("123.45"), 4, .Half_Up)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, v, i64(1_234_500))

	v, err = parse_fixed_bytes(transmute([]u8)string(" -0.0055 "), 2, .Half_Up)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, v, i64(-1))

	// Exact tie .005 -> HALF_EVEN rounds 0.005 to 0.00 (even), 0.015 to 0.02 (even)
	v, err = parse_fixed_bytes(transmute([]u8)string("0.005"), 2, .Half_Even)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, v, i64(0))

	v, err = parse_fixed_bytes(transmute([]u8)string("0.015"), 2, .Half_Even)
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, v, i64(2))

	_, bad := parse_fixed_bytes(transmute([]u8)string("abc"), 2, .Half_Up)
	testing.expect_value(t, bad, Error_Code.Parse_Error)
}

@(test)
test_parse_delimited :: proc(t: ^testing.T) {
	payload := transmute([]u8)string("10.5\n-2.25\n100")
	out: [3]i64
	n, err := parse_delimited_strings(payload, '\n', 2, .Half_Up, out[:])
	testing.expect_value(t, err, Error_Code.Ok)
	testing.expect_value(t, n, 3)
	testing.expect_value(t, out[0], i64(1050))
	testing.expect_value(t, out[1], i64(-225))
	testing.expect_value(t, out[2], i64(10000))
}
