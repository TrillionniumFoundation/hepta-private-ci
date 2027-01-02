use super::*;
use crate::cognitive_retrieval_learning::tests::observation;
use crate::cognitive_retrieval_learning::tests::sink_with_capacity;
use codex_hepta_types::ProbabilityQ32;

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000141").expect("owner")
}

fn assignment(label: &str) -> RetrievalAssignmentFact {
    let observation = observation(label);
    CognitiveRetrievalLearningSink::prepare_assignment(
        &owner(),
        7,
        3,
        Digest32::of_bytes(label.as_bytes()),
        &observation,
        &observation.selected_candidates,
        true,
        Some(Digest32::of_bytes(b"context")),
        None,
        ProbabilityQ32::ONE,
    )
    .expect("prepared")
}

fn publication(
    sink: Arc<CognitiveRetrievalLearningSink>,
    label: &str,
) -> ContextLearningPublication {
    ContextLearningPublication {
        sink,
        assignment: assignment(label),
        acknowledgment: Mutex::new(LearningAcknowledgmentState::Pending),
        dispatch_claimed: AtomicBool::new(false),
        completed: tokio::sync::Notify::new(),
    }
}

#[test]
fn repeated_ack_retains_the_original_append_result_and_never_uses_the_new_tail() {
    let clock = ContextPlanClock::default();
    let (_directory, sink) = sink_with_capacity(16);
    let sink = Arc::new(sink);
    let publication = publication(Arc::clone(&sink), "first");
    let first = publication
        .acknowledge(Instant::now() + CONTEXT_PLAN_LEASE_DURATION, &clock)
        .expect("first ACK");
    let selector = first.selector(&owner(), 7).expect("selector");
    assert_eq!(selector.sequence, 1);
    sink.append_prepared_assignment(assignment("later"))
        .expect("unrelated next row");
    // The cached historical result remains identical. The outer serving path
    // separately refuses expired registrations before and after this helper.
    let replay = publication
        .acknowledge(Instant::now(), &clock)
        .expect("same retained result");
    assert!(Arc::ptr_eq(&first, &replay));
    assert_eq!(replay.selector(&owner(), 7).expect("selector"), selector);
    assert_eq!(sink.append_attempt_count(), 2);
    let state = publication
        .acknowledgment
        .lock()
        .expect("publication state");
    assert!(matches!(&*state, LearningAcknowledgmentState::Committed(_)));
}

#[test]
fn rejected_append_is_not_retried_and_never_returns_a_selector() {
    let clock = ContextPlanClock::default();
    let (_directory, sink) = sink_with_capacity(1);
    let sink = Arc::new(sink);
    sink.append_prepared_assignment(assignment("fills-capacity"))
        .expect("first row");
    let publication = publication(Arc::clone(&sink), "rejected");
    assert!(
        publication
            .acknowledge(Instant::now() + CONTEXT_PLAN_LEASE_DURATION, &clock)
            .is_err()
    );
    let attempts = sink.append_attempt_count();
    assert!(
        publication
            .acknowledge(Instant::now() + CONTEXT_PLAN_LEASE_DURATION, &clock)
            .is_err()
    );
    assert_eq!(sink.append_attempt_count(), attempts);
    assert_eq!(sink.snapshot_for_test().records().len(), 1);
    assert!(matches!(
        &*publication.acknowledgment.lock().expect("state"),
        LearningAcknowledgmentState::Rejected
    ));
}

#[test]
fn expired_pending_ack_does_not_append_or_manufacture_a_receipt() {
    let clock = ContextPlanClock::default();
    let (_directory, sink) = sink_with_capacity(4);
    let sink = Arc::new(sink);
    let publication = publication(Arc::clone(&sink), "expired");
    assert!(publication.acknowledge(Instant::now(), &clock).is_err());
    assert_eq!(sink.append_attempt_count(), 0);
    assert!(sink.snapshot_for_test().records().is_empty());
}
