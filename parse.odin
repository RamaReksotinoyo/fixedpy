package fixedpy

// Parses a single ASCII decimal string (e.g. "123.45", "-0.005", "+100", ".5")
// into a fixed-point i64 at `scale`, applying `mode` if extra fractional digits exist.
parse_fixed_bytes :: proc "contextless" (
	raw:   []u8,
	scale: i32,
	mode:  Rounding,
) -> (i64, Error_Code) {
	if !is_valid_scale(scale) {
		return 0, .Invalid_Scale
	}

	// Trim ASCII whitespace.
	start := 0
	end := len(raw)
	for start < end && (raw[start] == ' ' || raw[start] == '\t' || raw[start] == '\r' || raw[start] == '\n') {
		start += 1
	}
	for end > start && (raw[end - 1] == ' ' || raw[end - 1] == '\t' || raw[end - 1] == '\r' || raw[end - 1] == '\n') {
		end -= 1
	}
	if start == end {
		return 0, .Parse_Error
	}

	s := raw[start:end]
	idx := 0
	neg := false
	if s[idx] == '-' {
		neg = true
		idx += 1
	} else if s[idx] == '+' {
		idx += 1
	}
	if idx == len(s) {
		return 0, .Parse_Error
	}

	// Parse integer part.
	int_part: i128 = 0
	has_digits := false
	for idx < len(s) {
		c := s[idx]
		if c >= '0' && c <= '9' {
			has_digits = true
			int_part = int_part * 10 + i128(c - '0')
			// Guard against absurdly long integer strings overflowing i128.
			if int_part > i128(max(i64)) + 1 {
				return 0, .Overflow
			}
			idx += 1
		} else if c == '_' {
			idx += 1
		} else {
			break
		}
	}

	// Parse optional fractional part.
	frac_part: i128 = 0
	frac_digits: i32 = 0
	extra_first: u8 = 0
	extra_has_nonzero_after := false
	has_extra := false

	if idx < len(s) && s[idx] == '.' {
		idx += 1
		for idx < len(s) {
			c := s[idx]
			if c >= '0' && c <= '9' {
				has_digits = true
				if frac_digits < scale {
					frac_part = frac_part * 10 + i128(c - '0')
					frac_digits += 1
				} else if !has_extra {
					has_extra = true
					extra_first = c - '0'
				} else if c != '0' {
					extra_has_nonzero_after = true
				}
				idx += 1
			} else if c == '_' {
				idx += 1
			} else {
				return 0, .Parse_Error
			}
		}
	}

	if idx != len(s) || !has_digits {
		return 0, .Parse_Error
	}

	// Pad remaining fractional digits up to `scale`.
	if frac_digits < scale {
		pad, ok := pow10_i128(scale - frac_digits)
		if !ok {
			return 0, .Invalid_Scale
		}
		frac_part *= pad
	}

	scale_mul, ok := pow10_i128(scale)
	if !ok {
		return 0, .Invalid_Scale
	}

	mag := int_part * scale_mul + frac_part

	// Apply rounding if there were non-zero extra fractional digits.
	has_remainder := has_extra && (extra_first != 0 || extra_has_nonzero_after)
	if has_remainder {
		inc: i128 = 0
		switch mode {
		case .Down:
			inc = 0
		case .Floor:
			inc = 1 if neg else 0
		case .Ceil:
			inc = 0 if neg else 1
		case .Half_Up:
			if extra_first >= 5 {
				inc = 1
			}
		case .Half_Even:
			if extra_first > 5 || (extra_first == 5 && extra_has_nonzero_after) {
				inc = 1
			} else if extra_first == 5 && (mag & 1) != 0 {
				inc = 1
			}
		}
		mag += inc
	}

	signed := -mag if neg else mag
	v, fits := to_i64_checked(signed)
	if !fits {
		return 0, .Overflow
	}
	return v, .Ok
}

// Parses a buffer of `delim`-separated ASCII decimal strings directly into `out`.
parse_delimited_strings :: proc "contextless" (
	buf:   []u8,
	delim: u8,
	scale: i32,
	mode:  Rounding,
	out:   []i64,
) -> (int, Error_Code) {
	if !is_valid_scale(scale) {
		return 0, .Invalid_Scale
	}
	if len(buf) == 0 {
		return 0, .Ok
	}

	count := 0
	start := 0
	for i := 0; i <= len(buf); i += 1 {
		if i == len(buf) || buf[i] == delim {
			if count >= len(out) {
				return count, .Invalid_Arg
			}
			v, err := parse_fixed_bytes(buf[start:i], scale, mode)
			if err != .Ok {
				return count, err
			}
			out[count] = v
			count += 1
			start = i + 1
		}
	}

	return count, .Ok
}
