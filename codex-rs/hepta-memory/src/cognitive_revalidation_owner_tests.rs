use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::MemoryExplanation;
use super::MemoryRevalidationBinding;
use super::RevalidationDrift;
use super::RevalidationStatus;
use super::binding_from_explanation;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::KgFactSetDraft;
use crate::MemoryDraft;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionDraft;
use crate::MemoryVerification;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;

async fn immutable_row_counts(store: &CognitiveStore) -> (i64, i64, i64, i64) {
    sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM source_ledger),
                (SELECT COUNT(*) FROM memory_revisions),
                (SELECT COUNT(*) FROM memory_citations),
                (SELECT COUNT(*) FROM kg_revision_fact_sets)",
    )
    .fetch_one(&store.pool)
    .await
    .expect("read the original owner's immutable rows")
}

fn drift_cases(
    original: &MemoryRevalidationBinding,
) -> Vec<(MemoryRevalidationBinding, RevalidationStatus)> {
    let mut cases = Vec::new();
    let mut bound = original.clone();
    bound.memory.revision += 1;
    bound.content_sha256 = Sha256Digest::for_bytes(b"also changed");
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::HeadRevision),
    ));

    let mut bound = original.clone();
    bound.scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: workspace("revalidation-authorized-workspace"),
    };
    bound.content_sha256 = Sha256Digest::for_bytes(b"also changed");
    cases.push((bound, RevalidationStatus::Stale(RevalidationDrift::Scope)));

    let mut bound = original.clone();
    bound.content_sha256 = Sha256Digest::for_bytes(b"changed content");
    bound.verification = MemoryVerification::Provisional;
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::ContentHash),
    ));

    let mut bound = original.clone();
    bound.verification = MemoryVerification::Provisional;
    bound.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "later drift".to_string(),
    };
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::Verification),
    ));

    let mut bound = original.clone();
    bound.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "withdrawn".to_string(),
    };
    bound.valid_to_unix_seconds = Some(200);
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::Lifecycle),
    ));

    let mut bound = original.clone();
    bound.valid_to_unix_seconds = Some(200);
    bound.citations.clear();
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::Validity),
    ));

    let mut bound = original.clone();
    bound.citations.push(original.citations[0].clone());
    bound.citations[0].content_sha256 = Sha256Digest::for_bytes(b"early source drift");
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::CitationSet),
    ));

    let mut bound = original.clone();
    bound.citations[0].content_sha256 = Sha256Digest::for_bytes(b"changed source");
    bound.kg_projection_generation = None;
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::SourceHash),
    ));

    let mut bound = original.clone();
    bound.kg_projection_generation = None;
    bound.kg_projection_generation_sha256 = None;
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::KgProjectionGeneration),
    ));

    let mut bound = original.clone();
    bound.kg_projection_generation_sha256 = None;
    cases.push((
        bound,
        RevalidationStatus::Stale(RevalidationDrift::KgProjectionGenerationDigest),
    ));
    cases
}

async fn assert_owner_decisions(
    store: &CognitiveStore,
    access: &CognitiveAccess,
    original: &MemoryExplanation,
) {
    let bound = binding_from_explanation(original);
    let mut cases = drift_cases(&bound);
    cases.push((
        bound.clone(),
        RevalidationStatus::Current(Box::new(original.clone())),
    ));
    let bindings = cases
        .iter()
        .map(|(binding, _)| binding.clone())
        .collect::<Vec<_>>();
    let expected = cases
        .into_iter()
        .map(|(_, status)| status)
        .collect::<Vec<_>>();
    assert_eq!(
        store
            .revalidate_memory_candidates(access, &bindings, 200)
            .await
            .expect("ordered real owner batch"),
        expected,
    );
    assert_eq!(
        store
            .revalidate_memory_candidate(access, &bound, 99)
            .await
            .expect("not yet eligible"),
        RevalidationStatus::Stale(RevalidationDrift::NotEligible),
    );

    let mut unauthorized = bound.clone();
    unauthorized.scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: workspace("revalidation-denied-workspace"),
    };
    assert!(matches!(
        store
            .revalidate_memory_candidates(access, &[bound.clone(), unauthorized], 200)
            .await,
        Err(CognitiveStoreError::AccessDenied(_)),
    ));
    let mut oversized_revision = bound;
    oversized_revision.memory.revision = u64::MAX;
    assert!(matches!(
        store
            .revalidate_memory_candidate(access, &oversized_revision, 200)
            .await,
        Err(CognitiveStoreError::Invalid(_)),
    ));
    assert_eq!(
        store
            .explain_memory_head(access, &original.memory.id.memory_id)
            .await
            .expect("unchanged full explanation"),
        *original,
    );
    assert_eq!(immutable_row_counts(store).await, (1, 1, 1, 1));
}

#[tokio::test]
async fn revalidation_preserves_real_owner_drift_order_without_appending_before_and_after_reopen() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(48);
    let layout = layout(&temp, &owner);
    let access =
        CognitiveAccess::workspace_private(owner, workspace("revalidation-authorized-workspace"));
    let store = CognitiveStore::open(&layout).await.expect("original owner");
    let content = "Revalidation reads this exact original source.";
    let receipt = store
        .remember_with_kg(
            &access,
            &source(CognitiveScope::AgentPrivate, "revalidation-source", content),
            &MemoryDraft {
                stable_key: "revalidation-memory".to_string(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: content.to_string(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: 100,
                    valid_to_unix_seconds: None,
                    citations: Vec::new(),
                },
            },
            &KgFactSetDraft::default(),
        )
        .await
        .expect("the existing writer binds its one exact source");
    let original = store
        .explain_memory_head(&access, &receipt.memory.id.memory_id)
        .await
        .expect("original explanation");
    assert_eq!(original.citations.len(), 1);
    assert_eq!(original.citations[0].id, receipt.source);
    assert_eq!(original.citations[0].content, content.as_bytes());
    assert_eq!(
        original.kg_projection_generation,
        Some(receipt.projection.generation)
    );
    assert_eq!(
        original.kg_projection_generation_sha256,
        Some(receipt.projection.generation_sha256)
    );
    assert_eq!(immutable_row_counts(&store).await, (1, 1, 1, 1));
    assert_owner_decisions(&store, &access, &original).await;
    store.close().await;

    // Exercise the existing integrity-checking reopen. This does not claim an
    // independent anti-rollback witness or change the authoritative writer.
    let reopened = CognitiveStore::open(&layout)
        .await
        .expect("cold original owner reopen");
    assert_owner_decisions(&reopened, &access, &original).await;
    reopened.close().await;
}

#[test]
fn kg_native_boundary_mapping_preserves_existing_corruption_messages() {
    use codex_hepta_kg::KnowledgeGenerationErrorV2;

    for context in [
        "canonical hepta-kg V2 generation rejected SQLite projection",
        "canonical hepta-kg V2 publication rejected SQLite projection",
        "persisted KG generation failed canonical V2 validation",
        "persisted KG generation failed canonical V2 query",
        "KG current projection `agent_private` publication receipt failed canonical reconstruction",
    ] {
        let error = CognitiveStoreError::from_knowledge_generation(
            KnowledgeGenerationErrorV2::NativeBoundary,
            context,
        );
        assert!(matches!(
            error,
            CognitiveStoreError::NativeBoundary(message)
                if message == format!("{context}: NativeBoundary"),
        ));
        for error in [
            KnowledgeGenerationErrorV2::EmptyDigest("source_snapshot"),
            KnowledgeGenerationErrorV2::DigestMismatch("generation"),
            KnowledgeGenerationErrorV2::InvalidValidityWindow,
            KnowledgeGenerationErrorV2::InvalidQueryLimit,
            KnowledgeGenerationErrorV2::InvalidPredecessor,
            KnowledgeGenerationErrorV2::AuthorityGranted,
        ] {
            let expected = format!("{context}: {error}");
            assert!(matches!(
                CognitiveStoreError::from_knowledge_generation(error, context),
                CognitiveStoreError::Corrupt(message) if message == expected,
            ));
        }
    }
}

async fn kg_publication_counts(store: &CognitiveStore) -> (i64, i64, i64, i64, i64, i64) {
    sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM kg_revision_entities),
                (SELECT COUNT(*) FROM kg_revision_relations),
                (SELECT COUNT(*) FROM kg_projection_generation_receipts),
                (SELECT COUNT(*) FROM kg_projection_generation_semantics),
                (SELECT COUNT(*) FROM kg_projection_generation_storage),
                (SELECT COALESCE(SUM(generation), 0) FROM kg_projection)",
    )
    .fetch_one(&store.pool)
    .await
    .expect("read the original owner's KG publication rows")
}

#[tokio::test]
async fn mapped_kg_failure_rolls_back_staged_owner_write_and_next_request_succeeds() {
    use codex_hepta_kg::KnowledgeGenerationErrorV2;

    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(49);
    let layout = layout(&temp, &owner);
    let access = CognitiveAccess::agent_private(owner);
    let store = CognitiveStore::open(&layout).await.expect("original owner");
    let content = "Alpha causes Beta.";
    let source = source(CognitiveScope::AgentPrivate, "kg-boundary-source", content);
    let draft = MemoryDraft {
        stable_key: "kg-boundary-memory".to_string(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: content.to_string(),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: 100,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    let facts = KgFactSetDraft {
        entities: ["alpha", "beta"]
            .into_iter()
            .map(|key| crate::KgEntityFactDraft {
                key: key.to_string(),
                entity_type: "concept".to_string(),
                label: if key == "alpha" { "Alpha" } else { "Beta" }.to_string(),
            })
            .collect(),
        relations: vec![crate::KgRelationFactDraft {
            key: "alpha-causes-beta".to_string(),
            from_entity_key: "alpha".to_string(),
            to_entity_key: "beta".to_string(),
            relation: crate::KgRelationSemanticV1::Causes.relation().to_string(),
        }],
    };

    // Construct the public KG error at the shared conversion boundary. This
    // tests real owner rollback, not a cross-crate native fault-injection seam.
    let failed: Result<(), CognitiveStoreError> = async {
        let mut transaction = store
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(crate::cognitive_store::unavailable)?;
        store
            .remember_with_kg_tx(&mut transaction, &access, &source, &draft, &facts)
            .await?;
        Err(CognitiveStoreError::from_knowledge_generation(
            KnowledgeGenerationErrorV2::NativeBoundary,
            "canonical hepta-kg V2 publication rejected SQLite projection",
        ))
    }
    .await;
    assert!(matches!(
        failed,
        Err(CognitiveStoreError::NativeBoundary(_))
    ));
    assert_eq!(immutable_row_counts(&store).await, (0, 0, 0, 0));
    assert_eq!(kg_publication_counts(&store).await, (0, 0, 0, 0, 0, 0));

    let receipt = store
        .remember_with_kg(&access, &source, &draft, &facts)
        .await
        .expect("the next explicit request commits once");
    assert_eq!(receipt.memory.id.revision, 1);
    assert_eq!(receipt.projection.generation.get(), 1);
    assert_eq!(immutable_row_counts(&store).await, (1, 1, 1, 1));
    assert_eq!(kg_publication_counts(&store).await, (2, 1, 1, 1, 1, 1));
    assert!(matches!(
        store
            .remember_with_kg(&access, &source, &draft, &facts)
            .await,
        Err(CognitiveStoreError::Conflict(_)),
    ));
    assert_eq!(immutable_row_counts(&store).await, (1, 1, 1, 1));
    assert_eq!(kg_publication_counts(&store).await, (2, 1, 1, 1, 1, 1));

    let request = crate::RetrievalRequest::new("Alpha", 200);
    let original = store
        .observe_memory_retrieval(&access, &request)
        .await
        .expect("a healthy public KG retrieval follows the mapped failure");
    assert_eq!(
        original
            .channels()
            .iter()
            .find(|row| row.channel == super::RetrievalChannel::Causal)
            .expect("the real typed KG channel")
            .candidate_count,
        1,
    );
    store.close().await;

    let reopened = CognitiveStore::open(&layout)
        .await
        .expect("the original integrity-checking reopen remains usable");
    let recovered = reopened
        .observe_memory_retrieval(&access, &request)
        .await
        .expect("the next read after reopen");
    assert_eq!(recovered, original);
    assert_eq!(immutable_row_counts(&reopened).await, (1, 1, 1, 1));
    assert_eq!(kg_publication_counts(&reopened).await, (2, 1, 1, 1, 1, 1));
    reopened.close().await;
}
