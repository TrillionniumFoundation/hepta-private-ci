//! Public-only input and complete FP32 semantic output for the pinned live
//! software predictor. These descriptions confer no training or effect rights.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

pub type SemanticPredictionResultV1<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SemanticEncoderIdentityV1 {
    pub model_repository: String,
    pub model_revision: String,
    pub weight_files: BTreeMap<String, String>,
    pub tokenizer_sha256: String,
    pub prompt_template_sha256: String,
    pub hidden_layer: i32,
    pub normalization: String,
    pub backend_sha256: String,
}

impl SemanticEncoderIdentityV1 {
    pub fn validate(&self) -> SemanticPredictionResultV1<()> {
        if !identifier(&self.model_repository)
            || !hexadecimal(&self.model_revision, /*width*/ 40)
            || !(1..=128).contains(&self.weight_files.len())
            || !identifier(&self.normalization)
            || !(-128..=1024).contains(&self.hidden_layer)
        {
            return Err("complete bounded encoder identity required".into());
        }
        for digest in [
            &self.tokenizer_sha256,
            &self.prompt_template_sha256,
            &self.backend_sha256,
        ] {
            require_digest(digest)?;
        }
        for (name, digest) in &self.weight_files {
            if !identifier(name) || !name.ends_with(".safetensors") {
                return Err("actual bounded safetensors identity required".into());
            }
            require_digest(digest)?;
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SoftwarePublicViewV1 {
    pub schema: String,
    pub context: String,
    pub specification: String,
    pub source: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SoftwarePublicCandidateV1 {
    pub candidate_id: String,
    pub view: SoftwarePublicViewV1,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SoftwareInferenceRequestV1 {
    pub schema: String,
    pub request_id: String,
    pub candidates: [SoftwarePublicCandidateV1; 2],
}

impl SoftwareInferenceRequestV1 {
    /// Exact Python canonical JSON for this string-only public schema. Targets,
    /// outcomes, hidden tests and calibration labels have no input fields.
    pub fn canonical_bytes(&self) -> SemanticPredictionResultV1<Vec<u8>> {
        if self.schema != "hepta.software-inference-request.v1" || !identifier(&self.request_id) {
            return Err("unsupported public software request".into());
        }
        for candidate in &self.candidates {
            let view = &candidate.view;
            if !identifier(&candidate.candidate_id)
                || view.schema != "hepta.software-view.v1"
                || !matches!(view.context.as_str(), "numeric" | "sequence" | "text")
                || !(1..=4096).contains(&view.specification.chars().count())
                || !(1..=4096).contains(&view.source.chars().count())
            {
                return Err("bounded public candidate required".into());
            }
        }
        let [left, right] = &self.candidates;
        if left.candidate_id == right.candidate_id
            || left.view == right.view
            || left.view.context != right.view.context
            || left.view.specification != right.view.specification
        {
            return Err("two distinct implementations of the same public task required".into());
        }
        let bytes = public_canonical_bytes(&serde_json::to_value(self)?)?;
        if bytes.len() >= 65536 {
            return Err("software input line budget exceeded".into());
        }
        Ok(bytes)
    }
}

pub(super) fn public_canonical_bytes(
    value: &serde_json::Value,
) -> SemanticPredictionResultV1<Vec<u8>> {
    fn append(value: &serde_json::Value, out: &mut String) -> SemanticPredictionResultV1<()> {
        match value {
            serde_json::Value::String(value) => {
                out.push('"');
                for unit in value.encode_utf16() {
                    match unit {
                        0x22 => out.push_str("\\\""),
                        0x5c => out.push_str("\\\\"),
                        8 => out.push_str("\\b"),
                        9 => out.push_str("\\t"),
                        10 => out.push_str("\\n"),
                        12 => out.push_str("\\f"),
                        13 => out.push_str("\\r"),
                        32..=126 => {
                            out.push(char::from_u32(u32::from(unit)).ok_or("ASCII conversion")?)
                        }
                        _ => {
                            use std::fmt::Write;
                            write!(out, "\\u{unit:04x}")?;
                        }
                    }
                }
                out.push('"');
            }
            serde_json::Value::Array(values) => {
                out.push('[');
                for (index, value) in values.iter().enumerate() {
                    if index != 0 {
                        out.push(',');
                    }
                    append(value, out)?;
                }
                out.push(']');
            }
            serde_json::Value::Object(values) => {
                out.push('{');
                let ordered: BTreeMap<_, _> = values.iter().collect();
                for (index, (key, value)) in ordered.into_iter().enumerate() {
                    if index != 0 {
                        out.push(',');
                    }
                    append(&serde_json::Value::String(key.clone()), out)?;
                    out.push(':');
                    append(value, out)?;
                }
                out.push('}');
            }
            serde_json::Value::Null | serde_json::Value::Bool(_) | serde_json::Value::Number(_) => {
                return Err("public software input supports string leaves only".into());
            }
        }
        Ok(())
    }
    let mut out = String::new();
    append(value, &mut out)?;
    Ok(out.into_bytes())
}

pub(super) fn identifier(value: &str) -> bool {
    (1..=256).contains(&value.len()) && value.chars().all(|c| c >= ' ')
}

pub(super) fn hexadecimal(value: &str, width: usize) -> bool {
    value.len() == width
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub(super) fn require_digest(value: &str) -> SemanticPredictionResultV1<Digest32> {
    if !hexadecimal(value, /*width*/ 64) || value.bytes().all(|b| b == b'0') {
        return Err("nonzero lowercase SHA256 required".into());
    }
    Ok(value.parse()?)
}

#[cfg(all(test, unix))]
#[path = "cell_semantic_wire_tests.rs"]
mod tests;
