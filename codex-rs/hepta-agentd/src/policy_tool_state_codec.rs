//! Complete public state data, not a proof of its derived arithmetic or custody.
//! The pinned child must still recompute every prior source before any update.
use crate::PolicyEligibleToolExposureV2;
use crate::SemanticPredictionResultV1 as Result;
use codex_hepta_types::Digest32;
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

#[path = "policy_tool_state_derived.rs"]
mod derived;

pub(crate) const MAX_BYTES: usize = 6 * 1024 * 1024;
pub(crate) const ARTIFACT: &str = "hepta.public-stage-cas-artifact.v2";
pub(crate) const STATE: &str = "hepta.public-tool-conditional-memory.v3";
pub(crate) const LEGACY: &str = "hepta.public-tool-conditional-memory.v2";
pub(crate) const RULE: &str = "hepta.exact-probe-and-bound-stage-learning.v1";
pub(crate) const LEGACY_SCOPE: &str = "only declared public modules/interpreter/runtime; not OS isolation or native custody";
pub(crate) const SCOPE: &str = "declared public probe/stage derivation only; external owner must bind historical windows and current rights";

/// Complete closed identity bound to actual host process pins. It is immutable
/// data, not a source grant, signature, lease, Dataset or execution capability.
pub(crate) struct PolicyToolStateIdentityV1 { value: Value, parameter_scope: String }
impl PolicyToolStateIdentityV1 {
    pub(crate) fn from_process(config: &crate::policy_tool_state_process::PolicyToolStateProcessConfigV1, value: Value) -> Result<Self> {
        identity(&value)?;
        let common = config.common();
        if Digest32::of_bytes(&canonical(&value["project_module_sha256"])?) != Digest32::of_bytes(&common.manifest_bytes()?)
            || Digest32::of_bytes(&canonical(&value["runtime"])?) != common.runtime_sha256
            || text(&value["runtime"]["executable_sha256"])? != common.python_sha256.to_string() {
            return Err("complete tool identity differs from actual source/runtime/Python pins".into());
        }
        let parameter_scope = format!("tool-state:{}", Digest32::of_bytes(&canonical(&serde_json::json!(["hepta.conditional-tool-state-scope.v1", value, RULE]))?));
        Ok(Self { value, parameter_scope })
    }
    pub(crate) fn value(&self) -> &Value { &self.value }
    pub(crate) fn parameter_scope(&self) -> &str { &self.parameter_scope }
}

pub(crate) fn fields(value: &Value, names: &str) -> Result<()> {
    let object = value.as_object().ok_or("exact public object required")?;
    let names: Vec<_> = names.split_whitespace().collect();
    if object.len() != names.len() || names.iter().any(|name| !object.contains_key(*name)) {
        return Err("unregistered or missing public state field".into());
    }
    Ok(())
}
pub(crate) fn array(value: &Value, bound: usize) -> Result<&Vec<Value>> {
    value.as_array().filter(|values| values.len() <= bound).ok_or_else(|| "bounded complete public array required".into())
}
pub(crate) fn text(value: &Value) -> Result<&str> { value.as_str().ok_or_else(|| "public string required".into()) }
pub(crate) fn count(value: &Value) -> Result<u64> { value.as_u64().ok_or_else(|| "exact public nonnegative integer required".into()) }

pub(crate) fn identity(value: &Value) -> Result<()> {
    fields(value, "schema project_module_sha256 runtime scope derivation_profile")?;
    if value["schema"] != "hepta.public-stage-window-child-identity.v1" || value["derivation_profile"] != RULE || value["scope"] != SCOPE {
        return Err("exact registered tool-state identity required".into());
    }
    fields(&value["project_module_sha256"], "__init__.py common.py exposure.py belief.py planner.py child_identity.py child.py stage_belief.py stage_identity.py stage_child.py")?;
    for pin in value["project_module_sha256"].as_object().ok_or("complete source pins")?.values() { crate::cell_semantic_wire::require_digest(text(pin)?)?; }
    let r = &value["runtime"];
    fields(r, "implementation python_version executable_sha256 unicode_version byteorder optimize declared_stdlib_modules")?;
    if r["implementation"] != "CPython" || !["little", "big"].contains(&text(&r["byteorder"])?)
        || count(&r["optimize"])? > 2 || text(&r["python_version"])?.len() > 512 || text(&r["unicode_version"])?.len() > 32 {
        return Err("bounded declared CPython semantics required".into());
    }
    crate::cell_semantic_wire::require_digest(text(&r["executable_sha256"])?)?;
    fields(&r["declared_stdlib_modules"], "argparse collections hashlib json json.decoder json.encoder json.scanner re re._compiler re._constants re._parser pathlib platform unicodedata _json _hashlib time")?;
    for module in r["declared_stdlib_modules"].as_object().ok_or("declared standard runtime")?.values() {
        match text(&module["kind"])? {
            "built-in" | "frozen" => fields(module, "kind")?,
            "file" => { fields(module, "kind sha256")?; crate::cell_semantic_wire::require_digest(text(&module["sha256"])?)?; }
            _ => return Err("unregistered runtime module kind".into()),
        }
    }
    canonical(value)?;
    Ok(())
}

/// Same ASCII exact-integer JSON domain as this frozen Python state profile.
/// Floating response timers are intentionally outside this artifact codec.
pub(crate) fn canonical(value: &Value) -> Result<Vec<u8>> {
    fn append(value: &Value, out: &mut String) -> Result<()> {
        match value {
            Value::Null | Value::Bool(_) => out.push_str(&value.to_string()),
            Value::Number(n) if n.as_i64().is_some() => out.push_str(&n.to_string()),
            Value::String(s) if s.is_ascii() => out.push_str(&serde_json::to_string(s)?.replace('\u{7f}', "\\u007f")),
            Value::Array(values) => {
                out.push('[');
                for (i, v) in values.iter().enumerate() { if i > 0 { out.push(','); } append(v, out)?; }
                out.push(']');
            }
            Value::Object(values) => {
                out.push('{');
                for (i, (k, v)) in values.iter().collect::<BTreeMap<_, _>>().into_iter().enumerate() {
                    if i > 0 { out.push(','); } append(&Value::String(k.clone()), out)?; out.push(':'); append(v, out)?;
                }
                out.push('}');
            }
            _ => return Err("state permits only ASCII strings, exact i64 integers, booleans and null".into()),
        }
        if out.len() >= MAX_BYTES { return Err("complete state exceeds its byte bound".into()); }
        Ok(())
    }
    let mut out = String::new(); append(value, &mut out)?; Ok(out.into_bytes())
}
pub(crate) fn canonical_line(value: &Value) -> Result<Vec<u8>> {
    let mut bytes = canonical(value)?; bytes.push(b'\n'); Ok(bytes)
}

pub(crate) fn windows(values: &Value, bodies: &BTreeMap<String, Value>) -> Result<BTreeSet<Vec<String>>> {
    let mut result = BTreeSet::new();
    for value in array(values, 128)? {
        fields(value, "schema public_body_sha256")?;
        let pins = array(&value["public_body_sha256"], 3)?.iter().map(|v| Ok(text(v)?.to_owned())).collect::<Result<Vec<_>>>()?;
        if value["schema"] != "hepta.public-stage-read-window.v1" || pins.len() != 3
            || pins.iter().collect::<BTreeSet<_>>().len() != 3 || pins.iter().any(|p| !bodies.contains_key(p))
            || !result.insert(pins) { return Err("distinct complete public window sources required".into()); }
    }
    Ok(result)
}

pub(crate) fn source_map(values: &Value) -> Result<BTreeMap<String, Value>> {
    let mut result = BTreeMap::new();
    let mut ordered = Vec::new();
    for raw in array(values, 256)? {
        let raw = text(raw)?.as_bytes();
        let digest = Digest32::of_bytes(raw);
        let source = PolicyEligibleToolExposureV2::from_original_bytes(raw, digest)?;
        ordered.push((source.source_id().to_owned(), raw));
        if result.insert(digest.to_string(), serde_json::from_slice(raw)?).is_some() {
            return Err("duplicate full prior source cannot become another exposure".into());
        }
    }
    if !ordered.windows(2).all(|pair| pair[0] < pair[1]) {
        return Err("original canonical source order required".into());
    }
    Ok(result)
}

/// Expected identity comes from the registered native process configuration.
/// Only an explicit migration may project its unchanged seven-file predecessor.
pub(crate) fn identity_for_state(expected_identity: &Value, state_schema: &str) -> Result<Value> {
    identity(expected_identity)?;
    let mut identity = expected_identity.clone();
    match state_schema {
        LEGACY => {
            identity["schema"] = Value::from("hepta.public-stage-cas-child-identity.v2");
            identity["scope"] = Value::from(LEGACY_SCOPE);
            identity.as_object_mut().ok_or("identity object")?.remove("derivation_profile");
            let pins = identity["project_module_sha256"].as_object_mut().ok_or("complete public source pins")?;
            for name in ["stage_belief.py", "stage_identity.py", "stage_child.py"] { pins.remove(name).ok_or("registered added source missing")?; }
        }
        STATE => (),
        _ => return Err("unregistered complete state epoch".into()),
    }
    Ok(identity)
}
pub(crate) fn artifact(bytes: &[u8], expected_identity: &Value, state_schema: &str) -> Result<Value> {
    let identity = identity_for_state(expected_identity, state_schema)?;
    if !(1..=MAX_BYTES).contains(&bytes.len()) { return Err("bounded complete artifact bytes required".into()); }
    let value: Value = serde_json::from_slice(bytes)?;
    if canonical_line(&value)? != bytes { return Err("complete canonical artifact bytes required".into()); }
    fields(&value, "schema identity checkpoint")?;
    if value["schema"] != ARTIFACT || value["identity"] != identity { return Err("actual artifact belongs to another implementation/runtime".into()); }
    let checkpoint = &value["checkpoint"];
    fields(checkpoint, if state_schema == LEGACY { "schema sources derived" } else { "schema sources stage_windows derived" })?;
    if checkpoint["schema"] != state_schema { return Err("explicit prior state version required".into()); }
    let bodies = source_map(&checkpoint["sources"])?;
    let empty = Value::Array(Vec::new());
    let window_set = windows(if state_schema == LEGACY { &empty } else { &checkpoint["stage_windows"] }, &bodies)?;
    derived::validate(&checkpoint["derived"], &bodies, &window_set, state_schema)?;
    Ok(value)
}

#[cfg(test)]
#[path = "policy_tool_state_codec_tests.rs"]
mod tests;
