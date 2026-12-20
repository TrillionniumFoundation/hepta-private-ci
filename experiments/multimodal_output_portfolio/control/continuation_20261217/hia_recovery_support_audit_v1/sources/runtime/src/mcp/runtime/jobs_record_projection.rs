// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Validate command strings while retaining only the ownership a reader needs.
use serde::de::{Deserializer, Visitor};
use serde::{Deserialize, Serialize};
use std::borrow::Cow;
use std::fmt;

// Unlike IgnoredAny this rejects numbers, arrays, objects, booleans and null.
// Plain JSON strings borrow the input. Escaped strings retain their decoded
// data so selected originals can be materialized without a second parse.
#[derive(Serialize)]
#[serde(transparent)]
pub(super) struct BorrowedJobString<'a>(Cow<'a, str>);

impl BorrowedJobString<'_> {
	pub(super) fn into_owned(self) -> String {
		self.0.into_owned()
	}

	#[cfg(test)]
	pub(super) fn is_borrowed(&self) -> bool {
		matches!(self.0, Cow::Borrowed(_))
	}
}

impl<'de> Deserialize<'de> for BorrowedJobString<'de> {
	fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
		struct StringVisitor;

		impl<'de> Visitor<'de> for StringVisitor {
			type Value = BorrowedJobString<'de>;

			fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
				formatter.write_str("a string")
			}

			fn visit_borrowed_str<E: serde::de::Error>(
				self,
				value: &'de str,
			) -> Result<Self::Value, E> {
				Ok(BorrowedJobString(Cow::Borrowed(value)))
			}

			fn visit_str<E: serde::de::Error>(self, value: &str) -> Result<Self::Value, E> {
				Ok(BorrowedJobString(Cow::Owned(value.to_owned())))
			}

			fn visit_string<E: serde::de::Error>(self, value: String) -> Result<Self::Value, E> {
				Ok(BorrowedJobString(Cow::Owned(value)))
			}
		}

		deserializer.deserialize_str(StringVisitor)
	}
}

// Inventory never returns private command text, including escaped text that
// cannot borrow the JSON buffer. Validate the same string type without copying
// the decoder's scratch string or keeping private payloads until the scan ends.
// IgnoredAny would also admit numbers, objects and null and is not equivalent.
#[cfg(unix)]
pub(super) struct ValidatedJobString;

#[cfg(unix)]
impl<'de> Deserialize<'de> for ValidatedJobString {
	fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
		struct StringVisitor;

		impl<'de> Visitor<'de> for StringVisitor {
			type Value = ValidatedJobString;

			fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
				formatter.write_str("a string")
			}

			fn visit_str<E: serde::de::Error>(self, _value: &str) -> Result<Self::Value, E> {
				Ok(ValidatedJobString)
			}
		}

		deserializer.deserialize_str(StringVisitor)
	}
}
