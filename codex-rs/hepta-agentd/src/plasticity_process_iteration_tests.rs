use super::*;
use serde_json::json;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn fixture(root: &Path) -> TestResult<ProcessBootstrapDescriptorV1> {
    let digest = Digest32::of_bytes(b"process iteration scope").to_string();
    let principal = json!({
        "principal_id": "owner:process", "credential_chain_digest": digest,
        "signing_key_digest": digest, "scope_digest": digest,
        "authority_epoch": 1, "authenticated_at": 1, "expires_at": 100
    });
    let value = json!({
        "schema": "hepta.agentd.plasticity-bootstrap.v1",
        "agent_id": "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12",
        "spawn_generation": 1, "queue_capacity": 8, "objective_digest": digest,
        "artifacts": {
            "path": root.join("artifacts"), "observed_at": 2, "expires_at": 100,
            "update_rule_artifact_id": "artifact:update", "mutation_policy_artifact_id": "artifact:mutation",
            "broadcast_artifact_id": "artifact:broadcast",
            "receipt": {"binding": digest, "head_digest": digest, "file_digest": digest,
                        "records": 1, "encoded_bytes": 1}
        },
        "ledger": {"path": root.join("ledger"), "binding": digest, "max_records": 32,
                   "anchor_sequence": 1, "anchor_chain_digest": digest},
        "dataset": {
            "snapshot": {"snapshot_id": "snapshot:process", "ledger_head_digest": digest,
                         "objective_digest": digest, "eligible_frontier": 1, "outcome_watermark": 1,
                         "source_record_digests": [digest], "pending_outcomes": 0,
                         "censored_outcomes": 0, "dataset_digest": digest},
            "producer": principal, "correction_cut_digest": digest, "revocation_cut_digest": digest,
            "inclusion_policy_digest": digest
        },
        "ndu": {"journal_path": root.join("ndu"), "subject_digest": digest,
                "owner_id": "owner:ndu", "modulator_values_raw_q32": []},
        "neuron": {
            "journal_path": root.join("neuron"), "owner_id": "owner:neuron", "scope_digest": digest,
            "objective_digest": digest, "max_records": 16, "anchor_sequence": 0,
            "anchor_checkpoint_digest": digest,
            "config": {"model_digest": digest, "normalization_digest": digest, "generation": 1,
                       "width": 1, "top_k": 1, "temporal_decay_q24": 0, "inhibition_gain_q24": 0,
                       "inhibition": [], "activity_decay_q24": 0, "target_activity_q24": 0,
                       "threshold_rate_q24": 0, "threshold_min_q24": 0, "threshold_max_q24": 0,
                       "eligibility_decay_q24": 0}
        },
        "signal_bindings": [],
        "trust": {"scope_digest": digest, "objective_digest": digest, "authority_epoch": 1, "signers": []},
        "owner_policy": {
            "dataset_owner_id": "owner:dataset", "update_rule_owner_id": "owner:update",
            "modulator_owner_id": "owner:ndu", "modulator_broadcast_owner_id": "owner:broadcast",
            "eligibility_owner_id": "owner:neuron", "parameter_signal_owner_id": "owner:neuron",
            "mutation_policy_owner_id": "owner:mutation"
        },
        "parameter_registry": {"mode": "bootstrap_new", "registry_path": root.join("parameter"),
                               "anchor_path": root.join("parameter-anchor"), "scope_digest": digest,
                               "maximum_records": 32},
        "topology_registry": {"mode": "bootstrap_new", "registry_path": root.join("topology"),
                              "anchor_path": root.join("topology-anchor"), "scope_digest": digest,
                              "maximum_records": 32},
        "iteration_journal": {"mode": "bootstrap_new", "path": root.join("terminal"),
                              "scope_digest": digest, "writer_fence": 7, "maximum_records": 8}
    });
    Ok(serde_json::from_value(value)?)
}

fn open(
    fixture: &ProcessBootstrapDescriptorV1,
    root: &Path,
) -> Result<OpenedIterationJournalV1, AgentdError> {
    let segments = super::super::select_neuron_segments_v1(
        fixture.neuron.journal_path.as_deref(),
        fixture.neuron.max_records,
        fixture.neuron.segment_chain.as_deref(),
    )?;
    open_for_descriptor(fixture, &root.join("descriptor.json"), &segments)?
        .ok_or_else(|| AgentdError::Invalid("expected configured journal".into()))
}

#[cfg(unix)]
#[test]
fn exact_modes_preserve_existing_bytes_and_never_fallback_to_creation() -> TestResult {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let path = root.join("terminal");
    let mut descriptor = fixture(&root)?;
    descriptor.iteration_journal.as_mut().ok_or("journal")?.mode =
        IterationJournalOpenModeV1::Reopen;
    assert!(open(&descriptor, &root).is_err());
    assert!(!path.exists());
    descriptor.iteration_journal.as_mut().ok_or("journal")?.mode =
        IterationJournalOpenModeV1::BootstrapNew;
    let opened = open(&descriptor, &root)?;
    assert_eq!(opened.journal.record_count(), 0);
    drop(opened);
    let before = std::fs::read(&path)?;
    assert!(open(&descriptor, &root).is_err());
    assert_eq!(std::fs::read(&path)?, before);
    descriptor.iteration_journal.as_mut().ok_or("journal")?.mode =
        IterationJournalOpenModeV1::Reopen;
    let reopened = open(&descriptor, &root)?;
    assert_eq!(reopened.journal.record_count(), 0);
    drop(reopened);
    assert_eq!(std::fs::read(&path)?, before);
    Ok(())
}

#[cfg(unix)]
#[test]
fn reopen_requires_exact_scope_and_fence_without_changing_the_original_file() -> TestResult {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let descriptor = fixture(&root)?;
    drop(open(&descriptor, &root)?);
    let before = std::fs::read(root.join("terminal"))?;
    for wrong_scope in [false, true] {
        let mut descriptor = fixture(&root)?;
        let journal = descriptor.iteration_journal.as_mut().ok_or("journal")?;
        journal.mode = IterationJournalOpenModeV1::Reopen;
        if wrong_scope {
            journal.scope_digest = Digest32::of_bytes(b"different scope").to_string();
        } else {
            journal.writer_fence += 1;
        }
        assert!(open(&descriptor, &root).is_err());
        assert_eq!(std::fs::read(root.join("terminal"))?, before);
    }
    Ok(())
}

#[cfg(unix)]
#[test]
fn all_bootstrap_input_roles_reject_aliases_before_any_file_changes() -> TestResult {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let names = [
        "descriptor.json",
        "artifacts",
        "ledger",
        "ndu",
        "neuron",
        "parameter",
        "parameter-anchor",
        "topology",
        "topology-anchor",
    ];
    for name in names {
        std::fs::write(root.join(name), name.as_bytes())?;
    }
    for alias in names {
        let mut descriptor = fixture(&root)?;
        descriptor.iteration_journal.as_mut().ok_or("journal")?.path = root.join(alias);
        match open(&descriptor, &root) {
            Err(AgentdError::Invalid(reason)) => {
                assert_eq!(
                    reason,
                    "plasticity iteration journal aliases a bootstrap input"
                );
            }
            Err(error) => return Err(error.into()),
            Ok(_) => return Err("input alias was accepted".into()),
        }
        for name in names {
            assert_eq!(std::fs::read(root.join(name))?, name.as_bytes());
        }
        assert!(!root.join("terminal").exists());
    }
    // Also reject two not-yet-created paths before either owner is constructed.
    let mut descriptor = fixture(&root)?;
    descriptor.parameter_registry.registry_path = root.join("absent-owner");
    descriptor.iteration_journal.as_mut().ok_or("journal")?.path = root.join("absent-owner");
    assert!(open(&descriptor, &root).is_err());
    assert!(!root.join("absent-owner").exists());
    let mut descriptor = fixture(&root)?;
    descriptor.neuron.journal_path = None;
    descriptor.neuron.max_records = None;
    descriptor.neuron.segment_chain = Some(vec![
        NeuronSegmentDescriptorV1 {
            journal_path: root.join("first-segment"),
            max_records: 8,
        },
        NeuronSegmentDescriptorV1 {
            journal_path: root.join("second-segment"),
            max_records: 8,
        },
    ]);
    descriptor.iteration_journal.as_mut().ok_or("journal")?.path = root.join("second-segment");
    match open(&descriptor, &root) {
        Err(AgentdError::Invalid(reason)) => {
            assert_eq!(
                reason,
                "plasticity iteration journal aliases a bootstrap input"
            );
        }
        Err(error) => return Err(error.into()),
        Ok(_) => return Err("later neuron-segment alias was accepted".into()),
    }
    assert!(!root.join("second-segment").exists());
    Ok(())
}

#[cfg(unix)]
#[test]
fn symlink_hardlink_and_noncanonical_parent_inputs_preserve_their_targets() -> TestResult {
    use std::os::unix::fs::symlink;
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let target = root.join("ledger");
    std::fs::write(&target, b"unchanged ledger")?;
    let mut descriptor = fixture(&root)?;
    let journal_path = root.join("terminal");
    symlink("ledger", &journal_path)?;
    assert!(open(&descriptor, &root).is_err());
    assert!(
        std::fs::symlink_metadata(&journal_path)?
            .file_type()
            .is_symlink()
    );
    assert_eq!(std::fs::read(&target)?, b"unchanged ledger");
    std::fs::remove_file(&journal_path)?;
    std::fs::hard_link(&target, &journal_path)?;
    assert!(open(&descriptor, &root).is_err());
    assert_eq!(std::fs::read(&target)?, b"unchanged ledger");
    std::fs::remove_file(&journal_path)?;
    let directory_link = root.join("linked");
    symlink(&root, &directory_link)?;
    descriptor.iteration_journal.as_mut().ok_or("journal")?.path = directory_link.join("terminal");
    assert!(open(&descriptor, &root).is_err());
    assert!(!journal_path.exists());
    assert_eq!(std::fs::read(&target)?, b"unchanged ledger");
    Ok(())
}

#[cfg(unix)]
#[test]
fn original_hptsit01_header_is_rejected_without_conversion_or_truncation() -> TestResult {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let mut descriptor = fixture(&root)?;
    let journal = descriptor.iteration_journal.as_mut().ok_or("journal")?;
    journal.mode = IterationJournalOpenModeV1::Reopen;
    // Exact original empty-journal encoding from 6bae encode_header: all fields
    // and the original checksum domain are retained; no historical driver runs.
    let mut original = b"HPTSIT01".to_vec();
    original.extend_from_slice(&1_u16.to_be_bytes());
    original.extend_from_slice(&8_u32.to_be_bytes());
    let mut scope_material = b"hepta.control-engineering.plasticity-terminal-scope.v1\0".to_vec();
    scope_material.extend_from_slice(descriptor.agent_id.as_bytes());
    original.extend_from_slice(Digest32::of_bytes(&scope_material).as_array());
    let mut material = b"hepta.control-engineering.plasticity-terminal-header.v1\0".to_vec();
    material.extend_from_slice(&original);
    original.extend_from_slice(Digest32::of_bytes(&material).as_array());
    std::fs::write(&journal.path, &original)?;
    assert!(open(&descriptor, &root).is_err());
    assert_eq!(std::fs::read(root.join("terminal"))?, original);
    Ok(())
}

#[test]
fn serialized_journal_configuration_rejects_unknown_or_invalid_context_before_creation()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    for (scope, fence, limit) in [
        (Digest32::ZERO, 7, 8),
        (Digest32::of_bytes(b"scope"), 0, 8),
        (Digest32::of_bytes(b"scope"), 7, 0),
        (
            Digest32::of_bytes(b"scope"),
            7,
            MAX_PROCESS_TERMINAL_RECORDS + 1,
        ),
    ] {
        let mut descriptor = fixture(&root)?;
        let journal = descriptor.iteration_journal.as_mut().ok_or("journal")?;
        journal.scope_digest = scope.to_string();
        journal.writer_fence = fence;
        journal.maximum_records = limit;
        match open(&descriptor, &root) {
            Err(AgentdError::Invalid(reason)) => {
                assert_eq!(reason, "plasticity iteration journal context is invalid")
            }
            Err(error) => return Err(error.into()),
            Ok(_) => return Err("invalid journal context was accepted".into()),
        }
        assert!(!root.join("terminal").exists());
    }
    let value = json!({"mode":"reopen","path":root.join("terminal"),"scope_digest":"x",
                       "writer_fence":7,"maximum_records":8,"automatic_upgrade":true});
    assert!(serde_json::from_value::<IterationJournalDescriptorV1>(value).is_err());
    Ok(())
}

#[cfg(not(unix))]
#[test]
fn configured_process_journal_preserves_the_original_explicit_platform_rejection() -> TestResult {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let descriptor = fixture(&root)?;
    match open(&descriptor, &root) {
        Err(AgentdError::Invalid(reason)) => assert_eq!(
            reason,
            "plasticity iteration journal protected process opening is unsupported"
        ),
        Err(error) => return Err(error.into()),
        Ok(_) => return Err("unsupported protected opener was accepted".into()),
    }
    assert!(!root.join("terminal").exists());
    Ok(())
}
