//! Bounded original JSON fragments. Hashes never round-trip through f64.
use std::collections::BTreeMap;
use std::fmt;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::de::MapAccess;
use serde::de::Visitor;
use serde_json::value::RawValue;

use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;

pub(super) struct RawObject(BTreeMap<String, Box<RawValue>>);

impl<'de> Deserialize<'de> for RawObject {
    fn deserialize<D: serde::Deserializer<'de>>(de: D) -> std::result::Result<Self, D::Error> {
        struct Unique;
        impl<'de> Visitor<'de> for Unique {
            type Value = RawObject;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("an object with unique keys")
            }
            fn visit_map<M: MapAccess<'de>>(
                self,
                mut map: M,
            ) -> std::result::Result<Self::Value, M::Error> {
                let mut fields = BTreeMap::new();
                while let Some((key, value)) = map.next_entry::<String, Box<RawValue>>()? {
                    if fields.insert(key, value).is_some() {
                        return Err(serde::de::Error::custom("duplicate source field"));
                    }
                }
                Ok(RawObject(fields))
            }
        }
        de.deserialize_map(Unique)
    }
}

impl RawObject {
    pub(super) fn parse(bytes: &[u8]) -> Result<Self> {
        if bytes.is_empty() || bytes.len() > 4 * 1024 * 1024 {
            return Err("bounded nonempty original JSON required".into());
        }
        Ok(serde_json::from_slice(bytes)?)
    }
    pub(super) fn fields(&self, names: &str) -> Result<()> {
        let wanted: Vec<_> = names.split_whitespace().collect();
        if self.0.len() != wanted.len() || wanted.iter().any(|key| !self.0.contains_key(*key)) {
            return Err("exact registered source fields required".into());
        }
        Ok(())
    }
    pub(super) fn raw(&self, key: &str) -> Result<&str> {
        Ok(self
            .0
            .get(key)
            .ok_or("missing original source field")?
            .get())
    }
    pub(super) fn object(&self, key: &str) -> Result<Self> {
        Self::parse(self.raw(key)?.as_bytes())
    }
    pub(super) fn text(&self, key: &str) -> Result<String> {
        Ok(serde_json::from_str(self.raw(key)?)?)
    }
    pub(super) fn count(&self, key: &str) -> Result<u64> {
        Ok(serde_json::from_str(self.raw(key)?)?)
    }
    pub(super) fn digest(&self, key: &str) -> Result<Digest32> {
        crate::cell_semantic_wire::require_digest(&self.text(key)?)
    }
    pub(super) fn hash(&self, key: &str) -> Result<Digest32> {
        Ok(Digest32::of_bytes(self.raw(key)?.as_bytes()))
    }
    pub(super) fn hash_without(&self, excluded: &str) -> Result<Digest32> {
        self.raw(excluded)?;
        let mut fields = Vec::new();
        for (key, value) in &self.0 {
            if !key.is_ascii() {
                return Err("registered ASCII source fields required".into());
            }
            if key != excluded {
                fields.push(format!("{}:{}", serde_json::to_string(key)?, value.get()));
            }
        }
        Ok(Digest32::of_bytes(
            format!("{{{}}}", fields.join(",")).as_bytes(),
        ))
    }
    pub(super) fn require_literal(&self, key: &str, expected: &str) -> Result<()> {
        if self.raw(key)? != expected {
            return Err(format!("invalid original {key}").into());
        }
        Ok(())
    }
}
