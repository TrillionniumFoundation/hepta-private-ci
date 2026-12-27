//! Restart this integration-test executable without the old Tokio runtime,
//! ledger writer, model object or stage adapters. Parent-held inputs are
//! forwarded through the test process, not reconstructed from the journal.
use super::*;

pub(super) const CONTROL: &str = "HEPTA_TERMINAL_FIT_RESTART";

pub(super) fn resume(scenario: Scenario, control: &str) -> TestResult<()> {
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
        next_selected,
        next_payload,
        next_artifact,
        next_dataset,
        next_sensor,
        next_profile,
    ] = parts.as_slice()
    else {
        return Err("invalid recovery inputs".into());
    };
    let mut request = test_request(scenario);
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
        .map_err(|err| format!("process recovery {err:?}"))?;
    assert_eq!(
        owner
            .snapshot()
            .map_err(|err| format!("restored {err:?}"))?
            .head_digest
            .to_string(),
        *head
    );
    assert_eq!(
        owner.reserve(u64::MAX),
        Ok(codex_hepta_agentd::AgentdLearningActionV1::Complete)
    );
    let chosen = owner
        .selected()
        .map_err(|err| format!("valid {err:?}"))?
        .ok_or("selection")?;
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
    assert_eq!(decision, scenario.first());
    let first = owner
        .snapshot()
        .map_err(|err| format!("first recovery {err:?}"))?;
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
        .map_err(|err| format!("continuation recovery {err:?}"))?;
    assert_eq!(
        second.reserve(u64::MAX),
        Ok(codex_hepta_agentd::AgentdLearningActionV1::Complete)
    );
    let final_state = second
        .snapshot()
        .map_err(|err| format!("second recovery {err:?}"))?;
    assert_eq!(final_state.head_digest.to_string(), *next_head);
    let resumed = second
        .selected()
        .map_err(|err| format!("continuation choice {err:?}"))?
        .ok_or("selection")?;
    assert_eq!(resumed.digest()?.to_string(), *next_selected);
    verify_files(next, final_state, resumed)?;
    let action = if resumed == chosen {
        assert_eq!(final_state.receipts.len(), 6);
        decision
    } else {
        assert_eq!(final_state.receipts.len(), 7);
        assert_eq!(resumed.rollback_predecessor, Some(chosen.digest()?));
        assert_eq!(resumed.generation, chosen.generation.next()?);
        let lineage = resumed.training_lineage.as_ref().ok_or("second lineage")?;
        assert_eq!(lineage.source_bundle, chosen.digest()?);
        assert_eq!(lineage.update_rule, next_rule.parse()?);
        let second_pin = TabularPayloadPinV1 {
            payload_digest: next_payload.parse()?,
            artifact_digest: next_artifact.parse()?,
            objective_digest: objective.parse()?,
            dataset_digest: next_dataset.parse()?,
            sensor_core_digest: next_sensor.parse()?,
            training_profile_digest: next_profile.parse()?,
            generation: resumed.generation,
        };
        assert_eq!(second_pin.payload_digest, resumed.components.heads);
        assert_eq!(second_pin.dataset_digest, lineage.dataset);
        let payload = std::fs::read(next.join("candidate"))?;
        let loaded = LoadedTabularOperatorV1::from_pinned_payload(&payload, &second_pin)?;
        let sense = fixture::id("terminal");
        let read = loaded.predict(&sense, &fixture::id("read"))?;
        let abstain = loaded.predict(&sense, &fixture::id("abstain"))?;
        if strictly_better(ScoreUse::Recover, abstain.value, read.value)? {
            "read"
        } else {
            "abstain"
        }
    };
    assert_eq!(action, scenario.final_action());
    persist(&next.join("readback"), action.as_bytes())?;
    persist(Path::new("readback"), decision.as_bytes())?;
    Ok(())
}

pub(super) fn verify_files(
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
    scenario: Scenario,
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
        second.selected.to_string(),
        second.pin.payload_digest.to_string(),
        second.pin.artifact_digest.to_string(),
        second.pin.dataset_digest.to_string(),
        second.pin.sensor_core_digest.to_string(),
        second.pin.training_profile_digest.to_string(),
    ])?;
    let case = scenario.case();
    let child = std::process::Command::new(std::env::current_exe()?)
        .current_dir(ports.storage.path())
        .env(CONTROL, control)
        .args(["--exact", case])
        .status()?;
    assert!(child.success());
    assert_eq!(
        std::fs::read(second.storage.path().join("readback"))?,
        scenario.final_action().as_bytes()
    );
    assert_eq!(
        std::fs::read(ports.storage.path().join("readback"))?,
        scenario.first().as_bytes()
    );
    Ok(())
}
