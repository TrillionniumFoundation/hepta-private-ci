//! Sequence allocation bounds are checked while parsing untrusted history.
use serde::Deserialize;
use serde::Deserializer;
use serde::Serialize;
use serde::de::Error;
use serde::de::IgnoredAny;
use serde::de::SeqAccess;
use serde::de::Visitor;
use std::fmt;
use std::marker::PhantomData;

#[derive(Clone, Serialize)]
#[serde(transparent)]
pub(super) struct Bounded<T, const LIMIT: usize>(pub(super) Vec<T>);

impl<'de, T: Deserialize<'de>, const LIMIT: usize> Deserialize<'de> for Bounded<T, LIMIT> {
    fn deserialize<D: Deserializer<'de>>(decoder: D) -> Result<Self, D::Error> {
        struct BoundedVisitor<T, const LIMIT: usize>(PhantomData<T>);
        impl<'de, T: Deserialize<'de>, const LIMIT: usize> Visitor<'de> for BoundedVisitor<T, LIMIT> {
            type Value = Bounded<T, LIMIT>;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                write!(f, "at most {LIMIT} history entries")
            }
            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                let hinted = seq.size_hint().unwrap_or(0);
                if hinted > LIMIT {
                    return Err(A::Error::custom("history sequence bound"));
                }
                let mut rows = Vec::with_capacity(hinted);
                while rows.len() < LIMIT {
                    match seq.next_element()? {
                        Some(value) => rows.push(value),
                        None => return Ok(Bounded(rows)),
                    }
                }
                if seq.next_element::<IgnoredAny>()?.is_some() {
                    return Err(A::Error::custom("history sequence bound"));
                }
                Ok(Bounded(rows))
            }
        }
        decoder.deserialize_seq(BoundedVisitor::<T, LIMIT>(PhantomData))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;

    #[test]
    fn sequence_limit_is_enforced_during_deserialization() {
        let exact = serde_json::from_str::<Bounded<u8, 2>>("[7,8]").expect("bounded JSON");
        assert_eq!(exact.0, vec![7, 8]);
        assert!(serde_json::from_str::<Bounded<u8, 2>>("[7,8,9]").is_err());
        assert!(serde_json::from_str::<Bounded<u8, 0>>("[7]").is_err());
    }
}
