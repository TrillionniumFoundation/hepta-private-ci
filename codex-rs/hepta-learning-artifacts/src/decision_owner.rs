//! Concrete DecisionCell owner over the existing artifact/CAS and state owners.
//!
//! This module is the first role-specific owner that drives the calibrated
//! intuition kernel through a durable artifact/checkpoint boundary.  It does
//! not emulate a decision with a digest: `execute` calls
//! `decide_calibrated_v3`, then projects that receipt through
//! `DecisionAdapterV1`.  CAS bytes and state bytes are still owned by the
//! existing `ArtifactCasOwnerV1` and `StateCheckpointOwnerV1` instances.
//!
//! Host and observer evidence are accepted as external receipts.  Supplying
//! repository or simulation evidence does not turn this owner into a
//! target-host production witness; the existing signed receipt verifiers and
//! target-host verifier remain the admission boundary.

use std::error::Error as StdError;
use std::fmt;
use std::fs::File;
use std::path::Path;

use codex_hepta_cell_roles::CellAdapterContextV1;
use codex_hepta_cell_roles::CellRoleStepV1;
use codex_hepta_cell_roles::DecisionAdapterErrorV1;
use codex_hepta_cell_roles::DecisionAdapterV1;
use codex_hepta_cell_roles::DecisionAuthenticationBindingV1;
use codex_hepta_cell_roles::DecisionExecutionBindingV1;
use codex_hepta_cell_roles::DecisionPolicyBindingV1;
use codex_hepta_cell_roles::DecisionResultV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibratedError;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::QualifiedCalibratedError;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::decide_calibrated_v3;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;

use crate::ArtifactCasOwnerV1;
use crate::ArtifactRegistry;
use crate::ArtifactWriteReceiptV1;
use crate::DurableStateError;
use crate::DurableStateOwnerV1;
use crate::ProductionOwnerError;
use crate::StateCheckpointOwnerV1;
use crate::StateCommitReceiptV1;
use codex_hepta_cell_roles::RoleQualificationEvidenceOriginV1;

pub const DECISION_CELL_OWNER_SCHEMA_V1: &str = "hepta.learning-artifacts.decision-cell-owner.v1";
const DECISION_POLICY_PAYLOAD_SCHEMA_V1: &[u8] = b"hepta.decision.policy-artifact-payload.v1";
const DECISION_STATE_PAYLOAD_SCHEMA_V1: &[u8] = b"hepta.decision.state-payload.v1";

/// Canonical payload convention for a Decision policy artifact.  A real
/// artifact publisher writes exactly these bytes (and records the resulting
/// digest in the registry); the owner then checks the loaded CAS payload
/// against the profile it is about to execute.
pub fn decision_policy_artifact_payload_v1(
    profile: &CanonicalPolicyProfileV1,
) -> Result<Vec<u8>, DecisionCellOwnerErrorV1> {
    let profile_digest = canonical_policy_profile_digest_v1(profile)?;
    let mut payload = DECISION_POLICY_PAYLOAD_SCHEMA_V1.to_vec();
    payload.extend_from_slice(profile_digest.as_array());
    Ok(payload)
}

/// Canonical checkpoint payload for the owner state.  The bytes are committed
/// through `StateCheckpointOwnerV1`; a successor digest is therefore backed by
/// a real state receipt rather than being copied from the predecessor.
fn decision_state_payload_v1(
    predecessor: Digest32,
    intuition_receipt: Digest32,
    decision_id: &StableId,
    sequence: u64,
) -> Vec<u8> {
    let mut payload = DECISION_STATE_PAYLOAD_SCHEMA_V1.to_vec();
    payload.extend_from_slice(predecessor.as_array());
    payload.extend_from_slice(intuition_receipt.as_array());
    payload.extend_from_slice(decision_id.as_str().as_bytes());
    payload.extend_from_slice(&sequence.to_be_bytes());
    payload
}

#[path = "decision_owner_models.rs"]
mod models;

pub use models::DecisionArtifactLoadReceiptV1;
pub use models::DecisionCellOwnerErrorV1;
pub use models::DecisionCellPhaseV1;
pub use models::DecisionPolicyArtifactBindingV1;
pub use models::DecisionRollbackReceiptV1;
pub use models::DecisionStateRecoveryReceiptV1;
pub use models::DecisionTombstoneReceiptV1;

#[path = "decision_owner_state.rs"]
mod state;

#[derive(Clone, Debug, Eq, PartialEq)]
struct PendingDecisionV1 {
    context: CellAdapterContextV1,
    request: CalibratedDecisionRequestV1,
    binding: DecisionExecutionBindingV1,
    intuition: CalibratedIntuitionReceiptV1,
    step: CellRoleStepV1<DecisionResultV1>,
    state_payload: Vec<u8>,
    operation_id: StableId,
}

/// Decision owner that combines the real intuition kernel with external CAS
/// and checkpoint owners.  The owner is still process-local; restart/reload
/// uses the supplied durable owner snapshots and therefore leaves target-host
/// attestation outside this crate.
#[derive(Clone, Debug)]
pub struct DecisionCellOwnerV1 {
    definition: CellDefinitionV2,
    profile: CanonicalPolicyProfileV1,
    artifact: DecisionPolicyArtifactBindingV1,
    artifact_owner: ArtifactCasOwnerV1,
    state_owner: StateCheckpointOwnerV1,
    state_schema_digest: Digest32,
    current_state: StateCommitReceiptV1,
    initial_state: StateCommitReceiptV1,
    loaded: Option<DecisionArtifactLoadReceiptV1>,
    pending: Option<PendingDecisionV1>,
    last: Option<PendingDecisionV1>,
    phase: DecisionCellPhaseV1,
    host_evidence_digest: Option<Digest32>,
    observer_evidence_digest: Option<Digest32>,
    durability_recovery_required: bool,
}

impl DecisionCellOwnerV1 {
    pub fn durability_recovery_required(&self) -> bool {
        self.durability_recovery_required
    }

    fn persist_candidate(
        &mut self,
        path: impl AsRef<std::path::Path>,
        mut candidate: Self,
        expected_digest: Option<Digest32>,
    ) -> Result<(), DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        match candidate.persist_state_if_digest(path, expected_digest) {
            Ok(_) => {
                *self = candidate;
                Ok(())
            }
            Err(error) => {
                self.durability_recovery_required |= candidate.durability_recovery_required;
                Err(error)
            }
        }
    }

    fn require_durable_ready(&self) -> Result<(), DecisionCellOwnerErrorV1> {
        if self.durability_recovery_required {
            return Err(DurableStateError::RecoveryRequired.into());
        }
        Ok(())
    }

    fn validate_initial_binding(
        definition: &CellDefinitionV2,
        profile: &CanonicalPolicyProfileV1,
        artifact: &DecisionPolicyArtifactBindingV1,
        initial_state: &StateCommitReceiptV1,
    ) -> Result<(), DecisionCellOwnerErrorV1> {
        definition
            .validate()
            .map_err(DecisionCellOwnerErrorV1::Definition)?;
        if definition.role != CellRoleV1::Decision
            || definition.owner_module.as_str() != DecisionAdapterV1::OWNER_MODULE
        {
            return Err(DecisionCellOwnerErrorV1::Binding("decision owner"));
        }
        artifact.validate()?;
        let profile_digest = canonical_policy_profile_digest_v1(profile)?;
        let payload = decision_policy_artifact_payload_v1(profile)?;
        if artifact.expected_write.artifact_digest != Digest32::of_bytes(&payload)
            || definition.parameter_bundle_digest != profile_digest
        {
            return Err(DecisionCellOwnerErrorV1::Binding("policy artifact"));
        }
        if initial_state.cell_id != definition.cell_id
            || initial_state.generation != definition.generation
            || initial_state.state_schema_digest != definition.state_schema_digest
            || artifact.state_checkpoint_digest != initial_state.content_digest()
        {
            return Err(DecisionCellOwnerErrorV1::Binding("initial state"));
        }
        if initial_state.state_digest.is_zero() || initial_state.authority.grants_any() {
            return Err(DecisionCellOwnerErrorV1::InvalidReceipt);
        }
        Ok(())
    }

    pub fn new(
        definition: CellDefinitionV2,
        profile: CanonicalPolicyProfileV1,
        artifact: DecisionPolicyArtifactBindingV1,
        artifact_owner: ArtifactCasOwnerV1,
        state_owner: StateCheckpointOwnerV1,
        initial_state: StateCommitReceiptV1,
    ) -> Result<Self, DecisionCellOwnerErrorV1> {
        Self::new_recovered(
            definition,
            profile,
            artifact,
            artifact_owner,
            state_owner,
            initial_state,
            false,
        )
    }

    /// Reopened tombstones are audit-only. No model or historical state bytes
    /// may be reloaded via this path, including the initial checkpoint.
    #[allow(clippy::too_many_arguments)]
    fn new_recovered(
        definition: CellDefinitionV2,
        profile: CanonicalPolicyProfileV1,
        artifact: DecisionPolicyArtifactBindingV1,
        artifact_owner: ArtifactCasOwnerV1,
        state_owner: StateCheckpointOwnerV1,
        initial_state: StateCommitReceiptV1,
        tombstoned: bool,
    ) -> Result<Self, DecisionCellOwnerErrorV1> {
        Self::validate_initial_binding(&definition, &profile, &artifact, &initial_state)?;
        if tombstoned {
            // The durable loader already authenticated the full snapshot and
            // its tombstones. Prove this caller-supplied initial receipt is in
            // that exact signed history, without exposing its state bytes.
            let snapshot = state_owner.snapshot();
            if !snapshot.tombstones.iter().any(|receipt| {
                receipt.cell_id == definition.cell_id && receipt.generation == definition.generation
            }) || !snapshot
                .entries
                .iter()
                .any(|(receipt, _)| receipt == &initial_state)
            {
                return Err(DecisionCellOwnerErrorV1::Binding("tombstoned history"));
            }
        } else {
            state_owner.reload(&definition.cell_id, &initial_state)?;
        }
        Ok(Self {
            definition,
            profile,
            artifact,
            artifact_owner,
            state_owner,
            state_schema_digest: initial_state.state_schema_digest,
            current_state: initial_state.clone(),
            initial_state,
            loaded: None,
            pending: None,
            last: None,
            phase: if tombstoned {
                DecisionCellPhaseV1::Tombstoned
            } else {
                DecisionCellPhaseV1::Unloaded
            },
            host_evidence_digest: None,
            observer_evidence_digest: None,
            durability_recovery_required: false,
        })
    }

    /// Reconstruct the owner after a clean process restart from the signed
    /// state snapshot. The caller still supplies the immutable definition,
    /// policy artifact binding and initial checkpoint identity, so a snapshot
    /// from another cell or generation cannot be adopted accidentally.
    #[allow(clippy::too_many_arguments)]
    pub fn reopen_from_state_snapshot(
        path: impl AsRef<Path>,
        owner_id: StableId,
        signing_key: SigningKey,
        definition: CellDefinitionV2,
        profile: CanonicalPolicyProfileV1,
        artifact: DecisionPolicyArtifactBindingV1,
        artifact_owner: ArtifactCasOwnerV1,
        initial_state: StateCommitReceiptV1,
    ) -> Result<Self, DecisionCellOwnerErrorV1> {
        let state_owner = DurableStateOwnerV1::reopen(path, owner_id, signing_key)?;
        // Observe only the already authenticated snapshot. A second unverified
        // file read could race a replacement between validation and inspection.
        let snapshot = state_owner.snapshot();
        let active_head = snapshot
            .active_heads
            .iter()
            .find(|(cell_id, _)| *cell_id == definition.cell_id)
            .map(|(_, digest)| *digest)
            .ok_or(DecisionCellOwnerErrorV1::Binding("active state head"))?;
        let current_state = snapshot
            .entries
            .iter()
            .find(|(receipt, _)| {
                receipt.cell_id == definition.cell_id && receipt.state_digest == active_head
            })
            .map(|(receipt, _)| receipt.clone())
            .ok_or(DecisionCellOwnerErrorV1::Binding("active state receipt"))?;
        if current_state.generation != definition.generation
            || current_state.state_schema_digest != definition.state_schema_digest
        {
            return Err(DecisionCellOwnerErrorV1::Binding("active state identity"));
        }
        let tombstoned = snapshot.tombstones.iter().any(|receipt| {
            receipt.cell_id == definition.cell_id && receipt.generation == definition.generation
        });
        if !tombstoned {
            // A recovered live owner may execute only the current head, never
            // a historical predecessor with an otherwise valid signature.
            state_owner.reload_active(&definition.cell_id, &current_state)?;
        }
        let mut owner = Self::new_recovered(
            definition,
            profile,
            artifact,
            artifact_owner,
            state_owner,
            initial_state,
            tombstoned,
        )?;
        owner.current_state = current_state;
        Ok(owner)
    }

    pub fn phase(&self) -> DecisionCellPhaseV1 {
        self.phase
    }

    pub fn definition(&self) -> &CellDefinitionV2 {
        &self.definition
    }

    /// Persist the complete append-only state history and active head owned by
    /// this DecisionCell. The policy artifact remains in CAS; this snapshot
    /// is the state half of the restart contract.
    pub fn persist_state(
        &mut self,
        path: impl AsRef<Path>,
    ) -> Result<Digest32, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        let result = DurableStateOwnerV1::persist(path, &self.state_owner.snapshot());
        if matches!(&result, Err(DurableStateError::Indeterminate { .. })) {
            self.durability_recovery_required = true;
        }
        Ok(result?)
    }

    pub fn persist_state_if_digest(
        &mut self,
        path: impl AsRef<Path>,
        expected_digest: Option<Digest32>,
    ) -> Result<Digest32, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        let result = DurableStateOwnerV1::persist_if_digest(
            path,
            &self.state_owner.snapshot(),
            expected_digest,
        );
        if matches!(&result, Err(DurableStateError::Indeterminate { .. })) {
            self.durability_recovery_required = true;
        }
        Ok(result?)
    }

    pub fn set_host_observer_evidence(
        &mut self,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<(), DecisionCellOwnerErrorV1> {
        if host_evidence_digest.is_some_and(Digest32::is_zero)
            || observer_evidence_digest.is_some_and(Digest32::is_zero)
        {
            return Err(DecisionCellOwnerErrorV1::EmptyDigest(
                "host/observer evidence",
            ));
        }
        self.host_evidence_digest = host_evidence_digest;
        self.observer_evidence_digest = observer_evidence_digest;
        Ok(())
    }

    pub fn load_committed_artifact(
        &mut self,
        operation_id: StableId,
        file: File,
        registry: &ArtifactRegistry,
        relative: impl AsRef<Path>,
    ) -> Result<DecisionArtifactLoadReceiptV1, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        self.ensure_live()?;
        let payload = decision_policy_artifact_payload_v1(&self.profile)?;
        let (bytes, cas_receipt) = self.artifact_owner.load_candidate(
            operation_id,
            file,
            registry,
            &self.artifact.artifact_id,
            &self.artifact.expected_write,
            relative,
            self.host_evidence_digest,
            self.observer_evidence_digest,
        )?;
        if bytes != payload
            || cas_receipt.payload_digest != self.artifact.expected_write.artifact_digest
        {
            return Err(DecisionCellOwnerErrorV1::Binding("policy payload"));
        }
        let definition_digest = self
            .definition
            .content_digest()
            .map_err(DecisionCellOwnerErrorV1::Definition)?;
        let profile_digest = canonical_policy_profile_digest_v1(&self.profile)?;
        let receipt = DecisionArtifactLoadReceiptV1 {
            cell_id: self.definition.cell_id.clone(),
            generation: self.definition.generation,
            definition_digest,
            profile_digest,
            artifact_load_digest: cas_receipt.content_digest(),
            cas_load_receipt_digest: cas_receipt.receipt_digest,
            registry_head_digest: cas_receipt.registry_head_digest,
            observer_evidence_digest: self.observer_evidence_digest,
            origin: self.artifact.origin,
            authority: AuthorityPosture::DENY_ALL,
        };
        receipt.validate()?;
        self.loaded = Some(receipt.clone());
        self.phase = DecisionCellPhaseV1::Ready;
        Ok(receipt)
    }

    pub fn execute(
        &mut self,
        context: &CellAdapterContextV1,
        request: CalibratedDecisionRequestV1,
        authentication: Option<DecisionAuthenticationBindingV1>,
        uncertainty_ppm: u32,
        ood_ppm: u32,
    ) -> Result<CellRoleStepV1<DecisionResultV1>, DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        self.ensure_live()?;
        if self.phase != DecisionCellPhaseV1::Ready {
            return Err(DecisionCellOwnerErrorV1::InvalidPhase(self.phase));
        }
        self.validate_context(context)?;
        if request.state_digest != self.current_state.state_digest {
            return Err(DecisionCellOwnerErrorV1::Binding("request state"));
        }
        let profile_digest = canonical_policy_profile_digest_v1(&self.profile)?;
        let intuition = decide_calibrated_v3(request.clone(), &self.profile)?;
        let candidate_set_digest = canonical_candidate_set_digest_v1(&request.candidates)?;
        let candidate_order_digest = canonical_candidate_order_digest_v1(&request.candidates)?;
        let state_payload = decision_state_payload_v1(
            self.current_state.state_digest,
            intuition.receipt_digest,
            &request.decision_id,
            request.sequence,
        );
        let state_successor_digest = Digest32::of_bytes(&state_payload);
        let binding = DecisionExecutionBindingV1 {
            policy: DecisionPolicyBindingV1 {
                policy_digest: request.policy_digest,
                policy_profile_digest: profile_digest,
                candidate_set_digest,
                candidate_order_digest,
                policy_generation: request.policy_generation,
                sequence: request.sequence,
            },
            authentication,
            completeness_receipt_digest: request.completeness.receipt_digest,
            state_successor_digest,
            uncertainty_ppm,
            ood_ppm,
        };
        let step = DecisionAdapterV1::adapt(context, &intuition, &binding)?;
        let operation_id = StableId::new(format!(
            "decision-state.{}.{}",
            request.decision_id, request.sequence
        ))
        .map_err(|_| DecisionCellOwnerErrorV1::EmptyId("state operation"))?;
        let pending = PendingDecisionV1 {
            context: context.clone(),
            request,
            binding,
            intuition,
            step: step.clone(),
            state_payload,
            operation_id,
        };
        self.pending = Some(pending);
        self.phase = DecisionCellPhaseV1::Running;
        Ok(step)
    }

    pub fn retire(&mut self) -> Result<(), DecisionCellOwnerErrorV1> {
        self.require_durable_ready()?;
        self.ensure_live()?;
        if self.phase == DecisionCellPhaseV1::Running {
            return Err(DecisionCellOwnerErrorV1::InvalidPhase(self.phase));
        }
        self.phase = DecisionCellPhaseV1::Retired;
        Ok(())
    }

    fn validate_context(
        &self,
        context: &CellAdapterContextV1,
    ) -> Result<(), DecisionCellOwnerErrorV1> {
        context
            .validate(CellRoleV1::Decision)
            .map_err(|_| DecisionCellOwnerErrorV1::Binding("execution context"))?;
        if context.cell_id != self.definition.cell_id
            || context.generation != self.definition.generation
            || context.scope_digest != self.definition.scope_digest
            || context.state_predecessor_digest != self.current_state.state_digest
        {
            return Err(DecisionCellOwnerErrorV1::Binding("execution context"));
        }
        let capability = self
            .definition
            .capability_digest()
            .map_err(DecisionCellOwnerErrorV1::Definition)?;
        if context.capability_digest != capability {
            return Err(DecisionCellOwnerErrorV1::Binding("capability"));
        }
        Ok(())
    }

    fn ensure_live(&self) -> Result<(), DecisionCellOwnerErrorV1> {
        if self.phase == DecisionCellPhaseV1::Tombstoned {
            Err(DecisionCellOwnerErrorV1::Tombstoned)
        } else {
            Ok(())
        }
    }
}

#[cfg(test)]
#[path = "decision_owner_tests.rs"]
mod tests;
