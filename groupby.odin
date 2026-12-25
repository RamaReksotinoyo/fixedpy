package fixedpy

// Accumulates values by integer group_id in [0, len(out_sums)).
// Overflow-checked on every addition; optionally populates out_counts when non-empty.
group_sum :: proc "contextless" (
	values:     []i64,
	group_ids:  []u32,
	out_sums:   []i64,
	out_counts: []u64,
) -> Error_Code {
	if len(values) != len(group_ids) {
		return .Invalid_Arg
	}
	has_counts := len(out_counts) > 0
	if has_counts && len(out_counts) != len(out_sums) {
		return .Invalid_Arg
	}

	num_groups := u32(len(out_sums))
	for g in 0 ..< len(out_sums) {
		out_sums[g] = 0
	}
	if has_counts {
		for g in 0 ..< len(out_counts) {
			out_counts[g] = 0
		}
	}

	for i in 0 ..< len(values) {
		gid := group_ids[i]
		if gid >= num_groups {
			return .Group_Out_Of_Range
		}
		next, fits := to_i64_checked(i128(out_sums[gid]) + i128(values[i]))
		if !fits {
			return .Overflow
		}
		out_sums[gid] = next
		if has_counts {
			out_counts[gid] += 1
		}
	}

	return .Ok
}

// Computes per-group min, max, and count in a single pass.
group_min_max :: proc "contextless" (
	values:     []i64,
	group_ids:  []u32,
	out_mins:   []i64,
	out_maxs:   []i64,
	out_counts: []u64,
) -> Error_Code {
	if len(values) != len(group_ids) {
		return .Invalid_Arg
	}
	num_groups := len(out_mins)
	if len(out_maxs) != num_groups || len(out_counts) != num_groups {
		return .Invalid_Arg
	}

	for g in 0 ..< num_groups {
		out_mins[g] = 0
		out_maxs[g] = 0
		out_counts[g] = 0
	}

	limit := u32(num_groups)
	for i in 0 ..< len(values) {
		gid := group_ids[i]
		if gid >= limit {
			return .Group_Out_Of_Range
		}
		v := values[i]
		if out_counts[gid] == 0 {
			out_mins[gid] = v
			out_maxs[gid] = v
		} else {
			if v < out_mins[gid] {
				out_mins[gid] = v
			}
			if v > out_maxs[gid] {
				out_maxs[gid] = v
			}
		}
		out_counts[gid] += 1
	}

	return .Ok
}
