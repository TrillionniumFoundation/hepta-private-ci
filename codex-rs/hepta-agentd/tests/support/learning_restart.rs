//! Restart this integration-test executable without the old Tokio runtime,
//! ledger writer, model object or stage adapters. Parent-held inputs are
//! forwarded through the test process, not reconstructed from the journal.
use super::*;

pub(super) const CONTROL: &str = "HEPTA_TERMINAL_FIT_RESTART";

pub(super) fn resume(expected: &str, control: &str) -> TestResult<()> {
    let parts: Vec<String> = serde_json::from_str(control)?;
    let [
        agent,
        source,
        task,
        objective,
        expiry,
        trust,
        rule,
        head,
        selected,
        payload,
        artifact,
        dataset,
        sensor,
        profile,
        next_dir,
        next_rule,
        next_head,
    ] = parts.as_slice()
    else {
        return Err("invalid recovery inputs".into());
    };
    let mut request = test_request();
    request.agent_id = fixture::id(agent);
    request.source_run_id = fixture::id(source);
    request.completed_task_receipt = task.parse()?;
    request.envelope.objective_digest = objective.parse()?;
    request.envelope.expiry_unix_seconds = expiry.parse()?;
    let mut owners = fixture::owners();
    owners.evidence_trust_digest = trust.parse()?;
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        rule.parse()?,
    )?;
    let here = Path::new(".");
    let binding = Binding {
        request,
        owners,
        scope,
    };
    let mut owner = Owner::recover(rw(here, "payload")?, rw(here, "witness")?, binding.clone())
        .expect("process recovery");
    assert_eq!(
        owner.snapshot().expect("restored").head_digest.to_string(),
        *head
    );
    assert_eq!(
        owner.reserve(u64::MAX),
        Ok(codex_hepta_agentd::AgentdLearningActionV1::Complete)
    );
    let chosen = owner.selected().expect("valid").ok_or("selection")?;
    assert_eq!(chosen.digest()?.to_string(), *selected);
    let decision = if chosen == &binding.request.selected_bundle {
        "abstain"
    } else {
        let bytes = std::fs::read("candidate")?;
        let pin = TabularPayloadPinV1 {
            payload_digest: payload.parse()?,
            artifact_digest: artifact.parse()?,
            objective_digest: objective.parse()?,
            dataset_digest: dataset.parse()?,
            sensor_core_digest: sensor.parse()?,
            training_profile_digest: profile.parse()?,
            generation: chosen.generation,
        };
        assert_eq!(pin.payload_digest, chosen.components.heads);
        assert_eq!(
            chosen.training_lineage.as_ref().ok_or("lineage")?.dataset,
            pin.dataset_digest
        );
        let loaded = LoadedTabularOperatorV1::from_pinned_payload(&bytes, &pin)?;
        let sense = fixture::id("terminal");
        let read = loaded.predict(&sense, &fixture::id("read"))?;
        let abstain = loaded.predict(&sense, &fixture::id("abstain"))?;
        assert!(strictly_better(
            ScoreUse::Recover,
            abstain.value,
            read.value
        )?);
        "read"
    };
    assert_eq!(decision, expected);
    let first = owner.snapshot().expect("first recovery");
    verify_files(here, first, chosen)?;
    let mut request = first.request.clone();
    let (run_id, task_receipt) = match &first.receipts.last().ok_or("first use")?.observation {
        Obs::NextUse {
            state_partition,
            committed_step_receipt,
            ..
        }
        | Obs::RetainedModelNextUse {
            state_partition,
            committed_step_receipt,
            ..
        } => (state_partition.run_id.clone(), *committed_step_receipt),
        _ => return Err("missing first next-use acknowledgement".into()),
    };
    request.operation_id = fixture::id(&format!("terminal.next.{}", first.head_digest));
    request.source_run_id = run_id;
    request.completed_task_receipt = task_receipt;
    request.selected_bundle = chosen.clone();
    request.selected_artifact_digest = chosen.components.heads;
    let owners = first.owners.clone();
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        next_rule.parse()?,
    )?;
    let next_binding = Binding {
        request,
        owners,
        scope,
    };
    let next = Path::new(next_dir);
    if next.file_name() != Some(next.as_os_str()) || !next_dir.starts_with("next") {
        return Err("invalid test continuation directory".into());
    }
    let mut second = Owner::recover(rw(next, "payload")?, rw(next, "witness")?, next_binding)
        .expect("continuation recovery");
    assert_eq!(
        second.reserve(u64::MAX),
        Ok(codex_hepta_agentd::AgentdLearningActionV1::Complete)
    );
    let final_state = second.snapshot().expect("second recovery");
    assert_eq!(final_state.head_digest.to_string(), *next_head);
    assert_eq!(final_state.receipts.len(), 6);
    assert_eq!(
        second.selected().expect("continuation choice"),
        Some(chosen)
    );
    verify_files(next, final_state, chosen)?;
    persist(&next.join("readback"), decision.as_bytes())?;
    persist(Path::new("readback"), decision.as_bytes())?;
    Ok(())
}

fn verify_files(
    dir: &Path,
    snapshot: &Snapshot,
    selected: &CellCompatibilityBundleV1,
) -> TestResult<()> {
    let (checkpoint, selection, task) = match &snapshot
        .receipts
        .last()
        .ok_or("no final receipt")?
        .observation
    {
        Obs::NextUse {
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            ..
        }
        | Obs::RetainedModelNextUse {
            checkpoint_digest,
            selection_digest,
            committed_step_receipt,
            ..
        } => (
            *checkpoint_digest,
            *selection_digest,
            *committed_step_receipt,
        ),
        _ => return Err("wrong stage".into()),
    };
    let bytes = std::fs::read(dir.join("selection"))?;
    assert_eq!(bytes, selected.digest()?.as_array());
    assert_eq!(Digest32::of_bytes(&bytes), selection);
    let mut expected = bytes;
    expected.extend_from_slice(task.as_array());
    let seen = std::fs::read(dir.join("checkpoint"))?;
    assert_eq!(seen, expected);
    assert_eq!(Digest32::of_bytes(&seen), checkpoint);
    Ok(())
}

pub(super) fn confirm(
    key: &str,
    ports: &Fit,
    binding: &Binding,
    snapshot: &Snapshot,
    chosen: &CellCompatibilityBundleV1,
    second: &continuation::CompletedRound,
) -> TestResult<()> {
    let fit = ports.fitted.as_ref().ok_or("trained")?;
    let model = fit.trained.artifact();
    let Obs::Training { candidate, .. } = &fit.observation else {
        return Err("fit observation".into());
    };
    let request = &binding.request;
    let control = serde_json::to_string(&[
        request.agent_id.to_string(),
        request.source_run_id.to_string(),
        request.completed_task_receipt.to_string(),
        request.envelope.objective_digest.to_string(),
        request.envelope.expiry_unix_seconds.to_string(),
        binding.owners.evidence_trust_digest.to_string(),
        terminal_fit_rule_v1(&ports.profile)?.to_string(),
        snapshot.head_digest.to_string(),
        chosen.digest()?.to_string(),
        candidate.components.heads.to_string(),
        model.artifact_digest.to_string(),
        model.dataset_digest.to_string(),
        model.sensor_core_digest.to_string(),
        model.training_profile_digest.to_string(),
        second
            .storage
            .path()
            .file_name()
            .and_then(std::ffi::OsStr::to_str)
            .ok_or("test directory")?
            .to_owned(),
        second.rule.to_string(),
        second.head.to_string(),
    ])?;
    let case = if key == "read" {
        "learning_fit::owner_fit_qualified_then_use"
    } else {
        "learning_fit::owner_fit_distribution_change_retains_parent"
    };
    let child = std::process::Command::new(std::env::current_exe()?)
        .current_dir(ports.storage.path())
        .env(CONTROL, control)
        .args(["--exact", case])
        .status()?;
    assert!(child.success());
    assert_eq!(
        std::fs::read(second.storage.path().join("readback"))?,
        key.as_bytes()
    );
    assert_eq!(
        std::fs::read(ports.storage.path().join("readback"))?,
        key.as_bytes()
    );
    Ok(())
}
