use super::*;
use crate::test_support::FixtureValue;
use crate::*;
use codex_hepta_types::AuthorityPosture;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

const WORKER_RECEIPT: &[u8] = b"synthetic boundary fixture with full cost receipt";
const SOLVER_RECORD: &[u8] = b"local JVP/VJP LSQR trace fixture";
const LINEAR_CHECK: &[u8] = b"independent primal and metric dual fixture";
const FORWARD_CHECK: &[u8] = b"independent deployed nonlinear forward fixture";
static NEXT: AtomicU64 = AtomicU64::new(1);

fn id(text: &str) -> StableId {
    StableId::new(text).fixture("id")
}

fn digest(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}

fn generation() -> Generation {
    Generation::new(/*value*/ 1).fixture("generation")
}

fn handoff(outcome: &PftBoundaryOutcomeV1) -> Vec<u8> {
    let b = &outcome.binding;
    let mut bytes = HANDOFF_MAGIC.to_vec();
    bytes.push(match outcome.terminal {
        PftBoundaryTerminalV1::Converged => 0,
        PftBoundaryTerminalV1::LinearSolveRejected => 1,
        PftBoundaryTerminalV1::OuterBudgetExhausted => 2,
    });
    for value in [
        Digest32::of_bytes(b.operation_id.as_str().as_bytes()),
        b.request_digest,
        b.training_code_digest,
        b.runtime_tuple_digest,
        b.graph_digest,
        b.variable_metric_digest,
        b.residual_metric_digest,
        b.variable_layout_digest,
        b.batch_measure_digest,
        b.base_checkpoint_digest,
        b.dataset_digest,
        b.boundary_digest,
        outcome.candidate_digest,
        outcome.solver_trace_digest,
        outcome.linear_check_digest,
        outcome.forward_check_digest,
        outcome.receipt_digest,
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    for value in [
        b.target_generation.get(),
        b.outer_step_budget,
        u64::from(b.logical_owners),
        b.trainable_parameters,
        outcome.accepted_outer_steps,
        outcome.attempted_linear_solves,
        u64::from(outcome.participating_owners),
        outcome.accounted_parameters,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes
}

fn evidence() -> PftBoundaryEvidenceV1<'static> {
    PftBoundaryEvidenceV1 {
        solver_record: SOLVER_RECORD,
        linear_check: LINEAR_CHECK,
        forward_check: FORWARD_CHECK,
        worker_receipt: WORKER_RECEIPT,
    }
}

#[test]
fn boundary_candidate_uses_fenced_owner_retries_and_reopens() {
    let fixture = Fixture::new();
    let prepared = fixture.prepare().fixture("checked boundary handoff");
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let receipt = prepared.clone().publish(&mut owner).fixture("publish");
    assert_eq!(prepared.publish(&mut owner).fixture("retry"), receipt);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        owner.registry().state(&id("pft-boundary-candidate")),
        Some(ArtifactState::Candidate)
    );
    drop(owner);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    let reopened = LearningArtifactOwnerService::open(config).fixture("reopen");
    assert_eq!(
        reopened.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
    assert_eq!(reopened.recovery_required(), None);
}

#[test]
fn failed_or_incomplete_coupled_solves_are_not_complete_candidates() {
    let mut fixture = Fixture::new();
    let good = fixture.outcome.clone();
    for case in 0..6 {
        fixture.outcome = good.clone();
        match case {
            0 => fixture.outcome.terminal = PftBoundaryTerminalV1::LinearSolveRejected,
            1 => fixture.outcome.terminal = PftBoundaryTerminalV1::OuterBudgetExhausted,
            2 => fixture.outcome.participating_owners = 1,
            3 => fixture.outcome.accounted_parameters = 39,
            4 => fixture.outcome.accepted_outer_steps = 3,
            5 => fixture.outcome.attempted_linear_solves = 3,
            _ => unreachable!(),
        }
        assert_eq!(
            fixture.prepare().err(),
            Some(PftBoundaryCandidateErrorV1::IncompleteSolve)
        );
    }
}

#[test]
fn metric_layout_measure_and_boundary_cannot_be_rebound() {
    let mut fixture = Fixture::new();
    let good = fixture.outcome.clone();
    for case in 0..4 {
        fixture.outcome = good.clone();
        match case {
            0 => fixture.outcome.binding.variable_metric_digest = digest("different-units"),
            1 => fixture.outcome.binding.variable_layout_digest = digest("different-layout"),
            2 => fixture.outcome.binding.batch_measure_digest = digest("duplicated-samples"),
            3 => fixture.outcome.binding.boundary_digest = digest("different-target"),
            _ => unreachable!(),
        }
        assert_eq!(
            fixture.prepare().err(),
            Some(PftBoundaryCandidateErrorV1::RequestMismatch)
        );
    }
}

#[test]
fn all_four_evidence_records_and_candidate_bytes_are_bound() {
    let mut fixture = Fixture::new();
    for case in 0..4 {
        let mut records = evidence();
        match case {
            0 => records.solver_record = b"changed solver trace",
            1 => records.linear_check = b"changed primal or metric dual check",
            2 => records.forward_check = b"changed deployed forward",
            3 => records.worker_receipt = b"changed cost receipt",
            _ => unreachable!(),
        }
        assert_eq!(
            prepare_pft_boundary_publication_v1(
                &fixture.binding,
                &handoff(&fixture.outcome),
                records,
                fixture.request.clone()
            )
            .err(),
            Some(PftBoundaryCandidateErrorV1::EvidenceMismatch)
        );
    }
    fixture.request.payload.push(0);
    assert_eq!(
        fixture.prepare().err(),
        Some(PftBoundaryCandidateErrorV1::PayloadMismatch)
    );
}

#[test]
fn handoff_rejects_bp_schema_trailing_data_unknown_status_and_wrong_operation() {
    let fixture = Fixture::new();
    let bytes = handoff(&fixture.outcome);
    assert_eq!(
        decode_pft_boundary_handoff_v1(&fixture.binding.operation_id, &bytes).fixture("decode"),
        fixture.outcome
    );
    let mut extra = bytes.clone();
    extra.push(0);
    let mut unknown = bytes.clone();
    unknown[HANDOFF_MAGIC.len()] = 9;
    let mut bp = bytes.clone();
    bp[..8].copy_from_slice(b"hepta.hc");
    for invalid in [extra, unknown, bp] {
        assert_eq!(
            decode_pft_boundary_handoff_v1(&fixture.binding.operation_id, &invalid).err(),
            Some(PftBoundaryCandidateErrorV1::InvalidHandoff)
        );
    }
    assert_eq!(
        decode_pft_boundary_handoff_v1(&id("another-operation"), &bytes).err(),
        Some(PftBoundaryCandidateErrorV1::RequestMismatch)
    );
}

#[test]
fn publication_still_requires_owner_authority_and_current_dataset_frontier() {
    let fixture = Fixture::new();
    let prepared = fixture.prepare().fixture("prepare");
    let mut config = fixture.config.clone();
    config.trust.writer_signers[0].revoked_at = Some(5);
    assert!(LearningArtifactOwnerService::open(config).is_err());
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let mut request = fixture.request.clone();
    request.signed_current_head.signature[0] ^= 1;
    let invalid = prepare_pft_boundary_publication_v1(
        &fixture.binding,
        &handoff(&fixture.outcome),
        evidence(),
        request,
    )
    .fixture("content checks do not replace signatures");
    assert!(invalid.publish(&mut owner).is_err());
    assert!(prepared.publish(&mut owner).is_ok());
    drop(owner);

    let fixture = Fixture::new();
    let prepared = fixture.prepare().fixture("prepare before withdrawal");
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).fixture("owner");
    let mut withdrawals = fixture.config.withdrawal_registry.clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("withdraw-after-training"),
            dataset_digest: fixture.binding.dataset_digest,
            source_tombstone_digest: digest("tombstone"),
            authority_id: id("test-authority"),
            credential_chain_digest: digest("credentials"),
            signing_key_digest: digest("notice-key"),
            authority_epoch: 1,
            issued_at: 10,
        })
        .fixture("withdraw dataset");
    owner
        .install_withdrawal_frontier(withdrawals)
        .fixture("new frontier");
    assert!(prepared.publish(&mut owner).is_err());
    assert_eq!(owner.registry().state(&id("pft-boundary-candidate")), None);
}

struct Fixture {
    root: PathBuf,
    config: LearningArtifactOwnerServiceConfigV1,
    binding: PftBoundaryBindingV1,
    outcome: PftBoundaryOutcomeV1,
    request: LearningArtifactPublishRequestV1,
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

impl Fixture {
    fn new() -> Self {
        Self::with_payload(|_| (b"synthetic tensor checkpoint".to_vec(), Vec::new()))
    }

    fn with_payload(build: impl FnOnce(&PftBoundaryBindingV1) -> (Vec<u8>, Vec<Digest32>)) -> Self {
        let root = std::env::temp_dir().join(format!(
            "hepta-pft-boundary-publication-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        std::fs::create_dir(&root).fixture("create unique test dir");
        let binding = PftBoundaryBindingV1 {
            operation_id: id("pft-boundary-training-operation"),
            request_digest: digest("admitted-request-with-owner-epochs"),
            training_code_digest: digest("worker-source"),
            runtime_tuple_digest: digest("runtime"),
            graph_digest: digest("two-hx-cells"),
            variable_metric_digest: digest("normalized-hidden-metric"),
            residual_metric_digest: digest("unscaled-residual-metric"),
            variable_layout_digest: digest("parameter-and-unique-hidden-layout"),
            batch_measure_digest: digest("normalized-two-sample-measure"),
            boundary_digest: digest("fixed-input-and-output-boundaries"),
            base_checkpoint_digest: digest("base-checkpoint"),
            dataset_digest: digest("dataset"),
            target_generation: generation(),
            outer_step_budget: 2,
            logical_owners: 2,
            trainable_parameters: 40,
        };
        let (payload, shard_lineage) = build(&binding);
        let outcome = PftBoundaryOutcomeV1 {
            binding: binding.clone(),
            terminal: PftBoundaryTerminalV1::Converged,
            candidate_digest: Digest32::of_bytes(&payload),
            solver_trace_digest: Digest32::of_bytes(SOLVER_RECORD),
            linear_check_digest: Digest32::of_bytes(LINEAR_CHECK),
            forward_check_digest: Digest32::of_bytes(FORWARD_CHECK),
            receipt_digest: Digest32::of_bytes(WORKER_RECEIPT),
            accepted_outer_steps: 2,
            attempted_linear_solves: 2,
            accounted_parameters: 40,
            participating_owners: 2,
        };
        let scope = DatasetWithdrawalScopeV1 {
            authority_domain_id: id("test-authority"),
            registry_id: id("withdrawals"),
            scope_id: id("test-scope"),
        };
        let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope.clone());
        let key = SigningKey::from_bytes(&[19; 32]);
        let signer = TrustedArtifactSignerV1 {
            signer_id: id("test-signer"),
            verifying_key: key.verifying_key().to_bytes(),
            minimum_authority_epoch: 1,
            maximum_authority_epoch: 1,
            valid_from: 1,
            expires_at: 1000,
            revoked_at: None,
        };
        let trust = ArtifactOwnerTrustV1 {
            registry_id: id("artifacts"),
            withdrawal_scope_digest: scope.digest(),
            minimum_registry_generation: generation(),
            genesis_predecessor_head_digest: Digest32::ZERO,
            minimum_authority_epoch: 1,
            writer_signers: vec![signer.clone()],
            head_signers: vec![signer],
        };
        let mut lease = SignedArtifactWriterLeaseV1 {
            lease_id: id("test-lease"),
            producer_id: id("worker"),
            registry_id: id("artifacts"),
            withdrawal_scope_digest: scope.digest(),
            signer_id: id("test-signer"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            authority_epoch: 1,
            lease_generation: 1,
            issued_at: 1,
            expires_at: 1000,
            signature: [0; 64],
        };
        lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
        let mut manifest = LearningArtifactManifestV2 {
            artifact_id: id("pft-boundary-candidate"),
            kind: ArtifactKind::Model,
            generation: generation(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![binding.dataset_digest],
            lineage_digests: vec![
                binding.request_digest,
                binding.graph_digest,
                binding.variable_metric_digest,
                binding.residual_metric_digest,
                binding.variable_layout_digest,
                binding.batch_measure_digest,
                binding.boundary_digest,
                binding.base_checkpoint_digest,
                outcome.solver_trace_digest,
                outcome.linear_check_digest,
                outcome.forward_check_digest,
                outcome.receipt_digest,
                Digest32::of_bytes(&handoff(&outcome)),
            ],
            predecessor_ids: Vec::new(),
            rollback_predecessor: None,
            bytes_digest: outcome.candidate_digest,
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: binding.training_code_digest,
            runtime_tuple_digest: binding.runtime_tuple_digest,
            device_profile_digest: digest("cpu"),
            objective_class_digest: digest("task-mse"),
            compatibility_digest: digest("hx-graph-v1"),
            schema_profile_digest: digest("checkpoint-v1"),
            normalization_digest: digest("identity"),
            producer_id: id("worker"),
            created_at: 1,
            expires_at: 1000,
        };
        manifest.lineage_digests.extend(shard_lineage);
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest,
            /*now*/ 10,
        )
        .fixture("manifest admission");
        let host =
            LearningArtifactOwnerHost::open(&root, trust.clone(), lease.clone(), /*now*/ 10)
                .fixture("preview owner");
        let mut registry = ArtifactRegistry::new();
        let transaction = ArtifactPublicationTransactionV1::begin(
            binding.operation_id.clone(),
            admission.clone(),
            &withdrawals,
            &registry,
            Digest32::ZERO,
            /*now*/ 10,
        )
        .fixture("preview transaction");
        host.stage_compatibility_registration(&transaction, &mut registry, /*now*/ 10)
            .fixture("preview registry");
        drop(host);
        let mut signed = SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: scope.digest(),
            binding: digest("storage"),
            witness: RegistryHeadWitnessV1 {
                registry_id: id("artifacts"),
                generation: generation(),
                head_digest: registry.snapshot().head_digest,
                predecessor_head_digest: Digest32::ZERO,
                authority_epoch: 1,
                signer_id: id("test-signer"),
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
            root: root.clone(),
            trust,
            writer_lease: lease,
            required_current_head: None,
            withdrawal_registry: withdrawals,
            storage_binding: digest("storage"),
            now: 10,
        };
        Self {
            root,
            config,
            binding,
            outcome,
            request,
        }
    }

    fn prepare(&self) -> Result<PreparedPftBoundaryPublicationV1, PftBoundaryCandidateErrorV1> {
        prepare_pft_boundary_publication_v1(
            &self.binding,
            &handoff(&self.outcome),
            evidence(),
            self.request.clone(),
        )
    }
}

#[path = "pft_parameter_shards_publication_tests.rs"]
#[cfg(unix)]
mod shard_publication_tests;
