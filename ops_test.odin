package fixedpy

import "core:testing"

@(test)
test_add_sub_overflow :: proc(t: ^testing.T) {
	a := [?]i64{100_00, -50_00, 0}
	b := [?]i64{25_00, 50_00, 12_34}
	out: [3]i64

	testing.expect_value(t, add_slice(a[:], b[:], out[:]), Error_Code.Ok)
	testing.expect_value(t, out[0], i64(125_00))
	testing.expect_value(t, out[1], i64(0))
	testing.expect_value(t, out[2], i64(12_34))

	testing.expect_value(t, sub_slice(a[:], b[:], out[:]), Error_Code.Ok)
	testing.expect_value(t, out[0], i64(75_00))
	testing.expect_value(t, out[1], i64(-100_00))

	ov_a := [?]i64{max(i64)}
	ov_b := [?]i64{1}
	ov_out: [1]i64
	testing.expect_value(t, add_slice(ov_a[:], ov_b[:], ov_out[:]), Error_Code.Overflow)
}

@(test)
test_mul_div_quantize :: proc(t: ^testing.T) {
	// 100.0000 * 0.0250 = 2.5000 (scale 4)
	a := [?]i64{1_000_000, -333_333}
	out: [2]i64
	testing.expect_value(t, mul_scalar(a[:], 4, 250, 4, out[:], 4, .Half_Up), Error_Code.Ok)
	testing.expect_value(t, out[0], i64(25_000))
	// -33.3333 * 0.0250 = -0.8333325 -> -0.8333
	testing.expect_value(t, out[1], i64(-8_333))

	// Quantize scale 4 -> scale 2
	q_in := [?]i64{12_3450, -12_3450}
	q_out: [2]i64
	testing.expect_value(t, quantize_slice(q_in[:], 4, q_out[:], 2, .Half_Up), Error_Code.Ok)
	testing.expect_value(t, q_out[0], i64(12_35))
	testing.expect_value(t, q_out[1], i64(-12_35))

	// Division by zero
	d_in := [?]i64{100}
	d_zero := [?]i64{0}
	d_out: [1]i64
	testing.expect_value(t, div_slice(d_in[:], 2, d_zero[:], 2, d_out[:], 2, .Half_Up), Error_Code.Division_By_Zero)
}

@(test)
test_i128_intermediate_overflow :: proc(t: ^testing.T) {
	out: [1]i64

	// 2^62 * 2^62 * 10^18 wraps i128 to 0 if unchecked.
	big := [?]i64{1 << 62}
	testing.expect_value(t, mul_slice(big[:], 0, big[:], 0, out[:], 18, .Half_Up), Error_Code.Overflow)
	testing.expect_value(t, mul_scalar(big[:], 0, 1 << 62, 0, out[:], 18, .Half_Up), Error_Code.Overflow)

	// 332 * 10^36 exceeds i128.
	n := [?]i64{332}
	one := [?]i64{1_000_000_000_000_000_000}
	testing.expect_value(t, div_slice(n[:], 0, one[:], 18, out[:], 18, .Half_Up), Error_Code.Overflow)
	testing.expect_value(t, div_scalar(n[:], 0, one[0], 18, out[:], 18, .Half_Up), Error_Code.Overflow)

	// Same scales, but the result fits.
	n[0] = -9
	testing.expect_value(t, div_slice(n[:], 0, one[:], 18, out[:], 18, .Half_Up), Error_Code.Ok)
	testing.expect_value(t, out[0], i64(-9_000_000_000_000_000_000))
}

@(test)
test_reverse_scalar_ops :: proc(t: ^testing.T) {
	a := [?]i64{25_00, -50_00, 100_00}
	out: [3]i64

	testing.expect_value(t, sub_from_scalar(100_00, a[:], out[:]), Error_Code.Ok)
	testing.expect_value(t, out[0], i64(75_00))
	testing.expect_value(t, out[1], i64(150_00))
	testing.expect_value(t, out[2], i64(0))

	// 100 / [25.00, -50.00, 100.00] -> [4.00, -2.00, 1.00]
	testing.expect_value(t, div_from_scalar(100, 0, a[:], 2, out[:], 2, .Half_Up), Error_Code.Ok)
	testing.expect_value(t, out[0], i64(4_00))
	testing.expect_value(t, out[1], i64(-2_00))
	testing.expect_value(t, out[2], i64(1_00))

	// Division by zero takes precedence even if scalar * factor would overflow i128.
	zero := [?]i64{0}
	z_out: [1]i64
	testing.expect_value(t, div_from_scalar(332, 0, zero[:], 18, z_out[:], 18, .Half_Up), Error_Code.Division_By_Zero)
}
