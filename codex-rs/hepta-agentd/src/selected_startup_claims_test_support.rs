//! Public claims from the actual fixture owners; no verified token is encoded.
use super::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::LedgerAnchor;
use serde_json::Value;
use serde_json::json;
use std::io::Write;
use std::path::PathBuf;

pub(super) fn save(path: &Path, value: &Value) -> TestResult<Digest32> {
    let bytes = serde_json::to_vec(value)?;
    if bytes.len() > super::super::json::MAX_DESCRIPTOR {
        return Err("fixture descriptor exceeds original V2 bound".into());
    }
    let mut file = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(path)?;
    file.write_all(&bytes)?;
    file.sync_all()?;
    std::fs::File::open(path.parent().ok_or("descriptor parent")?)?.sync_all()?;
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn owner_claim(mut value: Value) -> TestResult<Value> {
    match &mut value {
        Value::Object(fields) => {
            for (name, child) in fields {
                if matches!(name.as_str(), "verifying_key" | "signature") {
                    let bytes = child.as_array().ok_or("original fixed byte array")?;
                    let encoded = bytes
                        .iter()
                        .map(|v| v.as_u64().map(|byte| format!("{byte:02x}")).ok_or("byte"))
                        .collect::<Result<String, _>>()?;
                    *child = Value::String(encoded);
                } else {
                    *child = owner_claim(child.take())?;
                }
            }
        }
        Value::Array(items) => {
            for item in items {
                *item = owner_claim(item.take())?;
            }
        }
        _ => (),
    }
    Ok(value)
}

pub(super) fn learning(
    root: &Path,
    identity: &crate::AgentdIdentity,
    signing: &evaluation_owners::Signing,
    anchor: LedgerAnchor,
) -> TestResult<Value> {
    Ok(json!({
        "schema":"hepta.agentd.shared-learning-owner.v1", "agent_id":identity.agent_id.as_str(),
        "spawn_generation":identity.spawn_generation, "workspace":identity.workspace,
        "ledger":root.join("selected-learning/ledger"), "witness":root.join("selected-learning/witness"),
        "binding":digest("native-ledger-binding").to_string(), "max_records":64,
        "acknowledged_sequence":anchor.sequence, "acknowledged_chain_digest":anchor.chain_digest.to_string(),
        "required_trust_generation":1, "root":owner_claim(signing.root.wire())?,
        "distribution":owner_claim(signing.distribution.wire())?,
    }))
}

pub(super) fn owners(
    root: &Path,
    identity: &crate::AgentdIdentity,
    learning: Value,
    artifacts: Value,
    version: &str,
) -> TestResult<(PathBuf, Digest32)> {
    let lp = root.join(format!("learning-{version}.json"));
    let ap = root.join(format!("artifacts-{version}.json"));
    let ld = save(&lp, &learning)?;
    let ad = save(&ap, &artifacts)?;
    let value = json!({
        "schema":"hepta.agentd.shared-terminal-process.v1", "agent_id":identity.agent_id.as_str(),
        "spawn_generation":identity.spawn_generation, "workspace":identity.workspace,
        "queue_capacity":1, "parameter_scope":"native.terminal",
        "learning":{"path":lp,"digest":ld.to_string()}, "artifacts":{"path":ap,"digest":ad.to_string()},
        "intuition":{"policy_profile_digest":digest("native-policy-profile").to_string(),
            "policy_digest":digest("native-policy").to_string(),"policy_generation":1,
            "objective_class_digest":digest("native-objective-class").to_string(),
            "model_artifact_digest":digest("native-model").to_string(),
            "scorer_contract_digest":digest("native-scorer").to_string(),
            "calibration_artifact_digest":digest("native-calibration").to_string(),
            "ood_artifact_digest":digest("native-ood").to_string(),
            "risk_rule_digest":digest("native-risk-rule").to_string(),"rng_owner_digest":null},
    });
    let path = root.join(format!("owners-{version}.json"));
    let pin = save(&path, &value)?;
    Ok((path, pin))
}

pub(super) fn frontier(value: &SignedDatasetWithdrawalFrontierV1) -> Value {
    json!({"registry_id":value.registry_id.as_str(),"withdrawal_scope_digest":value.withdrawal_scope_digest.to_string(),
        "storage_binding":value.storage_binding.to_string(),"statement_sequence":value.statement_sequence,
        "predecessor_statement_digest":value.predecessor_statement_digest.to_string(),"records":value.records,
        "withdrawal_head_digest":value.withdrawal_head_digest.to_string(),"signer_id":value.signer_id.as_str(),
        "signing_key_digest":value.signing_key_digest.to_string(),"authority_epoch":value.authority_epoch,
        "issued_at":value.issued_at,"signature":value.signature.as_slice()})
}

fn rich(value: &LearningArtifactManifestV2) -> Value {
    json!({"artifact_id":value.artifact_id.as_str(),"kind":"policy","generation":value.generation.get(),
        "provenance_mode":"dataset-derived","source_dataset_digests":value.source_dataset_digests.wire(),
        "lineage_digests":value.lineage_digests.wire(),"predecessor_ids":value.predecessor_ids.wire(),
        "rollback_predecessor":value.rollback_predecessor.wire(),"bytes_digest":value.bytes_digest.to_string(),
        "encoded_size_bytes":value.encoded_size_bytes,"training_code_digest":value.training_code_digest.to_string(),
        "runtime_tuple_digest":value.runtime_tuple_digest.to_string(),"device_profile_digest":value.device_profile_digest.to_string(),
        "objective_class_digest":value.objective_class_digest.to_string(),"compatibility_digest":value.compatibility_digest.to_string(),
        "schema_profile_digest":value.schema_profile_digest.to_string(),"normalization_digest":value.normalization_digest.to_string(),
        "producer_id":value.producer_id.as_str(),"created_at":value.created_at,"expires_at":value.expires_at})
}

#[allow(clippy::too_many_arguments)]
pub(super) fn selected(
    root: &Path,
    identity: &crate::AgentdIdentity,
    owners: (PathBuf, Digest32),
    signing: &evaluation_owners::Signing,
    evaluated: &evaluation::Evaluation,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    publication: &publication::Published,
    model_pin: &codex_hepta_bellman_operator::TabularPayloadPinV1,
) -> TestResult<Value> {
    let trust_path = root.join("selection-trust.json");
    let trust_digest = save(&trust_path, &signing.distribution.wire())?;
    let holdout_path = root.join("selected-evaluation/original-final-holdout-cas");
    let retained = codex_hepta_intelligence_eval::inspect_locked_file_final_holdout_v1(
        crate::shared_terminal_process_ledger::open_existing(&holdout_path, false)?,
        digest("same-domain-original-final-holdout-owner"),
        evaluated.holdout_anchor,
    )?;
    let confirmed = retained
        .records
        .iter()
        .find(|record| {
            record.plan == evaluated.bundle.frozen_plan
                && record.use_receipt == evaluated.bundle.holdout_use
        })
        .ok_or("actual confirmed holdout record")?
        .sequence;
    let mut manifest = publication.manifest.wire();
    manifest["kind"] = json!("policy");
    Ok(json!({
        "schema":"hepta.agentd.selected-shared-terminal-process.v2", "agent_id":identity.agent_id.as_str(),
        "spawn_generation":identity.spawn_generation, "workspace":identity.workspace,
        "owners":{"path":owners.0,"digest":owners.1.to_string()},
        "selection_trust":{"root":signing.root.wire(), "distribution":{"path":trust_path,"digest":trust_digest.to_string()}, "minimum_generation":1},
        "holdout":{"path":holdout_path,"binding":digest("same-domain-original-final-holdout-owner").to_string(),
            "anchor":evaluated.holdout_anchor.wire(),"confirmed_sequence":confirmed},
        "candidate":{"snapshot":publication.snapshot,"payload":publication.payload,
            "registry_receipt":publication.receipt.wire(),"manifest":manifest,
            "pin":model_pin.wire(),"rich_manifest":rich(&publication.rich)},
        "withdrawal_frontier":frontier(&publication.frontier),
        "evaluation":{"bundle":wire::bundle(&evaluated.bundle),"roles":evaluated.roles.wire(),
            "evidence":evaluated.evidence.wire(),"timing":evaluated.timing.wire(),
            "policy":evaluated.policy.wire(),"request":evaluated.request.wire(),
            "selector":evaluated.selector.wire(),"dataset":dataset.wire()},
    }))
}
