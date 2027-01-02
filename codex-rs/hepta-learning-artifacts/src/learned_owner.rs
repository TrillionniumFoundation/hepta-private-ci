//! Durable learned-role state owner.
//!
//! This owner is shared by Representation, Predictor, Value, Decision and
//! Evaluator. It persists the bytes produced by a role runtime through the
//! signed `StateCheckpointOwnerV1`; it does not invoke a model, choose an
//! artifact, activate a route, or manufacture host/observer evidence.

use std::error::Error;
use std::fmt;
use std::path::Path;

use codex_hepta_cell_roles::CellRoleStepV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;

use crate::DurableStateError;
use crate::DurableStateOwnerV1;
use crate::ProductionOwnerError;
use crate::StateCheckpointOwnerV1;
use crate::StateCheckpointSnapshotV1;
use crate::StateCommitReceiptV1;
use crate::StateTombstoneReceiptV1;
use crate::is_generic_learned_role;

pub const DURABLE_LEARNED_ROLE_OWNER_SCHEMA_V1: &str = "hepta.learned-role.durable-owner.v1";

#[derive(Debug)]
pub enum DurableLearnedRoleOwnerErrorV1 {
    Definition,
    RoleNotLearned(CellRoleV1),
    Binding(&'static str),
    State(ProductionOwnerError),
    Durable(DurableStateError),
}

impl fmt::Display for DurableLearnedRoleOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for DurableLearnedRoleOwnerErrorV1 {}

impl From<ProductionOwnerError> for DurableLearnedRoleOwnerErrorV1 {
    fn from(value: ProductionOwnerError) -> Self {
        Self::State(value)
    }
}

impl From<DurableStateError> for DurableLearnedRoleOwnerErrorV1 {
    fn from(value: DurableStateError) -> Self {
        Self::Durable(value)
    }
}

/// State owner for one immutable learned-role definition.
#[derive(Clone, Debug)]
pub struct DurableLearnedRoleOwnerV1 {
    definition: CellDefinitionV2,
    owner_id: StableId,
    state: StateCheckpointOwnerV1,
    durability_recovery_required: bool,
}

impl DurableLearnedRoleOwnerV1 {
    pub fn durability_recovery_required(&self) -> bool {
        self.durability_recovery_required
    }

    fn persist_candidate(
        &mut self,
        path: impl AsRef<std::path::Path>,
        mut candidate: Self,
        expected_digest: Option<Digest32>,
    ) -> Result<(), DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        match candidate.persist_if_digest(path, expected_digest) {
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

    fn require_durable_ready(&self) -> Result<(), DurableLearnedRoleOwnerErrorV1> {
        if self.durability_recovery_required {
            return Err(DurableStateError::RecoveryRequired.into());
        }
        Ok(())
    }

    pub fn new(
        definition: CellDefinitionV2,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<Self, DurableLearnedRoleOwnerErrorV1> {
        definition
            .validate()
            .map_err(|_| DurableLearnedRoleOwnerErrorV1::Definition)?;
        if !is_generic_learned_role(definition.role) {
            return Err(DurableLearnedRoleOwnerErrorV1::RoleNotLearned(
                definition.role,
            ));
        }
        let state = StateCheckpointOwnerV1::new(owner_id.clone(), signing_key)?;
        Ok(Self {
            definition,
            owner_id,
            state,
            durability_recovery_required: false,
        })
    }

    #[must_use]
    pub fn definition(&self) -> &CellDefinitionV2 {
        &self.definition
    }

    #[must_use]
    pub fn owner_id(&self) -> &StableId {
        &self.owner_id
    }

    /// Commit state bytes corresponding to an adapter step. The digest in the
    /// typed step must equal the exact bytes handed to the state owner.
    pub fn commit_step(
        &mut self,
        operation_id: StableId,
        step: &CellStepReceiptV1,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        self.validate_step(step, &state_bytes)?;
        Ok(self.state.commit(
            operation_id,
            self.definition.cell_id.clone(),
            self.definition.generation,
            self.definition.state_schema_digest,
            step.state_predecessor_digest,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )?)
    }

    pub fn commit_adapter_step<T>(
        &mut self,
        operation_id: StableId,
        step: &CellRoleStepV1<T>,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.commit_step(
            operation_id,
            &step.receipt,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )
    }

    /// Commit and persist as one owner operation. The candidate owner is
    /// written first; the live in-memory head is replaced only after the
    /// durable snapshot succeeds, so a failed filesystem operation cannot
    /// leave the caller with an acknowledged but unpersisted state.
    pub fn commit_step_persisted(
        &mut self,
        path: impl AsRef<Path>,
        operation_id: StableId,
        step: &CellStepReceiptV1,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot =
            DurableStateOwnerV1::predecessor_for_snapshot(path.as_ref(), &self.state.snapshot())?;
        let mut candidate = self.clone();
        let receipt = candidate.commit_step(
            operation_id,
            step,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }

    pub fn commit_adapter_step_persisted<T>(
        &mut self,
        path: impl AsRef<Path>,
        operation_id: StableId,
        step: &CellRoleStepV1<T>,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.commit_step_persisted(
            path,
            operation_id,
            &step.receipt,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )
    }

    /// Persist the predecessor checkpoint required by the first typed step.
    /// The initial state is explicit; the owner never treats a missing
    /// predecessor as a valid successor transition.
    pub fn seed_initial_state(
        &mut self,
        operation_id: StableId,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        if state_bytes.is_empty() {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding("initial state"));
        }
        Ok(self.state.commit(
            operation_id,
            self.definition.cell_id.clone(),
            self.definition.generation,
            self.definition.state_schema_digest,
            Digest32::ZERO,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )?)
    }

    pub fn seed_initial_state_persisted(
        &mut self,
        path: impl AsRef<Path>,
        operation_id: StableId,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot =
            DurableStateOwnerV1::predecessor_for_snapshot(path.as_ref(), &self.state.snapshot())?;
        let mut candidate = self.clone();
        let receipt = candidate.seed_initial_state(
            operation_id,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }

    pub fn reload(
        &self,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, DurableLearnedRoleOwnerErrorV1> {
        if receipt.cell_id != self.definition.cell_id
            || receipt.generation != self.definition.generation
            || receipt.state_schema_digest != self.definition.state_schema_digest
        {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding("state receipt"));
        }
        Ok(self
            .state
            .reload_active(&self.definition.cell_id, receipt)?)
    }

    pub fn persist(
        &mut self,
        path: impl AsRef<Path>,
    ) -> Result<Digest32, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        let result = DurableStateOwnerV1::persist(path, &self.state.snapshot());
        if matches!(&result, Err(DurableStateError::Indeterminate { .. })) {
            self.durability_recovery_required = true;
        }
        Ok(result?)
    }

    pub fn persist_if_digest(
        &mut self,
        path: impl AsRef<Path>,
        expected_digest: Option<Digest32>,
    ) -> Result<Digest32, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        let result =
            DurableStateOwnerV1::persist_if_digest(path, &self.state.snapshot(), expected_digest);
        if matches!(&result, Err(DurableStateError::Indeterminate { .. })) {
            self.durability_recovery_required = true;
        }
        Ok(result?)
    }

    pub fn reopen(
        path: impl AsRef<Path>,
        definition: CellDefinitionV2,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<Self, DurableLearnedRoleOwnerErrorV1> {
        let owner = Self::new(definition, owner_id.clone(), signing_key.clone())?;
        let state = DurableStateOwnerV1::reopen(path, owner_id, signing_key)?;
        let snapshot = state.snapshot();
        // A valid signature does not make a checkpoint belong to this cell.
        // Never attach another role's or generation's durable state merely
        // because it was signed by an otherwise trusted checkpoint owner.
        let active_head = snapshot
            .active_heads
            .iter()
            .find(|(cell_id, _)| *cell_id == owner.definition.cell_id)
            .map(|(_, digest)| *digest)
            .ok_or(DurableLearnedRoleOwnerErrorV1::Binding("active state head"))?;
        if snapshot.active_heads.len() != 1
            || snapshot.entries.iter().any(|(receipt, _)| {
                receipt.cell_id != owner.definition.cell_id
                    || receipt.state_schema_digest != owner.definition.state_schema_digest
            })
            || !snapshot.entries.iter().rev().any(|(receipt, _)| {
                receipt.cell_id == owner.definition.cell_id
                    && receipt.state_digest == active_head
                    && receipt.generation == owner.definition.generation
                    && receipt.state_schema_digest == owner.definition.state_schema_digest
            })
        {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding(
                "checkpoint definition",
            ));
        }
        Ok(Self { state, ..owner })
    }

    #[must_use]
    pub fn snapshot(&self) -> StateCheckpointSnapshotV1 {
        self.state.snapshot()
    }

    pub fn rollback(
        &mut self,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        if receipt.cell_id != self.definition.cell_id
            || receipt.generation != self.definition.generation
            || receipt.state_schema_digest != self.definition.state_schema_digest
        {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding(
                "rollback definition",
            ));
        }
        Ok(self.state.rollback(&self.definition.cell_id, receipt)?)
    }

    pub fn rollback_persisted(
        &mut self,
        path: impl AsRef<Path>,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot =
            DurableStateOwnerV1::predecessor_for_snapshot(path.as_ref(), &self.state.snapshot())?;
        let mut candidate = self.clone();
        let bytes = candidate.rollback(receipt)?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(bytes)
    }

    pub fn tombstone(
        &mut self,
        reason_digest: Digest32,
    ) -> Result<StateTombstoneReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        Ok(self.state.tombstone(
            self.definition.cell_id.clone(),
            self.definition.generation,
            reason_digest,
        )?)
    }

    pub fn tombstone_persisted(
        &mut self,
        path: impl AsRef<Path>,
        reason_digest: Digest32,
    ) -> Result<StateTombstoneReceiptV1, DurableLearnedRoleOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot =
            DurableStateOwnerV1::predecessor_for_snapshot(path.as_ref(), &self.state.snapshot())?;
        let mut candidate = self.clone();
        let receipt = candidate.tombstone(reason_digest)?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }

    fn validate_step(
        &self,
        step: &CellStepReceiptV1,
        state_bytes: &[u8],
    ) -> Result<(), DurableLearnedRoleOwnerErrorV1> {
        step.validate()
            .map_err(|_| DurableLearnedRoleOwnerErrorV1::Binding("step contract"))?;
        if step.role != self.definition.role
            || step.cell_id != self.definition.cell_id
            || step.generation != self.definition.generation
            || step.scope_digest != self.definition.scope_digest
            || step.capability_digest
                != self
                    .definition
                    .capability_digest()
                    .map_err(|_| DurableLearnedRoleOwnerErrorV1::Binding("capability"))?
            || Digest32::of_bytes(state_bytes) != step.state_successor_digest
        {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding("typed step"));
        }
        if state_bytes.is_empty() || step.authority != AuthorityPosture::DENY_ALL {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding("state authority"));
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "learned_owner_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "learned_owner_persisted_tests.rs"]
mod persisted_tests;
