use std::time::Duration;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::ForgetMemoryDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::*;
use crate::cognitive_context::read_material_with_retrieval_context_and_learning;
use crate::cognitive_context::read_with_retrieval_context_and_learning;

const GENERATION: u64 = 1;
const QUERY: &str = "lemon";
const LIMIT: u16 = 4;

#[tokio::test]
async fn material_keeps_real_request_source_and_unextended_lease() {
    let temp = tempfile::tempdir().unwrap();
    let fleet = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet).unwrap();
    let fleet = std::fs::canonicalize(fleet).unwrap();
    let owner = AgentId::parse("00000000-0000-4000-8000-000000000197").unwrap();
    let layout = HeptaFleetRoot::parse(fleet).unwrap().layout().agent(&owner);
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(
            &access,
            &SourceDraft {
                scope: scope.clone(),
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "material-source".to_string(),
                content: b"verified lemon orchard".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "material-memory".to_string(),
                revision: MemoryRevisionDraft {
                    scope: scope.clone(),
                    content: "verified lemon orchard".to_string(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: 100,
                    valid_to_unix_seconds: None,
                    citations: vec![citation.clone()],
                },
            },
        )
        .await
        .unwrap();
    let expected_items = vec![crate::CognitiveContextItem {
        memory_id: memory.id.memory_id.as_str().to_string(),
        revision: memory.id.revision,
        content: memory.content.clone(),
        content_sha256: Sha256Digest::for_bytes(memory.content.as_bytes())
            .as_str()
            .to_string(),
    }];
    let host = ContextPlanningHostV1::default();
    let generation = GENERATION;
    let limit = LIMIT;
    let request_id = 41;
    let read = |request_id| {
        read_material_with_retrieval_context_and_learning(
            &host,
            &store,
            &owner,
            generation,
            QUERY,
            limit,
            /*ranker*/ None,
            /*current_retrieval*/ None,
            /*learning_sink*/ None,
            Some(request_id),
        )
    };
    let first = read(request_id).await.unwrap();
    assert_eq!(first.snapshot().items, expected_items);
    let original_expiration = first.expires_at();
    let current = revalidate_fixture_request(&first, &owner, request_id)
        .await
        .unwrap();
    assert_eq!(
        current,
        CognitiveContextRevalidation {
            snapshot_digest: first.snapshot().snapshot_digest.clone(),
            read_digest: first.snapshot().read_digest.clone(),
            verified_item_count: 1,
        }
    );
    let plan = first.snapshot().plan.as_ref().unwrap();
    let key = plan_lease_key(
        &owner,
        generation,
        &first.snapshot().snapshot_digest,
        &first.snapshot().read_digest,
        first.snapshot().omitted_records,
        &first.snapshot().items,
        plan,
    );
    assert_eq!(
        host.leases.lock().unwrap().get(&key).unwrap().expires_at,
        original_expiration
    );

    let other_owner = AgentId::parse("00000000-0000-4000-8000-000000000198").unwrap();
    for (who, epoch, query, result_limit, request) in [
        (&other_owner, generation, "lemon", limit, request_id),
        (&owner, generation + 1, "lemon", limit, request_id),
        (&owner, generation, "orchard", limit, request_id),
        (&owner, generation, "lemon", limit - 1, request_id),
        (&owner, generation, "lemon", limit, request_id + 1),
    ] {
        assert!(matches!(
            first
                .revalidate(
                    who,
                    epoch,
                    query,
                    result_limit,
                    Some(request),
                    /*ranker*/ None,
                    /*current_retrieval*/ None,
                )
                .await,
            Err(CognitiveContextError::Store(
                codex_hepta_cognitive_store::DurableCognitiveStoreError::Conflict(message)
            )) if message == "cognitive context material request changed"
        ));
    }

    // A second actual read has the same record/key but a different request
    // binding. It cannot silently turn the first material into the newer read.
    let second = read(request_id + 1).await.unwrap();
    assert_eq!(second.snapshot().items, expected_items);
    assert_eq!(second.snapshot().read_digest, first.snapshot().read_digest);
    assert_ne!(
        second.request_binding_digest(),
        first.request_binding_digest()
    );
    assert_ne!(
        second.authenticated_receipt_digest(),
        first.authenticated_receipt_digest()
    );
    assert!(matches!(
        revalidate_fixture_request(&first, &owner, request_id).await,
        Err(CognitiveContextError::Store(
            codex_hepta_cognitive_store::DurableCognitiveStoreError::Conflict(message)
        )) if message == "cognitive context material lease was replaced"
    ));
    revalidate_fixture_request(&second, &owner, request_id + 1)
        .await
        .unwrap();

    // Replace only registration identity, preserving every field and expiry.
    // This test mutation does not create a material or claim a real owner read.
    let same_value = Arc::new((*second.lease).clone());
    assert_eq!(same_value.as_ref(), second.lease.as_ref());
    host.leases.lock().unwrap().insert(key.clone(), same_value);
    assert!(matches!(
        revalidate_fixture_request(&second, &owner, request_id + 1).await,
        Err(CognitiveContextError::Store(
            codex_hepta_cognitive_store::DurableCognitiveStoreError::Conflict(message)
        )) if message == "cognitive context material lease was replaced"
    ));
    host.leases.lock().unwrap().remove(&key);
    assert!(matches!(
        revalidate_fixture_request(&second, &owner, request_id + 1).await,
        Err(CognitiveContextError::Store(
            codex_hepta_cognitive_store::DurableCognitiveStoreError::Conflict(message)
        )) if message == "cognitive context material lease is unknown"
    ));

    // Exercise the original DTO entry and its real final-use verification.
    let legacy = read_with_retrieval_context_and_learning(
        &host,
        &store,
        &owner,
        generation,
        "lemon",
        limit,
        /*ranker*/ None,
        /*current_retrieval*/ None,
        /*learning_sink*/ None,
        Some(request_id + 2),
    )
    .await
    .unwrap();
    assert_eq!(legacy.items, expected_items);
    assert_eq!(
        revalidate_with_retrieval_context(
            &host,
            &store,
            &owner,
            &legacy.snapshot_digest,
            &legacy.read_digest,
            legacy.omitted_records,
            &legacy.items,
            legacy.plan.as_ref(),
            /*ranker*/ None,
            generation,
            /*current_retrieval*/ None,
        )
        .await
        .unwrap(),
        CognitiveContextRevalidation {
            snapshot_digest: legacy.snapshot_digest,
            read_digest: legacy.read_digest,
            verified_item_count: 1,
        }
    );

    let withdrawn = read(request_id + 3).await.unwrap();
    store
        .forget_memory(
            &access,
            &memory.id.memory_id,
            memory.id.revision,
            &ForgetMemoryDraft {
                scope,
                reason: "withdrawn after material read".to_string(),
                valid_from_unix_seconds: 200,
                citations: vec![citation],
            },
        )
        .await
        .unwrap();
    withdrawn.require_original_lease().unwrap();
    assert!(matches!(
        revalidate_fixture_request(&withdrawn, &owner, request_id + 3).await,
        Err(CognitiveContextError::Store(
            codex_hepta_cognitive_store::DurableCognitiveStoreError::Conflict(message)
        )) if message == "cognitive context snapshot is stale"
    ));

    let expiring = read(request_id + 4).await.unwrap();
    assert!(expiring.snapshot().items.is_empty());
    let deadline = expiring.expires_at();
    tokio::time::sleep_until(tokio::time::Instant::from_std(
        deadline + Duration::from_millis(1),
    ))
    .await;
    assert!(matches!(
        revalidate_fixture_request(&expiring, &owner, request_id + 4).await,
        Err(CognitiveContextError::Store(
            codex_hepta_cognitive_store::DurableCognitiveStoreError::Conflict(message)
        )) if message == "cognitive context material lease expired"
    ));
}

async fn revalidate_fixture_request(
    material: &CognitiveContextMaterialV1<'_>,
    owner: &AgentId,
    request_id: u64,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    material
        .revalidate(
            owner,
            GENERATION,
            QUERY,
            LIMIT,
            Some(request_id),
            /*ranker*/ None,
            /*current_retrieval*/ None,
        )
        .await
}
