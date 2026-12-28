//! Preserve producer JSON number lexemes until the standard IEEE float parser.
//! The streaming serde JSON f64 visitor can differ by one ULP from Python's
//! shortest round-trip spelling. RawValue is already enabled by this workspace's
//! serde_json graph. This codec never rounds through an intermediate JSON float.

use serde::Deserialize;
use serde::Deserializer;
use serde::de::Error;
use serde_json::value::RawValue;

fn parse(raw: &RawValue) -> Result<f64, String> {
    let value = raw
        .get()
        .parse::<f64>()
        .map_err(|error| error.to_string())?;
    if !value.is_finite() {
        return Err("finite original JSON number required".into());
    }
    Ok(value)
}

pub(super) fn exact_f64<'de, D: Deserializer<'de>>(deserializer: D) -> Result<f64, D::Error> {
    let raw = Box::<RawValue>::deserialize(deserializer)?;
    parse(&raw).map_err(D::Error::custom)
}

pub(super) fn exact_f64_vector<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> Result<Vec<f64>, D::Error> {
    let raw = Vec::<Box<RawValue>>::deserialize(deserializer)?;
    if raw.len() > 1024 {
        return Err(D::Error::custom("bounded original numeric vector required"));
    }
    raw.iter()
        .map(|value| parse(value).map_err(D::Error::custom))
        .collect()
}
