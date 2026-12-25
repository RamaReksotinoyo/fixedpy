package fixedpy

import "core:testing"

@(test)
test_group_sum_and_min_max :: proc(t: ^testing.T) {
	vals := [?]i64{100, 200, -50, 300, 50}
	gids := [?]u32{0, 1, 0, 1, 2}

	sums: [3]i64
	counts: [3]u64
	testing.expect_value(t, group_sum(vals[:], gids[:], sums[:], counts[:]), Error_Code.Ok)
	testing.expect_value(t, sums[0], i64(50))
	testing.expect_value(t, sums[1], i64(500))
	testing.expect_value(t, sums[2], i64(50))
	testing.expect_value(t, counts[0], u64(2))
	testing.expect_value(t, counts[1], u64(2))
	testing.expect_value(t, counts[2], u64(1))

	mins: [3]i64
	maxs: [3]i64
	testing.expect_value(t, group_min_max(vals[:], gids[:], mins[:], maxs[:], counts[:]), Error_Code.Ok)
	testing.expect_value(t, mins[0], i64(-50))
	testing.expect_value(t, maxs[0], i64(100))
	testing.expect_value(t, mins[1], i64(200))
	testing.expect_value(t, maxs[1], i64(300))

	bad_gids := [?]u32{0, 99}
	small_vals := [?]i64{1, 2}
	testing.expect_value(t, group_sum(small_vals[:], bad_gids[:], sums[:], nil), Error_Code.Group_Out_Of_Range)
}
