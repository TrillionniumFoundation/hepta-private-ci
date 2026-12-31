//! Exercise the two actual owners together through the existing async boundary.
//! External model/profile fields remain the original explicit test fixtures.

use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::CurrentMemoryRetrievalContext;
use crate::OwnerCompactRetrievalContext;
use crate::ProductionAuthorityRetrievalContext;
use crate::cognitive_context::CognitiveContextError;

use super::source;
use super::support::Fixture;
use super::support::actual_now;

async fn both_orders(fixture: &Fixture) -> [Arc<dyn CurrentMemoryRetrievalContext>; 2] {
    let compact_inside = fixture.provider().await;
    let authority_outside: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        ProductionAuthorityRetrievalContext::new(Arc::clone(&fixture.writer), compact_inside)
            .unwrap_or_else(|error| {
                panic!(
                    "retain the real Compact owner inside the actual authority wrapper: {error:?}"
                )
            }),
    );
    let authority_inside: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        ProductionAuthorityRetrievalContext::new(
            Arc::clone(&fixture.writer),
            fixture.external_provider(),
        )
        .unwrap_or_else(|error| panic!("retain the attached actual production writer: {error:?}")),
    );
    let compact_outside: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        OwnerCompactRetrievalContext::new(
            authority_inside,
            Arc::clone(&fixture.compact),
            &fixture.owner,
            /*body_generation*/ 1,
        )
        .await
        .unwrap_or_else(|error| {
            panic!("retain the actual authority inside the Compact wrapper: {error:?}")
        }),
    );
    [authority_outside, compact_outside]
}

#[tokio::test]
async fn compact_and_live_authority_preserve_both_orders_and_typed_revocation() {
    // The original signed publication names epoch 21. Configure the actual
    // writer lease with that same test epoch; no context field is overwritten.
    let fixture = Fixture::with_authority_epoch(/*publish*/ true, /*authority_epoch*/ 21).await;
    let currents = both_orders(&fixture).await;
    let original = fixture.external.context();
    assert_eq!(
        original.generation_vector.authority_epoch,
        fixture.writer.writer().authority().authority_epoch
    );
    let owner_before = fixture.snapshot().await;
    let cut_before = fixture
        .writer
        .writer()
        .recovery_anchor()
        .await
        .expect("actual cut");
    let mut prepared = Vec::new();
    for current in &currents {
        assert!(Arc::ptr_eq(
            &current
                .compact_source()
                .expect("actual Compact handle retained"),
            &fixture.compact,
        ));
        assert!(Arc::ptr_eq(
            &current
                .production_authority()
                .expect("actual writer handle retained"),
            &fixture.writer,
        ));
        let loaded = source::load(
            current,
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1,
        )
        .await
        .expect("both actual owner reads");
        assert_eq!(loaded.context, original);
        let binding = source::current_binding(
            Some(current),
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1,
        )
        .await
        .expect("complete combined binding");
        source::current_binding(
            Some(current),
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1,
        )
        .await
        .expect("unchanged current owners")
        .revalidate(binding)
        .expect("original final-use comparison");
        prepared.push(binding);
    }
    assert_eq!(prepared[0].digest, prepared[1].digest);
    let compact_only = fixture.provider().await;
    let compact_binding = source::current_binding(
        Some(&compact_only),
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
    )
    .await
    .expect("original Compact-only binding");
    assert_ne!(prepared[0].digest, compact_binding.digest);
    assert_eq!(fixture.snapshot().await, owner_before);
    assert_eq!(
        fixture
            .writer
            .writer()
            .recovery_anchor()
            .await
            .expect("same cut"),
        cut_before
    );

    // Only the retained live verifier changes. The complete Compact CURRENT
    // and synchronous external context remain present; neither may mask the
    // typed authority failure at Agentd's actual async final-use boundary.
    fixture.authority_live.store(false, Ordering::SeqCst);
    for current in &currents {
        assert_eq!(
            current
                .current(&fixture.owner, /*body_generation*/ 1)
                .expect("external context"),
            original
        );
        assert!(matches!(
            source::current_binding(
                Some(current),
                &fixture.store,
                &fixture.owner,
                /*body_generation*/ 1
            )
            .await,
            Err(CognitiveContextError::ProductionAuthority(_))
        ));
    }
    assert_eq!(fixture.snapshot().await, owner_before);
}

#[tokio::test]
async fn compact_revocation_is_not_hidden_by_live_authority_in_either_order() {
    let fixture = Fixture::with_authority_epoch(/*publish*/ true, /*authority_epoch*/ 21).await;
    let currents = both_orders(&fixture).await;
    for current in &currents {
        source::current_binding(
            Some(current),
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1,
        )
        .await
        .expect("original complete combined binding");
    }
    fixture
        .compact
        .revoke_checkpoint(
            fixture.first.candidate().checkpoint().checkpoint_digest,
            Digest32::of_bytes(b"revoke real Compact CURRENT inside live authority"),
            actual_now(),
        )
        .await
        .expect("original owner revocation API");
    let after_revoke = fixture.snapshot().await;
    fixture
        .writer
        .writer()
        .verify_current_authority()
        .await
        .expect("authority remains current");
    for current in &currents {
        assert!(
            current
                .current(&fixture.owner, /*body_generation*/ 1)
                .is_ok()
        );
        assert!(matches!(
            source::current_binding(
                Some(current),
                &fixture.store,
                &fixture.owner,
                /*body_generation*/ 1
            )
            .await,
            Err(CognitiveContextError::RetrievalContextUnavailable)
        ));
    }
    assert_eq!(fixture.snapshot().await, after_revoke);
}

#[tokio::test]
async fn async_compact_configuration_keeps_the_attached_authority_requirement() {
    let mut rejected =
        Fixture::with_authority_epoch(/*publish*/ true, /*authority_epoch*/ 21).await;
    let current: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        ProductionAuthorityRetrievalContext::new(
            Arc::clone(&rejected.writer),
            rejected.external_provider(),
        )
        .expect("actual authority provider"),
    );
    let calls_before = rejected.external.threads();
    let before = rejected.snapshot().await;
    assert!(
        rejected
            .config
            .take()
            .expect("original configuration without an attached writer")
            .with_compact_cognitive_retrieval_context(current, Arc::clone(&rejected.compact))
            .await
            .is_err()
    );
    assert_eq!(rejected.external.threads(), calls_before);
    assert_eq!(rejected.snapshot().await, before);

    let mut accepted =
        Fixture::with_authority_epoch(/*publish*/ true, /*authority_epoch*/ 21).await;
    let current: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        ProductionAuthorityRetrievalContext::new(
            Arc::clone(&accepted.writer),
            accepted.external_provider(),
        )
        .expect("same actual authority provider"),
    );
    let configured = accepted
        .config
        .take()
        .expect("original configuration")
        .with_production_writer_host(Arc::clone(&accepted.writer))
        .expect("attach the exact owner")
        .with_compact_cognitive_retrieval_context(current, Arc::clone(&accepted.compact))
        .await
        .expect("async composition retains the original owner attachment contract");
    let current = configured
        .cognitive_retrieval_context()
        .expect("configured provider");
    assert!(Arc::ptr_eq(
        &current.production_authority().expect("authority forwarded"),
        &accepted.writer
    ));
    source::current_binding(
        Some(&current),
        &accepted.store,
        &accepted.owner,
        /*body_generation*/ 1,
    )
    .await
    .expect("actual configured async owner read");
}
