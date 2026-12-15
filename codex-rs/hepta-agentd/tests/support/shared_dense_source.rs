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

pub(super) use super::ledger_support::Fixture;
use super::ledger_support::decision;
use super::ledger_support::digest;
use super::ledger_support::id;
use super::ledger_support::outcome;
use super::ledger_support::sign;

pub(super) const Q: i64 = 1 << 24;

pub(super) fn receiver_id() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000032").unwrap()
}

pub(super) fn purpose() -> SharedExperiencePurposeV1 {
    SharedExperiencePurposeV1::Replay {
        parameter_scope: "domain.dense".into(),
        artifact_consumer: receiver_id(),
    }
}

pub(super) fn document() -> SharedDenseSourceDocumentV1 {
    SharedDenseSourceDocumentV1 {
        profile: SHARED_DENSE_SOURCE_PROFILE_V1.into(),
        input_origin: SharedDenseInputOriginV1::AuthorizedSourceAssertion,
        cell_id: "cell".into(),
        encoder_digest: digest("encoder").into_array(),
        objective_digest: digest("objective").into_array(),
        unit_profile_digest: digest("reward-units").into_array(),
        action_ids: vec!["abstain".into(), "read".into()],
        rows: [-Q, Q, -Q / 2]
            .into_iter()
            .enumerate()
            .map(|(i, x)| SharedDenseSourceRowV1 {
                episode_id: format!("dense-{i}.episode"),
                run_snapshot_digest: digest("run-snapshot").into_array(),
                role: if i == 2 {
                    SharedDenseRowRoleV1::Retention
                } else {
                    SharedDenseRowRoleV1::Training
                },
                input_features_q24: vec![x],
            })
            .collect(),
    }
}

pub(super) struct SourceFixture {
    _temp: tempfile::TempDir,
    pub(super) store: Arc<CognitiveStore>,
    pub(super) access: CognitiveAccess,
    pub(super) consumer: FederationConsumerAccess,
    pub(super) granted: SharedExperienceUseV1,
}

impl SourceFixture {
    pub(super) async fn new(content: String, grant_purpose: SharedExperiencePurposeV1) -> Self {
        let temp = tempfile::tempdir().unwrap();
        let fleet_root = temp.path().join("fleet");
        #[cfg(windows)]
        let _fleet_directory = codex_utils_path::open_private_state_directory(&fleet_root)
            .expect("private fleet root");
        #[cfg(not(windows))]
        std::fs::create_dir(&fleet_root).expect("fleet root");
        let fleet = HeptaFleetRoot::parse(fleet_root.canonicalize().expect("canonical fleet root"))
            .unwrap()
            .layout();
        let owner = AgentId::parse("00000000-0000-4000-8000-000000000031").unwrap();
        let store = Arc::new(CognitiveStore::open(&fleet.agent(&owner)).await.unwrap());
        let access = CognitiveAccess::agent_private(owner);
        let consumer = FederationConsumerAccess::new(
            receiver_id(),
            Sha256Digest::for_bytes(b"dense-workspace"),
        );
        let citation = store
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: "dense.source.assertion".into(),
                    content: content.as_bytes().to_vec(),
                    observed_at_unix_seconds: 100,
                },
            )
            .await
            .unwrap();
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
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
                },
            )
            .await
            .unwrap();
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_secs() as i64;
        let granted = store
            .grant_shared_experience(
                &access,
                &SharedExperienceGrantV1 {
                    memory_id: memory.id.memory_id,
                    memory_revision: memory.id.revision,
                    consumer: consumer.clone(),
                    purpose: grant_purpose,
                    expires_at_unix_seconds: now + 3600,
                },
                /*expected_revision*/ 0,
            )
            .await
            .unwrap();
        Self {
            _temp: temp,
            store,
            access,
            consumer,
            granted,
        }
    }
}

pub(super) fn collect(
    owner: &mut LedgerWriter,
    doc: &SharedDenseSourceDocumentV1,
    support: Digest32,
    values: &[i64],
) {
    for (index, row) in doc.rows.iter().enumerate() {
        let mut request = decision();
        request.record_id = id(&format!("dense-{index}.decision"));
        request.episode_id = id(&row.episode_id);
        request.selected_candidate_id = id(if row.input_features_q24[0] > 0 {
            "read"
        } else {
            "abstain"
        });
        request.support_digest = support;
        let signed = sign(
            owner.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&request).unwrap(),
        );
        let head = owner.witness_frontier().unwrap().anchor.chain_digest;
        let receipt = owner
            .append_decision(head, request, &signed, /*now*/ 50)
            .unwrap();
        let mut observed = outcome(
            &format!("dense-{index}.outcome-record"),
            &format!("dense-{index}.outcome"),
            /*predecessor*/ None,
            values[index],
        );
        observed.episode_id = id(&row.episode_id);
        let signed = sign(
            owner.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&observed),
        );
        owner
            .append_outcome(receipt.chain_digest, observed, &signed, /*now*/ 50)
            .unwrap();
    }
}

pub(super) fn freeze(owner: &LedgerWriter) -> DatasetSnapshotReceiptV3 {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("dense.snapshot"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-active-owner-episodes"),
    };
    let payload = dataset_freeze_signing_payload_v2(&owner.snapshot().unwrap(), &plan).unwrap();
    let signed = sign(
        owner.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    owner.freeze_dataset(plan, &signed, /*now*/ 50).unwrap()
}
