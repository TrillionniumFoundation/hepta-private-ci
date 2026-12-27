use super::*;
use codex_hepta_contracts::AgentId;
use std::time::Duration;

fn handoff() -> (
    NativeWorkerConfig,
    NativeIntelligenceRunBinding,
    AgentRunReceipt,
) {
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
    let mut fence = b"hepta:agentd:objective-fence:v1\0".to_vec();
    fence.extend_from_slice(agent_id.as_str().as_bytes());
    fence.extend_from_slice(&1_u64.to_be_bytes());
    fence.extend_from_slice(&2_u64.to_be_bytes());
    let expected = NativeIntelligenceRunBinding {
        run_id: "run:original-cancellation".into(),
        expected_revision: 2,
        context_digest: Digest32::of_bytes(b"original-context").to_string(),
        envelope_digest: Digest32::of_bytes(b"original-compiled-envelope").to_string(),
    };
    let receipt = AgentRunReceipt {
        run_id: expected.run_id.clone(),
        revision: expected.expected_revision,
        phase: AgentRunPhase::ContextAttached,
        context_digest: Some(expected.context_digest.clone()),
        compilation_receipt_digest: Some(expected.envelope_digest.clone()),
        authority_epoch: 7,
        generation: 2,
        fence_digest: Digest32::of_bytes(&fence).to_string(),
        deadline_ms: 40_000,
        cancel_reason: None,
        cancel_ack_deadline_ms: None,
        terminal_observed: false,
        idempotent: false,
    };
    (
        NativeWorkerConfig {
            agentd_socket: "/fixture/agentd.sock".into(),
            agent_id,
            generation: 1,
            model: "fixture-model".into(),
            timeout: Duration::from_secs(20),
        },
        expected,
        receipt,
    )
}

fn dispatched() -> (RetainedIntelligenceRun, AgentRunReceipt) {
    let (config, expected, mut receipt) = handoff();
    let mut retained =
        RetainedIntelligenceRun::from_handoff(&config, &expected, receipt.clone()).unwrap();
    receipt.phase = AgentRunPhase::Dispatched;
    receipt.revision += 1;
    receipt.idempotent = false;
    retained.accept_dispatch(&receipt).unwrap();
    (retained, receipt)
}

#[test]
fn spawn_one_retains_run_two_and_dispatch_cannot_be_reused() {
    let (config, expected, mut receipt) = handoff();
    let mut retained =
        RetainedIntelligenceRun::from_handoff(&config, &expected, receipt.clone()).unwrap();
    receipt.generation = 1;
    assert!(retained.accept_dispatch(&receipt).is_err());
    receipt.generation = 2;
    receipt.phase = AgentRunPhase::Dispatched;
    receipt.revision += 1;
    receipt.idempotent = true;
    assert!(
        retained.accept_dispatch(&receipt).is_err(),
        "idempotent ACK is not a physical-send permit"
    );
    receipt.idempotent = false;
    retained.accept_dispatch(&receipt).unwrap();
    assert_eq!(
        retained.observe(Some(receipt.clone())),
        Ok(RunObservation::Dispatched)
    );
    assert!(retained.accept_dispatch(&receipt).is_err());
    assert_eq!(retained.revision(), receipt.revision);
}

#[test]
fn every_retained_identity_field_and_revision_is_checked_without_advancing() {
    let mutations: &[fn(&mut AgentRunReceipt)] = &[
        |r| r.run_id.push_str("-other"),
        |r| r.context_digest = Some(Digest32::of_bytes(b"other-context").to_string()),
        |r| r.compilation_receipt_digest = Some(Digest32::of_bytes(b"other-envelope").to_string()),
        |r| r.authority_epoch += 1,
        |r| r.generation += 1,
        |r| r.fence_digest = Digest32::of_bytes(b"other-fence").to_string(),
        |r| r.deadline_ms += 1,
        |r| r.revision -= 1,
        |r| r.terminal_observed = true,
    ];
    for mutate in mutations {
        let (mut retained, mut receipt) = dispatched();
        let before = retained.clone();
        mutate(&mut receipt);
        assert!(retained.observe(Some(receipt)).is_err());
        assert_eq!(retained, before);
    }
}

#[test]
fn missing_indeterminate_and_terminal_projection_never_become_a_terminal_witness() {
    let (mut retained, receipt) = dispatched();
    let before = retained.clone();
    assert!(retained.observe(/*receipt*/ None).is_err());
    for phase in [
        AgentRunPhase::Admitted,
        AgentRunPhase::ContextAttached,
        AgentRunPhase::Indeterminate,
        AgentRunPhase::Cancelled,
        AgentRunPhase::Succeeded,
        AgentRunPhase::Failed,
    ] {
        let mut changed = receipt.clone();
        changed.phase = phase;
        changed.revision += 1;
        changed.terminal_observed = matches!(
            phase,
            AgentRunPhase::Cancelled | AgentRunPhase::Succeeded | AgentRunPhase::Failed
        );
        assert!(retained.observe(Some(changed)).is_err());
        assert_eq!(retained, before);
    }
}

#[test]
fn external_cancelling_is_one_checked_revision_transition() {
    let (mut retained, mut receipt) = dispatched();
    let before = retained.clone();
    receipt.phase = AgentRunPhase::Cancelling;
    receipt.cancel_reason = Some("original operator cancellation".into());
    receipt.cancel_ack_deadline_ms = Some(23_000);
    assert!(
        retained.observe(Some(receipt.clone())).is_err(),
        "same revision is mixed"
    );
    assert_eq!(retained, before);
    receipt.revision += 1;
    assert_eq!(
        retained.observe(Some(receipt.clone())),
        Ok(RunObservation::Cancelling)
    );
    assert!(
        retained.observe(Some(receipt)).is_err(),
        "no second cancellation consumption"
    );
}

#[test]
fn rejected_cancel_receipts_cannot_guess_or_roll_back_the_run_revision() {
    let (retained, receipt) = dispatched();
    for (phase, disposition, increment) in [
        (
            AgentRunPhase::Indeterminate,
            AgentCancellationDisposition::CancellingAfterDispatch,
            1,
        ),
        (
            AgentRunPhase::Cancelling,
            AgentCancellationDisposition::CancellingAfterDispatch,
            0,
        ),
        (
            AgentRunPhase::Cancelling,
            AgentCancellationDisposition::CancellingAfterDispatch,
            2,
        ),
        (
            AgentRunPhase::Cancelled,
            AgentCancellationDisposition::CancelledBeforeDispatch,
            1,
        ),
    ] {
        let mut candidate = retained.clone();
        let mut changed = receipt.clone();
        changed.phase = phase;
        changed.revision += increment;
        changed.cancel_reason = Some("operator".into());
        changed.cancel_ack_deadline_ms = Some(23_000);
        changed.terminal_observed = phase == AgentRunPhase::Cancelled;
        assert!(
            candidate
                .accept_cancellation(&AgentRunCancellation {
                    disposition,
                    receipt: changed
                })
                .is_err()
        );
        assert_eq!(candidate, retained);
    }
}

#[test]
fn current_lifecycle_generation_is_retained_with_its_original_process_fence() {
    let (config, expected, mut receipt) = handoff();
    receipt.generation = 7;
    assert!(
        RetainedIntelligenceRun::from_handoff(&config, &expected, receipt.clone()).is_err(),
        "a different lifecycle cannot reuse the previous fence"
    );
    let mut fence = b"hepta:agentd:objective-fence:v1\0".to_vec();
    fence.extend_from_slice(config.agent_id.as_str().as_bytes());
    fence.extend_from_slice(&config.generation.to_be_bytes());
    fence.extend_from_slice(&receipt.generation.to_be_bytes());
    receipt.fence_digest = Digest32::of_bytes(&fence).to_string();
    let mut retained =
        RetainedIntelligenceRun::from_handoff(&config, &expected, receipt.clone()).unwrap();
    receipt.phase = AgentRunPhase::Dispatched;
    receipt.revision += 1;
    retained.accept_dispatch(&receipt).unwrap();
    let before = retained.clone();
    receipt.generation = 2;
    assert!(retained.observe(Some(receipt)).is_err());
    assert_eq!(retained, before);
}

fn original_dispatch_fixture() -> (
    NativeWorkerConfig,
    NativeIntelligenceRunBinding,
    AgentRunReceipt,
    AgentRunReceipt,
) {
    let (config, binding, handoff) = handoff();
    let dispatched = AgentRunReceipt {
        phase: AgentRunPhase::Dispatched,
        revision: handoff.revision + 1,
        idempotent: false,
        ..handoff.clone()
    };
    (config, binding, handoff, dispatched)
}

#[test]
fn runtime_generation_is_bound_to_handoff_not_process_spawn() {
    let (config, binding, handoff, dispatched) = original_dispatch_fixture();
    let mut retained = RetainedIntelligenceRun::from_handoff(&config, &binding, handoff).unwrap();
    assert_ne!(dispatched.generation, config.generation);
    assert!(retained.accept_dispatch(&dispatched).is_ok());
}

#[test]
fn dispatch_acknowledgement_cannot_drift_or_authorize_replay() {
    type Mutation = fn(&mut AgentRunReceipt);
    let cases: &[(&str, Mutation)] = &[
        ("run", |r| r.run_id.push('x')),
        ("phase", |r| r.phase = AgentRunPhase::ContextAttached),
        ("revision", |r| r.revision += 1),
        ("generation", |r| r.generation = 1),
        ("fence", |r| r.fence_digest = "d".repeat(64)),
        ("authority", |r| r.authority_epoch += 1),
        ("deadline", |r| r.deadline_ms += 1),
        ("context", |r| r.context_digest = Some("d".repeat(64))),
        ("envelope", |r| {
            r.compilation_receipt_digest = Some("d".repeat(64))
        }),
        ("terminal", |r| r.terminal_observed = true),
        ("replay", |r| r.idempotent = true),
        ("cancel", |r| {
            r.cancel_reason = Some("cancelled".to_string())
        }),
        ("cancel acknowledgement", |r| {
            r.cancel_ack_deadline_ms = Some(50)
        }),
    ];
    let (config, binding, handoff, dispatched) = original_dispatch_fixture();
    for (name, mutate) in cases {
        let mut retained =
            RetainedIntelligenceRun::from_handoff(&config, &binding, handoff.clone()).unwrap();
        let mut changed = dispatched.clone();
        mutate(&mut changed);
        assert_ne!(changed, dispatched, "mutation {name} must be effective");
        assert!(
            retained.accept_dispatch(&changed).is_err(),
            "accepted {name}"
        );
    }
}

#[test]
fn dispatch_revision_overflow_and_invalid_handoff_are_rejected() {
    let (config, mut binding, mut handoff, dispatched) = original_dispatch_fixture();
    handoff.revision = u64::MAX;
    binding.expected_revision = u64::MAX;
    let mut retained = RetainedIntelligenceRun::from_handoff(&config, &binding, handoff).unwrap();
    assert!(retained.accept_dispatch(&dispatched).is_err());
    let (config, binding, mut handoff, _dispatched) = original_dispatch_fixture();
    handoff.phase = AgentRunPhase::Dispatched;
    assert!(RetainedIntelligenceRun::from_handoff(&config, &binding, handoff).is_err());
}

#[test]
fn durable_effect_entry_binds_the_handoff_lifecycle_and_advances_once() {
    use pretty_assertions::assert_eq;
    use pretty_assertions::assert_ne;
    let (config, expected, mut run_receipt) = handoff();
    let mut retained =
        RetainedIntelligenceRun::from_handoff(&config, &expected, run_receipt.clone()).unwrap();
    let binding = retained.owner_binding(Digest32::of_bytes(b"compiled-codex-request").to_string());
    assert_ne!(binding.generation, config.generation);
    assert_eq!(binding.generation, run_receipt.generation);
    assert_eq!(binding.context_digest, expected.context_digest);
    assert_eq!(binding.compilation_receipt_digest, expected.envelope_digest);
    let receipt = CodexEffectReceipt {
        binding: super::super::pre_effect::wire_binding(&binding),
        decision: CodexEffectDecision::Entered,
        reason: None,
        owner_revision: run_receipt.revision + 1,
        idempotent: false,
    };
    retained.accept_effect_dispatch(&binding, &receipt).unwrap();
    run_receipt.phase = AgentRunPhase::Dispatched;
    run_receipt.revision = receipt.owner_revision;
    assert_eq!(
        retained.observe(Some(run_receipt)),
        Ok(RunObservation::Dispatched)
    );
    let before = retained.clone();
    assert!(retained.accept_effect_dispatch(&binding, &receipt).is_err());
    assert_eq!(retained, before);
}

#[test]
fn durable_effect_reply_drift_and_idempotence_never_issue_a_send_permit() {
    use pretty_assertions::assert_eq;
    let (config, expected, run_receipt) = handoff();
    let retained = RetainedIntelligenceRun::from_handoff(&config, &expected, run_receipt).unwrap();
    let binding = retained.owner_binding(Digest32::of_bytes(b"compiled-codex-request").to_string());
    let receipt = CodexEffectReceipt {
        binding: super::super::pre_effect::wire_binding(&binding),
        decision: CodexEffectDecision::Entered,
        reason: None,
        owner_revision: binding.expected_revision + 1,
        idempotent: false,
    };
    let mutations: &[fn(&mut CodexEffectReceipt)] = &[
        |r| r.binding.run_id.push_str("-other"),
        |r| r.binding.generation += 1,
        |r| r.binding.expected_revision += 1,
        |r| r.binding.request_digest = Digest32::of_bytes(b"other-request").to_string(),
        |r| r.binding.context_digest = Digest32::of_bytes(b"other-context").to_string(),
        |r| {
            r.binding.compilation_receipt_digest = Digest32::of_bytes(b"other-envelope").to_string()
        },
        |r| r.decision = CodexEffectDecision::AbortedBeforeEffect,
        |r| r.reason = Some("aborted".to_string()),
        |r| r.owner_revision -= 1,
        |r| r.owner_revision += 1,
        |r| r.idempotent = true,
    ];
    for mutate in mutations {
        let mut candidate = retained.clone();
        let mut changed = receipt.clone();
        mutate(&mut changed);
        assert!(
            candidate
                .accept_effect_dispatch(&binding, &changed)
                .is_err()
        );
        assert_eq!(candidate, retained);
    }
}

fn prepared_terminal_owner_fixture()
-> (RetainedIntelligenceRun, NativeOwnerBinding, AgentRunReceipt) {
    let (config, expected, receipt) = handoff();
    let mut retained =
        RetainedIntelligenceRun::from_handoff(&config, &expected, receipt.clone()).unwrap();
    let owner = retained.owner_binding(Digest32::of_bytes(b"terminal-owner-request").to_string());
    let prepared = retained.prepare_terminal_owner(&owner).unwrap();
    assert_eq!(prepared.owner, owner);
    assert_eq!(prepared.owner_revision, owner.expected_revision);
    assert_eq!(prepared.authority_epoch, receipt.authority_epoch);
    assert_eq!(prepared.fence_digest, receipt.fence_digest);
    assert_eq!(prepared.deadline_ms, receipt.deadline_ms);
    assert!(!prepared.effect_entered);
    assert!(retained.entered_terminal_owner().is_err());
    (retained, owner, receipt)
}

fn enter_prepared_terminal_owner(
    retained: &mut RetainedIntelligenceRun,
    owner: &NativeOwnerBinding,
) {
    retained
        .accept_effect_dispatch(
            owner,
            &CodexEffectReceipt {
                binding: super::super::pre_effect::wire_binding(owner),
                decision: CodexEffectDecision::Entered,
                reason: None,
                owner_revision: owner.expected_revision + 1,
                idempotent: false,
            },
        )
        .unwrap();
}

#[test]
fn terminal_owner_retains_original_entry_identity_across_verified_cancellation() {
    use pretty_assertions::assert_eq;
    let (mut retained, owner, mut receipt) = prepared_terminal_owner_fixture();
    enter_prepared_terminal_owner(&mut retained, &owner);
    let entered = retained.entered_terminal_owner().unwrap();
    assert_eq!(entered.owner, owner);
    assert_eq!(entered.owner_revision, owner.expected_revision + 1);
    assert!(entered.effect_entered);
    receipt.phase = AgentRunPhase::Cancelling;
    receipt.revision = entered.owner_revision + 1;
    receipt.cancel_reason = Some("operator cancellation".to_string());
    receipt.cancel_ack_deadline_ms = Some(23_000);
    assert_eq!(
        retained.observe(Some(receipt.clone())),
        Ok(RunObservation::Cancelling)
    );
    let cancelled = retained.entered_terminal_owner().unwrap();
    assert_eq!(cancelled.owner, owner);
    assert_eq!(cancelled.owner_revision, entered.owner_revision);
    assert_eq!(retained.revision(), receipt.revision);
    assert_eq!(cancelled.authority_epoch, entered.authority_epoch);
    assert_eq!(cancelled.fence_digest, entered.fence_digest);
    assert_eq!(cancelled.deadline_ms, entered.deadline_ms);
    assert!(cancelled.effect_entered);
}

#[test]
fn terminal_receipt_never_rebases_the_pending_terminal_compare_and_swap() {
    use pretty_assertions::assert_eq;
    let (mut retained, owner, mut receipt) = prepared_terminal_owner_fixture();
    enter_prepared_terminal_owner(&mut retained, &owner);
    let entered = retained.entered_terminal_owner().unwrap();
    receipt.phase = AgentRunPhase::Succeeded;
    receipt.revision = entered.owner_revision + 1;
    receipt.terminal_observed = true;
    retained
        .accept_cancellation(&AgentRunCancellation {
            disposition: AgentCancellationDisposition::AlreadyTerminal,
            receipt: receipt.clone(),
        })
        .unwrap();
    assert_eq!(retained.revision(), receipt.revision);
    assert_eq!(retained.entered_terminal_owner().unwrap(), entered);
}

#[test]
fn prepared_terminal_owner_cannot_be_replaced_or_entered_for_another_request() {
    use pretty_assertions::assert_eq;
    let (mut retained, owner, _receipt) = prepared_terminal_owner_fixture();
    let before = retained.clone();
    let mut other = owner.clone();
    other.request_digest = Digest32::of_bytes(b"other-terminal-owner-request").to_string();
    assert!(retained.prepare_terminal_owner(&other).is_err());
    assert_eq!(retained, before);
    let entered = CodexEffectReceipt {
        binding: super::super::pre_effect::wire_binding(&other),
        decision: CodexEffectDecision::Entered,
        reason: None,
        owner_revision: other.expected_revision + 1,
        idempotent: false,
    };
    assert!(retained.accept_effect_dispatch(&other, &entered).is_err());
    assert_eq!(retained, before);
    enter_prepared_terminal_owner(&mut retained, &owner);
    assert!(retained.prepare_terminal_owner(&owner).is_err());
    assert_eq!(retained.entered_terminal_owner().unwrap().owner, owner);
}
