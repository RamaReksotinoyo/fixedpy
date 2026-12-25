package fixedpy

@(export)
fixedpy_add :: proc "c" (n: i64, a, b, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(add_slice(a[:cnt], b[:cnt], out[:cnt]))
}

@(export)
fixedpy_sub :: proc "c" (n: i64, a, b, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(sub_slice(a[:cnt], b[:cnt], out[:cnt]))
}

@(export)
fixedpy_add_scalar :: proc "c" (n: i64, a: [^]i64, scalar: i64, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(add_scalar(a[:cnt], scalar, out[:cnt]))
}

@(export)
fixedpy_sub_from_scalar :: proc "c" (n: i64, scalar: i64, a: [^]i64, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(sub_from_scalar(scalar, a[:cnt], out[:cnt]))
}

@(export)
fixedpy_neg :: proc "c" (n: i64, a, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(neg_slice(a[:cnt], out[:cnt]))
}

@(export)
fixedpy_abs :: proc "c" (n: i64, a, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(abs_slice(a[:cnt], out[:cnt]))
}

@(export)
fixedpy_quantize :: proc "c" (
	n:         i64,
	a:         [^]i64,
	src_scale: i32,
	out:       [^]i64,
	dst_scale: i32,
	mode:      i32,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(quantize_slice(a[:cnt], src_scale, out[:cnt], dst_scale, Rounding(mode)))
}

@(export)
fixedpy_mul :: proc "c" (
	n:         i64,
	a:         [^]i64,
	scale_a:   i32,
	b:         [^]i64,
	scale_b:   i32,
	out:       [^]i64,
	out_scale: i32,
	mode:      i32,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(mul_slice(a[:cnt], scale_a, b[:cnt], scale_b, out[:cnt], out_scale, Rounding(mode)))
}

@(export)
fixedpy_mul_scalar :: proc "c" (
	n:         i64,
	a:         [^]i64,
	scale_a:   i32,
	scalar:    i64,
	scale_s:   i32,
	out:       [^]i64,
	out_scale: i32,
	mode:      i32,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(mul_scalar(a[:cnt], scale_a, scalar, scale_s, out[:cnt], out_scale, Rounding(mode)))
}

@(export)
fixedpy_div :: proc "c" (
	n:         i64,
	a:         [^]i64,
	scale_a:   i32,
	b:         [^]i64,
	scale_b:   i32,
	out:       [^]i64,
	out_scale: i32,
	mode:      i32,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(div_slice(a[:cnt], scale_a, b[:cnt], scale_b, out[:cnt], out_scale, Rounding(mode)))
}

@(export)
fixedpy_div_scalar :: proc "c" (
	n:         i64,
	a:         [^]i64,
	scale_a:   i32,
	scalar:    i64,
	scale_s:   i32,
	out:       [^]i64,
	out_scale: i32,
	mode:      i32,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(div_scalar(a[:cnt], scale_a, scalar, scale_s, out[:cnt], out_scale, Rounding(mode)))
}

@(export)
fixedpy_div_from_scalar :: proc "c" (
	n:         i64,
	scalar:    i64,
	scale_s:   i32,
	a:         [^]i64,
	scale_a:   i32,
	out:       [^]i64,
	out_scale: i32,
	mode:      i32,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(div_from_scalar(scalar, scale_s, a[:cnt], scale_a, out[:cnt], out_scale, Rounding(mode)))
}

@(export)
fixedpy_sum :: proc "c" (n: i64, a: [^]i64, out_lo: ^u64, out_hi: ^i64) -> i32 {
	if n < 0 || out_lo == nil || out_hi == nil {
		return i32(Error_Code.Invalid_Arg)
	}
	total := sum_slice(a[:int(n)])
	bits := transmute(u128)total
	out_lo^ = u64(bits & 0xFFFF_FFFF_FFFF_FFFF)
	out_hi^ = i64(bits >> 64)
	return i32(Error_Code.Ok)
}

@(export)
fixedpy_min :: proc "c" (n: i64, a: [^]i64, out_val: ^i64) -> i32 {
	if n < 0 || out_val == nil {
		return i32(Error_Code.Invalid_Arg)
	}
	v, err := min_slice(a[:int(n)])
	if err != .Ok {
		return i32(err)
	}
	out_val^ = v
	return i32(Error_Code.Ok)
}

@(export)
fixedpy_max :: proc "c" (n: i64, a: [^]i64, out_val: ^i64) -> i32 {
	if n < 0 || out_val == nil {
		return i32(Error_Code.Invalid_Arg)
	}
	v, err := max_slice(a[:int(n)])
	if err != .Ok {
		return i32(err)
	}
	out_val^ = v
	return i32(Error_Code.Ok)
}

@(export)
fixedpy_mean :: proc "c" (n: i64, a: [^]i64, mode: i32, out_val: ^i64) -> i32 {
	if n < 0 || out_val == nil {
		return i32(Error_Code.Invalid_Arg)
	}
	v, err := mean_slice(a[:int(n)], Rounding(mode))
	if err != .Ok {
		return i32(err)
	}
	out_val^ = v
	return i32(Error_Code.Ok)
}

@(export)
fixedpy_cumsum :: proc "c" (n: i64, a, out: [^]i64) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	return i32(cumsum_slice(a[:cnt], out[:cnt]))
}

@(export)
fixedpy_group_sum :: proc "c" (
	n:          i64,
	values:     [^]i64,
	group_ids:  [^]u32,
	num_groups: u32,
	out_sums:   [^]i64,
	out_counts: [^]u64,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	ng := int(num_groups)
	counts_slice: []u64 = out_counts[:ng] if out_counts != nil else nil
	return i32(group_sum(values[:cnt], group_ids[:cnt], out_sums[:ng], counts_slice))
}

@(export)
fixedpy_group_min_max :: proc "c" (
	n:          i64,
	values:     [^]i64,
	group_ids:  [^]u32,
	num_groups: u32,
	out_mins:   [^]i64,
	out_maxs:   [^]i64,
	out_counts: [^]u64,
) -> i32 {
	if n < 0 {
		return i32(Error_Code.Invalid_Arg)
	}
	cnt := int(n)
	ng := int(num_groups)
	return i32(group_min_max(values[:cnt], group_ids[:cnt], out_mins[:ng], out_maxs[:ng], out_counts[:ng]))
}

@(export)
fixedpy_parse_delimited :: proc "c" (
	buf:        [^]u8,
	buf_len:    i64,
	delim:      u8,
	scale:      i32,
	mode:       i32,
	out:        [^]i64,
	out_cap:    i64,
	out_parsed: ^i64,
) -> i32 {
	if buf_len < 0 || out_cap < 0 || out_parsed == nil {
		return i32(Error_Code.Invalid_Arg)
	}
	parsed, err := parse_delimited_strings(buf[:int(buf_len)], delim, scale, Rounding(mode), out[:int(out_cap)])
	out_parsed^ = i64(parsed)
	return i32(err)
}
