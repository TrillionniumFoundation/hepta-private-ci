//! One-shot admission of the retained borrow-based transport boundary.
use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn refused_borrowed_entry_cannot_be_retried_through_the_same_ready_handle() {
    let fixture = Fixture::new().await.unwrap();
    let (queued, binding) = fixture.queued("operation:one-shot-borrow").await.unwrap();
    let signed = fixture.grant(&binding, "grant:one-shot-borrow").unwrap();
    let (entry, observation) = fixture
        .writer
        .begin_effect_entry(
            &fixture.final_use,
            &signed,
            &binding,
            "destination:fixture:model",
            queued.clone(),
        )
        .await
        .unwrap();
    let mut ready = entry.revalidate().await.unwrap();
    let refused = FixtureCurrentness {
        allowed: false,
        entered: AtomicUsize::new(0),
    };
    assert!(matches!(
        ready.enter(&refused),
        Err(ProductionWriterError::AuthorityRejected(_))
    ));
    let changed = FixtureCurrentness {
        allowed: true,
        entered: AtomicUsize::new(0),
    };
    assert!(matches!(
        ready.enter(&changed),
        Err(ProductionWriterError::Invalid(_))
    ));
    assert_eq!(changed.entered.load(Ordering::SeqCst), 0);
    assert!(!observation.started());
    assert_eq!(fixture.final_use.capacity().unwrap().used_nonces, 0);
    assert_eq!(
        fixture.writer.status(&queued.occurrence_key).await.unwrap(),
        LocalOutcomeState::Indeterminate
    );
}
