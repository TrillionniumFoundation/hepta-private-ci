use super::super::tests::complete;
use super::super::tests::observed;
use super::super::tests::start;
use super::super::tests::terminal;
use super::*;
use serde_json::Value;

fn observing() -> OrdinaryMcpHistoryCaptureV1 {
    observing_with_scope(super::super::tests::scope())
}

fn observing_with_scope(scope: OrdinaryMcpTraceScopeV1) -> OrdinaryMcpHistoryCaptureV1 {
    use super::super::tests::intent;
    use super::super::tests::params;
    use super::super::tests::thread_observation;
    let p = params();
    let thread = thread_observation();
    let mut capture = OrdinaryMcpTraceCaptureV1::freeze(
        scope,
        intent(&p, thread.connection_id()),
        &thread,
        p,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap()
    .with_callback_history()
    .unwrap();
    capture.capture.params = None;
    capture.capture.turn_id = Some(StableId::new("turn:test").unwrap());
    capture.capture.phase = Phase::Observing;
    capture
}

fn named(mut notification: ServerNotification, call: &str) -> RemoteAppServerObservedEvent {
    let item = match &mut notification {
        ServerNotification::ItemStarted(value) => &mut value.item,
        ServerNotification::ItemCompleted(value) => &mut value.item,
        _ => panic!("not a call event"),
    };
    if let ThreadItem::McpToolCall { id, .. } = item {
        *id = call.into();
    }
    observed(notification)
}

fn finish(mut capture: OrdinaryMcpHistoryCaptureV1) -> OrdinaryObservedMcpHistoryV1 {
    capture
        .observe(&observed(terminal(TurnStatus::Completed)))
        .unwrap();
    capture.finish().unwrap()
}

#[test]
fn sequential_callback_prefixes_exclude_own_and_later_results_and_preserve_v1_bytes() {
    use super::super::tests::params;
    use super::super::tests::scope;
    use super::super::tests::thread_observation;
    let mut history = observing();
    // Freeze the pairing with the same deadline-bearing intent. Mutating the
    // intent after freezing would leave its request digest bound to a different
    // millisecond and make this byte-equivalence control timing-dependent.
    let mut original = OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        history.capture.intent.clone(),
        &thread_observation(),
        params(),
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap();
    original.params = None;
    original.turn_id = history.capture.turn_id.clone();
    original.phase = Phase::Observing;
    for event in [
        named(start(), "first"),
        named(complete(), "first"),
        named(start(), "second"),
        named(complete(), "second"),
        observed(terminal(TurnStatus::Completed)),
    ] {
        original.observe(&event).unwrap();
        history.observe(&event).unwrap();
    }
    let result = history.finish().unwrap();
    let original = original.finish().unwrap();
    assert_eq!(
        (result.trace().payload(), result.trace().digest()),
        (original.payload(), original.digest())
    );
    assert_eq!(
        result.calls,
        vec![
            ObservedMcpPrefixV1 {
                call_id: StableId::new("first").unwrap(),
                first_start_observation_ordinal: 1,
                first_completion_observation_ordinal: Some(2),
                observed_completions_mask: 0
            },
            ObservedMcpPrefixV1 {
                call_id: StableId::new("second").unwrap(),
                first_start_observation_ordinal: 3,
                first_completion_observation_ordinal: Some(4),
                observed_completions_mask: 1
            },
        ]
    );
    let sidecar: Value = serde_json::from_slice(result.sidecar_payload()).unwrap();
    assert_eq!(sidecar["traceDigest"], original.digest().to_string());
    assert_eq!(
        sidecar["schema"],
        "hepta.observable_mcp_callback_history.v1"
    );
    assert_eq!(sidecar["orderBasis"], "observer_invocation_order");
    assert_eq!(sidecar["transportDeliveryOrderBinding"], "unknown");
    assert_eq!(sidecar["modelInputBinding"], "unknown");
    assert_eq!(sidecar["decisionCohortBinding"], "unknown");
    assert!(!String::from_utf8_lossy(result.sidecar_payload()).contains("visible result"));
}

#[test]
fn overlapping_and_replayed_calls_never_backfill_a_first_start() {
    let mut capture = observing();
    for event in [
        named(start(), "first"),
        named(start(), "second"),
        named(complete(), "first"),
        named(start(), "second"),
        named(complete(), "second"),
        named(complete(), "first"),
    ] {
        capture.observe(&event).unwrap();
    }
    assert_eq!(
        finish(capture).calls,
        vec![
            ObservedMcpPrefixV1 {
                call_id: StableId::new("first").unwrap(),
                first_start_observation_ordinal: 1,
                first_completion_observation_ordinal: Some(3),
                observed_completions_mask: 0
            },
            ObservedMcpPrefixV1 {
                call_id: StableId::new("second").unwrap(),
                first_start_observation_ordinal: 2,
                first_completion_observation_ordinal: Some(5),
                observed_completions_mask: 0
            },
        ]
    );
}

#[test]
fn observed_result_cannot_be_promoted_to_unknown_model_input_or_cohort() {
    // These same notifications can come from two sequential model requests or
    // one response that planned both actions before either result was delivered.
    let mut capture = observing();
    for event in [
        named(start(), "first"),
        named(complete(), "first"),
        named(start(), "second"),
        named(complete(), "second"),
    ] {
        capture.observe(&event).unwrap();
    }
    let result = finish(capture);
    let second = StableId::new("second").unwrap();
    assert_eq!(
        result
            .context_for_call(&second, McpPrefixPurposeV1::InspectCallbacks)
            .unwrap()
            .observed_completions_mask,
        1
    );
    assert_eq!(
        result.context_for_call(&second, McpPrefixPurposeV1::TrainCausalPolicy),
        Err(McpPrefixErrorV1::MissingModelInputBinding)
    );
    assert_eq!(
        result.context_for_call(
            &StableId::new("missing").unwrap(),
            McpPrefixPurposeV1::InspectCallbacks
        ),
        Err(McpPrefixErrorV1::UnknownCall)
    );
    let empty = finish(observing());
    assert_eq!(
        empty.context_for_call(&second, McpPrefixPurposeV1::TrainCausalPolicy),
        Err(McpPrefixErrorV1::UnknownCall)
    );
}

#[test]
fn buffered_reordering_changes_callbacks_but_never_admits_a_training_sample() {
    // The same immutable transport wrappers may be buffered by the caller.
    // RemoteAppServerObservedEvent does not carry a transport receive ordinal.
    let received = [
        named(start(), "first"),
        named(start(), "second"),
        named(complete(), "first"),
        named(complete(), "second"),
    ];
    let mut in_order = observing();
    let mut reordered = observing();
    for event in &received {
        in_order.observe(event).unwrap();
    }
    for index in [0, 2, 1, 3] {
        reordered.observe(&received[index]).unwrap();
    }
    let second = StableId::new("second").unwrap();
    let in_order = finish(in_order);
    let reordered = finish(reordered);
    assert_eq!(
        in_order
            .context_for_call(&second, McpPrefixPurposeV1::InspectCallbacks)
            .unwrap()
            .observed_completions_mask,
        0
    );
    assert_eq!(
        reordered
            .context_for_call(&second, McpPrefixPurposeV1::InspectCallbacks)
            .unwrap()
            .observed_completions_mask,
        1
    );
    for result in [&in_order, &reordered] {
        assert_eq!(
            result.context_for_call(&second, McpPrefixPurposeV1::TrainCausalPolicy),
            Err(McpPrefixErrorV1::MissingModelInputBinding)
        );
        let sidecar: Value = serde_json::from_slice(result.sidecar_payload()).unwrap();
        assert_eq!(sidecar["transportDeliveryOrderBinding"], "unknown");
    }
}

#[test]
fn terminal_replay_keeps_first_ordinals_but_post_terminal_calls_refuse_export() {
    let mut capture = observing();
    for event in [
        named(start(), "first"),
        named(complete(), "first"),
        observed(terminal(TurnStatus::Completed)),
        observed(terminal(TurnStatus::Completed)),
    ] {
        capture.observe(&event).unwrap();
    }
    let result = capture.finish().unwrap();
    assert_eq!(result.calls[0].first_start_observation_ordinal, 1);
    assert_eq!(
        result.calls[0].first_completion_observation_ordinal,
        Some(2)
    );
    for after_end in [
        named(start(), "second"),
        named(complete(), "first"),
        observed(terminal(TurnStatus::Failed)),
    ] {
        let mut capture = observing();
        for event in [
            named(start(), "first"),
            named(complete(), "first"),
            observed(terminal(TurnStatus::Completed)),
        ] {
            capture.observe(&event).unwrap();
        }
        assert!(capture.observe(&after_end).is_err());
        assert!(capture.calls.is_empty());
        assert!(capture.finish().is_err());
    }
}

#[test]
fn all_sixty_four_completion_bits_fit_and_the_next_call_refuses() {
    let make = || {
        let mut scope = super::super::tests::scope();
        scope.maximum_calls = 64;
        scope.maximum_capture_bytes = 256 * 1024;
        observing_with_scope(scope)
    };
    let fill = |capture: &mut OrdinaryMcpHistoryCaptureV1| {
        for index in 0..64 {
            let id = format!("call:{index}");
            capture.observe(&named(start(), &id)).unwrap();
            capture.observe(&named(complete(), &id)).unwrap();
        }
    };
    let mut capture = make();
    fill(&mut capture);
    assert_eq!(capture.completed, u64::MAX);
    let result = finish(capture);
    assert_eq!(result.calls.len(), 64);
    assert_eq!(result.calls[63].observed_completions_mask, u64::MAX >> 1);
    assert_eq!(
        result.calls[63].first_completion_observation_ordinal,
        Some(128)
    );
    let mut excess = make();
    fill(&mut excess);
    assert_eq!(
        excess.observe(&named(start(), "call:64")),
        Err(CaptureError::BudgetExceeded)
    );
    assert!(excess.calls.is_empty());
    assert_eq!(excess.finish().err(), Some(CaptureError::BudgetExceeded));
}

#[test]
fn history_refuses_late_attachment_changed_replay_and_gap() {
    assert!(observing().capture.with_callback_history().is_err());
    let mut capture = observing();
    capture.observe(&named(start(), "first")).unwrap();
    let mut changed = start();
    if let ServerNotification::ItemStarted(value) = &mut changed {
        value.started_at_ms += 1;
    }
    assert!(capture.observe(&named(changed, "first")).is_err());
    assert!(capture.calls.is_empty());
    assert!(capture.finish().is_err());
    let mut gap = observing();
    gap.observe(&named(start(), "first")).unwrap();
    gap.observation_gap();
    assert_eq!(
        gap.observe(&named(complete(), "first")),
        Err(CaptureError::StreamLost)
    );
    assert!(gap.finish().is_err());
}

#[test]
fn sidecar_bytes_and_history_capacity_share_the_original_budget() {
    let mut limited = observing();
    limited.capture.scope.maximum_capture_bytes = HEADER_RESERVE;
    assert_eq!(
        limited.observe(&named(start(), "first")),
        Err(CaptureError::BudgetExceeded)
    );
    let mut capture = observing();
    capture.observe(&named(start(), "first")).unwrap();
    capture.observe(&named(complete(), "first")).unwrap();
    capture
        .observe(&observed(terminal(TurnStatus::Completed)))
        .unwrap();
    capture.capture.scope.maximum_capture_bytes = 1;
    assert_eq!(capture.finish().err(), Some(CaptureError::BudgetExceeded));
    let mut overflow = observing();
    overflow.ordinal = u64::MAX;
    assert_eq!(
        overflow.observe(&named(start(), "first")),
        Err(CaptureError::BudgetExceeded)
    );
}

#[test]
fn revocation_and_cancel_still_block_history_export() {
    let mut revoked = observing();
    revoked.observe(&named(start(), "first")).unwrap();
    revoked.revoke();
    assert_eq!(revoked.finish().err(), Some(CaptureError::Revoked));
    let mut cancelled = observing();
    cancelled.cancel();
    assert_eq!(cancelled.finish().err(), Some(CaptureError::Cancelled));
}

#[tokio::test]
async fn history_wrapper_does_not_defer_single_dispatch_state_transition() {
    use super::super::tests::TransportFixture;
    use super::super::tests::intent;
    use super::super::tests::params;
    use super::super::tests::scope;
    use super::super::tests::transport;
    let TransportFixture {
        client,
        thread,
        peer,
        ..
    } = transport().await;
    let p = params();
    let mut history = OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        intent(&p, client.connection_id()),
        &thread,
        p,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap()
    .with_callback_history()
    .unwrap();
    drop(history.dispatch(&client));
    assert_eq!(
        history.dispatch(&client).await.err(),
        Some(CaptureError::DispatchAlreadyStarted)
    );
    client.shutdown().await.unwrap();
    assert_eq!(
        tokio::time::timeout(Duration::from_secs(15), peer)
            .await
            .unwrap()
            .unwrap(),
        0
    );
}
