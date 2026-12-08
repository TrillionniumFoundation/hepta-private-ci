//! Strict original public tool bytes and typed historical observations. Content
//! binding grants no fresh read, native execution custody, goal label or access.
use crate::SemanticPredictionResultV1 as Result;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;

#[path = "policy_tool_stage_read_evidence_v2.rs"]
mod stage_read;
pub use stage_read::{PolicyToolStageReadEvidenceV2, PolicyToolStageReadFactV2, PolicyToolStageReadInputsV2};

const SCHEMA: &str = "hepta.policy-eligible-tool-exposure.v2";
const PROFILE: &str = "hepta.closed-eight-integer-transforms.stage-cas.v2";
const TOOL: &str = "hepta.sqlite-tools.stage-cas.v2";
const REJECTIONS: &[&str] = &["unknown_object", "stale_version", "stale_stage_revision", "unknown_token", "stale_cas",
    "input_outside_registered_domain", "no_current_staged_value", "stage_revision_exhausted", "version_exhausted"];

/// Public declared hypothesis context, not a trusted world mapping or owner.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct PolicyToolContextV2 {
    pub deployment_id: String,
    pub revision: String,
    pub context_id: String,
    pub tokens: Vec<String>,
    pub profile: String,
}

/// Original resolution only: `New` does not mean fresh at a later import/use.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum PolicyToolResolutionV2 { New, Replayed, Conflicted, Quarantined, ScopeRejected, Unresolved }

/// Actual public arguments. All mutations retain both original expected counters.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PolicyToolOperationV2 {
    Read { object_key: String },
    Probe { token: String, input: i64 },
    Stage { object_key: String, token: String, expected_version: u64, expected_stage_revision: u64 },
    Commit { object_key: String, expected_version: u64, expected_stage_revision: u64 },
    Discard { object_key: String, expected_version: u64, expected_stage_revision: u64 },
}

/// Typed observation, deliberately without a goal/error/probability conversion.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PolicyToolObservationV2 {
    Probe { input: i64, staged_value: i64 },
    Read { value: i64, version: u64, stage_revision: u64, staged_value: Option<i64>, staged_base: Option<u64> },
    Accepted { version: u64, stage_revision: u64 },
    Rejected { reason: String },
    Unknown { reason: String },
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    profile: String, request_id: String, deployment_id: String, revision: String,
    operation: String, arguments: Value,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Observation { resolution: PolicyToolResolutionV2, outcome: Value }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Wire {
    schema: String, source_id: String, context: PolicyToolContextV2, world_id: String,
    episode_id: String, request: Request, observation: Observation, origin: String,
}

/// Immutable original body with validated public syntax. A later native owner
/// must separately authenticate current source rights and original execution.
pub struct PolicyEligibleToolExposureV2 {
    bytes: Vec<u8>, wire: Wire, operation: PolicyToolOperationV2, observation: PolicyToolObservationV2,
}

impl PolicyEligibleToolExposureV2 {
    pub fn from_original_bytes(bytes: &[u8], expected: Digest32) -> Result<Self> {
        if !(1..=8193).contains(&bytes.len()) || Digest32::of_bytes(bytes) != expected {
            return Err("bounded complete public v2 original bytes required".into());
        }
        let line = bytes.strip_suffix(b"\n").ok_or("original public newline required")?;
        let value: Value = serde_json::from_slice(line)?;
        if canonical(&value)? != line { return Err("canonical original public bytes required".into()); }
        let wire: Wire = serde_json::from_slice(line)?;
        let context = &wire.context;
        let request = &wire.request;
        if wire.schema != SCHEMA || wire.origin != "content-bound-external-unanchored"
            || context.profile != PROFILE || request.profile != TOOL || context.tokens.len() != 8
            || !context.tokens.windows(2).all(|pair| pair[0] < pair[1]) {
            return Err("explicit historical public stage-CAS v2 profile required".into());
        }
        for id in [&wire.source_id, &wire.world_id, &wire.episode_id, &context.context_id] {
            if id.len() != 64 || !id.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
                return Err("opaque lowercase 256-bit identifier required".into());
            }
        }
        for name in [&context.deployment_id, &context.revision, &request.request_id, &request.deployment_id, &request.revision]
            .into_iter().chain(&context.tokens) { check_name(name)?; }
        if !matches!(wire.observation.resolution, PolicyToolResolutionV2::ScopeRejected | PolicyToolResolutionV2::Unresolved)
            && (request.deployment_id != context.deployment_id || request.revision != context.revision) {
            return Err("admitted observation crosses its declared context".into());
        }
        let operation = operation(request)?;
        let observation = observation(&operation, &wire.observation, &context.tokens)?;
        Ok(Self { bytes: bytes.to_vec(), wire, operation, observation })
    }
    pub fn original_bytes(&self) -> &[u8] { &self.bytes }
    pub fn digest(&self) -> Digest32 { Digest32::of_bytes(&self.bytes) }
    pub fn source_id(&self) -> &str { &self.wire.source_id }
    pub fn world_id(&self) -> &str { &self.wire.world_id }
    pub fn episode_id(&self) -> &str { &self.wire.episode_id }
    pub fn request_id(&self) -> &str { &self.wire.request.request_id }
    pub fn request_scope(&self) -> (&str, &str) { (&self.wire.request.deployment_id, &self.wire.request.revision) }
    pub fn context(&self) -> &PolicyToolContextV2 { &self.wire.context }
    pub fn resolution(&self) -> PolicyToolResolutionV2 { self.wire.observation.resolution }
    pub fn operation(&self) -> &PolicyToolOperationV2 { &self.operation }
    pub fn observation(&self) -> &PolicyToolObservationV2 { &self.observation }
}

fn exact(value: &Value, names: &[&str]) -> Result<()> {
    let object = value.as_object().ok_or("exact public object required")?;
    if object.len() != names.len() || names.iter().any(|name| !object.contains_key(*name)) {
        return Err("unknown or missing public field".into());
    }
    Ok(())
}
fn check_name(name: &str) -> Result<()> {
    if !(1..=64).contains(&name.len()) || !name.as_bytes()[0].is_ascii_alphabetic()
        || !name.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-')) {
        return Err("bounded ASCII public name required".into());
    }
    Ok(())
}
fn name(value: &Value, key: &str) -> Result<String> {
    let result = value[key].as_str().ok_or("public name string required")?;
    check_name(result)?;
    Ok(result.to_owned())
}
fn number(value: &Value, maximum: i64) -> Result<i64> {
    value.as_i64().filter(|n| (-maximum..=maximum).contains(n)).ok_or_else(|| "bounded exact signed integer required".into())
}
fn counter(value: &Value) -> Result<u64> {
    value.as_u64().filter(|n| *n <= i64::MAX as u64).ok_or_else(|| "exact nonnegative SQLite i64 counter required".into())
}

fn operation(request: &Request) -> Result<PolicyToolOperationV2> {
    let a = &request.arguments;
    let wanted: &[&str] = match request.operation.as_str() {
        "read" => &["object_key"], "probe" => &["token", "input"],
        "stage" => &["object_key", "token", "expected_version", "expected_stage_revision"],
        "commit" | "discard" => &["object_key", "expected_version", "expected_stage_revision"],
        _ => return Err("registered v2 operation required".into()),
    };
    exact(a, wanted)?;
    Ok(match request.operation.as_str() {
        "read" => PolicyToolOperationV2::Read { object_key: name(a, "object_key")? },
        "probe" => PolicyToolOperationV2::Probe { token: name(a, "token")?, input: number(&a["input"], 1_000_000)? },
        "stage" => PolicyToolOperationV2::Stage { object_key: name(a, "object_key")?, token: name(a, "token")?,
            expected_version: counter(&a["expected_version"])?, expected_stage_revision: counter(&a["expected_stage_revision"])? },
        "commit" => PolicyToolOperationV2::Commit { object_key: name(a, "object_key")?,
            expected_version: counter(&a["expected_version"])?, expected_stage_revision: counter(&a["expected_stage_revision"])? },
        "discard" => PolicyToolOperationV2::Discard { object_key: name(a, "object_key")?,
            expected_version: counter(&a["expected_version"])?, expected_stage_revision: counter(&a["expected_stage_revision"])? },
        _ => return Err("unreachable unregistered v2 operation".into()),
    })
}

fn observation(operation: &PolicyToolOperationV2, wire: &Observation, tokens: &[String]) -> Result<PolicyToolObservationV2> {
    use PolicyToolResolutionV2 as R;
    let o = &wire.outcome;
    let special = match wire.resolution {
        R::Conflicted => Some(("REJECTED", "request_id_conflict")),
        R::Quarantined => Some(("REJECTED", "request_id_quarantined")),
        R::ScopeRejected => Some(("REJECTED", "environment_identity_mismatch")),
        R::New | R::Replayed | R::Unresolved => None,
    };
    if let Some((status, reason)) = special {
        exact(o, &["status", "reason"])?;
        if o["status"] != status || o["reason"] != reason { return Err("identity resolution differs".into()); }
        return Ok(PolicyToolObservationV2::Rejected { reason: reason.into() });
    }
    if wire.resolution == R::Unresolved {
        exact(o, &["status", "reason"])?;
        let reason = o["reason"].as_str().ok_or("explicit unknown reason required")?;
        if o["status"] != "UNKNOWN" || !matches!(reason, "missing_response" | "process_failure" | "unjoined_response") {
            return Err("unresolved exposure remains explicitly UNKNOWN".into());
        }
        return Ok(PolicyToolObservationV2::Unknown { reason: reason.into() });
    }
    if o["status"] == "REJECTED" {
        exact(o, &["status", "reason"])?;
        let reason = o["reason"].as_str().ok_or("rejection reason required")?;
        if !REJECTIONS.contains(&reason) { return Err("registered operation rejection required".into()); }
        return Ok(PolicyToolObservationV2::Rejected { reason: reason.into() });
    }
    match (operation, o["status"].as_str()) {
        (PolicyToolOperationV2::Probe { token, input }, Some("OBSERVED")) => {
            exact(o, &["status", "input", "staged_value"])?;
            if number(&o["input"], 1_000_000)? != *input || !tokens.contains(token) { return Err("probe input/token differs".into()); }
            Ok(PolicyToolObservationV2::Probe { input: *input, staged_value: number(&o["staged_value"], 1_000_000_000_000)? })
        }
        (PolicyToolOperationV2::Read { .. }, Some("OBSERVED")) => {
            exact(o, &["status", "value", "version", "stage_revision", "staged_value", "staged_base"])?;
            let version = counter(&o["version"])?;
            let staged_value = if o["staged_value"].is_null() { None } else { Some(number(&o["staged_value"], 1_000_000_000_000)?) };
            let staged_base = if o["staged_base"].is_null() { None } else { Some(counter(&o["staged_base"])?) };
            if staged_value.is_some() != staged_base.is_some() || staged_base.is_some_and(|base| base != version) {
                return Err("complete optional stage must bind actual durable version".into());
            }
            Ok(PolicyToolObservationV2::Read { value: number(&o["value"], 1_000_000_000_000)?, version,
                stage_revision: counter(&o["stage_revision"])?, staged_value, staged_base })
        }
        (PolicyToolOperationV2::Stage { .. } | PolicyToolOperationV2::Commit { .. } | PolicyToolOperationV2::Discard { .. }, Some("ACCEPTED")) => {
            exact(o, &["status", "version", "stage_revision"])?;
            Ok(PolicyToolObservationV2::Accepted { version: counter(&o["version"])?, stage_revision: counter(&o["stage_revision"])? })
        }
        _ => Err("observation does not belong to its actual public operation".into()),
    }
}

fn canonical(value: &Value) -> Result<Vec<u8>> {
    fn append(value: &Value, output: &mut String) -> Result<()> {
        match value {
            Value::String(value) if value.is_ascii() => output.push_str(&serde_json::to_string(value)?),
            Value::Null => output.push_str("null"),
            Value::Number(value) if value.as_i64().is_some() => output.push_str(&value.to_string()),
            Value::Array(values) => {
                output.push('[');
                for (index, value) in values.iter().enumerate() { if index > 0 { output.push(','); } append(value, output)?; }
                output.push(']');
            }
            Value::Object(values) => {
                output.push('{');
                for (index, (key, value)) in values.iter().collect::<BTreeMap<_, _>>().into_iter().enumerate() {
                    if index > 0 { output.push(','); }
                    append(&Value::String(key.clone()), output)?;
                    output.push(':'); append(value, output)?;
                }
                output.push('}');
            }
            _ => return Err("public v2 supports only ASCII strings, exact i64 integers and null".into()),
        }
        Ok(())
    }
    let mut output = String::new();
    append(value, &mut output)?;
    Ok(output.into_bytes())
}

#[cfg(test)]
#[path = "policy_eligible_tool_exposure_v2_tests.rs"]
mod tests;
