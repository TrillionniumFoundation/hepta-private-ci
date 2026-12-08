//! Closed public summary vocabulary. Mathematical truth is recomputed by the
//! unchanged child; no arbitrary owner fields can hitchhike inside a prior.
use super::*;

const BASE: &str = "hypothesis_profile contexts quarantined_requests ambiguous_source_ids source_identities exposure_body_variants functional_facts arithmetic_function_evaluations enumeration_nodes statement_scope native_authority qualified_risk adoption_status independent_science_n";
const EXTRA: &str = "derivation_profile functional_probe_facts functional_stage_facts stage_window_records rejected_stage_windows failed_contexts status";
const FUNCTIONS: &[&str] = &["increment", "decrement", "double", "negate", "square", "floor_half", "mod_five", "add_seven"];
const QUARANTINE: &[&str] = &["source_identity_has_different_bytes", "request_identity_has_different_semantics",
    "observed_request_quarantine", "multiple_new_resolutions_for_one_request", "inconsistent_original_and_replayed_outcomes"];
const REJECTED: &[&str] = &["multiple_windows_for_one_stage_source", "source_or_request_quarantined",
    "window_crosses_context_revision_world_or_episode", "replay_rejection_or_unknown_is_not_a_new_stage_window",
    "distinct_source_and_request_identities_required", "read_stage_read_operations_required", "clean_observed_pre_read_required",
    "registered_token_and_stage_successor_required", "object_both_cas_counters_and_stage_ack_must_agree",
    "exact_original_input_and_successor_staged_read_required", "bounded exact integer required"];

fn status(value: &Value) -> Result<()> {
    if !["CONDITIONAL_COMPATIBLE", "INCONSISTENT_UNKNOWN"].contains(&text(value)?) { return Err("registered conditional state status required".into()); }
    Ok(())
}
fn vocabulary(values: &Value, allowed: &[&str], bound: usize) -> Result<()> {
    for value in array(values, bound)? {
        if !allowed.contains(&text(value)?) { return Err("unregistered summary vocabulary".into()); }
    }
    Ok(())
}
fn histogram(value: &Value, allowed: &[&str]) -> Result<()> {
    for (key, value) in value.as_object().ok_or("public histogram object")? {
        if !allowed.contains(&key.as_str()) || count(value)? > 256 { return Err("registered bounded exposure count required".into()); }
    }
    Ok(())
}

pub(super) fn validate(d: &Value, bodies: &BTreeMap<String, Value>, window_set: &BTreeSet<Vec<String>>, schema: &str) -> Result<()> {
    let extended = schema == STATE;
    fields(d, &if extended { format!("{BASE} {EXTRA}") } else { BASE.into() })?;
    if d["hypothesis_profile"] != "hepta.closed-eight-integer-transforms.stage-cas.v2" || d["native_authority"] != false
        || !d["qualified_risk"].is_null() || d["adoption_status"] != "NO_ADOPTION" || d["independent_science_n"] != 0
        || d["statement_scope"] != if extended {
            "conditional exact mappings from full public probe and externally owner-bound stage-window sources; no custody or permission granted"
        } else { "conditional deterministic bijections supported by supplied public v2 probe bodies" } {
        return Err("public summary cannot claim authority, probability or a different target".into());
    }
    for key in ["source_identities", "exposure_body_variants", "functional_facts", "arithmetic_function_evaluations", "enumeration_nodes"] { count(&d[key])?; }
    let contexts: BTreeMap<_, _> = bodies.values().map(|b| Ok((text(&b["context"]["context_id"])?.to_owned(), &b["context"]))).collect::<Result<_>>()?;
    for b in bodies.values() {
        if contexts.get(text(&b["context"]["context_id"])?).copied() != Some(&b["context"]) { return Err("one context has incompatible public metadata".into()); }
    }
    for id in array(&d["ambiguous_source_ids"], 256)? {
        if !bodies.values().any(|b| b["source_id"] == *id) { return Err("unknown ambiguous source identity".into()); }
    }
    for q in array(&d["quarantined_requests"], 256)? {
        fields(q, "context_id world_id request_id reasons")?;
        if !bodies.values().any(|b| b["context"]["context_id"] == q["context_id"] && b["world_id"] == q["world_id"]
            && b["request"]["request_id"] == q["request_id"]) { return Err("quarantine is detached from complete sources".into()); }
        vocabulary(&q["reasons"], QUARANTINE, QUARANTINE.len())?;
    }
    let mut found = BTreeSet::new();
    for c in array(&d["contexts"], 16)? {
        fields(c, &format!("context status compatible_bijections possibilities arithmetic_function_evaluations enumeration_nodes support exposure_body_variants resolution_counts status_counts{}", if extended { " identified_token_mappings" } else { "" }))?;
        let id = text(&c["context"]["context_id"])?;
        if contexts.get(id).copied() != Some(&c["context"]) || !found.insert(id.to_owned()) { return Err("complete original public context required".into()); }
        status(&c["status"])?;
        for key in ["compatible_bijections", "arithmetic_function_evaluations", "enumeration_nodes", "exposure_body_variants"] { count(&c[key])?; }
        if extended && count(&c["identified_token_mappings"])? > 8 { return Err("bounded identified mapping count required".into()); }
        let tokens = array(&c["context"]["tokens"], 8)?.iter().map(text).collect::<Result<Vec<_>>>()?;
        let possibilities = c["possibilities"].as_object().ok_or("complete hypothesis map")?;
        if possibilities.len() != tokens.len() || possibilities.keys().any(|key| !tokens.contains(&key.as_str())) { return Err("hypothesis keys differ from public tokens".into()); }
        for values in possibilities.values() { vocabulary(values, FUNCTIONS, 8)?; }
        histogram(&c["resolution_counts"], &["new", "replayed", "conflicted", "quarantined", "scope_rejected", "unresolved"])?;
        histogram(&c["status_counts"], &["OBSERVED", "ACCEPTED", "REJECTED", "UNKNOWN"])?;
        for fact in array(&c["support"], 384)? {
            let is_stage = extended && fact["evidence_kind"] == "stage_read_window";
            fields(fact, &format!("source_id body_sha256 world_id request_id token input actual_value{}{}",
                if extended { " evidence_kind" } else { "" }, if is_stage { " window_public_body_sha256" } else { "" }))?;
            if extended && !is_stage && fact["evidence_kind"] != "probe" { return Err("registered public support kind required".into()); }
            let body = bodies.get(text(&fact["body_sha256"])?).ok_or("full support source missing")?;
            if body["source_id"] != fact["source_id"] || body["world_id"] != fact["world_id"]
                || body["request"]["request_id"] != fact["request_id"] || body["request"]["arguments"]["token"] != fact["token"]
                || body["context"] != c["context"] || body["observation"]["resolution"] != "new" {
                return Err("support differs from its complete public source".into());
            }
            if is_stage {
                let pins = array(&fact["window_public_body_sha256"], 3)?.iter().map(|v| Ok(text(v)?.to_owned())).collect::<Result<Vec<_>>>()?;
                if !window_set.contains(&pins) || pins[1] != text(&fact["body_sha256"])?
                    || body["request"]["operation"] != "stage" || fact["input"] != bodies[&pins[0]]["observation"]["outcome"]["value"]
                    || fact["actual_value"] != bodies[&pins[2]]["observation"]["outcome"]["staged_value"] {
                    return Err("stage summary differs from its complete public window".into());
                }
            } else if body["request"]["operation"] != "probe" || body["observation"]["outcome"]["status"] != "OBSERVED"
                || fact["input"] != body["request"]["arguments"]["input"] || fact["actual_value"] != body["observation"]["outcome"]["staged_value"] {
                return Err("probe summary differs from its complete public observation".into());
            }
        }
    }
    if found != contexts.keys().cloned().collect() { return Err("summary omitted a public context".into()); }
    if extended {
        if d["derivation_profile"] != RULE { return Err("registered exact derivation profile required".into()); }
        status(&d["status"])?;
        for key in ["functional_probe_facts", "functional_stage_facts", "stage_window_records"] { count(&d[key])?; }
        for rejected in array(&d["rejected_stage_windows"], 128)? {
            fields(rejected, "window reason")?;
            if !REJECTED.contains(&text(&rejected["reason"])?) || !windows(&Value::Array(vec![rejected["window"].clone()]), bodies)?.is_subset(window_set) {
                return Err("rejected window differs from complete original state".into());
            }
        }
        for failed in array(&d["failed_contexts"], 16)? {
            fields(failed, "context_id revision")?;
            let context = contexts.get(text(&failed["context_id"])?).ok_or("failed public context absent")?;
            if failed["revision"] != context["revision"] { return Err("failed context revision changed".into()); }
        }
    }
    Ok(())
}
