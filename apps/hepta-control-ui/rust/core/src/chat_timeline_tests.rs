use super::*;
fn fixture() -> (Timeline, ViewFence, History) {
    let fence = ViewFence {
        owner_session: "fixture-owner".into(),
        generation: 7,
    };
    let history = History {
        thread_id: "fixture-thread".into(),
        title: "Fixture conversation".into(),
        revision: 1,
        event_sequence: 10,
        messages: vec![Message {
            id: "item-1".into(),
            turn_id: "turn-1".into(),
            role: Role::Assistant,
            text: "Hello".into(),
            phase: MessagePhase::Streaming,
        }],
    };
    let mut timeline = Timeline::default();
    timeline.bind(fence.clone()).unwrap();
    timeline.replace_history(&fence, history.clone()).unwrap();
    (timeline, fence, history)
}
#[test]
fn streamed_unicode_is_exact_deduplicated_and_gap_requires_resync() {
    let (mut t, f, _) = fixture();
    t.user_scrolled(false);
    assert_eq!(
        t.delta(&f, "fixture-thread", "item-1", 11, " 世界"),
        Ok(true)
    );
    assert_eq!(
        t.delta(&f, "fixture-thread", "item-1", 11, " 世界"),
        Ok(false)
    );
    assert_eq!(t.history().unwrap().messages[0].text, "Hello 世界");
    assert!(t.scroll.new_activity);
    assert_eq!(
        t.delta(&f, "fixture-thread", "item-1", 11, "changed"),
        Err(ProjectionError::Conflict)
    );
    assert_eq!(
        t.delta(&f, "fixture-thread", "item-1", 13, "gap"),
        Err(ProjectionError::Gap)
    );
    assert!(t.needs_resync);
    assert_eq!(t.history().unwrap().messages[0].text, "Hello 世界");
    t.jump_to_latest();
    assert!(!t.scroll.new_activity);
}
#[test]
fn stale_or_cross_owner_history_cannot_replace_observed_transcript() {
    let (mut t, f, h) = fixture();
    let original = t.history().cloned();
    let wrong = ViewFence {
        owner_session: "another".into(),
        generation: 7,
    };
    assert_eq!(
        t.replace_history(&wrong, h.clone()),
        Err(ProjectionError::WrongOwner)
    );
    let mut changed = h.clone();
    changed.messages[0].text = "different".into();
    assert_eq!(
        t.replace_history(&f, changed),
        Err(ProjectionError::Conflict)
    );
    assert_eq!(t.history().cloned(), original);
    t.bind(ViewFence {
        owner_session: f.owner_session,
        generation: 8,
    })
    .unwrap();
    assert!(t.history().is_none());
    assert_eq!(
        t.delta(&wrong, "fixture-thread", "item-1", 11, "late"),
        Err(ProjectionError::WrongOwner)
    );
}
#[test]
fn oversized_history_and_unknown_delta_are_atomic_rejections() {
    let (mut t, f, mut h) = fixture();
    h.revision = 2;
    h.messages[0].text = "界".repeat(MAX_MESSAGE_BYTES);
    assert_eq!(t.replace_history(&f, h), Err(ProjectionError::Limit));
    assert_eq!(t.history().unwrap().messages[0].text, "Hello");
    assert_eq!(
        t.delta(&f, "fixture-thread", "not-started", 11, "x"),
        Err(ProjectionError::UnknownItem)
    );
    assert_eq!(t.history().unwrap().event_sequence, 10);
}
