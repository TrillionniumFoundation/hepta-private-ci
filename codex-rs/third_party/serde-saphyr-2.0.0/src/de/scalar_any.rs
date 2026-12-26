//! Scalar inference is a leaf operation of the streaming deserializer.
//!
//! Keep its scratch space out of recursive sequence and mapping frames. The
//! already-peeked value, original event source, options, and visitor are unchanged.

use super::EffectiveScalar;
use super::YamlDeserializer;
use crate::de::error::Error;
use crate::de::tags::SfTag;
use crate::parse_scalars::compatibility_leading_zero_integer;
use crate::parse_scalars::leading_zero_decimal;
use crate::parse_scalars::parse_int_signed;
use crate::parse_scalars::parse_int_unsigned;
use crate::parse_scalars::parse_strict_bool;
use crate::parse_scalars::parse_yaml11_bool;
use crate::parse_scalars::scalar_is_null;
use crate::parse_scalars::try_parse_float_incl_overflow;
use crate::parse_scalars::yaml_trim;
use granit_parser::ScalarStyle;
use serde_core::de::Deserializer as _;
use serde_core::de::Visitor;
use std::borrow::Cow;

impl<'de> YamlDeserializer<'de, '_> {
    // Inlining would put all scalar inference temporaries back into every
    // recursive container frame, including unoptimized builds.
    #[inline(never)]
    pub(super) fn deserialize_scalar_any<V: Visitor<'de>>(
        mut self,
        (value, tag, style, location): EffectiveScalar<'de>,
        visitor: V,
    ) -> Result<V::Value, Error> {
        #[cfg(feature = "hepta-legacy-scalars")]
        let tag = crate::de::hepta_typed::untyped_scalar_tag(self.ev, tag)?;
        // Explicit scalar types take precedence over implicit null and string inference,
        // including for quoted and block scalars buffered by Serde's flatten support.
        match tag {
            SfTag::Null => {
                let _ = self.take_scalar_event()?;
                return visitor.visit_unit();
            }
            SfTag::Bool => return self.deserialize_bool(visitor),
            SfTag::Int if yaml_trim(&value).starts_with('-') => {
                return self.deserialize_i64(visitor);
            }
            SfTag::Int => return self.deserialize_u64(visitor),
            SfTag::Float => {
                let view = self.take_scalar_view()?;
                let value = try_parse_float_incl_overflow(
                    &view.effective,
                    view.location,
                    view.tag,
                    self.cfg.angle_conversions,
                )
                .ok_or(Error::InvalidScalar {
                    ty: "floating point",
                    location: view.location,
                })?;
                return self.visit_typeless_float(
                    value,
                    view.raw.into_owned(),
                    view.location,
                    visitor,
                );
            }
            _ => {}
        }
        let is_plain = matches!(style, ScalarStyle::Plain);
        // String tags (!!str and !) preserve null-like text (null, ~, empty).
        if scalar_is_null(&tag, &value, &style) {
            let _ = self.ev.next()?; // consume
            return visitor.visit_unit();
        }
        if !is_plain || !tag.can_parse_into_string() || tag == SfTag::Binary || tag.forces_string()
        {
            // For string-ish scalars, rely on the parser's own zero-copy capability:
            // if the scalar is returned as `Cow::Borrowed`, we can pass it through.
            // Otherwise we fall back to owning.
            if tag == SfTag::Binary && !self.cfg.ignore_binary_tag_for_string {
                return visitor.visit_string(self.take_string_scalar()?);
            }
            if !(tag.can_parse_into_string()
                || self.cfg.ignore_binary_tag_for_string && tag == SfTag::Binary)
            {
                return Err(Error::TaggedScalarCannotDeserializeIntoString { location });
            }

            let (cow, _tag2, _location) = self.take_scalar_cow_event()?;
            return match cow {
                Cow::Borrowed(b) => visitor.visit_borrowed_str(b),
                Cow::Owned(s) => visitor.visit_string(s),
            };
        }

        // Consume the scalar and attempt typed parses in order: bool -> int -> float.
        // Parse the effective value, but keep the raw source text for diagnostics.
        let view = self.take_scalar_view()?;
        let effective = view.effective;
        let location = view.location;

        // Try booleans.
        if self.cfg.strict_booleans {
            let tt = yaml_trim(&effective);
            if let Some(value) = parse_strict_bool(tt) {
                return visitor.visit_bool(value);
            }
            // otherwise not a bool in strict mode; continue to numbers/float/string
        } else if let Ok(b) = parse_yaml11_bool(&effective) {
            return visitor.visit_bool(b);
        }

        // Try integers: signed if leading '-', else unsigned, using 64-bit visitors.
        let t = yaml_trim(&effective);
        if t.starts_with('-') {
            if (!leading_zero_decimal(t) || self.cfg.legacy_octal_numbers)
                && let Ok(v) =
                    parse_int_signed::<i64>(t, "i64", location, self.cfg.legacy_octal_numbers)
            {
                return visitor.visit_i64(v);
            }
        } else {
            if let Ok(v) =
                parse_int_unsigned::<u64>(t, "u64", location, self.cfg.legacy_octal_numbers)
            {
                return visitor.visit_u64(v);
            }
        }

        // The previous Value deserializer tried 128-bit integers before
        // floating-point inference. Its Value visitor rejects those outside
        // 64 bits, whereas a typed i128/u128 visitor can still accept them.
        // Keep that distinction instead of rejecting every large decimal
        // or silently rounding a valid integer into an f64.
        if cfg!(feature = "hepta-legacy-scalars") {
            if t.starts_with('-') {
                if let Ok(value) =
                    parse_int_signed::<i128>(t, "i128", location, self.cfg.legacy_octal_numbers)
                {
                    return visitor.visit_i128(value);
                }
            } else if let Ok(value) =
                parse_int_unsigned::<u128>(t, "u128", location, self.cfg.legacy_octal_numbers)
            {
                return visitor.visit_u128(value);
            }
        }

        // Try float per YAML 1.2 forms, treating an f64-overflowing literal (e.g.
        // `1e999`) as non-finite too, so both shapes are handled consistently below.
        // The opt-in legacy path keeps leading-zero integers as strings and
        // uses finite inference; explicit YAML infinities remain supported.
        let float =
            if cfg!(feature = "hepta-legacy-scalars") && compatibility_leading_zero_integer(t) {
                None
            } else {
                try_parse_float_incl_overflow(&effective, location, tag, self.cfg.angle_conversions)
            };
        if let Some(v) = float {
            return self.visit_typeless_float(v, view.raw.into_owned(), location, visitor);
        }

        // Fallback: treat as string as-is, preserving zero-copy borrowing when the
        // parser handed us a slice of the original input.
        match effective {
            Cow::Borrowed(b) => visitor.visit_borrowed_str(b),
            Cow::Owned(s) => visitor.visit_string(s),
        }
    }
}
