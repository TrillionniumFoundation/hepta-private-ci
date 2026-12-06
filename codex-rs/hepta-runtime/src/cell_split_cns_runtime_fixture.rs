use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt as _;
use std::str::FromStr as _;
use std::sync::Arc;

use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_control_plane::NduPublicationOwnerV1;
use codex_hepta_operator_acceptance::CellSplitCnsRuntimePortV1;
use codex_hepta_paths::HeptaStateRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::NduSnapshotRefV1;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer as _;
use ed25519_dalek::SigningKey;
use sha2::Sha256;

use crate::RuntimeStateAdapter;
use crate::RuntimeStateStatus;

use super::*;

#[derive(Debug)]
struct ReadOnlyState;

impl RuntimeStateAdapter for ReadOnlyState {
    fn status(&self) -> RuntimeStateStatus {
        RuntimeStateStatus {
            adapter: "cns-port-fixture",
            schema_version: 5,
            outcome_generation: 1,
            preference_generation: 1,
            runtime_snapshot_version: 1,
            runtime_snapshot_generation: 1,
            integrity_binding_present: true,
            integrity_verification: "test-only",
            open_mode: "read-only-test",
        }
    }
}

/// Test-only witness. It can return a historical signed record for
/// read-only negative regressions, but never admits a successor, writes a
/// runtime mutation or grants production CNS/Control authority.
struct DenyingWitness {
    _authority_root: tempfile::TempDir,
    signer: SigningKey,
    stale_nonce: bool,
    deny_authority: bool,
    signed_history: Option<CellSplitCnsRuntimeCommitV1>,
    durable_sequence: u64,
    advance_durable_sequence_after_read: bool,
    advance_durable_sequence_on_signed_route: bool,
    original_commit_reads: usize,
    live_route_reads: usize,
}

impl CellSplitCnsKernelWitnessV1 for DenyingWitness {
    type Error = &'static str;

    fn verify_preconditions(
        &mut self,
        _plan: &CellSplitExecutionPlanV1,
        _intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error> {
        if self.deny_authority {
            Err("independent NDU/Selector denied")
        } else {
            Ok(())
        }
    }

    fn signed_current_route(
        &mut self,
        runtime: &RuntimeTopologySnapshotV1,
        nonce: &str,
    ) -> Result<CellSplitCnsLiveRouteV1, Self::Error> {
        self.live_route_reads += 1;
        if self.advance_durable_sequence_on_signed_route {
            // Synthetic WAL-only revision; retain the identical signed route.
            self.advance_durable_sequence_on_signed_route = false;
            self.durable_sequence += 1;
        }
        let observed_nonce = if self.stale_nonce {
            "00".repeat(32)
        } else {
            nonce.to_owned()
        };
        let mut observation = CellSplitCnsLiveRouteV1 {
            cns_id: runtime.cns_id().to_string(),
            scope_digest: "11".repeat(32),
            generation: runtime.generation().get(),
            artifact_digest: "22".repeat(32),
            route_digest: runtime.hierarchy_digest().to_string(),
            route_fence_digest: "55".repeat(32),
            authority_epoch: 7,
            old_writer_fenced: true,
            unknown_effect_count: 0,
            challenge_nonce: observed_nonce,
            live_runtime_proof_bytes: Vec::new(),
        };
        observation.live_runtime_proof_bytes = self
            .signer
            .sign(
                &cell_split_cns_live_route_signing_bytes_v1(&observation).expect("canonical route"),
            )
            .to_bytes()
            .to_vec();
        Ok(observation)
    }

    fn take_admitted_successor(
        &mut self,
        _plan: &CellSplitExecutionPlanV1,
        _binding: &CellSplitCnsRouteBindingV1,
        _intent: &CellSplitExecutionIntentV1,
    ) -> Result<(SignedFinalUseGrant, RuntimeTopologyApplyRequestV1), Self::Error> {
        Err("no signed final-use grant and admitted runtime candidate")
    }

    fn persist_actual_runtime_receipt(
        &mut self,
        _plan: &CellSplitExecutionPlanV1,
        _binding: &CellSplitCnsRouteBindingV1,
        _intent: &CellSplitExecutionIntentV1,
        _actual: &RuntimeTopologyApplyReceiptV1,
    ) -> Result<(), Self::Error> {
        Err("never persist a synthetic runtime receipt")
    }

    fn read_original_commit(
        &mut self,
        _key: &str,
    ) -> Result<Option<CellSplitCnsRuntimeCommitV1>, Self::Error> {
        self.original_commit_reads += 1;
        Ok(self.signed_history.clone())
    }

    fn current_durable_sequence(&mut self, _cns_id: &str) -> Result<u64, Self::Error> {
        let observed = self.durable_sequence;
        if self.advance_durable_sequence_after_read {
            self.advance_durable_sequence_after_read = false;
            self.durable_sequence += 1;
        }
        Ok(observed)
    }
}

fn fixture(
    stale_nonce: bool,
    deny_authority: bool,
    trusted_key: SigningKey,
    actual_key: SigningKey,
) -> (
    HeptaRuntime,
    CellSplitExecutionPlanV1,
    CellSplitCnsRouteBindingV1,
    CellSplitExecutionIntentV1,
    CellSplitCnsKernelRuntimePortV1<DenyingWitness>,
) {
    let root = HeptaStateRoot::parse(std::env::temp_dir().join("hepta-cell-split-live-cns-port"))
        .expect("runtime state root");
    let runtime = HeptaRuntime::from_adapter(root, Arc::new(ReadOnlyState));
    let current = runtime.topology_snapshot().expect("actual current CNS");
    let plan = CellSplitExecutionPlanV1 {
        split_id: "split.cns.live".into(),
        scope_digest: "11".repeat(32),
        parent_generation: current.generation().get(),
        child_generation: current.generation().get() + 1,
        parent_artifact_digest: "22".repeat(32),
        child_artifact_digest: "33".repeat(32),
        ndu_snapshot_digest: "44".repeat(32),
        route_fence_digest: "55".repeat(32),
        owner_ids: [
            "cas-owner".into(),
            "migration-owner".into(),
            "cns-owner".into(),
            "supervisor-owner".into(),
        ],
    };
    let binding = CellSplitCnsRouteBindingV1 {
        cns_id: current.cns_id().to_string(),
        predecessor_route_digest: current.hierarchy_digest().to_string(),
        successor_route_digest: "aa".repeat(32),
        authority_epoch: 7,
    };
    let predecessor = "77".repeat(32);
    let plan_digest = plan.digest().expect("frozen plan");
    let idempotency_key = format!(
        "{:x}",
        Sha256::digest(
            format!(
                "hepta.learning.cell-split.execution-owner.v1\0{}\0{}\0{}",
                plan_digest,
                CellSplitExecutionStepV1::CnsRouteCutover.index(),
                predecessor,
            )
            .as_bytes()
        ),
    );
    let intent = CellSplitExecutionIntentV1 {
        schema: "hepta.learning.cell-split.execution-owner.v1".into(),
        plan_digest,
        step: CellSplitExecutionStepV1::CnsRouteCutover,
        owner_id: "cns-owner".into(),
        idempotency_key,
        previous_receipt_digest: predecessor,
    };
    let private = tempfile::tempdir().expect("private final-use state");
    std::fs::set_permissions(private.path(), std::fs::Permissions::from_mode(0o700))
        .expect("private authority directory");
    let pinned_authority = Arc::new(
        FinalUseAuthority::open_state_dir(
            private.path(),
            "cns-port-independent-test-issuer".to_owned(),
            SigningKey::from_bytes(&[55; 32]).verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("independent fixed verifier"),
    );
    let port = CellSplitCnsKernelRuntimePortV1::new(
        runtime.clone(),
        pinned_authority,
        plan.clone(),
        binding.clone(),
        intent.clone(),
        trusted_key.verifying_key(),
        DenyingWitness {
            _authority_root: private,
            signer: actual_key,
            stale_nonce,
            deny_authority,
            signed_history: None,
            durable_sequence: 1,
            advance_durable_sequence_after_read: false,
            advance_durable_sequence_on_signed_route: false,
            original_commit_reads: 0,
            live_route_reads: 0,
        },
    )
    .expect("CNS runtime bridge");
    (runtime, plan, binding, intent, port)
}

#[derive(Clone, Copy)]
enum IndependentControlWitnessFault {
    None,
    ReplayedChallenge,
    WrongStoredSequence,
    WrongScope,
    WrongPlan,
    CorruptedSignature,
}

/// This mock signs a privately retained test snapshot. Crucially its runtime
/// port receives ONLY split/scope/challenge, never the local WAL contents.
struct IndependentControlWitnessFixture {
    stored: NduPublicationLocalFrontierV1,
    signer: SigningKey,
    plan_digest: String,
    observer_id: String,
    fault: IndependentControlWitnessFault,
}

impl CellSplitIndependentControlObserverV1 for IndependentControlWitnessFixture {
    type Error = &'static str;

    fn read_signed_highwater(
        &mut self,
        split_id: &str,
        _scope_id: &str,
        challenge_nonce: &str,
    ) -> Result<CellSplitSignedControlHighwaterV1, Self::Error> {
        let s = &self.stored.snapshot;
        let mut proof = CellSplitSignedControlHighwaterV1 {
            schema: CELL_SPLIT_SIGNED_CONTROL_HIGHWATER_SCHEMA_V1.into(),
            observer_id: self.observer_id.clone(),
            plan_digest: self.plan_digest.clone(),
            split_id: split_id.into(),
            scope_id: s.scope_id.to_string(),
            ndu_owner_id: s.owner_id.to_string(),
            ndu_snapshot_digest: s.snapshot_digest.to_string(),
            generation: s.generation.get(),
            route_fence: s.route_fence,
            revocation_epoch: s.revocation_epoch,
            sequence: self.stored.sequence,
            wal_head: self.stored.head.to_string(),
            checkpoint_digest: self.stored.checkpoint.to_string(),
            wal_bytes: self.stored.wal_bytes,
            wal_device: self.stored.wal_device,
            wal_inode: self.stored.wal_inode,
            marker_device: self.stored.marker_device,
            marker_inode: self.stored.marker_inode,
            original_cns_receipt_binding: self
                .stored
                .original_cns_receipt_binding
                .map(|digest| digest.to_string()),
            challenge_nonce: challenge_nonce.to_owned(),
            observer_signature_bytes: Vec::new(),
        };
        match self.fault {
            IndependentControlWitnessFault::None
            | IndependentControlWitnessFault::CorruptedSignature => {}
            IndependentControlWitnessFault::ReplayedChallenge => {
                proof.challenge_nonce = "00".repeat(32);
            }
            IndependentControlWitnessFault::WrongStoredSequence => {
                proof.sequence += 1;
            }
            IndependentControlWitnessFault::WrongScope => {
                proof.scope_id = "another-unrelated-scope".into();
            }
            IndependentControlWitnessFault::WrongPlan => {
                proof.plan_digest = "ee".repeat(32);
            }
        }
        proof.observer_signature_bytes = self
            .signer
            .sign(
                &cell_split_control_highwater_signing_bytes_v1(&proof)
                    .expect("canonical external Observer payload"),
            )
            .to_bytes()
            .to_vec();
        if matches!(
            self.fault,
            IndependentControlWitnessFault::CorruptedSignature
        ) {
            proof.observer_signature_bytes[0] ^= 1;
        }
        Ok(proof)
    }
}

fn independent_control_snapshot(plan: &CellSplitExecutionPlanV1) -> NduSnapshotRefV1 {
    NduSnapshotRefV1 {
        scope_id: StableId::new("observed-scope").expect("stable scope"),
        owner_id: StableId::new("original-control-owner").expect("stable owner"),
        generation: Generation::new(3).expect("generation"),
        route_fence: 7,
        revocation_epoch: 9,
        policy_digest: Digest32::of_bytes(b"control-observer-policy"),
        snapshot_digest: Digest32::from_str(&plan.ndu_snapshot_digest)
            .expect("frozen plan has canonical NDU digest"),
        projection_head_digest: Digest32::of_bytes(b"control-observer-projection"),
    }
}

fn orphan_control_snapshots(
    plan: &CellSplitExecutionPlanV1,
) -> (NduSnapshotRefV1, NduSnapshotRefV1) {
    let mut parent = independent_control_snapshot(plan);
    parent.generation = Generation::new(plan.parent_generation).expect("parent generation");
    let mut child = parent.clone();
    child.generation = Generation::new(plan.child_generation).expect("child generation");
    child.route_fence += 1;
    (parent, child)
}

