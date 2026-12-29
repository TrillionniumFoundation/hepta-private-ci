//! A separate, bounded producer protocol; none of these fields grants authority.
pub use crate::shared_wire::Endpoint;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

pub const API_SOURCE_COMMIT: &str = "08e013ee3bb077a906c60fa9c4798ada5dadbebc";
pub const REQUEST_SCHEMA: &str = "hepta.memory-ridge.producer.request.v1";
pub const PROFILE: &[u8] = b"hepta.memory-ridge.producer.v1:one-observation;D=8;H=1;K=4;source=U4090-coordinate1;query=registered-corner;prelabel=actual-port-predict;synthetic-head0=16777216;other-targets=actual-prior;weight=1;lambda-raw=16777216;identity-capacity=1;fresh-propose=1;L2=3/4096;raw-bound=16384;replace-residual=8192;minimum-improvement=402653184;provenance=predeclared-source-recipe-v2;candidate=actual-returned-bytes;wide-integer=canonical-decimal;f64=exact-hex-bits";
pub const S: i64 = 4096;
pub const Q: i64 = 1 << 24;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub schema: String,
    pub execution_id: String,
    pub profile_sha256: String,
    pub source: Endpoint,
    pub source_selected_path: String,
    pub source_model_identity: String,
    pub expected_frontier: String,
    pub producer_build_identity: String,
    pub epoch_id: String,
    pub observation_id: String,
    pub objective_digest: String,
    pub target_projection_digest: String,
    pub candidate_source_recipe: String,
}

pub fn digest(value: &str) -> Result<Digest32, String> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    {
        return Err("invalid_canonical_digest".to_owned());
    }
    let result: Digest32 = value.parse().map_err(|_| "invalid_digest".to_owned())?;
    if result.is_zero() {
        return Err("zero_digest".to_owned());
    }
    Ok(result)
}

impl Request {
    pub fn validate(&self) -> Result<(), String> {
        if self.schema != REQUEST_SCHEMA
            || digest(&self.profile_sha256)? != Digest32::of_bytes(PROFILE)
            || self.execution_id.is_empty()
            || self.execution_id.len() > 96
            || !self
                .execution_id
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
            || self.execution_id == "."
            || self.execution_id == ".."
            || self.source.selected.generation == 0
            || self.source.selected.generation == u64::MAX
        {
            return Err("request_profile_or_identity".to_owned());
        }
        for path in [
            &self.source.artifact_path,
            &self.source.manifest_path,
            &self.source_selected_path,
        ] {
            if !std::path::Path::new(path).is_absolute() || path.len() > 4096 {
                return Err("expected_bounded_absolute_source_paths".to_owned());
            }
        }
        let query = self.source.query_q12()?;
        if query != [-4096, 4096, 4096, 4096, -4096, -4096, -4096, -4096] {
            return Err("registered_source_query".to_owned());
        }
        for value in [
            &self.source_model_identity,
            &self.expected_frontier,
            &self.producer_build_identity,
            &self.epoch_id,
            &self.observation_id,
            &self.objective_digest,
            &self.target_projection_digest,
            &self.candidate_source_recipe,
        ] {
            digest(value)?;
        }
        Ok(())
    }

    pub fn source_recipe_digest(&self, source_weights: Digest32) -> Result<Digest32, String> {
        let mut bytes = b"hepta.memory-ridge.producer-source-recipe.v2\0".to_vec();
        bytes.extend_from_slice(PROFILE);
        for text in [
            &self.source_model_identity,
            &self.producer_build_identity,
            &self.epoch_id,
            &self.observation_id,
            &self.objective_digest,
            &self.target_projection_digest,
        ] {
            bytes.extend_from_slice(digest(text)?.as_array());
        }
        bytes.extend_from_slice(source_weights.as_array());
        bytes.extend_from_slice(&self.source.selected.generation.to_le_bytes());
        bytes.extend_from_slice(&self.source.query_bytes);
        Ok(Digest32::of_bytes(&bytes))
    }
}
