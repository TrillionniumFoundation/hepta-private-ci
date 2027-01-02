//! Real SQLite/journal controls with authored test credentials. These tests do
//! not establish an installed production issuer or an observed teacher source.

use super::*;
use crate::CognitiveScope;
use crate::LedgerSourceKind;
use crate::MemoryLifecycleState;
use crate::MemoryVerification;
use codex_hepta_paths::HeptaFleetRoot;
use std::assert_eq;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use tempfile::TempDir;

struct TestVerifier(Arc<AtomicBool>);

impl ProductionAuthorityVerifier for TestVerifier {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        if self.0.load(Ordering::SeqCst) {
            Err("test authority revoked".into())
        } else {
            Ok(())
        }
    }
}

fn owner() -> AgentId {
    AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap()
}

fn authority(generation: u64) -> ProductionAuthorityLease {
    ProductionAuthorityLease::from_verified_parts(
        owner(),
        Sha256Digest::for_bytes(format!("test-grant-{generation}").as_bytes()),
        9 + generation,
        4 + generation,
        now_unix_seconds().unwrap() + 3600,
        ProductionAuthorityToken::from_verified_bytes(
            format!("test-token-{generation}").into_bytes(),
        )
        .unwrap(),
    )
    .unwrap()
}

async fn open(
    temp: &TempDir,
    authority: ProductionAuthorityLease,
    verifier: Arc<dyn ProductionAuthorityVerifier>,
    lease_id: &str,
    generation: u64,
) -> Arc<ProductionDurableWriter> {
    let fleet_path = temp.path().join("fleet");
    #[cfg(not(windows))]
    std::fs::create_dir_all(&fleet_path).unwrap();
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path).unwrap();
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize().unwrap()).unwrap();
    let store = CognitiveStore::open(&fleet.layout().agent(&owner()))
        .await
        .unwrap();
    Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store, authority, verifier, lease_id, generation,
        )
        .await
        .unwrap(),
    )
}

fn drafts() -> (CognitiveAccess, SourceDraft, MemoryDraft, KgFactSetDraft) {
    let now = i64::try_from(now_unix_seconds().unwrap()).unwrap();
    let content = "An authored physical-observation fixture, not a teacher trace.";
    (
        CognitiveAccess::agent_private(owner()),
        SourceDraft {
            scope: CognitiveScope::AgentPrivate,
            kind: LedgerSourceKind::TurnSummary,
            event_key: "readback-source".into(),
            content: content.as_bytes().to_vec(),
            observed_at_unix_seconds: now,
        },
        MemoryDraft {
            stable_key: "readback-memory".into(),
            revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content: content.into(),
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: now,
                valid_to_unix_seconds: None,
                citations: Vec::new(),
            },
        },
        KgFactSetDraft::default(),
    )
}

fn acknowledged(
    query: ProductionCognitiveMutationQueryV1,
    receipt: &ProductionCognitiveMutationReceiptV1,
) -> ProductionCognitiveCommitAcknowledgementV1 {
    ProductionCognitiveCommitAcknowledgementV1 {
        query,
        memory: receipt.write.memory.id.clone(),
        source: receipt.write.source.clone(),
        provenance_event_id: receipt.provenance_event_id.clone(),
        provenance_outbox_id: receipt.provenance_outbox_id.clone(),
        provenance_commit_event_id: receipt.provenance_commit_event_id.clone(),
        write_digest: receipt.write_digest.clone(),
        projection_output_sha256: receipt.write.projection.output_sha256.clone(),
    }
}

#[tokio::test]
async fn prepared_readback_survives_response_loss_reopen_and_historical_head_change() {
    let temp = TempDir::new().unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let auth = authority(/*generation*/ 1);
    let writer = open(
        &temp,
        auth.clone(),
        Arc::clone(&verifier),
        "readback-lease",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let (access, source, draft, facts) = drafts();
    let before = writer.recovery_anchor().await.unwrap();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let query: ProductionCognitiveMutationQueryV1 =
        serde_json::from_slice(&serde_json::to_vec(&query).unwrap()).unwrap();
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        None
    );
    assert_eq!(writer.recovery_anchor().await.unwrap(), before);
    let receipt = capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await
        .unwrap();
    assert_eq!(receipt.operation_digest, query.operation_digest);
    let expected = acknowledged(query.clone(), &receipt);
    let committed = writer.recovery_anchor().await.unwrap();
    drop(capability);
    drop(writer);

    let writer = open(
        &temp,
        auth,
        Arc::clone(&verifier),
        "readback-lease",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        Some(expected.clone())
    );
    assert_eq!(writer.recovery_anchor().await.unwrap(), committed);
    assert!(matches!(
        capability
            .remember_prepared(&query, &access, &source, &draft, &facts)
            .await,
        Err(ProductionCognitiveMutationError::Authority(
            ProductionWriterError::Local(LocalLeaseOutboxError::IllegalTransition(_))
        ))
    ));
    assert_eq!(writer.recovery_anchor().await.unwrap(), committed);

    let tombstone_source = SourceDraft {
        event_key: "readback-withdrawal".into(),
        content: b"fixture withdrawal".to_vec(),
        ..source.clone()
    };
    capability
        .forget_with_kg(
            &access,
            &receipt.write.memory.id.memory_id,
            /*expected_revision*/ 1,
            &tombstone_source,
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: "fixture withdrawal".into(),
                valid_from_unix_seconds: source.observed_at_unix_seconds + 1,
                citations: Vec::new(),
            },
        )
        .await
        .unwrap();
    let latest = writer
        .store()
        .latest_memory(&access, &receipt.write.memory.id.memory_id)
        .await
        .unwrap();
    assert!(matches!(
        latest.lifecycle,
        MemoryLifecycleState::Tombstoned { .. }
    ));
    let withdrawn = writer.recovery_anchor().await.unwrap();
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        Some(expected)
    );
    assert_eq!(writer.recovery_anchor().await.unwrap(), withdrawn);
}

#[tokio::test]
async fn historical_successor_read_does_not_reauthorize_prepared_write_or_cross_lease() {
    let temp = TempDir::new().unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let writer = open(
        &temp,
        authority(/*generation*/ 1),
        Arc::clone(&verifier),
        "readback-successor",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let (access, source, draft, facts) = drafts();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let receipt = capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await
        .unwrap();
    let expected = acknowledged(query.clone(), &receipt);
    writer.release().await.unwrap();
    drop(capability);
    drop(writer);
    let writer = open(
        &temp,
        authority(/*generation*/ 2),
        Arc::clone(&verifier),
        "readback-successor",
        /*generation*/ 2,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let before = writer.recovery_anchor().await.unwrap();
    assert_eq!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .unwrap(),
        Some(expected)
    );
    assert!(matches!(
        capability
            .remember_prepared(&query, &access, &source, &draft, &facts)
            .await,
        Err(ProductionCognitiveMutationError::Authority(
            ProductionWriterError::StaleReceipt
        ))
    ));
    assert_eq!(writer.recovery_anchor().await.unwrap(), before);
    writer.release().await.unwrap();
    drop(capability);
    drop(writer);
    let writer = open(
        &temp,
        authority(/*generation*/ 3),
        verifier,
        "a-different-lease",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let before = writer.recovery_anchor().await.unwrap();
    assert!(matches!(
        capability.read_remember_commit(&access, &query).await,
        Err(ProductionCognitiveReadbackError::Authority(
            ProductionWriterError::StaleReceipt
        ))
    ));
    assert_eq!(writer.recovery_anchor().await.unwrap(), before);
}

#[tokio::test]
async fn query_binding_and_current_authority_fail_closed_without_another_write() {
    let temp = TempDir::new().unwrap();
    let revoked = Arc::new(AtomicBool::new(false));
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::clone(&revoked)));
    let writer = open(
        &temp,
        authority(/*generation*/ 1),
        verifier,
        "readback-binding",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let (_, mut source, mut draft, facts) = drafts();
    let workspace = Sha256Digest::for_bytes(b"actual fixture workspace");
    let access = CognitiveAccess::workspace_private(owner(), workspace.clone());
    source.scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: workspace,
    };
    draft.revision.scope = source.scope.clone();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await
        .unwrap();
    let before = writer.recovery_anchor().await.unwrap();
    let mut changed = Vec::new();
    let mut q = query.clone();
    q.input_payload_sha256 = Sha256Digest::for_bytes(b"different input");
    changed.push(q);
    let mut q = query.clone();
    q.generation += 1;
    changed.push(q);
    let mut q = query.clone();
    q.source_content_sha256 = Sha256Digest::for_bytes(b"different source");
    changed.push(q);
    let mut q = query.clone();
    q.lease_id.push_str("-other");
    changed.push(q);
    let mut q = query.clone();
    q.schema_version += 1;
    changed.push(q);
    for query in changed {
        assert!(
            capability
                .read_remember_commit(&access, &query)
                .await
                .is_err()
        );
        assert_eq!(writer.recovery_anchor().await.unwrap(), before);
    }
    let foreign = CognitiveAccess::agent_private(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").unwrap(),
    );
    assert!(
        capability
            .read_remember_commit(&foreign, &query)
            .await
            .is_err()
    );
    let wrong_workspace =
        CognitiveAccess::workspace_private(owner(), Sha256Digest::for_bytes(b"foreign workspace"));
    assert!(
        capability
            .read_remember_commit(&wrong_workspace, &query)
            .await
            .is_err()
    );
    assert!(
        capability
            .read_remember_commit(&CognitiveAccess::agent_private(owner()), &query)
            .await
            .is_err()
    );
    let mut altered = draft.clone();
    altered.stable_key.push_str("-other");
    assert!(matches!(
        capability
            .remember_prepared(&query, &access, &source, &altered, &facts)
            .await,
        Err(ProductionCognitiveMutationError::Authority(
            ProductionWriterError::StaleReceipt
        ))
    ));
    assert_eq!(writer.recovery_anchor().await.unwrap(), before);
    revoked.store(true, Ordering::SeqCst);
    assert!(matches!(
        capability.read_remember_commit(&access, &query).await,
        Err(ProductionCognitiveReadbackError::Authority(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
    assert!(
        capability
            .remember_prepared(&query, &access, &source, &draft, &facts)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn pending_or_forged_terminal_marker_cannot_substitute_for_the_domain_commit() {
    let temp = TempDir::new().unwrap();
    let verifier: Arc<dyn ProductionAuthorityVerifier> =
        Arc::new(TestVerifier(Arc::new(AtomicBool::new(false))));
    let writer = open(
        &temp,
        authority(/*generation*/ 1),
        verifier,
        "readback-marker",
        /*generation*/ 1,
    )
    .await;
    let capability = writer.cognitive_mutation_capability().unwrap();
    let (access, source, draft, facts) = drafts();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await
        .unwrap();
    let prepared = capability
        .prepare_semantic_mutation(
            "remember",
            &source,
            /*expected_predecessor_revision*/ None,
            &(&draft, &facts),
        )
        .unwrap();
    writer
        .admit(
            &prepared.occurrence_key,
            PRODUCTION_COGNITIVE_MUTATION_TOPIC,
            prepared.intent_json,
        )
        .await
        .unwrap();
    let queued = writer.recovery_anchor().await.unwrap();
    assert!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .is_err()
    );
    assert_eq!(writer.recovery_anchor().await.unwrap(), queued);
    let fake = serde_json::json!({
        "schema_version": PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
        "namespace": PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
        "operation_digest": query.operation_digest,
        "write_digest": Sha256Digest::for_bytes(b"no domain mutation"),
        "source_content_sha256": query.source_content_sha256,
        "source_observed_at_unix_seconds": query.source_observed_at_unix_seconds,
        "memory_id": query.memory_id, "memory_revision": 1,
        "source_id": query.source_id, "source_revision": 1,
        "projection_output_sha256": Sha256Digest::for_bytes(b"no projection"),
    });
    writer
        .apply(&prepared.occurrence_key, fake.to_string())
        .await
        .unwrap();
    let terminal = writer.recovery_anchor().await.unwrap();
    assert!(
        capability
            .read_remember_commit(&access, &query)
            .await
            .is_err()
    );
    assert_eq!(writer.recovery_anchor().await.unwrap(), terminal);
}

#[path = "production_cognitive_marker_tests.rs"]
mod marker_tests;

#[path = "production_cognitive_settlement_tests.rs"]
mod settlement_tests;
