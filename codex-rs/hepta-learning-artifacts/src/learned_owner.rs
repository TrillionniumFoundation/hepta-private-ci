//! Durable learned-role state owner.
//!
//! This owner is shared by Representation, Predictor, Value, Decision and
//! Evaluator. It persists the bytes produced by a role runtime through the
//! signed `StateCheckpointOwnerV1`; it does not invoke a model, choose an
//! artifact, activate a route, or manufacture host/observer evidence.

//!
//! The host must retain its exclusive writer lease and protected state directory
//! across construction, persistence and recovery. Persistence errors that are
//! indeterminate stop the durable state handle's write/step admission until it is recreated
//! from an authenticated, synchronized file reopen. Historical getters do not
//! constitute a current authorization or directory durability proof.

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
    /// Whether this handle needs an explicit, authenticated file reopen.
    /// Clones are staging snapshots, not independent host writer leases.
    #[must_use]
    pub fn durability_recovery_required(&self) -> bool {
        self.durability_recovery_required
    }

    fn require_durable_ready(&self) -> Result<(), DurableLearnedRoleOwnerErrorV1> {
        if self.durability_recovery_required {
            return Err(DurableStateError::RecoveryRequired.into());
        }
        Ok(())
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
        if expected_snapshot.is_some() {
            return Err(DurableLearnedRoleOwnerErrorV1::Binding(
                "initial checkpoint exists",
            ));
        }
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
        let active_generation = snapshot
            .entries
            .iter()
            .filter(|(receipt, _)| {
                receipt.cell_id == owner.definition.cell_id && receipt.state_digest == active_head
            })
            .map(|(receipt, _)| receipt.generation)
            .max();
        if snapshot.active_heads.len() != 1
            || snapshot.entries.iter().any(|(receipt, _)| {
                receipt.cell_id != owner.definition.cell_id
                    || receipt.state_schema_digest != owner.definition.state_schema_digest
            })
            || active_generation != Some(owner.definition.generation)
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
mod tests {
    use super::*;
    use codex_hepta_types::CellCapabilityProfileV1;
    use codex_hepta_types::CellPersistenceClassV1;
    use codex_hepta_types::CellRoleV1;
    use codex_hepta_types::CellStepStatusV1;
    use codex_hepta_types::CellUpdateModeV1;
    use codex_hepta_types::Generation;
    use pretty_assertions::assert_eq;

    fn d(seed: u8) -> Digest32 {
        Digest32::from_array([seed; 32])
    }
    fn id(value: &str) -> StableId {
        StableId::new(value).expect("id")
    }

    fn definition() -> CellDefinitionV2 {
        let role = CellRoleV1::Representation;
        let capability_profile = CellCapabilityProfileV1 {
            role,
            observation_schema_digest: d(1),
            output_schema_digest: d(2),
            state_schema_digest: d(3),
            input_port_digest: d(4),
            output_port_digest: d(5),
            termination_port_digest: d(6),
            owner_module: id("hepta.rep.owner"),
            persistence_class: CellPersistenceClassV1::Checkpointed,
            update_mode: CellUpdateModeV1::InferenceOnly,
            fallback_role: None,
            objective_digest: d(7),
            resource_budget_digest: d(8),
            evaluation_profile_digest: d(9),
            authority: AuthorityPosture::DENY_ALL,
        };
        CellDefinitionV2 {
            cell_id: id("cell.rep.durable"),
            generation: Generation::new(1).expect("gen"),
            scope_digest: d(10),
            lineage_digest: d(11),
            role,
            capability_profile,
            parameter_bundle_digest: d(12),
            state_schema_digest: d(3),
            port_abi_digest: d(13),
            owner_module: id("hepta.rep.owner"),
            objective_digest: d(7),
            fallback_role: None,
            evidence_owner: id("learning.eval.rep"),
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    #[test]
    fn state_owner_commits_reloads_persists_and_reopens() {
        let key = SigningKey::from_bytes(&[7; 32]);
        let definition = definition();
        let mut owner =
            DurableLearnedRoleOwnerV1::new(definition.clone(), id("owner.rep"), key.clone())
                .expect("owner");
        let state = b"representation-state-v1".to_vec();
        let genesis = owner
            .seed_initial_state(id("op.rep.genesis"), b"genesis-state".to_vec(), None, None)
            .expect("genesis");
        let step = CellStepReceiptV1 {
            cell_id: definition.cell_id.clone(),
            generation: definition.generation,
            scope_digest: definition.scope_digest,
            role: definition.role,
            capability_digest: definition.capability_digest().expect("cap"),
            input_frontier_digest: d(20),
            state_predecessor_digest: genesis.state_digest,
            state_successor_digest: Digest32::of_bytes(&state),
            output_digest: d(22),
            uncertainty_ppm: 1,
            ood_ppm: 2,
            resource_receipt_digest: d(23),
            evidence_digest: d(24),
            status: CellStepStatusV1::Accepted,
            authority: AuthorityPosture::DENY_ALL,
        };
        let receipt = owner
            .commit_step(id("op.rep"), &step, state.clone(), None, None)
            .expect("commit");
        assert_eq!(owner.reload(&receipt).expect("reload"), state);
        let path = std::env::temp_dir().join(format!("hepta-role-state-{}", std::process::id()));
        let _ = std::fs::remove_file(&path);
        owner.persist(&path).expect("persist");
        let saved_digest = DurableStateOwnerV1::snapshot_digest(&path)
            .expect("snapshot")
            .expect("present");
        let mut fresh_instance =
            DurableLearnedRoleOwnerV1::new(definition.clone(), id("owner.rep"), key.clone())
                .expect("fresh");
        assert!(
            fresh_instance
                .seed_initial_state_persisted(
                    &path,
                    id("op.rep.reseed"),
                    b"foreign-genesis".to_vec(),
                    None,
                    None,
                )
                .is_err()
        );
        assert_eq!(
            DurableStateOwnerV1::snapshot_digest(&path).expect("unchanged"),
            Some(saved_digest),
        );
        let reopened = DurableLearnedRoleOwnerV1::reopen(
            path.clone(),
            definition.clone(),
            id("owner.rep"),
            key.clone(),
        )
        .expect("reopen");
        assert_eq!(
            reopened.reload(&receipt).expect("reloaded"),
            b"representation-state-v1"
        );
        let mut foreign = definition.clone();
        foreign.cell_id = id("cell.foreign");
        assert!(
            DurableLearnedRoleOwnerV1::reopen(&path, foreign, id("owner.rep"), key.clone(),)
                .is_err()
        );
        let mut next_generation = definition;
        next_generation.generation = Generation::new(2).expect("generation");
        assert!(
            DurableLearnedRoleOwnerV1::reopen(&path, next_generation, id("owner.rep"), key,)
                .is_err()
        );
        let _ = std::fs::remove_file(path);
    }

    #[test]
    fn reopen_rejects_older_definition_for_byte_identical_new_generation() {
        let mut original_definition = definition();
        original_definition.generation = Generation::new(1).expect("generation");
        let mut current_definition = original_definition.clone();
        current_definition.generation = Generation::new(2).expect("generation");
        let key = SigningKey::from_bytes(&[71; 32]);
        let owner_id = id("owner.learned.generation-fence");
        let mut state =
            StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("signed state owner");
        let bytes = b"byte-identical-generation-state".to_vec();
        let first = state
            .commit(
                id("operation.learned.generation.1"),
                original_definition.cell_id.clone(),
                original_definition.generation,
                original_definition.state_schema_digest,
                Digest32::ZERO,
                bytes.clone(),
                None,
                None,
            )
            .expect("first generation");
        let second = state
            .commit(
                id("operation.learned.generation.2"),
                current_definition.cell_id.clone(),
                current_definition.generation,
                current_definition.state_schema_digest,
                first.state_digest,
                bytes.clone(),
                None,
                None,
            )
            .expect("same bytes next generation");
        assert_eq!(first.state_digest, second.state_digest);
        let directory = tempfile::tempdir().expect("temporary state directory");
        let path = directory.path().join("state.snapshot");
        DurableStateOwnerV1::persist(&path, &state.snapshot()).expect("signed snapshot");
        assert!(matches!(
            DurableLearnedRoleOwnerV1::reopen(
                &path,
                original_definition,
                owner_id.clone(),
                key.clone(),
            ),
            Err(DurableLearnedRoleOwnerErrorV1::Binding(
                "checkpoint definition"
            ))
        ));
        let reopened = DurableLearnedRoleOwnerV1::reopen(&path, current_definition, owner_id, key)
            .expect("current generation reopen");
        assert_eq!(reopened.reload(&second).expect("current bytes"), bytes);
        assert!(reopened.reload(&first).is_err());
    }
}
