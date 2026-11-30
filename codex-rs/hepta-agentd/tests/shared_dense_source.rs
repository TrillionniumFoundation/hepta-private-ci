#![allow(
    clippy::unwrap_used,
    reason = "real owner fixture setup and integration assertions fail immediately"
)]

use codex_hepta_agentd::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use std::sync::Arc;

#[path = "support/terminal_cell_owner.rs"]
mod ledger_support;
use ledger_support::Fixture;
use ledger_support::decision;
use ledger_support::digest;
use ledger_support::id;
use ledger_support::outcome;
use ledger_support::sign;

const Q: i64 = 1 << 24;

fn receiver_id() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000032").unwrap()
}

fn purpose() -> SharedExperiencePurposeV1 {
    SharedExperiencePurposeV1::Replay {
        parameter_scope: "domain.dense".into(),
        artifact_consumer: receiver_id(),
    }
}

fn document() -> SharedDenseSourceDocumentV1 {
    SharedDenseSourceDocumentV1 {
        profile: SHARED_DENSE_SOURCE_PROFILE_V1.into(),
        input_origin: SharedDenseInputOriginV1::AuthorizedSourceAssertion,
        cell_id: "cell".into(),
        encoder_digest: digest("encoder").into_array(),
        objective_digest: digest("objective").into_array(),
        unit_profile_digest: digest("reward-units").into_array(),
        action_ids: vec!["abstain".into(), "read".into()],
        rows: [-Q, Q, -Q / 2].into_iter().enumerate().map(|(i, x)| {
            SharedDenseSourceRowV1 {
                episode_id: format!("dense-{i}.episode"),
                run_snapshot_digest: digest("run-snapshot").into_array(),
                role: if i == 2 { SharedDenseRowRoleV1::Retention } else {
                    SharedDenseRowRoleV1::Training
                },
                input_features_q24: vec![x],
            }
        }).collect(),
    }
}

struct SourceFixture {
    _temp: tempfile::TempDir,
    store: Arc<CognitiveStore>,
    access: CognitiveAccess,
    consumer: FederationConsumerAccess,
    granted: SharedExperienceUseV1,
}

impl SourceFixture {
    async fn new(content: String, grant_purpose: SharedExperiencePurposeV1) -> Self {
        let temp = tempfile::tempdir().unwrap();
        let fleet = HeptaFleetRoot::parse(temp.path().to_path_buf()).unwrap().layout();
        let owner = AgentId::parse("00000000-0000-4000-8000-000000000031").unwrap();
        let store = Arc::new(CognitiveStore::open(&fleet.agent(&owner)).await.unwrap());
        let access = CognitiveAccess::agent_private(owner);
        let consumer = FederationConsumerAccess::new(receiver_id(), Sha256Digest::for_bytes(b"dense-workspace"));
        let citation = store.append_source(&access, &SourceDraft {
            scope: CognitiveScope::AgentPrivate,
            kind: LedgerSourceKind::PersistedToolResult,
            event_key: "dense.source.assertion".into(),
            content: content.as_bytes().to_vec(),
            observed_at_unix_seconds: 100,
        }).await.unwrap();
        let memory = store.remember_memory(&access, &MemoryDraft {
            stable_key: "dense.source.assertion".into(),
            revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content,
                verification: MemoryVerification::Verified,
                lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: 100,
                valid_to_unix_seconds: None,
                citations: vec![citation],
            },
        }).await.unwrap();
        let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_secs() as i64;
        let granted = store.grant_shared_experience(&access, &SharedExperienceGrantV1 {
            memory_id: memory.id.memory_id,
            memory_revision: memory.id.revision,
            consumer: consumer.clone(),
            purpose: grant_purpose,
            expires_at_unix_seconds: now + 3600,
        }, /*expected_revision*/ 0).await.unwrap();
        Self { _temp: temp, store, access, consumer, granted }
    }
}

fn collect(owner: &mut LedgerWriter, doc: &SharedDenseSourceDocumentV1, support: Digest32, values: &[i64]) {
    for (index, row) in doc.rows.iter().enumerate() {
        let mut request = decision();
        request.record_id = id(&format!("dense-{index}.decision"));
        request.episode_id = id(&row.episode_id);
        request.selected_candidate_id = id(if row.input_features_q24[0] > 0 { "read" } else { "abstain" });
        request.support_digest = support;
        let signed = sign(owner.verifier(), "generator", LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&request).unwrap());
        let head = owner.witness_frontier().unwrap().anchor.chain_digest;
        let receipt = owner.append_decision(head, request, &signed, 50).unwrap();
        let mut observed = outcome(&format!("dense-{index}.outcome-record"), &format!("dense-{index}.outcome"),
            /*predecessor*/ None, values[index]);
        observed.episode_id = id(&row.episode_id);
        let signed = sign(owner.verifier(), "observer", LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&observed));
        owner.append_outcome(receipt.chain_digest, observed, &signed, 50).unwrap();
    }
}

fn freeze(owner: &LedgerWriter) -> DatasetSnapshotReceiptV3 {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("dense.snapshot"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-active-owner-episodes"),
    };
    let payload = dataset_freeze_signing_payload_v2(&owner.snapshot().unwrap(), &plan).unwrap();
    let signed = sign(owner.verifier(), "evaluator", LearningEvidenceRoleV1::Evaluator, &payload);
    owner.freeze_dataset(plan, &signed, 50).unwrap()
}

#[tokio::test]
async fn source_projection_uses_real_consent_signed_ledger_and_durable_readback() {
    let doc = document();
    let source = SourceFixture::new(serde_json::to_string(&doc).unwrap(), purpose()).await;
    let fixture = Fixture::new();
    let mut ledger = fixture.writer();
    let support = source.granted.source_support_digest().as_str().parse().unwrap();
    collect(&mut ledger, &doc, support, &[0, 1 << 32, 0]);
    let data = freeze(&ledger);
    let mut oversized = data.clone();
    oversized.snapshot.source_record_digests.resize(4097, Digest32::ZERO);
    assert!(matches!(
        freeze_shared_dense_source_v1(&source.store, &source.consumer,
            &Sha256Digest::for_bytes(b"absent-policy"), &purpose(), &ledger, &oversized, 50).await,
        Err(SharedDenseSourceError::Binding("dataset receipt bound"))
    ));
    let forged = freeze_dataset_receipt_v3(DatasetFreezeRequestV1 {
        snapshot_id: data.snapshot.snapshot_id.clone(),
        producer: data.producer.clone(),
        ledger_head_digest: data.snapshot.ledger_head_digest,
        objective_digest: data.snapshot.objective_digest,
        eligible_frontier: data.snapshot.eligible_frontier + 1,
        outcome_watermark: data.snapshot.outcome_watermark + 1,
        correction_cut_digest: digest("caller-invented-correction-cut"),
        revocation_cut_digest: data.revocation_cut_digest,
        inclusion_policy_digest: data.inclusion_policy_digest,
        source_record_digests: data.snapshot.source_record_digests.clone(),
        pending_outcomes: data.snapshot.pending_outcomes,
        censored_outcomes: data.snapshot.censored_outcomes,
    }, 50).unwrap();
    ledger.revalidate_dataset_snapshot(&forged, 50).unwrap();
    assert!(matches!(
        freeze_shared_dense_source_v1(&source.store, &source.consumer, source.granted.policy_id(),
            &purpose(), &ledger, &forged, 50).await,
        Err(SharedDenseSourceError::Binding("current owner dataset"))
    ));
    let frozen = freeze_shared_dense_source_v1(&source.store, &source.consumer, source.granted.policy_id(),
        &purpose(), &ledger, &data, 50).await.unwrap();
    assert_eq!(frozen.action_ids(), &[id("abstain"), id("read")]);
    assert_eq!(frozen.rows().iter().map(|row| row.targets_q24.clone()).collect::<Vec<_>>(),
        vec![vec![Q, 0, 0], vec![0, Q, Q], vec![Q, 0, 0]]);
    assert_eq!(frozen.dataset(), &data);
    let frontier = ledger.witness_frontier().unwrap();
    drop(ledger);
    let recovered = fixture.recover_writer(/*limit*/ 64, frontier);
    let readback = freeze_shared_dense_source_v1(&source.store, &source.consumer, source.granted.policy_id(),
        &purpose(), &recovered, &data, 50).await.unwrap();
    assert_eq!(readback.rows(), frozen.rows());
    assert_eq!(readback.projection_digest(), frozen.projection_digest());
    source.store.revoke_shared_experience(&source.access, &source.granted).await.unwrap();
    assert!(frozen.revalidate(&source.store, &source.consumer, &purpose(), &recovered, 50).await.is_err());
}

#[tokio::test]
async fn source_projection_refuses_missing_permission_wrong_source_and_overlap() {
    enum Attack { Recall, WrongSupport, WrongRun, DuplicateInput, UnknownField, WrongWorkspace }
    for attack in [Attack::Recall, Attack::WrongSupport, Attack::WrongRun, Attack::DuplicateInput,
        Attack::UnknownField, Attack::WrongWorkspace] {
        let mut doc = document();
        let grant_purpose = match attack {
            Attack::Recall => SharedExperiencePurposeV1::Recall,
            Attack::WrongSupport | Attack::WrongRun | Attack::DuplicateInput | Attack::UnknownField
                | Attack::WrongWorkspace => purpose(),
        };
        match attack {
            Attack::WrongRun => doc.rows[2].run_snapshot_digest = digest("other-run").into_array(),
            Attack::DuplicateInput => doc.rows[2].input_features_q24 = doc.rows[0].input_features_q24.clone(),
            Attack::Recall | Attack::WrongSupport | Attack::UnknownField | Attack::WrongWorkspace => {}
        }
        let mut content = serde_json::to_string(&doc).unwrap();
        if matches!(attack, Attack::UnknownField) {
            content.insert_str(1, "\"targets_q24\":[1],");
        }
        let mut source = SourceFixture::new(content, grant_purpose).await;
        let fixture = Fixture::new();
        let mut ledger = fixture.writer();
        let support = if matches!(attack, Attack::WrongSupport) { digest("unrelated-source") } else {
            source.granted.source_support_digest().as_str().parse().unwrap()
        };
        collect(&mut ledger, &doc, support, &[0, 1 << 32, 0]);
        let data = freeze(&ledger);
        if matches!(attack, Attack::WrongWorkspace) {
            source.consumer = FederationConsumerAccess::new(receiver_id(), Sha256Digest::for_bytes(b"other-workspace"));
        }
        assert!(freeze_shared_dense_source_v1(&source.store, &source.consumer, source.granted.policy_id(),
            &purpose(), &ledger, &data, 50).await.is_err());
    }
}
