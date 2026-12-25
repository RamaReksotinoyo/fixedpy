package fixedpy

MAX_SCALE :: 18

Rounding :: enum i32 {
	Half_Up   = 0, // Away from zero on .5 ties (decimal.ROUND_HALF_UP)
	Half_Even = 1, // Banker's rounding (decimal.ROUND_HALF_EVEN)
	Down      = 2, // Truncate toward zero (decimal.ROUND_DOWN)
	Floor     = 3, // Toward -infinity (decimal.ROUND_FLOOR)
	Ceil      = 4, // Toward +infinity (decimal.ROUND_CEIL)
}

Error_Code :: enum i32 {
	Ok                 = 0,
	Invalid_Arg        = 1,
	Invalid_Scale      = 2,
	Overflow           = 3,
	Division_By_Zero   = 4,
	Parse_Error        = 5,
	Empty_Array        = 6,
	Group_Out_Of_Range = 7,
}

@(rodata)
POW10_TABLE := [MAX_SCALE + 1]i128 {
	1,
	10,
	100,
	1_000,
	10_000,
	100_000,
	1_000_000,
	10_000_000,
	100_000_000,
	1_000_000_000,
	10_000_000_000,
	100_000_000_000,
	1_000_000_000_000,
	10_000_000_000_000,
	100_000_000_000_000,
	1_000_000_000_000_000,
	10_000_000_000_000_000,
	100_000_000_000_000_000,
	1_000_000_000_000_000_000,
}

is_valid_scale :: #force_inline proc "contextless" (scale: i32) -> bool {
	return scale >= 0 && scale <= MAX_SCALE
}

// Computes 10^exp in i128 for 0 <= exp <= 36 (10^36 < max(i128) ~ 1.7e38).
pow10_i128 :: #force_inline proc "contextless" (exp: i32) -> (i128, bool) {
	if exp < 0 || exp > 36 {
		return 0, false
	}
	if exp <= MAX_SCALE {
		return POW10_TABLE[exp], true
	}
	return POW10_TABLE[MAX_SCALE] * POW10_TABLE[exp - MAX_SCALE], true
}

to_i64_checked :: #force_inline proc "contextless" (v: i128) -> (i64, bool) {
	if v < i128(min(i64)) || v > i128(max(i64)) {
		return 0, false
	}
	return i64(v), true
}

// Exact integer division with Python decimal-compatible rounding modes.
div_round_i128 :: proc "contextless" (num: i128, den: i128, mode: Rounding) -> (i128, Error_Code) {
	if den == 0 {
		return 0, .Division_By_Zero
	}

	n := num
	d := den
	if d < 0 {
		n = -n
		d = -d
	}

	q := n / d
	r := n % d
	if r == 0 {
		return q, .Ok
	}

	switch mode {
	case .Down:
		return q, .Ok

	case .Floor:
		if n < 0 {
			return q - 1, .Ok
		}
		return q, .Ok

	case .Ceil:
		if n > 0 {
			return q + 1, .Ok
		}
		return q, .Ok

	case .Half_Up:
		abs_r := -r if r < 0 else r
		// Compare 2 * abs_r vs d without risking overflow when d is huge.
		half := d / 2
		is_odd := (d & 1) != 0
		round_away := (abs_r > half) || (!is_odd && abs_r == half)
		if round_away {
			return (q + 1 if n > 0 else q - 1), .Ok
		}
		return q, .Ok

	case .Half_Even:
		abs_r := -r if r < 0 else r
		half := d / 2
		is_odd := (d & 1) != 0
		if abs_r > half {
			return (q + 1 if n > 0 else q - 1), .Ok
		}
		if !is_odd && abs_r == half {
			// Exact tie: round away from zero only if q is odd.
			if (q & 1) != 0 {
				return (q + 1 if n > 0 else q - 1), .Ok
			}
		}
		return q, .Ok
	}

	return 0, .Invalid_Arg
}
