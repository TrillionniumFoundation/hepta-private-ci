//! Research bytes are real retained outputs; every owner identity here is test-only.
use std::fs::File;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use crate::*;

pub(super) const EM: &str = include_str!("../tests/fixtures/hcsn_v2/em.vector");
pub(super) const EDIT: &str = include_str!("../tests/fixtures/hcsn_v2/edit.vector");
pub(super) const SHD: &str = include_str!("../tests/fixtures/hcsn_v2/shd.vector");

pub(super) fn field<'a>(record: &'a str, key: &str) -> &'a str {
    record
        .lines()
        .find_map(|line| line.strip_prefix(key)?.strip_prefix('='))
        .fixture("research vector field")
}

pub(super) fn hex(value: &str) -> Vec<u8> {
    value
        .as_bytes()
        .chunks_exact(2)
        .map(|chunk| {
            u8::from_str_radix(std::str::from_utf8(chunk).fixture("hex ASCII"), 16)
                .fixture("hex byte")
        })
        .collect()
}

pub(super) fn numbers(record: &str, key: &str) -> Vec<f64> {
    field(record, key)
        .split(',')
        .map(|part| part.parse().fixture("number"))
        .collect()
}

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).fixture("test id")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn binding(record: &str) -> HcsnLearningBindingV2 {
    let hash = |key| {
        field(record, key)
            .parse::<Digest32>()
            .fixture("research digest")
    };
    let (rule, family) = match field(record, "rule") {
        "0" => (
            HcsnLearningRuleV2::StoppedPathExpectationMaximization,
            HcsnParameterFamilyV2::FixedFirstPassageDrift,
        ),
        "1" => (
            HcsnLearningRuleV2::ProtectedMinimaxEdit,
            HcsnParameterFamilyV2::ProtectedLinearReadout,
        ),
        other => panic!("unknown fixture rule {other}"),
    };
    HcsnLearningBindingV2 {
        operation_id: id(field(record, "operation_id")),
        request_digest: hash("request_digest"),
        training_code_digest: hash("training_code_digest"),
        runtime_tuple_digest: hash("runtime_tuple_digest"),
        graph_digest: hash("graph_digest"),
        time_profile_digest: hash("time_profile_digest"),
        base_checkpoint_digest: hash("base_checkpoint_digest"),
        dataset_digest: hash("dataset_digest"),
        objective_class_digest: hash("objective_class_digest"),
        parameter_contract: HcsnParameterContractV2 {
            family,
            input_width: field(record, "input_width").parse().fixture("input width"),
            output_width: field(record, "output_width")
                .parse()
                .fixture("output width"),
            feature_digest: hash("feature_digest"),
            dynamics_digest: hash("dynamics_digest"),
            normalization_digest: hash("normalization_digest"),
        },
        rule,
        target_generation: Generation::new(/*value*/ 1).fixture("generation"),
        requested_updates: field(record, "updates").parse().fixture("updates"),
    }
}

pub(super) struct Fixture {
    pub root: TempDir,
    pub config: LearningArtifactOwnerServiceConfigV1,
    pub binding: HcsnLearningBindingV2,
    pub outcome: HcsnLearningOutcomeV2,
    pub request: LearningArtifactPublishRequestV1,
    pub solver: Vec<u8>,
    pub evaluation: Vec<u8>,
    pub cost: Vec<u8>,
}

impl Fixture {
    pub fn new(record: &str) -> Self {
        let root = artifact_test_dir();
        let binding = binding(record);
        let outcome =
            decode_hcsn_handoff_v2(&hex(field(record, "handoff"))).fixture("research handoff");
        let payload = hex(field(record, "payload"));
        let scope = DatasetWithdrawalScopeV1 {
            authority_domain_id: id("synthetic-test-authority"),
            registry_id: id("test-withdrawals"),
            scope_id: id("test-scope"),
        };
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope.clone());
        let key = SigningKey::from_bytes(&[31; 32]);
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("synthetic-test-signer"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 1000,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("test-artifacts"),
            withdrawal_scope_digest: scope.digest(),
            minimum_registry_generation: binding.target_generation,
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("synthetic-test-lease"),
            producer_id: id("synthetic-test-producer"),
            registry_id: id("test-artifacts"),
            withdrawal_scope_digest: scope.digest(),
            signer_id: id("synthetic-test-signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: 1,
            expires_at: 1000,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        let manifest = LearningArtifactManifestV2 {
            artifact_id: id("hcsn-v2-test-parameters"),
            kind: ArtifactKind::Parameters,
            generation: binding.target_generation,
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![binding.dataset_digest],
            lineage_digests: vec![
                binding.request_digest,
                binding.graph_digest,
                binding.time_profile_digest,
                binding.base_checkpoint_digest,
                binding.parameter_contract.feature_digest,
                binding.parameter_contract.dynamics_digest,
                binding.digest(),
                outcome.solver_trace_digest,
                outcome.evaluation_digest,
                outcome.receipt_digest,
                Digest32::of_bytes(&encode_hcsn_handoff_v2(&outcome)),
            ],
            predecessor_ids: Vec::new(),
            rollback_predecessor: None,
            bytes_digest: outcome.candidate_digest,
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: binding.training_code_digest,
            runtime_tuple_digest: binding.runtime_tuple_digest,
            device_profile_digest: digest("test-cpu-f64"),
            objective_class_digest: binding.objective_class_digest,
            compatibility_digest: binding.parameter_contract.digest(),
            schema_profile_digest: HcsnParameterContractV2::schema_digest(),
            normalization_digest: binding.parameter_contract.normalization_digest,
            producer_id: id("synthetic-test-producer"),
            created_at: 1,
            expires_at: 1000,
        };
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest,
            10,
        )
        .fixture("test source admission");
        let host = LearningArtifactOwnerHost::open(root.path(), trust.clone(), lease.clone(), 10)
            .fixture("preview owner");
        let mut registry = ArtifactRegistry::new();
        let transaction = ArtifactPublicationTransactionV1::begin(
            binding.operation_id.clone(),
            admission.clone(),
            &withdrawals,
            &registry,
            Digest32::ZERO,
            10,
        )
        .fixture("preview transaction");
        host.stage_compatibility_registration(&transaction, &mut registry, 10)
            .fixture("preview registry");
        drop(host);
        let mut signed = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: scope.digest(),
            binding: digest("test-storage"),
            witness: RegistryHeadWitnessV1 {
                registry_id: id("test-artifacts"),
                generation: binding.target_generation,
                head_digest: registry.snapshot().head_digest,
                predecessor_head_digest: Digest32::ZERO,
                authority_epoch: 1,
                signer_id: id("synthetic-test-signer"),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                issued_at: 10,
                expires_at: 1000,
            },
            signature: [0; 64],
        };
        signed.signature = key.sign(&signed.signing_bytes()).to_bytes();
        let request = LearningArtifactPublishRequestV1 {
            operation_id: binding.operation_id.clone(),
            admission,
            payload,
            signed_current_head: signed,
            expected_registry_predecessor_head: Digest32::ZERO,
            now: 10,
        };
        let config = LearningArtifactOwnerServiceConfigV1 {
            root: root.path().to_path_buf(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("test-storage"),
            now: 10,
        };
        Self {
            root,
            config,
            binding,
            outcome,
            request,
            solver: hex(field(record, "solver_hex")),
            evaluation: hex(field(record, "evaluation_hex")),
            cost: hex(field(record, "cost_hex")),
        }
    }

    pub fn prepare(&self) -> Result<PreparedHcsnPublicationV2, HcsnCandidateErrorV2> {
        prepare_hcsn_publication_v2(
            &self.binding,
            &encode_hcsn_handoff_v2(&self.outcome),
            HcsnLearningEvidenceV2 {
                solver_trace: &self.solver,
                evaluation: &self.evaluation,
                cost_receipt: &self.cost,
            },
            self.request.clone(),
        )
    }

    pub fn publish(&self) -> LearningArtifactOwnerService {
        let mut owner = LearningArtifactOwnerService::open(self.config.clone()).fixture("owner");
        let prepared = self.prepare().fixture("v2 prepare");
        let first = prepared.clone().publish(&mut owner).fixture("publish");
        assert_eq!(
            first,
            prepared.publish(&mut owner).fixture("idempotent retry")
        );
        assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(
            owner.registry().state(&id("hcsn-v2-test-parameters")),
            Some(ArtifactState::Candidate)
        );
        owner
    }

    pub fn load(
        &self,
        owner: &LearningArtifactOwnerService,
    ) -> Result<PublishedHcsnParametersV2, HcsnParameterConsumerErrorV2> {
        let snapshot = self.root.path().join("consumer-snapshot");
        let payload = self.root.path().join("consumer-payload");
        if !snapshot.exists() {
            write_registry_snapshot(
                CreateOnlyArtifactFile::create(&snapshot).fixture("create snapshot"),
                owner.registry(),
                owner
                    .current_registry_view(10)
                    .fixture("current view")
                    .receipt()
                    .binding,
            )
            .fixture("snapshot");
            write_candidate_payload(
                CreateOnlyArtifactFile::create(&payload).fixture("create payload"),
                owner.registry(),
                &id("hcsn-v2-test-parameters"),
                &self.request.payload,
            )
            .fixture("payload");
        }
        load_hcsn_parameters_v2(
            owner,
            self.binding.clone(),
            self.request.admission.validated_manifest.manifest.clone(),
            File::open(snapshot).fixture("open snapshot"),
            File::open(payload).fixture("open payload"),
            10,
        )
    }

    pub fn withdraw(&self, owner: &mut LearningArtifactOwnerService) {
        let mut withdrawals = self.config.withdrawal_registry.clone();
        withdrawals
            .append(DatasetWithdrawalNoticeV1 {
                notice_id: id("withdraw-v2-test-source"),
                dataset_digest: self.binding.dataset_digest,
                source_tombstone_digest: digest("test-tombstone"),
                authority_id: id("synthetic-test-authority"),
                credential_chain_digest: digest("test-chain"),
                signing_key_digest: digest("test-notice-key"),
                authority_epoch: 1,
                issued_at: 10,
            })
            .fixture("test withdrawal");
        owner
            .install_withdrawal_frontier(withdrawals)
            .fixture("install current withdrawal");
    }
}
