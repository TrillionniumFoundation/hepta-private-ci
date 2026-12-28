use std::sync::atomic::Ordering;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::memory_cell_test_support::*;
use super::*;

#[tokio::test]
async fn completed_source_revalidation_does_not_reopen_admission() {
    let f = fixture().await;
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .unwrap();
    let digest = Digest32::of_bytes(b"completed-execution");
    let receipt = f
        .writer
        .finish_memory_cell(&admission, digest)
        .await
        .unwrap();
    assert_eq!(&receipt.binding, admission.binding());

    f.writer
        .revalidate_memory_cell_source(&admission)
        .await
        .unwrap();
    assert!(matches!(
        f.writer.revalidate_memory_cell(&admission).await,
        Err(MemoryCellSourceError::Replay)
    ));
    assert!(matches!(
        f.writer.finish_memory_cell(&admission, digest).await,
        Err(MemoryCellSourceError::Replay)
    ));
    assert!(matches!(
        f.writer
            .admit_memory_cell(&f.access, &f.query, &f.claim)
            .await,
        Err(MemoryCellSourceError::Replay)
    ));
}

#[tokio::test]
async fn completed_source_revalidation_keeps_the_original_owner_fence() {
    let f = fixture().await;
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .unwrap();
    f.writer
        .finish_memory_cell(&admission, Digest32::of_bytes(b"completed-execution"))
        .await
        .unwrap();
    let store = f.writer.store.clone();
    let owner = store.owner_agent_id().clone();
    let lease_id = f.writer.lease_id().to_string();
    f.writer.release().await.unwrap();
    drop(f.writer);

    let authority = ProductionAuthorityLease::from_verified_parts(
        owner,
        Sha256Digest::for_bytes(b"delivery-successor-grant"),
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 2,
        now_unix_seconds().unwrap() + 3600,
        ProductionAuthorityToken::from_verified_bytes(b"delivery-successor-token".to_vec())
            .unwrap(),
    )
    .unwrap();
    let successor = ProductionDurableWriter::open_with_live_verifier(
        store, authority, f.verifier, lease_id, /*generation*/ 2,
    )
    .await
    .unwrap();
    // The retained source remains valid; only the original admission is stale.
    assert_eq!(
        successor
            .authorize_memory_cell(&f.access, &f.query, &f.claim)
            .await
            .unwrap(),
        *admission.binding()
    );
    assert!(matches!(
        successor.revalidate_memory_cell_source(&admission).await,
        Err(MemoryCellSourceError::Invalid("admission owner changed"))
    ));
}

#[tokio::test]
async fn completed_source_revalidation_checks_live_authority_and_current_revision() {
    let f = fixture().await;
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .unwrap();
    f.writer
        .finish_memory_cell(&admission, Digest32::of_bytes(b"completed-execution"))
        .await
        .unwrap();
    f.verifier.0.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        f.writer.revalidate_memory_cell_source(&admission).await,
        Err(MemoryCellSourceError::Authority(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
    f.verifier.0.store(/*val*/ false, Ordering::SeqCst);
    let changed = source(&f.query, "delivery-correction", "new-current-value");
    f.writer
        .cognitive_mutation_capability()
        .unwrap()
        .correct_with_kg(
            &f.access,
            &f.claim.production.write.memory.id.memory_id,
            /*expected_revision*/ 1,
            &changed,
            &revision(&changed),
            &KgFactSetDraft::default(),
        )
        .await
        .unwrap();
    assert!(matches!(
        f.writer.revalidate_memory_cell_source(&admission).await,
        Err(MemoryCellSourceError::Invalid(
            "current source revision or typed identity"
        ))
    ));
}

#[tokio::test]
async fn default_sender_process_binding_preserves_verifier_and_generation_checks() {
    let f = fixture().await;
    let verify = |local_generation, spawn_generation| {
        f.verifier.verify_sender_process_binding(
            f.writer.authority(),
            f.writer.owner_agent_id(),
            f.writer.lease_id(),
            local_generation,
            spawn_generation,
        )
    };
    assert_eq!(
        verify(/*local_generation*/ 1, /*spawn_generation*/ 1),
        Ok(())
    );
    for (local, spawn) in [(1, 0), (1, 2), (0, 0)] {
        assert_eq!(
            verify(local, spawn),
            Err("sender process generation is not authorized by this verifier".to_string())
        );
    }
    f.verifier.0.store(/*val*/ true, Ordering::SeqCst);
    // Revocation is reported first, even when the supplied generation is invalid.
    assert_eq!(
        verify(/*local_generation*/ 1, /*spawn_generation*/ 0),
        Err("withdrawn".to_string())
    );
}
