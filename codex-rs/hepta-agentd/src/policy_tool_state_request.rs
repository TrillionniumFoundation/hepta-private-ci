//! Fixed child data from the actual live entry and its complete pinned prior.
//! The proposal is still unsigned: these bytes grant no ModelUpdate authority.
use crate::SemanticPredictionResultV1 as Result;
use crate::PolicyEligibleToolExposureV2;
use crate::learning_process_profile::LearningProcessProfileV1;
use crate::policy_tool_state_codec as codec;
use crate::policy_tool_state_dataset::PolicyToolStateDatasetEntryV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use codex_hepta_types::{Digest32, StableId};
use serde_json::{Value, json};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum PolicyToolStateModeV1 { Migrate, Continue, Restore }
impl PolicyToolStateModeV1 {
    pub(crate) fn name(self) -> &'static str { match self { Self::Migrate => "migrate", Self::Continue => "continue", Self::Restore => "restore" } }
    pub(crate) fn prior_schema(self) -> &'static str { match self { Self::Migrate => codec::LEGACY, Self::Continue | Self::Restore => codec::STATE } }
}

pub(crate) struct PolicyToolStateRequestV1 {
    bytes: Vec<u8>,
    proposal_digest: Digest32,
    parameter_scope: String,
}
impl PolicyToolStateRequestV1 {
    pub(crate) fn bytes(&self) -> &[u8] { &self.bytes }
    pub(crate) fn digest(&self) -> Digest32 { Digest32::of_bytes(&self.bytes) }
    pub(crate) fn proposal_digest(&self) -> Digest32 { self.proposal_digest }
    pub(crate) fn parameter_scope(&self) -> &str { &self.parameter_scope }
}

/// Complete body bytes, including UNKNOWN and conflicting identities; never
/// a caller-selected subset or an unsigned claimed current source identifier.
pub(crate) fn public_sources(values: &Value) -> Result<BTreeMap<String, Value>> {
    let entries = codec::array(values, 256)?;
    if entries.is_empty() { return Err("nonempty complete current public source set required".into()); }
    let mut bodies = BTreeMap::new();
    for entry in entries {
        codec::fields(entry, "body_utf8 body_sha256")?;
        let raw = codec::text(&entry["body_utf8"])?.as_bytes();
        let digest = Digest32::of_bytes(raw);
        if codec::text(&entry["body_sha256"])? != digest.to_string() { return Err("current public source bytes changed".into()); }
        PolicyEligibleToolExposureV2::from_original_bytes(raw, digest)?;
        if bodies.insert(digest.to_string(), serde_json::from_slice(raw)?).is_some() { return Err("duplicate current public source copy".into()); }
    }
    Ok(bodies)
}

fn compose(inputs: &[u8], prior: &[u8], operation: &StableId, expected: &Value, mode: PolicyToolStateModeV1) -> Result<Vec<u8>> {
    let name = operation.as_str();
    if !(1..=64).contains(&name.len()) || !name.as_bytes()[0].is_ascii_alphabetic()
        || !name.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-')) { return Err("public operation name required".into()); }
    if !(1..=codec::MAX_BYTES).contains(&inputs.len()) { return Err("bounded complete current public inputs required".into()); }
    let inputs: Value = serde_json::from_slice(inputs)?;
    codec::fields(&inputs, "schema sources stage_windows")?;
    if inputs["schema"] != "hepta.conditional-tool-state-public-inputs.v1" { return Err("registered public Dataset projection required".into()); }
    let bodies = public_sources(&inputs["sources"])?;
    let windows = codec::windows(&inputs["stage_windows"], &bodies)?;
    let prior_value = codec::artifact(prior, expected, mode.prior_schema())?;
    let old = &prior_value["checkpoint"];
    let old_bodies = codec::source_map(&old["sources"])?;
    let empty = json!([]);
    let old_windows = codec::windows(if mode == PolicyToolStateModeV1::Migrate { &empty } else { &old["stage_windows"] }, &old_bodies)?;
    if old_bodies.iter().any(|(key, value)| bodies.get(key) != Some(value)) || !old_windows.is_subset(&windows) {
        return Err("complete prior cannot bypass current source/window read rights".into());
    }
    if mode == PolicyToolStateModeV1::Restore && (bodies != old_bodies || inputs["stage_windows"] != old["stage_windows"]) {
        return Err("restore requires exactly the original source and ordered window sets".into());
    }
    codec::canonical_line(&json!({"schema":"hepta.public-stage-window-child-request.v1","operation_id":name,
        "mode":mode.name(),"expected_identity":expected,"prior_artifact":prior_value,
        "prior_artifact_sha256":Digest32::of_bytes(prior).to_string(),"sources":inputs["sources"],"stage_windows":inputs["stage_windows"]}))
}

impl PolicyToolStateDatasetEntryV1<'_> {
    pub(crate) fn request(&self, config: &PolicyToolStateProcessConfigV1, operation: &StableId, identity: &codec::PolicyToolStateIdentityV1, mode: PolicyToolStateModeV1) -> Result<PolicyToolStateRequestV1> {
        self.require_artifact_lineage()?;
        let expected = identity.value();
        let scope = identity.parameter_scope();
        if self.parameter_scope() != scope { return Err("actual Replay purpose does not authorize this tool-state identity".into()); }
        let bytes = compose(self.public_inputs(), self.prior_payload(), operation, expected, mode)?;
        if codec::text(&expected["runtime"]["executable_sha256"])? != config.common().python_sha256.to_string() {
            return Err("declared runtime executable differs from the actual process pin".into());
        }
        LearningProcessProfileV1::ToolState.validate_request(config.common(), &bytes)?;
        self.check_current()?;
        Ok(PolicyToolStateRequestV1 { bytes, proposal_digest:Digest32::of_bytes(self.signing_payload()), parameter_scope:scope.into() })
    }
}

#[cfg(test)]
#[path = "policy_tool_state_request_tests.rs"]
mod tests;
