//! Strict bounded startup claims. Parsing grants no owner or signature authority.
use serde::Deserialize;
use serde::Deserializer;
use serde::de::Error;
use serde::de::MapAccess;
use serde::de::SeqAccess;
use serde::de::Visitor;
use serde_json::Map;
use serde_json::Value;
use std::fmt;

pub(super) const MAX_DESCRIPTOR: usize = 1_048_576;
pub(super) fn invalid(error: impl fmt::Display) -> crate::AgentdError {
    crate::AgentdError::Invalid(format!("selected startup: {error}"))
}
struct StrictValue(Value);
impl<'de> Deserialize<'de> for StrictValue {
    fn deserialize<D: Deserializer<'de>>(de: D) -> Result<Self, D::Error> {
        struct Strict;
        impl<'de> Visitor<'de> for Strict {
            type Value = StrictValue;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("bounded claims with unique members and integer numeric values")
            }
            fn visit_unit<E: Error>(self) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Null))
            }
            fn visit_bool<E: Error>(self, v: bool) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Bool(v)))
            }
            fn visit_i64<E: Error>(self, v: i64) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::from(v)))
            }
            fn visit_u64<E: Error>(self, v: u64) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::from(v)))
            }
            fn visit_str<E: Error>(self, v: &str) -> Result<Self::Value, E> {
                if v.len() > 4096 {
                    return Err(E::custom("claim string bound"));
                }
                Ok(StrictValue(Value::String(v.to_owned())))
            }
            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                let mut values = Vec::new();
                while let Some(value) = seq.next_element::<StrictValue>()? {
                    if values.len() == 32_768 {
                        return Err(A::Error::custom("claim array bound"));
                    }
                    values.push(value.0);
                }
                Ok(StrictValue(Value::Array(values)))
            }
            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
                let mut values = Map::new();
                while let Some(key) = map.next_key::<String>()? {
                    if key.len() > 128 || values.len() == 64 || values.contains_key(&key) {
                        return Err(A::Error::custom("duplicate or unbounded claim member"));
                    }
                    values.insert(key, map.next_value::<StrictValue>()?.0);
                }
                Ok(StrictValue(Value::Object(values)))
            }
        }
        de.deserialize_any(Strict)
    }
}

pub(super) fn parse(bytes: &[u8]) -> Result<Value, crate::AgentdError> {
    if bytes.len() > MAX_DESCRIPTOR {
        return Err(invalid("descriptor exceeds one MiB"));
    }
    // The serde_json recursion limit remains enabled. Duplicate members are
    // rejected before Value can silently replace an earlier value.
    serde_json::from_slice::<StrictValue>(bytes)
        .map(|v| v.0)
        .map_err(invalid)
}

pub(super) fn exact<'a>(
    value: &'a Value,
    keys: &[&str],
) -> Result<&'a Map<String, Value>, crate::AgentdError> {
    let fields = value
        .as_object()
        .ok_or_else(|| invalid("object required"))?;
    if fields.len() != keys.len() || keys.iter().any(|key| !fields.contains_key(*key)) {
        return Err(invalid("unexpected or missing claim field"));
    }
    Ok(fields)
}
