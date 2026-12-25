package fixedpy

// Exact sum in i128 so even summing millions of large i64 values never overflows.
sum_slice :: proc "contextless" (a: []i64) -> i128 {
	total: i128 = 0
	for v in a {
		total += i128(v)
	}
	return total
}

min_slice :: proc "contextless" (a: []i64) -> (i64, Error_Code) {
	if len(a) == 0 {
		return 0, .Empty_Array
	}
	m := a[0]
	for v in a[1:] {
		if v < m {
			m = v
		}
	}
	return m, .Ok
}

max_slice :: proc "contextless" (a: []i64) -> (i64, Error_Code) {
	if len(a) == 0 {
		return 0, .Empty_Array
	}
	m := a[0]
	for v in a[1:] {
		if v > m {
			m = v
		}
	}
	return m, .Ok
}

mean_slice :: proc "contextless" (a: []i64, mode: Rounding) -> (i64, Error_Code) {
	if len(a) == 0 {
		return 0, .Empty_Array
	}
	total := sum_slice(a)
	q, err := div_round_i128(total, i128(len(a)), mode)
	if err != .Ok {
		return 0, err
	}
	v, fits := to_i64_checked(q)
	if !fits {
		return 0, .Overflow
	}
	return v, .Ok
}

cumsum_slice :: proc "contextless" (a, out: []i64) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	acc: i128 = 0
	for i in 0 ..< len(a) {
		acc += i128(a[i])
		v, fits := to_i64_checked(acc)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}
