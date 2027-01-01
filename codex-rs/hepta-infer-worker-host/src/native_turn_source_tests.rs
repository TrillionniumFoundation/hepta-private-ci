use super::*;
use codex_hepta_agentd::AgentRunReceipt;

fn intelligence() -> (
    NativeIntelligenceRunBinding,
    IntelligenceHandoffFence,
    AgentRunReceipt,
) {
    let binding = NativeIntelligenceRunBinding {
        run_id: "intelligence:fixture".into(),
        expected_revision: 7,
        context_digest: Digest32::of_bytes(b"attached context").to_string(),
        envelope_digest: Digest32::of_bytes(b"original compilation").to_string(),
    };
    // Fleet lifecycle generation deliberately differs from worker generation 1.
    let handoff = IntelligenceHandoffFence {
        revision: 7,
        generation: 9,
    };
    let ack = AgentRunReceipt {
        run_id: binding.run_id.clone(),
        revision: 8,
        phase: AgentRunPhase::Dispatched,
        context_digest: Some(binding.context_digest.clone()),
        compilation_receipt_digest: Some(binding.envelope_digest.clone()),
        authority_epoch: 3,
        generation: handoff.generation,
        fence_digest: Digest32::of_bytes(b"synthetic test fence").to_string(),
        deadline_ms: 10_000,
        cancel_reason: None,
        cancel_ack_deadline_ms: None,
        terminal_observed: false,
        idempotent: false,
    };
    (binding, handoff, ack)
}

#[test]
fn settled_source_preserves_actual_records_and_legacy_turn_bytes() {
    let (binding, handoff, ack) = intelligence();
    let (mut pending, output) = pending();
    let (_directory, control, dispatch) = journal(Some(output));
    pending.intelligence_source = Some(
        PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack).unwrap(),
    );
    let owner = owner(/*maximum_payload_bytes*/ 1024 * 1024);
    owner
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    let source = captured.intelligence_source().unwrap();
    let body: serde_json::Value = serde_json::from_slice(source.payload()).unwrap();
    assert_eq!(
        body,
        serde_json::json!({
            "schema": "hepta.native.intelligence-source.v1",
            "native_request": &dispatch.request,
            "native_dispatch_revision": dispatch.revision,
            "native_dispatch": &dispatch.dispatch,
            "intelligence_run_id": &binding.run_id,
            "expected_run_revision": binding.expected_revision,
            "context_digest": &binding.context_digest,
            "envelope_digest": &binding.envelope_digest,
            "dispatch_ack": &ack,
        }),
    );
    assert_eq!(source.observed_turn_digest(), captured.digest());
    assert_eq!(
        source.settled_revision(),
        control.native_record("message-a").unwrap().revision
    );
    assert_eq!(
        source.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );

    let legacy = self::owner(/*maximum_payload_bytes*/ 1024 * 1024);
    let (pending, _) = self::pending();
    legacy
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    let legacy = legacy.get("message-a").unwrap().unwrap();
    assert!(legacy.intelligence_source().is_none());
    assert_eq!(
        (
            captured.digest(),
            captured.request_payload(),
            captured.terminal_payload(),
            captured.output_payload()
        ),
        (
            legacy.digest(),
            legacy.request_payload(),
            legacy.terminal_payload(),
            legacy.output_payload()
        ),
    );
    let retained = captured.request_payload().len()
        + captured.terminal_payload().len()
        + captured.output_payload().len()
        + source.payload().len();
    let tight = self::owner(retained - 1);
    let (mut pending, _) = self::pending();
    pending.intelligence_source = Some(
        PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack).unwrap(),
    );
    tight
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    assert!(tight.get("message-a").unwrap().is_none());
    assert_eq!(tight.capacity_refusals().unwrap(), 1);
}

#[test]
fn mismatched_or_nonfresh_ack_cannot_construct_source() {
    let (_directory, _control, dispatch) = journal(/*output*/ None);
    for change in 0..11 {
        let (binding, handoff, mut ack) = intelligence();
        match change {
            0 => ack.idempotent = true,
            1 => ack.phase = AgentRunPhase::ContextAttached,
            2 => ack.run_id = "another-run".into(),
            3 => ack.generation = dispatch.request.worker_generation,
            4 => ack.revision = binding.expected_revision,
            5 => ack.context_digest = Some(Digest32::of_bytes(b"wrong context").to_string()),
            6 => {
                ack.compilation_receipt_digest =
                    Some(Digest32::of_bytes(b"wrong envelope").to_string())
            }
            7 => ack.terminal_observed = true,
            8 => ack.cancel_reason = Some("cancelled".into()),
            9 => ack.cancel_ack_deadline_ms = Some(9000),
            _ => ack.fence_digest = "x".repeat(8193),
        }
        assert!(
            PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack)
                .is_err(),
            "change={change}",
        );
    }
}

#[test]
fn unsettled_and_rejected_settlement_never_publish_source() {
    let (binding, handoff, ack) = intelligence();
    for reject_settlement in [false, true] {
        let (_directory, mut control, dispatch) = journal(/*output*/ None);
        let (mut pending, mut output) = pending();
        pending.intelligence_source = Some(
            PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack)
                .unwrap(),
        );
        if reject_settlement {
            control
                .native_started("message-a", output.turn_id.clone())
                .unwrap();
            output.turn_id = "wrong-turn".into();
            assert!(control.settle_native("message-a", output).is_err());
        }
        let owner = owner(/*maximum_payload_bytes*/ 1024 * 1024);
        owner
            .publish(&config(), "message-a", pending, &control)
            .unwrap();
        assert!(owner.get("message-a").unwrap().is_none());
    }
}

#[test]
fn a_foreign_frozen_request_or_dispatch_cannot_join_the_settled_owner() {
    let (binding, handoff, ack) = intelligence();
    for change in 0..3 {
        let (mut pending, output) = pending();
        let (_directory, control, mut foreign) = journal(Some(output));
        // Only a negative private-constructor fixture; no public caller can
        // hydrate this pending value or replace the live owner's actual record.
        match change {
            0 => foreign.request.principal_id = "another-principal".into(),
            1 => foreign.request.model = "another-model".into(),
            _ => {
                foreign.dispatch.as_mut().unwrap().context_digest =
                    Digest32::of_bytes(b"another-dispatch-context").to_string()
            }
        }
        pending.intelligence_source = Some(
            PendingIntelligenceSource::after_dispatch_ack(&foreign, &binding, handoff, &ack)
                .unwrap(),
        );
        let owner = owner(/*maximum_payload_bytes*/ 1024 * 1024);
        assert!(
            owner
                .publish(&config(), "message-a", pending, &control)
                .is_err()
        );
        assert!(owner.get("message-a").unwrap().is_none());
    }
}

#[test]
fn configured_empty_objective_owner_never_backfills_a_historical_source() {
    let objective_owner = Arc::new(
        codex_hepta_agentd::AgentdObjectiveInputOwnerV1::new(
            config().agent_id,
            config().generation,
            codex_hepta_agentd::ObjectiveInputCapacityV1 {
                maximum_records: 1,
                maximum_objective_bytes: 1024 * 1024,
            },
        )
        .unwrap(),
    );
    let owner = owner(/*maximum_payload_bytes*/ 1024 * 1024)
        .with_objective_input_owner(Arc::clone(&objective_owner))
        .unwrap();
    let (binding, handoff, ack) = intelligence();
    let (mut pending, output) = pending();
    let (_directory, control, dispatch) = journal(Some(output));
    pending.intelligence_source = Some(
        PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack).unwrap(),
    );
    owner
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    let captured = owner.get("message-a").unwrap().unwrap();
    assert!(captured.intelligence_source().is_some());
    assert!(captured.canonical_history().is_none());
    assert_eq!(
        captured.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert!(owner.with_objective_input_owner(objective_owner).is_err());
}

#[test]
fn source_payload_is_charged_on_commit_and_released_on_take() {
    let config = config();
    let (binding, handoff, ack) = intelligence();
    let (mut first, output) = pending();
    let (_directory, control, dispatch) = journal(Some(output.clone()));
    first.intelligence_source = Some(
        PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack).unwrap(),
    );
    let probe = owner(/*maximum_payload_bytes*/ 1024 * 1024);
    probe
        .publish(&config, "message-a", first, &control)
        .unwrap();
    let captured = probe.get("message-a").unwrap().unwrap();
    let retained = captured.request_payload().len()
        + captured.terminal_payload().len()
        + captured.output_payload().len()
        + captured.intelligence_source().unwrap().payload().len();
    let bounded = NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        config.generation,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 2,
            maximum_payload_bytes: 2 * retained - 1,
        },
    )
    .unwrap();
    for expected_refusals in [0, 1] {
        let (mut next, _) = pending();
        next.intelligence_source = Some(
            PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack)
                .unwrap(),
        );
        bounded
            .publish(&config, "message-a", next, &control)
            .unwrap();
        assert_eq!(bounded.capacity_refusals().unwrap(), expected_refusals);
    }
    let outside = bounded.take("message-a").unwrap().unwrap();
    let (mut next, _) = pending();
    next.intelligence_source = Some(
        PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack).unwrap(),
    );
    bounded
        .publish(&config, "message-a", next, &control)
        .unwrap();
    assert_eq!(bounded.capacity_refusals().unwrap(), 1);
    assert_eq!(
        bounded
            .get("message-a")
            .unwrap()
            .unwrap()
            .intelligence_source(),
        outside.intelligence_source(),
    );
}

#[test]
fn replay_with_same_legacy_payloads_rejects_changed_or_missing_source() {
    let config = config();
    let owner = NativeTurnObservationOwnerV1::new(
        config.agent_id.clone(),
        config.generation,
        config.model.clone(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 2,
            maximum_payload_bytes: 1024 * 1024,
        },
    )
    .unwrap();
    let (binding, handoff, ack) = intelligence();
    let (mut first, output) = pending();
    let (_directory, control, dispatch) = journal(Some(output));
    first.intelligence_source = Some(
        PendingIntelligenceSource::after_dispatch_ack(&dispatch, &binding, handoff, &ack).unwrap(),
    );
    owner
        .publish(&config, "message-a", first, &control)
        .unwrap();
    let before = owner.get("message-a").unwrap().unwrap();
    for with_changed_source in [false, true] {
        let (mut replay, _) = pending();
        if with_changed_source {
            let mut changed_ack = ack.clone();
            changed_ack.fence_digest = Digest32::of_bytes(b"changed source fence").to_string();
            replay.intelligence_source = Some(
                PendingIntelligenceSource::after_dispatch_ack(
                    &dispatch,
                    &binding,
                    handoff,
                    &changed_ack,
                )
                .unwrap(),
            );
        }
        assert!(
            owner
                .publish(&config, "message-a", replay, &control)
                .is_err()
        );
        let after = owner.get("message-a").unwrap().unwrap();
        assert_eq!(after.intelligence_source(), before.intelligence_source());
        assert_eq!(
            after.output_payload().as_ptr(),
            before.output_payload().as_ptr()
        );
    }
    assert_eq!(owner.capacity_refusals().unwrap(), 0);
}

#[test]
fn objective_attachment_checks_actual_live_records_after_take() {
    let objective_owner = Arc::new(
        codex_hepta_agentd::AgentdObjectiveInputOwnerV1::new(
            config().agent_id,
            config().generation,
            codex_hepta_agentd::ObjectiveInputCapacityV1 {
                maximum_records: 1,
                maximum_objective_bytes: 1024 * 1024,
            },
        )
        .unwrap(),
    );
    let populated = owner(/*maximum_payload_bytes*/ 1024 * 1024);
    let (pending, output) = pending();
    let (_directory, control, _) = journal(Some(output));
    populated
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    assert!(
        populated
            .with_objective_input_owner(Arc::clone(&objective_owner))
            .is_err()
    );
    let drained = owner(/*maximum_payload_bytes*/ 1024 * 1024);
    let (pending, _) = self::pending();
    drained
        .publish(&config(), "message-a", pending, &control)
        .unwrap();
    let outside = drained.take("message-a").unwrap().unwrap();
    let attached = drained.with_objective_input_owner(objective_owner).unwrap();
    assert!(attached.get("message-a").unwrap().is_none());
    assert!(!outside.output_payload().is_empty());
}
