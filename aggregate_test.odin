package fixedpy

import "core:testing"

@(test)
test_aggregations :: proc(t: ^testing.T) {
	a := [?]i64{100, -25, 50, 75}
	testing.expect_value(t, sum_slice(a[:]), i128(200))

	mn, err1 := min_slice(a[:])
	testing.expect_value(t, err1, Error_Code.Ok)
	testing.expect_value(t, mn, i64(-25))

	mx, err2 := max_slice(a[:])
	testing.expect_value(t, err2, Error_Code.Ok)
	testing.expect_value(t, mx, i64(100))

	avg, err3 := mean_slice(a[:], .Half_Up)
	testing.expect_value(t, err3, Error_Code.Ok)
	testing.expect_value(t, avg, i64(50))

	cs: [4]i64
	testing.expect_value(t, cumsum_slice(a[:], cs[:]), Error_Code.Ok)
	testing.expect_value(t, cs[0], i64(100))
	testing.expect_value(t, cs[1], i64(75))
	testing.expect_value(t, cs[2], i64(125))
	testing.expect_value(t, cs[3], i64(200))

	// Empty array handling
	empty: []i64
	_, empty_err := min_slice(empty)
	testing.expect_value(t, empty_err, Error_Code.Empty_Array)
}

@(test)
test_sum_exceeds_i64 :: proc(t: ^testing.T) {
	big := [?]i64{max(i64), max(i64)}
	expected := i128(max(i64)) * 2
	testing.expect_value(t, sum_slice(big[:]), expected)
}
