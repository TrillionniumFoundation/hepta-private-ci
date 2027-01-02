//! Qualification-only credentials. Reuses native owner fixtures from commit
//! 0a8153d938270adf6b1c07f272894ce1cae32fd2, with explicit ms/us owner domains.
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalCandidateV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("qualification ID")
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) struct Signing {
    pub now: u64,
    pub verifier: Arc<LearningEvidenceVerifierV1>,
    pub principals: Vec<AuthenticatedPrincipalV1>,
    keys: [SigningKey; 4],
    unit: u64,
    activated: ActivatedLearningTrustV1,
}

impl Signing {
    pub fn sign(&self, role: LearningEvidenceRoleV1, payload: &[u8]) -> SignedLearningEvidenceV1 {
        self.sign_until(role, payload, self.now + 300_000 * self.unit)
    }

    pub fn sign_until(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            LearningEvidenceRoleV1::Selector => 3,
            _ => panic!("unsupported test role"),
        };
        let principal = &self.principals[index];
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!("native-evidence-{role:?}")),
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at: self.now - 50 * self.unit,
            expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

pub(super) fn open_directory(path: &Path) -> File {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(path)
            .expect("directory")
    }
    #[cfg(not(windows))]
    {
        File::open(path).expect("directory")
    }
}

pub(super) fn learning(
    path: &Path,
    now: u64,
    unit: u64,
    objective_digest: Digest32,
) -> (Arc<IntuitionPolicyLearningSink>, Signing) {
    std::fs::create_dir(path).expect("ledger directory");
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[22; 32]),
        SigningKey::from_bytes(&[33; 32]),
        SigningKey::from_bytes(&[44; 32]),
    ];
    let names = ["generator", "observer", "evaluator", "selector"];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Observer,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::Selector,
    ];
    let principals: Vec<_> = names
        .iter()
        .zip(&keys)
        .map(|(name, key)| AuthenticatedPrincipalV1 {
            principal_id: id(name),
            credential_chain_digest: digest(&format!("{name}-credential")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("native-scope"),
            authority_epoch: 7,
            authenticated_at: now - 1_000 * unit,
            expires_at: now + 600_000 * unit,
        })
        .collect();
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("native-scope"),
        objective_digest,
        authority_epoch: 7,
        signers: principals
            .iter()
            .zip(&keys)
            .zip(roles)
            .map(|((principal, key), role)| TrustedLearningSignerV1 {
                principal: principal.clone(),
                controller_id: id(&format!("{}-controller", principal.principal_id.as_str())),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![role],
                revoked_at: None,
            })
            .collect(),
    };
    let root_key = SigningKey::from_bytes(&[99; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("native-learning-root"),
        scope_digest: digest("native-scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 10_000 * unit,
        expires_at: now + 1_200_000 * unit,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("native-learning-distribution"),
            generation: 1,
            effective_at: now - 500 * unit,
            trust,
        },
        root_id: root.root_id.clone(),
        issued_at: now - 600 * unit,
        expires_at: now + 600_000 * unit,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&distribution.signing_bytes().expect("distribution"))
        .to_bytes();
    let activated = activate_learning_trust(&root, distribution, /*previous*/ None, now)
        .expect("activated trust");
    let verifier = Arc::new(activated.verifier().clone());
    let create = |name: &str| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("owned file")
    };
    let binding = digest("native-ledger-binding");
    let ledger =
        DurableLedger::create(create("ledger"), binding, /*max_records*/ 64).expect("ledger");
    let writable = LedgerWitnessStore::create(create("witness"), binding).expect("witness");
    let witness = writable;
    let parent = open_directory(path);
    let writer = LedgerWriter::from_durable(ledger, witness, activated.clone(), &parent, &parent)
        .expect("sole writer");
    (
        Arc::new(IntuitionPolicyLearningSink::new(writer)),
        Signing {
            now,
            verifier,
            principals,
            keys,
            unit,
            activated,
        },
    )
}

/// Read durable bytes only after the sole owner has closed its original locks.
/// Recover from the exact acknowledged frontier and retained activated trust;
/// this test helper neither creates replacement history nor signs a new grant.
pub(super) fn close_read_recover(
    learning: Arc<IntuitionPolicyLearningSink>,
    path: &Path,
    signing: &Signing,
) -> (Arc<IntuitionPolicyLearningSink>, [Vec<u8>; 2]) {
    let (records, frontier) = learning
        .with_writer(|writer| {
            (
                writer
                    .snapshot()
                    .expect("before close snapshot")
                    .records()
                    .to_vec(),
                writer.witness_frontier().expect("before close witness"),
            )
        })
        .expect("sole owner");
    assert_eq!(
        Arc::strong_count(&learning),
        1,
        "close the actual sole owner"
    );
    drop(learning);
    let bytes = [
        std::fs::read(path.join("ledger")).expect("closed ledger bytes"),
        std::fs::read(path.join("witness")).expect("closed witness bytes"),
    ];
    let open = |name: &str| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("original existing file")
    };
    let binding = digest("native-ledger-binding");
    let witness =
        LedgerWitnessStore::recover(open("witness"), binding).expect("original witness recovery");
    assert_eq!(witness.frontier().expect("recovered witness"), frontier);
    let ledger = DurableLedger::recover(
        open("ledger"),
        binding,
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(frontier.anchor),
    )
    .expect("original acknowledged ledger recovery");
    let parent = open_directory(path);
    let writer =
        LedgerWriter::from_durable(ledger, witness, signing.activated.clone(), &parent, &parent)
            .expect("one recovered writer with original trust");
    assert_eq!(
        writer.snapshot().expect("recovered snapshot").records(),
        records.as_slice()
    );
    assert_eq!(
        writer.witness_frontier().expect("recovered writer witness"),
        frontier
    );
    (Arc::new(IntuitionPolicyLearningSink::new(writer)), bytes)
}

impl Signing {
    pub fn sign_at(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
        issued_at: u64,
    ) -> SignedLearningEvidenceV1 {
        let mut evidence = self.sign(role, payload);
        evidence.issued_at = issued_at;
        let index = match role {
            LearningEvidenceRoleV1::Generator => 0,
            LearningEvidenceRoleV1::Observer => 1,
            LearningEvidenceRoleV1::Evaluator => 2,
            LearningEvidenceRoleV1::Selector => 3,
            _ => panic!("unsupported qualification role"),
        };
        evidence.signature = self.keys[index].sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

pub(super) fn artifact_owner(path: &Path, now: u64) -> LearningArtifactOwnerService {
    std::fs::create_dir(path).expect("artifact directory");
    let key = SigningKey::from_bytes(&[9; 32]);
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("native-dataset-authority"),
        registry_id: id("native-withdrawals"),
        scope_id: id("native-scope"),
    });
    let scope = withdrawals.scope_digest().expect("withdrawal scope");
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("native-artifact-authority"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 1,
        valid_from: now - 1_000,
        expires_at: now + 600_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("native-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(/*value*/ 1).expect("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let mut writer_lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("native-writer-lease"),
        producer_id: id("generator"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("native-artifact-authority"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 600_000,
        signature: [0; 64],
    };
    writer_lease.signature = key.sign(&writer_lease.signing_bytes()).to_bytes();
    LearningArtifactOwnerService::open(LearningArtifactOwnerServiceConfigV1 {
        root: path.to_path_buf(),
        trust,
        writer_lease,
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("native-artifact-binding"),
        now,
    })
    .expect("artifact owner")
}

pub(super) fn decision(
    name: &str,
    context: &super::fixture::ObservationContext,
) -> ProductionDecisionV2 {
    let candidates = vec![context.read_action.clone(), id("abstain")];
    ProductionDecisionV2 {
        record_id: id(&format!("{name}.decision")),
        episode_id: id(&format!("{name}.episode")),
        run_snapshot_digest: context.run_snapshot_digest,
        objective_digest: context.objective_digest,
        policy_digest: digest("native-policy"),
        candidate_ids: candidates.clone(),
        selected_candidate_id: context.read_action.clone(),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id(&format!("{name}.candidate-set")),
            state_digest: digest("native-state"),
            generator_id: id("generator"),
            generator_code_digest: digest("native-generator-code"),
            grammar_digest: digest("native-grammar"),
            hard_filter_digest: digest("native-hard-filter"),
            truncation_digest: digest("native-truncation"),
            candidates_digest: candidate_ids_digest_v2(&candidates),
            candidate_count: 2,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&candidates),
            complete_for_generator: true,
        },
        support_digest: digest("original-production-support"),
    }
}
// Independent fixture head authority computes the declared genesis projection.
// The real service must verify this request against its own durable registry.
pub(super) fn publication_request(
    candidate: &SharedTerminalCandidateV1,
    now: u64,
) -> artifacts::LearningArtifactPublishRequestV1 {
    let artifact = candidate.artifact();
    let payload = encode_tabular_payload_v1(artifact).expect("payload");
    let withdrawals =
        artifacts::DatasetWithdrawalRegistry::new_scoped(artifacts::DatasetWithdrawalScopeV1 {
            authority_domain_id: id("native-dataset-authority"),
            registry_id: id("native-withdrawals"),
            scope_id: id("native-scope"),
        });
    let registry = artifacts::ArtifactRegistry::new();
    let predecessor = registry.snapshot().head_digest;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        artifacts::LearningArtifactManifestV2 {
            artifact_id: artifact.artifact_id.clone(),
            kind: artifacts::ArtifactKind::Policy,
            generation: artifact.generation,
            provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![artifact.dataset_digest],
            lineage_digests: vec![
                artifact.artifact_digest,
                artifact.sensor_core_digest,
                artifact.training_profile_digest,
                candidate.source_use_digest(),
            ],
            predecessor_ids: Vec::new(),
            rollback_predecessor: None,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("native-test-terminal-code"),
            runtime_tuple_digest: digest("native-test-runtime"),
            device_profile_digest: digest("native-test-host"),
            objective_class_digest: artifact.objective_digest,
            compatibility_digest: artifact.training_profile_digest,
            schema_profile_digest: digest("tabular-payload-v1"),
            normalization_digest: digest("q32-units"),
            producer_id: artifact.producer_id.clone(),
            created_at: now,
            expires_at: now + 120_000,
        },
        now,
    )
    .expect("manifest admission");
    let operation_id = id("native-publish-terminal");
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        &withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("preview");
    let value = &admission.validated_manifest.manifest;
    let mut staged = registry;
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: artifacts::ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: None,
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })
        .expect("independent registry projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().expect("scope"),
        binding: digest("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: Generation::new(/*value*/ 1).expect("generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 120_000,
        },
        signature: [0; 64],
    };
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    artifacts::LearningArtifactPublishRequestV1 {
        operation_id,
        admission,
        payload,
        signed_current_head: head,
        expected_registry_predecessor_head: predecessor,
        now,
    }
}
