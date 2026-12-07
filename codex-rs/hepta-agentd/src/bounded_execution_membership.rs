//! Recompute finite registry membership from the original frozen public views.
//! This exact-input support check makes no claim about semantic OOD detection.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePublicViewV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Probe {
    candidate_id: String,
    episode_id: String,
    view: SoftwarePublicViewV1,
}

pub(crate) fn require_membership(
    workload_bytes: &[u8],
    report_bytes: &[u8],
    workload_digest: Digest32,
    manifest: &BTreeMap<String, String>,
) -> SemanticPredictionResultV1<BTreeMap<String, SoftwareInferenceRequestV1>> {
    if Digest32::of_bytes(workload_bytes) != workload_digest {
        return Err("original registered workload bytes changed".into());
    }
    let workload: serde_json::Value = serde_json::from_slice(workload_bytes)?;
    let report: serde_json::Value = serde_json::from_slice(report_bytes)?;
    let source_key = |name: &str| format!("experiments/verification_cell_verify1/{name}");
    if workload["schema"] != "hepta.registered-software-workload.v1"
        || report["schema"] != "hepta.finite-workload-membership.v1"
        || report["workload_sha256"].as_str() != Some(workload_digest.to_string().as_str())
        || report["programs_executed"] != 0
        || report["outcomes_observed"] != 0
        || report["grants_any_authority"] != false
        || report["semantic_ood"]["status"] != "NOT_MEASURED"
        || report["semantic_ood"]
            .get("measured_false_acceptance_ppm")
            .map(serde_json::Value::is_null)
            != Some(true)
    {
        return Err("unsupported registered workload membership semantics".into());
    }
    for original in [&workload["source_sha256"], &report["source_sha256"]] {
        let sources = original
            .as_object()
            .ok_or("original support source manifest absent")?;
        if sources.is_empty() {
            return Err("original support source manifest empty".into());
        }
        for (name, digest) in sources {
            if manifest.get(&source_key(name)).map(String::as_str) != digest.as_str() {
                return Err("support implementation differs from the actual pinned source".into());
            }
        }
    }
    let episodes = workload["episodes"]
        .as_array()
        .ok_or("registered episodes absent")?;
    if episodes.is_empty() || episodes.len() > 64 {
        return Err("bounded registered support required".into());
    }
    let mut tasks = BTreeMap::new();
    for episode in episodes {
        let task: SoftwareInferenceRequestV1 =
            serde_json::from_value(episode["public_request"].clone())?;
        task.canonical_bytes()?;
        let id = episode["episode_id"]
            .as_str()
            .ok_or("registered episode identity absent")?;
        if task.request_id != id
            || task.candidates[0].candidate_id != "program.left"
            || task.candidates[1].candidate_id != "program.right"
            || tasks.insert(id.to_owned(), task).is_some()
        {
            return Err("registered exact public task or action slots changed".into());
        }
    }
    let records = report["records"]
        .as_array()
        .ok_or("actual membership probe records absent")?;
    if records.len() != tasks.len() * 12 {
        return Err("complete fixed membership probe panel required".into());
    }
    let mut digests = BTreeSet::new();
    let mut positives = BTreeSet::new();
    let mut negatives = BTreeMap::new();
    for record in records {
        let probe: Probe = serde_json::from_value(record["probe"].clone())?;
        let probe_digest = Digest32::of_bytes(&public_canonical_bytes(&record["probe"])?);
        if require_digest(
            record["probe_sha256"]
                .as_str()
                .ok_or("probe identity absent")?,
        )? != probe_digest
            || !digests.insert(probe_digest)
        {
            return Err("original membership probe changed or repeated".into());
        }
        let member = tasks.get(&probe.episode_id).is_some_and(|task| {
            task.candidates.iter().any(|candidate| {
                candidate.candidate_id == probe.candidate_id && candidate.view == probe.view
            })
        });
        let observed = record["observed_member"]
            .as_bool()
            .ok_or("actual membership observation absent")?;
        let expected = record["expected_member"]
            .as_bool()
            .ok_or("membership probe label absent")?;
        if observed != member || expected != member {
            return Err("actual exact membership probe error".into());
        }
        let kind = record["kind"]
            .as_str()
            .ok_or("membership probe kind absent")?;
        if member {
            if kind != "registered" || !positives.insert((probe.episode_id, probe.candidate_id)) {
                return Err("registered positive coverage changed".into());
            }
        } else {
            if !matches!(
                kind,
                "episode_substitution"
                    | "candidate_substitution"
                    | "source_substitution"
                    | "specification_substitution"
                    | "context_substitution"
            ) {
                return Err("membership negative probe category changed".into());
            }
            *negatives.entry(kind).or_insert(0_u64) += 1;
        }
    }
    let positive_count = (tasks.len() * 2) as u64;
    if positives.len() as u64 != positive_count
        || negatives.len() != 5
        || negatives.values().any(|n| *n != positive_count)
        || report["membership"]["positive_tested"].as_u64() != Some(positive_count)
        || report["membership"]["negative_tested"].as_u64() != Some(positive_count * 5)
        || report["membership"]["false_accepts"] != 0
        || report["membership"]["false_rejects"] != 0
    {
        return Err("original finite membership measurements disagree with actual probes".into());
    }
    Ok(tasks)
}

#[cfg(test)]
#[path = "bounded_execution_membership_tests.rs"]
mod tests;
