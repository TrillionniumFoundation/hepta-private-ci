//! Test keys qualify the relation verifier, not an external user's permission.
#![allow(
    clippy::unwrap_used,
    reason = "integration setup and assertions fail immediately"
)]

use codex_hepta_agentd::DecisionReplayBindingErrorV1;
use codex_hepta_agentd::DecisionReplayBindingV1;
use codex_hepta_agentd::SignedDecisionReplayBindingV1;
use codex_hepta_agentd::decision_replay_binding_payload_v1;
use codex_hepta_agentd::verify_decision_replay_bindings_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

#[allow(dead_code, reason = "reuse existing real ledger and trust fixture")]
#[path = "support/terminal_cell_owner.rs"]
mod support;
use support::Fixture;
use support::decision;
use support::digest;
use support::id;
use support::outcome;
use support::sign;

struct Source {
    _root: tempfile::TempDir,
    store: CognitiveStore,
    owner: CognitiveAccess,
    grant: SharedExperienceGrantV1,
    current: SharedExperienceUseV1,
}

async fn source(owner_id: &str) -> Source {
    source_with_content(owner_id, "qualified observation fixture").await
}

async fn source_with_content(owner_id: &str, content: &str) -> Source {
    source_with_scope(owner_id, content, "terminal.qualification").await
}

async fn source_with_scope(owner_id: &str, content: &str, parameter_scope: &str) -> Source {
    let root = tempfile::tempdir().unwrap();
    let fleet_root = root.path().join("fleet");
    #[cfg(windows)]
    let _fleet_directory = codex_utils_path::open_private_state_directory(&fleet_root).unwrap();
    #[cfg(not(windows))]
    std::fs::create_dir(&fleet_root).unwrap();
    let fleet = HeptaFleetRoot::parse(fleet_root.canonicalize().unwrap())
        .unwrap()
        .layout();
    #[cfg(windows)]
    drop(codex_utils_path::create_private_state_directory(fleet.agents_root()).unwrap());
    let owner_id = AgentId::parse(owner_id).unwrap();
    let store = CognitiveStore::open(&fleet.agent(&owner_id)).await.unwrap();
    let owner = CognitiveAccess::agent_private(owner_id);
    let citation = store
        .append_source(
            &owner,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "binding.qualification.source".into(),
                content: content.as_bytes().to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &owner,
            &MemoryDraft {
                stable_key: "binding.qualification.memory".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: content.into(),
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
    let consumer = AgentId::parse("00000000-0000-4000-8000-000000000022").unwrap();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs() as i64;
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            consumer.clone(),
            Sha256Digest::for_bytes(b"workspace"),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: parameter_scope.into(),
            artifact_consumer: consumer,
        },
        expires_at_unix_seconds: now + 3600,
    };
    let current = store
        .grant_shared_experience(&owner, &grant, /*expected_revision*/ 0)
        .await
        .unwrap();
    Source {
        _root: root,
        store,
        owner,
        grant,
        current,
    }
}

fn freeze(owner: &LedgerWriter, name: &str) -> DatasetSnapshotReceiptV3 {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id(name),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-qualified-episodes"),
    };
    let payload = dataset_freeze_signing_payload_v2(&owner.snapshot().unwrap(), &plan).unwrap();
    let evidence = sign(
        owner.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    owner.freeze_dataset(plan, &evidence, /*now*/ 50).unwrap()
}

struct Experiment {
    _files: Fixture,
    owner: LedgerWriter,
    dataset: DatasetSnapshotReceiptV3,
    records: Vec<LedgerRecord>,
    signed: Vec<SignedDecisionReplayBindingV1>,
}

impl Experiment {
    fn new(source: &SharedExperienceUseV1) -> Self {
        Self::new_with_actions(source, ["read", "read"])
    }

    fn new_with_actions(source: &SharedExperienceUseV1, actions: [&str; 2]) -> Self {
        Self::new_with_candidates(source, actions, &[id("read"), id("abstain")])
    }

    fn new_with_candidates<const N: usize>(
        source: &SharedExperienceUseV1,
        actions: [&str; N],
        candidates: &[StableId],
    ) -> Self {
        let files = Fixture::new();
        let mut owner = files.writer();
        for (index, action) in actions.into_iter().enumerate() {
            let label = match index {
                0 => "first".to_owned(),
                1 => "second".to_owned(),
                2 => "third".to_owned(),
                _ => format!("additional-{index}"),
            };
            let mut request = decision();
            request.record_id = id(&format!("{label}.decision"));
            request.episode_id = id(&format!("{label}.episode"));
            request.selected_candidate_id = id(action);
            request.candidate_ids = candidates.to_vec();
            request.completeness.candidates_digest = candidate_ids_digest_v2(candidates);
            request.completeness.candidate_count = candidates.len().try_into().unwrap();
            request.completeness.canonical_order_digest = candidate_order_digest_v2(candidates);
            let evidence = sign(
                owner.verifier(),
                "generator",
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&request).unwrap(),
            );
            let head = owner.witness_frontier().unwrap().anchor.chain_digest;
            let receipt = owner
                .append_decision(head, request, &evidence, /*now*/ 50)
                .unwrap();
            let mut result = outcome(
                &format!("{label}.result"),
                &format!("{label}.outcome"),
                /*predecessor*/ None,
                /*value*/ 0,
            );
            result.episode_id = id(&format!("{label}.episode"));
            let evidence = sign(
                owner.verifier(),
                "observer",
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&result),
            );
            owner
                .append_outcome(receipt.chain_digest, result, &evidence, /*now*/ 50)
                .unwrap();
        }
        let dataset = freeze(&owner, "frozen.training");
        let records = owner
            .read_dataset_records(&dataset, /*now*/ 50)
            .unwrap()
            .into_iter()
            .cloned()
            .collect::<Vec<_>>();
        let signed = records
            .iter()
            .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
            .map(|record| {
                let binding = DecisionReplayBindingV1::for_decision(
                    source,
                    dataset.snapshot.dataset_digest,
                    record,
                )
                .unwrap();
                let evidence = sign(
                    owner.verifier(),
                    "generator",
                    LearningEvidenceRoleV1::Generator,
                    &decision_replay_binding_payload_v1(&binding).unwrap(),
                );
                SignedDecisionReplayBindingV1 { binding, evidence }
            })
            .collect();
        Self {
            _files: files,
            owner,
            dataset,
            records,
            signed,
        }
    }

    fn verify(
        &self,
        source: &SharedExperienceUseV1,
        signed: &[SignedDecisionReplayBindingV1],
    ) -> Result<Digest32, DecisionReplayBindingErrorV1> {
        verify_decision_replay_bindings_v1(
            source,
            source.consumer(),
            &self.dataset,
            &self.records,
            self.owner.verifier(),
            signed,
            /*now*/ 50,
        )
    }
}

#[tokio::test]
async fn real_owner_relation_preserves_distinct_commitments_and_canonical_order() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    let mut experiment = Experiment::new(&source.current);
    let original = experiment.owner.records().unwrap();
    for signed in &experiment.signed {
        assert_ne!(
            signed.binding.decision_support_digest,
            signed.binding.source_support_digest
        );
    }
    let digest = experiment
        .verify(&source.current, &experiment.signed)
        .unwrap();
    assert!(!digest.is_zero());
    experiment.signed.reverse();
    experiment.records.reverse();
    pretty_assertions::assert_eq!(
        experiment
            .verify(&source.current, &experiment.signed)
            .unwrap(),
        digest
    );
    pretty_assertions::assert_eq!(experiment.owner.records().unwrap(), original);
}

#[tokio::test]
async fn incomplete_duplicate_extra_and_other_dataset_relations_are_rejected() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    let mut experiment = Experiment::new(&source.current);
    assert!(experiment.verify(&source.current, &[]).is_err());
    assert!(
        experiment
            .verify(&source.current, &experiment.signed[..1])
            .is_err()
    );
    let duplicate = vec![experiment.signed[0].clone(), experiment.signed[0].clone()];
    assert!(experiment.verify(&source.current, &duplicate).is_err());
    let mut extra = experiment.signed.clone();
    extra.push(experiment.signed[0].clone());
    assert!(experiment.verify(&source.current, &extra).is_err());
    let mut wrong = experiment.signed.clone();
    wrong[0].binding.decision_record_id = id("unrelated.decision");
    wrong[0].evidence = sign(
        experiment.owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_replay_binding_payload_v1(&wrong[0].binding).unwrap(),
    );
    assert!(experiment.verify(&source.current, &wrong).is_err());
    experiment.dataset = freeze(&experiment.owner, "different.authenticated.dataset");
    assert!(
        experiment
            .verify(&source.current, &experiment.signed)
            .is_err()
    );
}

#[tokio::test]
async fn dataset_records_and_original_decision_support_cannot_be_substituted() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    let mut experiment = Experiment::new(&source.current);
    let mut wrong = experiment.signed.clone();
    wrong[0].binding.decision_support_digest = wrong[0].binding.source_support_digest;
    wrong[0].evidence = sign(
        experiment.owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_replay_binding_payload_v1(&wrong[0].binding).unwrap(),
    );
    assert!(experiment.verify(&source.current, &wrong).is_err());
    let original = experiment.records.clone();
    experiment.records.pop();
    assert!(
        experiment
            .verify(&source.current, &experiment.signed)
            .is_err()
    );
    experiment.records = original;
    experiment.records[0] = experiment.records[1].clone();
    assert!(
        experiment
            .verify(&source.current, &experiment.signed)
            .is_err()
    );
}

#[tokio::test]
async fn actual_replay_revision_scope_consumer_and_owner_are_exact() {
    let mut source = source("00000000-0000-4000-8000-000000000021").await;
    let experiment = Experiment::new(&source.current);
    let wrong_consumer = FederationConsumerAccess::new(
        source.current.consumer().agent_id().clone(),
        Sha256Digest::for_bytes(b"another-workspace"),
    );
    assert!(
        verify_decision_replay_bindings_v1(
            &source.current,
            &wrong_consumer,
            &experiment.dataset,
            &experiment.records,
            experiment.owner.verifier(),
            &experiment.signed,
            /*now*/ 50
        )
        .is_err()
    );
    source.grant.expires_at_unix_seconds -= 10;
    let renewed = source
        .store
        .grant_shared_experience(&source.owner, &source.grant, /*expected_revision*/ 1)
        .await
        .unwrap();
    assert!(
        source
            .store
            .revalidate_shared_experience(&source.current)
            .await
            .is_err()
    );
    assert!(experiment.verify(&renewed, &experiment.signed).is_err());
    let mut other_scope = source.grant.clone();
    other_scope.purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: "other.parameters".into(),
        artifact_consumer: source.current.consumer().agent_id().clone(),
    };
    let other = source
        .store
        .grant_shared_experience(&source.owner, &other_scope, /*expected_revision*/ 0)
        .await
        .unwrap();
    assert!(experiment.verify(&other, &experiment.signed).is_err());
    let mut recall = source.grant.clone();
    recall.purpose = SharedExperiencePurposeV1::Recall;
    let recall = source
        .store
        .grant_shared_experience(&source.owner, &recall, /*expected_revision*/ 0)
        .await
        .unwrap();
    assert!(experiment.verify(&recall, &experiment.signed).is_err());
    let other_owner = self::source("00000000-0000-4000-8000-000000000023").await;
    pretty_assertions::assert_eq!(
        source.current.memory().content_sha256,
        other_owner.current.memory().content_sha256
    );
    assert!(
        experiment
            .verify(&other_owner.current, &experiment.signed)
            .is_err()
    );
    source
        .store
        .revoke_shared_experience(&source.owner, &renewed)
        .await
        .unwrap();
    assert!(
        source
            .store
            .read_shared_experience(renewed.consumer(), renewed.policy_id(), renewed.purpose())
            .await
            .is_err()
    );
}

#[tokio::test]
async fn signatures_roles_and_validity_windows_are_checked_by_existing_verifier() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    let experiment = Experiment::new(&source.current);
    let mut wrong = experiment.signed.clone();
    wrong[0].evidence.signature[0] ^= 1;
    assert!(matches!(
        experiment.verify(&source.current, &wrong),
        Err(DecisionReplayBindingErrorV1::Evidence(
            SignedEvidenceError::InvalidSignature
        ))
    ));
    wrong[0].evidence = sign(
        experiment.owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &decision_replay_binding_payload_v1(&wrong[0].binding).unwrap(),
    );
    assert!(matches!(
        experiment.verify(&source.current, &wrong),
        Err(DecisionReplayBindingErrorV1::Evidence(
            SignedEvidenceError::RoleMismatch
        ))
    ));
    for now in [19, 91] {
        assert!(
            verify_decision_replay_bindings_v1(
                &source.current,
                source.current.consumer(),
                &experiment.dataset,
                &experiment.records,
                experiment.owner.verifier(),
                &experiment.signed,
                now
            )
            .is_err()
        );
    }
}

#[tokio::test]
async fn valid_signatures_cannot_borrow_a_changed_generator_identity() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    let experiment = Experiment::new(&source.current);
    let key = SigningKey::from_bytes(&[1; 32]);
    let base = TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id: id("generator"),
            credential_chain_digest: digest("generator-credential"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("scope"),
            authority_epoch: 7,
            authenticated_at: 10,
            expires_at: 100,
        },
        controller_id: id("generator-controller"),
        verifying_key: key.verifying_key().to_bytes(),
        roles: vec![LearningEvidenceRoleV1::Generator],
        revoked_at: None,
    };
    let mut controller = base.clone();
    controller.controller_id = id("different-controller");
    let mut credential = base.clone();
    credential.principal.credential_chain_digest = digest("different-credential");
    let mut principal = base.clone();
    principal.principal.principal_id = id("different-generator");
    let mut scope = base.clone();
    scope.principal.scope_digest = digest("different-scope");
    let mut epoch = base.clone();
    epoch.principal.authority_epoch += 1;
    let rotated_key = SigningKey::from_bytes(&[27; 32]);
    let mut changed_key = base.clone();
    changed_key.verifying_key = rotated_key.verifying_key().to_bytes();
    changed_key.principal.signing_key_digest = Digest32::of_bytes(&changed_key.verifying_key);
    let mut revoked = base;
    revoked.revoked_at = Some(49);
    for (signer, key) in [
        (controller, key.clone()),
        (credential, key.clone()),
        (principal, key.clone()),
        (scope, key.clone()),
        (epoch, key.clone()),
        (changed_key, rotated_key),
        (revoked, key),
    ] {
        let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: signer.principal.scope_digest,
            objective_digest: digest("objective"),
            authority_epoch: signer.principal.authority_epoch,
            signers: vec![signer.clone()],
        })
        .unwrap();
        let mut signed = experiment.signed.clone();
        for row in &mut signed {
            row.evidence.principal_id = signer.principal.principal_id.clone();
            row.evidence.trust_digest = verifier.trust_digest();
            row.evidence.scope_digest = verifier.scope_digest();
            row.evidence.authority_epoch = verifier.authority_epoch();
            row.evidence.signature = key.sign(&row.evidence.signing_bytes()).to_bytes();
            if signer.revoked_at.is_none() {
                verifier
                    .verify(
                        LearningEvidenceRoleV1::Generator,
                        &row.evidence,
                        &decision_replay_binding_payload_v1(&row.binding).unwrap(),
                        /*now*/ 50,
                    )
                    .unwrap();
            }
        }
        assert!(
            verify_decision_replay_bindings_v1(
                &source.current,
                source.current.consumer(),
                &experiment.dataset,
                &experiment.records,
                &verifier,
                &signed,
                /*now*/ 50
            )
            .is_err()
        );
    }
}

#[path = "support/decision_replay_training.rs"]
mod training;

#[tokio::test]
async fn current_memory_replay_does_not_turn_a_reservation_into_a_decision() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    source
        .store
        .revalidate_shared_experience(&source.current)
        .await
        .unwrap();
    // The pure ledger accepts structural facts, not authenticated production
    // admission. Even this valid original-chain fact cannot obtain a Decision
    // relation from a real, currently authorized Memory Replay read.
    let row = AuthenticatedInputReservationRecordV1 {
        record_id: id("reserved.input"),
        episode_id: id("reserved.run"),
        context: InputReservationContextV1 {
            ledger_binding: digest("original-ledger"),
            predecessor_chain_digest: Digest32::ZERO,
            run_start_owner: id("original-host"),
            run_start_sequence: 1,
            run_start_record_digest: digest("run-record"),
            run_start_chain_digest: digest("run-chain"),
            run_start_authentication_digest: digest("run-auth"),
            capture_scope_digest: digest("capture-scope"),
            capture_sequence: 1,
            capture_record_digest: digest("capture-record"),
            capture_chain_digest: digest("capture-chain"),
            request_bytes: 32,
            request_digest: digest("actual-request"),
            run_context_bytes: 64,
            run_context_digest: digest("actual-context"),
            run_snapshot_digest: digest("snapshot"),
            objective_digest: digest("objective"),
            policy_digest: digest("policy"),
            input_profile_digest: digest("hepta.agentd.durable-invocation-input.v1"),
            budget_digest: digest("complete-budget"),
            lifecycle_fence_digest: digest("fence"),
            authority_epoch: 1,
            lifecycle_generation: 1,
        },
        generator_id: id("generator"),
        generator_controller_id: id("controller"),
        generator_credential_chain_digest: digest("credential"),
        generator_signing_key_digest: digest("key"),
        generator_scope_digest: digest("scope"),
        generator_authority_epoch: 1,
        trust_distribution_digest: digest("distribution"),
        trust_generation: 1,
        authentication_digest: digest("asserted-evidence"),
    };
    let mut core = LearningLedger::new();
    core.append(LedgerEvent::AuthenticatedInputReservationV1(row))
        .unwrap();
    let original = core.snapshot();
    assert!(matches!(
        DecisionReplayBindingV1::for_decision(
            &source.current,
            digest("dataset"),
            &original.records()[0]
        ),
        Err(DecisionReplayBindingErrorV1::Binding(
            "authenticated Decision"
        ))
    ));
    pretty_assertions::assert_eq!(core.snapshot(), original);
    source
        .store
        .revalidate_shared_experience(&source.current)
        .await
        .unwrap();
}

#[path = "support/shared_ridge_replay.rs"]
mod ridge_training;

#[path = "support/shared_ridge_restore.rs"]
mod shared_ridge_restore;
#[path = "support/shared_ridge_circuit.rs"]
mod ridge_circuit;
