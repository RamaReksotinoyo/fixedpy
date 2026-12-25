package fixedpy

add_slice :: proc "contextless" (a, b, out: []i64) -> Error_Code {
	if len(a) != len(b) || len(a) != len(out) {
		return .Invalid_Arg
	}
	for i in 0 ..< len(a) {
		v, ok := to_i64_checked(i128(a[i]) + i128(b[i]))
		if !ok {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

sub_slice :: proc "contextless" (a, b, out: []i64) -> Error_Code {
	if len(a) != len(b) || len(a) != len(out) {
		return .Invalid_Arg
	}
	for i in 0 ..< len(a) {
		v, ok := to_i64_checked(i128(a[i]) - i128(b[i]))
		if !ok {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

add_scalar :: proc "contextless" (a: []i64, scalar: i64, out: []i64) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	s := i128(scalar)
	for i in 0 ..< len(a) {
		v, ok := to_i64_checked(i128(a[i]) + s)
		if !ok {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

sub_from_scalar :: proc "contextless" (scalar: i64, a: []i64, out: []i64) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	s := i128(scalar)
	for i in 0 ..< len(a) {
		v, ok := to_i64_checked(s - i128(a[i]))
		if !ok {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

neg_slice :: proc "contextless" (a, out: []i64) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	for i in 0 ..< len(a) {
		if a[i] == min(i64) {
			return .Overflow
		}
		out[i] = -a[i]
	}
	return .Ok
}

abs_slice :: proc "contextless" (a, out: []i64) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	for i in 0 ..< len(a) {
		if a[i] == min(i64) {
			return .Overflow
		}
		out[i] = -a[i] if a[i] < 0 else a[i]
	}
	return .Ok
}

quantize_slice :: proc "contextless" (
	a:         []i64,
	src_scale: i32,
	out:       []i64,
	dst_scale: i32,
	mode:      Rounding,
) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	if !is_valid_scale(src_scale) || !is_valid_scale(dst_scale) {
		return .Invalid_Scale
	}

	if src_scale == dst_scale {
		for i in 0 ..< len(a) {
			out[i] = a[i]
		}
		return .Ok
	}

	if dst_scale > src_scale {
		factor, ok := pow10_i128(dst_scale - src_scale)
		if !ok {
			return .Invalid_Scale
		}
		for i in 0 ..< len(a) {
			v, fits := to_i64_checked(i128(a[i]) * factor)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	denom, ok := pow10_i128(src_scale - dst_scale)
	if !ok {
		return .Invalid_Scale
	}
	for i in 0 ..< len(a) {
		q, err := div_round_i128(i128(a[i]), denom, mode)
		if err != .Ok {
			return err
		}
		v, fits := to_i64_checked(q)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

mul_slice :: proc "contextless" (
	a:         []i64,
	scale_a:   i32,
	b:         []i64,
	scale_b:   i32,
	out:       []i64,
	out_scale: i32,
	mode:      Rounding,
) -> Error_Code {
	if len(a) != len(b) || len(a) != len(out) {
		return .Invalid_Arg
	}
	if !is_valid_scale(scale_a) || !is_valid_scale(scale_b) || !is_valid_scale(out_scale) {
		return .Invalid_Scale
	}

	shift := (scale_a + scale_b) - out_scale
	if shift == 0 {
		for i in 0 ..< len(a) {
			v, fits := to_i64_checked(i128(a[i]) * i128(b[i]))
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	if shift > 0 {
		denom, ok := pow10_i128(shift)
		if !ok {
			return .Invalid_Scale
		}
		for i in 0 ..< len(a) {
			q, err := div_round_i128(i128(a[i]) * i128(b[i]), denom, mode)
			if err != .Ok {
				return err
			}
			v, fits := to_i64_checked(q)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	factor, ok := pow10_i128(-shift)
	if !ok {
		return .Invalid_Scale
	}
	for i in 0 ..< len(a) {
		// If the product alone exceeds i64, scaling it up can only overflow further.
		p, p_fits := to_i64_checked(i128(a[i]) * i128(b[i]))
		if !p_fits {
			return .Overflow
		}
		v, fits := to_i64_checked(i128(p) * factor)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

mul_scalar :: proc "contextless" (
	a:         []i64,
	scale_a:   i32,
	scalar:    i64,
	scale_s:   i32,
	out:       []i64,
	out_scale: i32,
	mode:      Rounding,
) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	if !is_valid_scale(scale_a) || !is_valid_scale(scale_s) || !is_valid_scale(out_scale) {
		return .Invalid_Scale
	}

	s := i128(scalar)
	shift := (scale_a + scale_s) - out_scale
	if shift == 0 {
		for i in 0 ..< len(a) {
			v, fits := to_i64_checked(i128(a[i]) * s)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	if shift > 0 {
		denom, ok := pow10_i128(shift)
		if !ok {
			return .Invalid_Scale
		}
		for i in 0 ..< len(a) {
			q, err := div_round_i128(i128(a[i]) * s, denom, mode)
			if err != .Ok {
				return err
			}
			v, fits := to_i64_checked(q)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	factor, ok := pow10_i128(-shift)
	if !ok {
		return .Invalid_Scale
	}
	for i in 0 ..< len(a) {
		// If the product alone exceeds i64, scaling it up can only overflow further.
		p, p_fits := to_i64_checked(i128(a[i]) * s)
		if !p_fits {
			return .Overflow
		}
		v, fits := to_i64_checked(i128(p) * factor)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

div_slice :: proc "contextless" (
	a:         []i64,
	scale_a:   i32,
	b:         []i64,
	scale_b:   i32,
	out:       []i64,
	out_scale: i32,
	mode:      Rounding,
) -> Error_Code {
	if len(a) != len(b) || len(a) != len(out) {
		return .Invalid_Arg
	}
	if !is_valid_scale(scale_a) || !is_valid_scale(scale_b) || !is_valid_scale(out_scale) {
		return .Invalid_Scale
	}

	// Exact result: (a / 10^scale_a) / (b / 10^scale_b) * 10^out_scale
	shift := out_scale + scale_b - scale_a
	if shift >= 0 {
		factor, ok := pow10_i128(shift)
		if !ok {
			return .Invalid_Scale
		}
		// Beyond this, a * factor exceeds i128. The quotient would then be at least
		// 2^127 / 2^63 = 2^64, so it could never fit in i64 anyway.
		limit := max(i128) / factor
		for i in 0 ..< len(a) {
			if b[i] == 0 {
				return .Division_By_Zero
			}
			n := i128(a[i])
			if n > limit || n < -limit {
				return .Overflow
			}
			q, err := div_round_i128(n * factor, i128(b[i]), mode)
			if err != .Ok {
				return err
			}
			v, fits := to_i64_checked(q)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	denom_factor, ok := pow10_i128(-shift)
	if !ok {
		return .Invalid_Scale
	}
	for i in 0 ..< len(a) {
		if b[i] == 0 {
			return .Division_By_Zero
		}
		q, err := div_round_i128(i128(a[i]), i128(b[i]) * denom_factor, mode)
		if err != .Ok {
			return err
		}
		v, fits := to_i64_checked(q)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

div_scalar :: proc "contextless" (
	a:         []i64,
	scale_a:   i32,
	scalar:    i64,
	scale_s:   i32,
	out:       []i64,
	out_scale: i32,
	mode:      Rounding,
) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	if !is_valid_scale(scale_a) || !is_valid_scale(scale_s) || !is_valid_scale(out_scale) {
		return .Invalid_Scale
	}
	if scalar == 0 {
		return .Division_By_Zero
	}

	s := i128(scalar)
	shift := out_scale + scale_s - scale_a
	if shift >= 0 {
		factor, ok := pow10_i128(shift)
		if !ok {
			return .Invalid_Scale
		}
		// Beyond this, a * factor exceeds i128. The quotient would then be at least
		// 2^127 / 2^63 = 2^64, so it could never fit in i64 anyway.
		limit := max(i128) / factor
		for i in 0 ..< len(a) {
			n := i128(a[i])
			if n > limit || n < -limit {
				return .Overflow
			}
			q, err := div_round_i128(n * factor, s, mode)
			if err != .Ok {
				return err
			}
			v, fits := to_i64_checked(q)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	denom_factor, ok := pow10_i128(-shift)
	if !ok {
		return .Invalid_Scale
	}
	den := s * denom_factor
	for i in 0 ..< len(a) {
		q, err := div_round_i128(i128(a[i]), den, mode)
		if err != .Ok {
			return err
		}
		v, fits := to_i64_checked(q)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}

div_from_scalar :: proc "contextless" (
	scalar:    i64,
	scale_s:   i32,
	a:         []i64,
	scale_a:   i32,
	out:       []i64,
	out_scale: i32,
	mode:      Rounding,
) -> Error_Code {
	if len(a) != len(out) {
		return .Invalid_Arg
	}
	if !is_valid_scale(scale_s) || !is_valid_scale(scale_a) || !is_valid_scale(out_scale) {
		return .Invalid_Scale
	}

	// Exact result: (scalar / 10^scale_s) / (a / 10^scale_a) * 10^out_scale
	s := i128(scalar)
	shift := out_scale + scale_a - scale_s
	if shift >= 0 {
		factor, ok := pow10_i128(shift)
		if !ok {
			return .Invalid_Scale
		}
		limit := max(i128) / factor
		if s > limit || s < -limit {
			// Check for division by zero first so 100 / 0 always raises ZeroDivisionError.
			for i in 0 ..< len(a) {
				if a[i] == 0 {
					return .Division_By_Zero
				}
			}
			return .Overflow if len(a) > 0 else .Ok
		}
		num := s * factor
		for i in 0 ..< len(a) {
			if a[i] == 0 {
				return .Division_By_Zero
			}
			q, err := div_round_i128(num, i128(a[i]), mode)
			if err != .Ok {
				return err
			}
			v, fits := to_i64_checked(q)
			if !fits {
				return .Overflow
			}
			out[i] = v
		}
		return .Ok
	}

	denom_factor, ok := pow10_i128(-shift)
	if !ok {
		return .Invalid_Scale
	}
	for i in 0 ..< len(a) {
		if a[i] == 0 {
			return .Division_By_Zero
		}
		q, err := div_round_i128(s, i128(a[i]) * denom_factor, mode)
		if err != .Ok {
			return err
		}
		v, fits := to_i64_checked(q)
		if !fits {
			return .Overflow
		}
		out[i] = v
	}
	return .Ok
}
