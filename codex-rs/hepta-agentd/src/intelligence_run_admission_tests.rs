use super::*;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use pretty_assertions::assert_eq;

fn owner() -> AgentRunCoordinator {
    let mut owner = AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.epoch".to_string(),
        supervisor_generation: 2,
        agentd_generation: 2,
        configuration_digest: Digest32::of_bytes(b"config").to_string(),
        ports_digest: Digest32::of_bytes(b"ports").to_string(),
        max_active_runs: 1,
    })
    .expect("composition");
    owner
        .bind_run_epoch(
            AgentdRunEpochV1::running(
                "agent.epoch",
                /*spawn_generation*/ 2,
                /*current_generation*/ 3,
            )
            .expect("Running epoch"),
        )
        .expect("bind once");
    owner
}

fn record() -> RunStartRecordV1 {
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.epoch",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.fence_digest = crate::intelligence_identity::objective_run_fence_digest(
        "agent.epoch",
        /*spawn_generation*/ 2,
        /*current_generation*/ 3,
    );
    record
}

fn context(snapshot: &RunSnapshot) -> ContextAttachment {
    ContextAttachment {
        run_id: snapshot.run_id.clone(),
        request_digest: snapshot.request_digest.clone(),
        objective_digest: snapshot.objective_digest.clone(),
        body_digest: snapshot.body_digest.clone(),
        artifact_set_digest: snapshot.artifact_set_digest.clone(),
        authority_epoch: snapshot.authority_epoch,
        generation: snapshot.generation,
        fence_digest: snapshot.fence_digest.clone(),
        deadline_ms: snapshot.deadline_ms,
        context_digest: Digest32::of_bytes(b"context").to_string(),
        compilation_receipt_digest: Digest32::of_bytes(b"compiled").to_string(),
    }
}

#[test]
fn running_epoch_cannot_alias_spawn_drain_or_another_process() {
    for generation in [0, 1, 2, 4] {
        assert_eq!(
            AgentdRunEpochV1::running("agent.epoch", /*spawn_generation*/ 2, generation),
            Err(AgentRunError::InvalidGeneration),
        );
    }
    assert_eq!(
        AgentdRunEpochV1::running("agent.epoch", u64::MAX, /*current_generation*/ 1),
        Err(AgentRunError::InvalidGeneration),
    );
    let mut owner = owner();
    let snapshot = AgentdRunStartV1::from_record(&record())
        .expect("record")
        .snapshot;
    let mut wrong_generation = snapshot.clone();
    wrong_generation.generation = 2;
    let mut wrong_fence = snapshot;
    wrong_fence.fence_digest = Digest32::of_bytes(b"another process").to_string();
    for changed in [wrong_generation, wrong_fence] {
        assert_eq!(
            owner.start_run(/*now_ms*/ 1_000, changed),
            Err(AgentRunError::MixedSnapshot)
        );
        assert_eq!(owner.active_run_count(), 0);
    }
    let other = AgentdRunEpochV1::running(
        "agent.epoch",
        /*spawn_generation*/ 4,
        /*current_generation*/ 5,
    )
    .expect("different epoch");
    assert_eq!(
        owner.bind_run_epoch(other),
        Err(AgentRunError::MixedSnapshot)
    );
}

#[test]
fn atomic_context_rejection_keeps_capacity_and_retained_records_unchanged() {
    let mut owner = owner();
    let record = record();
    let snapshot = AgentdRunStartV1::from_record(&record)
        .expect("record")
        .snapshot;
    let mut bad = context(&snapshot);
    bad.body_digest = Digest32::of_bytes(b"wrong body").to_string();
    assert_eq!(
        owner.admit_revalidated_intelligence_context(
            /*now_ms*/ 1_000,
            &record,
            snapshot.clone(),
            bad
        ),
        Err(AgentRunError::MixedSnapshot),
    );
    assert!(owner.runs.is_empty());
    owner
        .admit_revalidated_intelligence_context(
            /*now_ms*/ 1_000,
            &record,
            snapshot.clone(),
            context(&snapshot),
        )
        .expect("one atomic admission");
    let before = owner.runs.clone();
    let mut other = record;
    other.snapshot.run_id = codex_hepta_types::StableId::new("run.other").expect("id");
    let snapshot = AgentdRunStartV1::from_record(&other)
        .expect("other record")
        .snapshot;
    assert_eq!(
        owner.admit_revalidated_intelligence_context(
            /*now_ms*/ 1_001,
            &other,
            snapshot.clone(),
            context(&snapshot)
        ),
        Err(AgentRunError::CapacityExceeded),
    );
    assert_eq!(owner.runs, before);
}

#[test]
fn revalidated_admitted_slot_gains_context_without_rebinding_or_capacity_leak() {
    let mut owner = owner();
    let record = record();
    owner
        .start_revalidated_run_start(/*now_ms*/ 1_000, &record)
        .expect("fallback admission");
    let snapshot = AgentdRunStartV1::from_record(&record)
        .expect("record")
        .snapshot;
    let before = owner.runs.clone();
    let mut changed = record.clone();
    changed.authentication.sequence += 1;
    assert_eq!(
        owner.admit_revalidated_intelligence_context(
            /*now_ms*/ 1_001,
            &changed,
            snapshot.clone(),
            context(&snapshot)
        ),
        Err(AgentRunError::Conflict),
    );
    assert_eq!(owner.runs, before);
    let attached = owner
        .admit_revalidated_intelligence_context(
            /*now_ms*/ 1_001,
            &record,
            snapshot.clone(),
            context(&snapshot),
        )
        .expect("same retained record can attach");
    assert_eq!(attached.phase, RunPhase::ContextAttached);
    assert_eq!(attached.revision, 2);
    assert_eq!(owner.active_run_count(), 1);
}

#[test]
fn only_an_empty_admitted_slot_may_acquire_a_revalidated_record_binding() {
    let record = record();
    let snapshot = AgentdRunStartV1::from_record(&record)
        .expect("record")
        .snapshot;
    let mut owner = owner();
    owner
        .start_run(/*now_ms*/ 1_000, snapshot.clone())
        .expect("unbound empty slot");
    owner
        .admit_revalidated_intelligence_context(
            /*now_ms*/ 1_001,
            &record,
            snapshot.clone(),
            context(&snapshot),
        )
        .expect("live revalidation binds an empty slot");
    let before = owner.runs.clone();
    owner
        .start_run(/*now_ms*/ 1_002, snapshot)
        .expect("generic replay observes receipt");
    assert_eq!(owner.runs, before);
    assert_eq!(
        owner.runs["run.epoch"].run_start_identity,
        Some(record.identity_digest().expect("full record identity")),
    );
}

#[test]
fn advanced_or_recovered_unbound_records_cannot_claim_canonical_replay() {
    let record = record();
    let snapshot = AgentdRunStartV1::from_record(&record)
        .expect("record")
        .snapshot;
    for phase in [
        RunPhase::ContextAttached,
        RunPhase::Dispatched,
        RunPhase::Indeterminate,
        RunPhase::Cancelled,
        RunPhase::Succeeded,
        RunPhase::Failed,
    ] {
        let mut owner = owner();
        let attached = owner
            .admit_intelligence_context(/*now_ms*/ 1_000, snapshot.clone(), context(&snapshot))
            .expect("generic context");
        if phase != RunPhase::ContextAttached {
            let dispatched = owner
                .mark_dispatched(/*now_ms*/ 1_001, "run.epoch", attached.revision)
                .expect("generic dispatch");
            if phase != RunPhase::Dispatched {
                owner
                    .observe_terminal(
                        "run.epoch",
                        dispatched.revision,
                        phase,
                        phase != RunPhase::Indeterminate,
                    )
                    .expect("observed transition");
            }
        }
        let before = owner.runs.clone();
        assert_eq!(
            owner.admit_revalidated_intelligence_context(
                /*now_ms*/ 1_002,
                &record,
                snapshot.clone(),
                context(&snapshot),
            ),
            Err(AgentRunError::Conflict),
        );
        assert_eq!(owner.runs, before);
    }
    let mut owner = owner();
    let attachment = context(&snapshot);
    owner
        .recover_indeterminate(RunRecovery {
            snapshot: snapshot.clone(),
            revision: 3,
            context_digest: attachment.context_digest,
            compilation_receipt_digest: attachment.compilation_receipt_digest,
            dispatch_binding_digest: None,
            pre_effect_abort_digest: None,
            cancel_reason: None,
        })
        .expect("generic recovery remains reconcile-only");
    let before = owner.runs.clone();
    assert_eq!(
        owner.admit_revalidated_intelligence_context(
            /*now_ms*/ 1_002,
            &record,
            snapshot.clone(),
            context(&snapshot),
        ),
        Err(AgentRunError::Conflict),
    );
    assert_eq!(owner.runs, before);
}

#[test]
fn exact_durable_replay_preserves_every_phase_and_deadline_after_expiry() {
    let record = record();
    let snapshot = AgentdRunStartV1::from_record(&record)
        .expect("record")
        .snapshot;
    for phase in [
        RunPhase::ContextAttached,
        RunPhase::Dispatched,
        RunPhase::Cancelling,
        RunPhase::Indeterminate,
        RunPhase::Cancelled,
        RunPhase::Succeeded,
        RunPhase::Failed,
    ] {
        let mut owner = owner();
        let attached = owner
            .admit_revalidated_intelligence_context(
                /*now_ms*/ 1_000,
                &record,
                snapshot.clone(),
                context(&snapshot),
            )
            .expect("durable context");
        if phase != RunPhase::ContextAttached {
            let dispatched = owner
                .mark_dispatched_bound(
                    /*now_ms*/ 1_001,
                    "run.epoch",
                    attached.revision,
                    &Digest32::of_bytes(b"dispatch").to_string(),
                    &Digest32::of_bytes(&[1_u8; 32]).to_string(),
                )
                .expect("bound dispatch");
            match phase {
                RunPhase::Cancelling | RunPhase::Indeterminate => {
                    owner
                        .cancel_run(
                            /*now_ms*/ 1_002,
                            "run.epoch",
                            dispatched.revision,
                            "cancel",
                        )
                        .expect("cancel after dispatch");
                    if phase == RunPhase::Indeterminate {
                        owner
                            .expire_deadlines(/*now_ms*/ 5_000)
                            .expect("cancel ack expires");
                    }
                }
                RunPhase::Cancelled => {
                    owner
                        .abort_before_effect(
                            "run.epoch",
                            dispatched.revision,
                            &Digest32::of_bytes(b"dispatch").to_string(),
                            &"01".repeat(/*n*/ 32),
                            "abort",
                        )
                        .expect("pre-effect cancellation");
                }
                RunPhase::Succeeded | RunPhase::Failed => {
                    owner
                        .observe_terminal(
                            "run.epoch",
                            dispatched.revision,
                            phase,
                            /*terminal_observed*/ true,
                        )
                        .expect("terminal observation");
                }
                RunPhase::Dispatched => {}
                RunPhase::Admitted | RunPhase::ContextAttached => unreachable!(),
            }
        }
        owner.close_admissions();
        let before = owner.runs.clone();
        let mut expected = owner.run("run.epoch").expect("retained receipt");
        expected.idempotent = true;
        assert_eq!(
            owner
                .admit_revalidated_intelligence_context(
                    snapshot.deadline_ms + 1,
                    &record,
                    snapshot.clone(),
                    context(&snapshot),
                )
                .expect("exact replay is observational"),
            expected,
        );
        assert_eq!(owner.runs, before);
    }
}

#[test]
fn unprojected_admission_drift_cannot_change_an_attached_context() {
    let mut owner = owner();
    let record = record();
    let snapshot = AgentdRunStartV1::from_record(&record)
        .expect("record")
        .snapshot;
    owner
        .admit_revalidated_intelligence_context(
            /*now_ms*/ 1_000,
            &record,
            snapshot.clone(),
            context(&snapshot),
        )
        .expect("durable context");
    let before = owner.runs.clone();
    let mut changed = record;
    changed.admission.observed_at_unix_micros += 1;
    assert_eq!(
        owner.admit_revalidated_intelligence_context(
            /*now_ms*/ 1_001,
            &changed,
            snapshot.clone(),
            context(&snapshot),
        ),
        Err(AgentRunError::Conflict),
    );
    assert_eq!(owner.runs, before);
}
