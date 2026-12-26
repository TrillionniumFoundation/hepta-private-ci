use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_types::Digest32;

use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalEngramSource;
use crate::OwnerCompactRetrievalContext;
use crate::OwnerEngramRetrievalContext;
use crate::PromptBoundRetrievalContext;

use super::source;

#[path = "cognitive_context_compact_test_support.rs"]
mod support;

use support::Fixture;
use support::actual_now;
use support::context_from_publication;

#[tokio::test(flavor = "current_thread")]
async fn existing_sync_provider_keeps_original_binding_and_blocking_pool() {
    let mut fixture = Fixture::new(false).await;
    let current = fixture.external_provider();
    let original = fixture.external.context();
    let config = fixture
        .config
        .take()
        .expect("one original configuration")
        .with_cognitive_retrieval_context(Arc::clone(&current))
        .expect("unchanged synchronous configuration");
    assert!(config.cognitive_retrieval_context().is_some());
    let before_calls = fixture.external.threads().len();
    let runtime_thread = std::thread::current().id();
    let before = fixture.snapshot().await;
    let loaded = source::load(
        &current,
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
    )
    .await
    .expect("unchanged async loader for a synchronous provider");
    assert_eq!(loaded.context.binding_digest(), original.binding_digest());
    assert_eq!(loaded.source, MemoryRetrievalEngramSource::Provider);
    let binding = source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
        .await
        .expect("original provider binding");
    assert_eq!(binding.digest, Some(original.binding_digest()));
    assert!(binding.owner_engram.is_none());
    let calls = fixture.external.threads();
    assert!(calls.len() > before_calls);
    assert!(
        calls[before_calls..]
            .iter()
            .all(|thread| *thread != runtime_thread)
    );
    assert_eq!(fixture.snapshot().await, before);
}

#[tokio::test(flavor = "current_thread")]
async fn async_compact_config_preserves_claimed_outbox_and_owner_cut() {
    let mut fixture = Fixture::new(true).await;
    let event = fixture
        .compact
        .claim_next_publication_event(actual_now(), "still-running-publication-worker")
        .await
        .expect("claim real publication")
        .expect("real publication event");
    let before = fixture.snapshot().await;
    let writer_before = fixture
        .writer
        .writer()
        .recovery_anchor()
        .await
        .expect("writer cut");
    let original = fixture.external.context();
    let runtime_thread = std::thread::current().id();
    let config = fixture
        .config
        .take()
        .expect("one original configuration")
        .with_compact_cognitive_retrieval_context(
            fixture.external_provider(),
            Arc::clone(&fixture.compact),
        )
        .await
        .expect("explicit real-owner async configuration");
    let current = config
        .cognitive_retrieval_context()
        .expect("configured provider");
    let compact = current
        .compact_source()
        .expect("same existing Compact host");
    assert!(Arc::ptr_eq(&compact, &fixture.compact));
    let loaded = source::load(
        &current,
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
    )
    .await
    .expect("actual CURRENT loaded");
    assert_eq!(loaded.context.binding_digest(), original.binding_digest());
    let binding = source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
        .await
        .expect("full provider plus Compact binding");
    assert!(binding.digest.is_some());
    assert_ne!(binding.digest, Some(original.binding_digest()));
    assert!(
        fixture
            .external
            .threads()
            .iter()
            .all(|thread| *thread != runtime_thread)
    );
    assert_eq!(fixture.snapshot().await, before);
    assert_eq!(
        fixture
            .writer
            .writer()
            .recovery_anchor()
            .await
            .expect("writer cut after"),
        writer_before
    );
    fixture
        .compact
        .complete_publication_event(&event, actual_now())
        .await
        .expect("the original worker retains its exact claim");
}

#[tokio::test]
async fn compact_current_uses_resulting_generation_without_rewriting_external_cut() {
    let fixture = Fixture::new(true).await;
    let current = fixture.provider().await;
    let successor = fixture.publish_second().await;
    assert_eq!(
        successor
            .candidate()
            .source_snapshot()
            .vector
            .compact_checkpoint_generation,
        fixture.first.candidate().checkpoint().generation
    );
    assert_ne!(
        successor
            .candidate()
            .source_snapshot()
            .vector
            .compact_checkpoint_generation,
        successor.candidate().checkpoint().generation
    );
    let before = fixture.snapshot().await;
    let predecessor_context = context_from_publication(&successor, false);
    let predecessor_digest = predecessor_context.binding_digest();
    fixture.external.replace(predecessor_context);
    assert!(
        source::load(
            &current,
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1
        )
        .await
        .is_err()
    );
    assert_eq!(
        fixture.external.context().binding_digest(),
        predecessor_digest
    );
    let resulting_context = context_from_publication(&successor, true);
    let resulting_digest = resulting_context.binding_digest();
    fixture.external.replace(resulting_context);
    let loaded = source::load(
        &current,
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
    )
    .await
    .expect("provider explicitly names the published checkpoint generation");
    assert_eq!(loaded.context.binding_digest(), resulting_digest);
    assert_eq!(
        fixture.external.context().binding_digest(),
        resulting_digest
    );
    assert_eq!(fixture.snapshot().await, before);
}

#[tokio::test]
async fn compact_current_head_change_fails_original_final_use_revalidation() {
    let fixture = Fixture::new(true).await;
    let current = fixture.provider().await;
    let prepared = source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
        .await
        .expect("original prepared binding");
    let same = source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
        .await
        .expect("same owner binding");
    same.revalidate(prepared)
        .expect("unchanged CURRENT passes original comparison");
    let successor = fixture.publish_second().await;
    assert!(
        source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
            .await
            .is_err()
    );
    fixture
        .external
        .replace(context_from_publication(&successor, true));
    let before = fixture.snapshot().await;
    let current_binding =
        source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
            .await
            .expect("new authenticated cut");
    assert!(current_binding.revalidate(prepared).is_err());
    assert_ne!(current_binding.digest, prepared.digest);
    assert_eq!(fixture.snapshot().await, before);
}

#[tokio::test]
async fn compact_current_signed_revocation_fails_closed_without_owner_writes() {
    let fixture = Fixture::new(true).await;
    let current = fixture.provider().await;
    fixture.revoke_evaluator().await;
    let before = fixture.snapshot().await;
    assert!(
        source::load(
            &current,
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1
        )
        .await
        .is_err()
    );
    assert!(
        source::current_binding(Some(&current), &fixture.store, &fixture.owner, 1)
            .await
            .is_err()
    );
    assert_eq!(fixture.snapshot().await, before);
}

#[tokio::test]
async fn compact_current_writer_authority_revocation_fails_closed_without_owner_writes() {
    let fixture = Fixture::new(true).await;
    let current = fixture.provider().await;
    let before = fixture.snapshot().await;
    fixture.authority_live.store(false, Ordering::SeqCst);
    assert!(
        source::load(
            &current,
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1
        )
        .await
        .is_err()
    );
    assert_eq!(fixture.snapshot().await, before);
}

#[tokio::test]
async fn compact_and_engram_adapters_preserve_both_authorities_in_either_order() {
    let fixture = Fixture::new(true).await;
    let compact_first = fixture.provider().await;
    let engram_outside: Arc<dyn CurrentMemoryRetrievalContext> =
        Arc::new(OwnerEngramRetrievalContext::new(compact_first));
    let engram_first: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        OwnerEngramRetrievalContext::new(fixture.external_provider()),
    );
    let compact_outside: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        OwnerCompactRetrievalContext::new(
            engram_first,
            Arc::clone(&fixture.compact),
            &fixture.owner,
            1,
        )
        .await
        .expect("explicit combined owner selection"),
    );
    let before = fixture.snapshot().await;
    for current in [&engram_outside, &compact_outside] {
        assert_eq!(
            current.engram_source(),
            MemoryRetrievalEngramSource::CognitiveStore
        );
        assert!(Arc::ptr_eq(
            &current
                .compact_source()
                .expect("Compact authority retained"),
            &fixture.compact,
        ));
        let loaded = source::load(
            current,
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1,
        )
        .await
        .expect("actual Compact read with the SQLite source selection preserved");
        assert_eq!(loaded.source, MemoryRetrievalEngramSource::CognitiveStore);
        assert_eq!(
            loaded.context.binding_digest(),
            fixture.external.context().binding_digest()
        );
    }
    assert_eq!(fixture.snapshot().await, before);
    fixture.revoke_evaluator().await;
    let revoked = fixture.snapshot().await;
    for current in [&engram_outside, &compact_outside] {
        assert!(
            source::load(
                current,
                &fixture.store,
                &fixture.owner,
                /*body_generation*/ 1
            )
            .await
            .is_err()
        );
    }
    assert_eq!(fixture.snapshot().await, revoked);
}

#[tokio::test]
async fn compact_config_rejects_absent_current_wrong_owner_and_duplicate_sources() {
    let fixture = Fixture::new(false).await;
    let before = fixture.snapshot().await;
    assert!(
        OwnerCompactRetrievalContext::new(
            fixture.external_provider(),
            Arc::clone(&fixture.compact),
            &fixture.owner,
            1,
        )
        .await
        .is_err()
    );
    let other =
        AgentId::parse("00000000-0000-4000-8000-00000000ca12").expect("distinct actual Agent id");
    assert!(
        OwnerCompactRetrievalContext::new(
            fixture.external_provider(),
            Arc::clone(&fixture.compact),
            &other,
            1,
        )
        .await
        .is_err()
    );
    assert!(
        OwnerCompactRetrievalContext::new(
            fixture.external_provider(),
            Arc::clone(&fixture.compact),
            &fixture.owner,
            2,
        )
        .await
        .is_err()
    );
    assert_eq!(fixture.snapshot().await, before);
    fixture
        .compact
        .publish_checkpoint("first", &fixture.first, actual_now() + 500, actual_now())
        .await
        .expect("only the explicit original owner publishes");
    let current = fixture.provider().await;
    let published = fixture.snapshot().await;
    assert!(OwnerCompactRetrievalContext::new(
        current,
        Arc::clone(&fixture.compact),
        &fixture.owner,
        1,
    )
    .await
    .is_err());
    assert_eq!(fixture.snapshot().await, published);
}

#[tokio::test]
async fn compact_current_rejects_incoherent_external_generation_without_overwrite() {
    let fixture = Fixture::new(true).await;
    let current = fixture.provider().await;
    let mut context = fixture.external.context();
    context.generation_vector.model_digest = Digest32::of_bytes(b"new authenticated model");
    context.engram_snapshot = EngramSnapshotV1::new(
        context.generation_vector.digest(),
        Digest32::of_bytes(b"new explicit external graph"),
        Vec::new(),
        Vec::new(),
    )
    .expect("valid graph with the new external vector");
    context
        .validate()
        .expect("complete and valid external context");
    let original_digest = context.binding_digest();
    fixture.external.replace(context);
    let before = fixture.snapshot().await;
    assert!(
        source::load(
            &current,
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1
        )
        .await
        .is_err()
    );
    assert_eq!(fixture.external.context().binding_digest(), original_digest);
    assert_eq!(fixture.snapshot().await, before);
}

#[tokio::test]
async fn prompt_and_compact_wrappers_preserve_actual_final_use_in_both_orders() {
    let fixture = Fixture::new(true).await;
    let pipeline = fixture.prompt_owner();
    let prompt_before = pipeline.current_registry().expect("actual Prompt CURRENT");
    let prompt_outside: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        PromptBoundRetrievalContext::new(Arc::clone(&pipeline), fixture.provider().await),
    );
    let prompt_first: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        PromptBoundRetrievalContext::new(Arc::clone(&pipeline), fixture.external_provider()),
    );
    let compact_outside: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(
        OwnerCompactRetrievalContext::new(
            prompt_first,
            Arc::clone(&fixture.compact),
            &fixture.owner,
            1,
        )
        .await
        .expect("real Prompt owner composed inside real Compact owner"),
    );
    let before = fixture.snapshot().await;
    let mut prepared = Vec::new();
    for current in [&prompt_outside, &compact_outside] {
        assert!(Arc::ptr_eq(
            &current
                .compact_source()
                .expect("Prompt must forward Compact authority"),
            &fixture.compact,
        ));
        let binding = source::current_binding(Some(current), &fixture.store, &fixture.owner, 1)
            .await
            .expect("full actual composed final-use binding");
        let unchanged = source::current_binding(Some(current), &fixture.store, &fixture.owner, 1)
            .await
            .expect("same two retained owners");
        unchanged
            .revalidate(binding)
            .expect("original final-use comparison");
        prepared.push(binding);
    }
    assert_eq!(prepared[0].digest, prepared[1].digest);
    assert_eq!(fixture.snapshot().await, before);
    assert_eq!(
        pipeline.current_registry().expect("Prompt still current"),
        prompt_before
    );

    fixture
        .compact
        .revoke_checkpoint(
            fixture.first.candidate().checkpoint().checkpoint_digest,
            Digest32::of_bytes(b"revoke the actual Compact selection"),
            actual_now(),
        )
        .await
        .expect("actual owner revocation");
    let revoked = fixture.snapshot().await;
    for current in [&prompt_outside, &compact_outside] {
        // Prompt and the external provider are still healthy. Their synchronous
        // callback alone cannot replace the async Compact final-use read.
        assert!(current.current(&fixture.owner, 1).is_ok());
        assert!(
            source::current_binding(Some(current), &fixture.store, &fixture.owner, 1)
                .await
                .is_err()
        );
    }
    assert_eq!(fixture.snapshot().await, revoked);
    assert_eq!(
        pipeline.current_registry().expect("unchanged Prompt owner"),
        prompt_before
    );
}

#[path = "cognitive_context_compact_authority_tests.rs"]
mod authority_composition_tests;
