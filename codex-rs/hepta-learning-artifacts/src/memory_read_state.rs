use super::*;

/// Durable state owner for one MemoryRead cell.
///
/// Retrieval itself remains owned by `MemoryReadArtifactOwnerV1` and the
/// cognitive store. This owner supplies the missing lifecycle half: the
/// adapter's state successor is checked against the exact bytes committed to
/// the signed checkpoint owner, then the history can be persisted, reopened,
/// rolled back, and tombstoned after a process restart.
#[derive(Clone, Debug)]
pub struct DurableMemoryReadStateOwnerV1 {
    definition: CellDefinitionV2,
    owner_id: StableId,
    state: StateCheckpointOwnerV1,
    durability_recovery_required: bool,
}

#[derive(Debug)]
pub enum DurableMemoryReadStateOwnerErrorV1 {
    Contract(CellRoleContractErrorV1),
    State(crate::ProductionOwnerError),
    Durable(DurableStateError),
    EmptyId(&'static str),
    RoleMismatch,
    Binding(&'static str),
}

impl fmt::Display for DurableMemoryReadStateOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for DurableMemoryReadStateOwnerErrorV1 {}

impl From<CellRoleContractErrorV1> for DurableMemoryReadStateOwnerErrorV1 {
    fn from(value: CellRoleContractErrorV1) -> Self {
        Self::Contract(value)
    }
}

impl From<crate::ProductionOwnerError> for DurableMemoryReadStateOwnerErrorV1 {
    fn from(value: crate::ProductionOwnerError) -> Self {
        Self::State(value)
    }
}

impl From<DurableStateError> for DurableMemoryReadStateOwnerErrorV1 {
    fn from(value: DurableStateError) -> Self {
        Self::Durable(value)
    }
}

impl DurableMemoryReadStateOwnerV1 {
    pub fn durability_recovery_required(&self) -> bool {
        self.durability_recovery_required
    }

    fn persist_candidate(
        &mut self,
        path: impl AsRef<std::path::Path>,
        mut candidate: Self,
        expected_digest: Option<Digest32>,
    ) -> Result<(), DurableMemoryReadStateOwnerErrorV1> {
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

    fn require_durable_ready(&self) -> Result<(), DurableMemoryReadStateOwnerErrorV1> {
        if self.durability_recovery_required {
            return Err(DurableStateError::RecoveryRequired.into());
        }
        Ok(())
    }

    pub fn new(
        definition: CellDefinitionV2,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<Self, DurableMemoryReadStateOwnerErrorV1> {
        definition.validate()?;
        if definition.role != CellRoleV1::MemoryRead {
            return Err(DurableMemoryReadStateOwnerErrorV1::RoleMismatch);
        }
        if owner_id.as_str().is_empty() {
            return Err(DurableMemoryReadStateOwnerErrorV1::EmptyId("owner"));
        }
        Ok(Self {
            definition,
            owner_id: owner_id.clone(),
            state: StateCheckpointOwnerV1::new(owner_id, signing_key)?,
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

    pub fn seed_initial_state(
        &mut self,
        operation_id: StableId,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        if state_bytes.is_empty() {
            return Err(DurableMemoryReadStateOwnerErrorV1::Binding("initial state"));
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
        path: impl AsRef<std::path::Path>,
        operation_id: StableId,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableMemoryReadStateOwnerErrorV1> {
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

    pub fn commit_execution(
        &mut self,
        operation_id: StableId,
        execution: &MemoryReadExecutionV1,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        self.validate_step(&execution.role_step.receipt, &state_bytes)?;
        Ok(self.state.commit(
            operation_id,
            self.definition.cell_id.clone(),
            self.definition.generation,
            self.definition.state_schema_digest,
            execution.role_step.receipt.state_predecessor_digest,
            state_bytes,
            host_evidence_digest,
            observer_evidence_digest,
        )?)
    }

    pub fn commit_execution_persisted(
        &mut self,
        path: impl AsRef<std::path::Path>,
        operation_id: StableId,
        execution: &MemoryReadExecutionV1,
        state_bytes: Vec<u8>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<StateCommitReceiptV1, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot =
            DurableStateOwnerV1::predecessor_for_snapshot(path.as_ref(), &self.state.snapshot())?;
        let mut candidate = self.clone();
        let receipt = candidate.commit_execution(
            operation_id,
            execution,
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
    ) -> Result<Vec<u8>, DurableMemoryReadStateOwnerErrorV1> {
        self.validate_receipt(receipt)?;
        Ok(self
            .state
            .reload_active(&self.definition.cell_id, receipt)?)
    }

    pub fn persist(
        &mut self,
        path: impl AsRef<std::path::Path>,
    ) -> Result<Digest32, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        let result = DurableStateOwnerV1::persist(path, &self.state.snapshot());
        if matches!(&result, Err(DurableStateError::Indeterminate { .. })) {
            self.durability_recovery_required = true;
        }
        Ok(result?)
    }

    pub fn persist_if_digest(
        &mut self,
        path: impl AsRef<std::path::Path>,
        expected_digest: Option<Digest32>,
    ) -> Result<Digest32, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        let result =
            DurableStateOwnerV1::persist_if_digest(path, &self.state.snapshot(), expected_digest);
        if matches!(&result, Err(DurableStateError::Indeterminate { .. })) {
            self.durability_recovery_required = true;
        }
        Ok(result?)
    }

    pub fn reopen(
        path: impl AsRef<std::path::Path>,
        definition: CellDefinitionV2,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<Self, DurableMemoryReadStateOwnerErrorV1> {
        // Reopen verifies signatures first. Inspect exactly that verified
        // snapshot rather than an earlier unchecked read of the same path.
        let owner = Self::new(definition, owner_id.clone(), signing_key.clone())?;
        let state = DurableStateOwnerV1::reopen(path, owner_id, signing_key)?;
        let snapshot = state.snapshot();
        let active_head = snapshot
            .active_heads
            .iter()
            .find(|(cell_id, _)| *cell_id == owner.definition.cell_id)
            .map(|(_, digest)| *digest)
            .ok_or(DurableMemoryReadStateOwnerErrorV1::Binding(
                "active state head",
            ))?;
        if snapshot.active_heads.len() != 1
            || snapshot.entries.iter().any(|(receipt, _)| {
                receipt.cell_id != owner.definition.cell_id
                    || receipt.state_schema_digest != owner.definition.state_schema_digest
            })
            || !snapshot.entries.iter().rev().any(|(receipt, _)| {
                receipt.cell_id == owner.definition.cell_id
                    && receipt.state_digest == active_head
                    && receipt.generation == owner.definition.generation
            })
        {
            return Err(DurableMemoryReadStateOwnerErrorV1::Binding(
                "checkpoint definition",
            ));
        }
        Ok(Self { state, ..owner })
    }

    pub fn snapshot(&self) -> StateCheckpointSnapshotV1 {
        self.state.snapshot()
    }

    pub fn rollback(
        &mut self,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        self.validate_receipt(receipt)?;
        Ok(self.state.rollback(&self.definition.cell_id, receipt)?)
    }

    pub fn rollback_persisted(
        &mut self,
        path: impl AsRef<std::path::Path>,
        receipt: &StateCommitReceiptV1,
    ) -> Result<Vec<u8>, DurableMemoryReadStateOwnerErrorV1> {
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
    ) -> Result<StateTombstoneReceiptV1, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        Ok(self.state.tombstone(
            self.definition.cell_id.clone(),
            self.definition.generation,
            reason_digest,
        )?)
    }

    pub fn tombstone_persisted(
        &mut self,
        path: impl AsRef<std::path::Path>,
        reason_digest: Digest32,
    ) -> Result<StateTombstoneReceiptV1, DurableMemoryReadStateOwnerErrorV1> {
        self.require_durable_ready()?;
        let expected_snapshot =
            DurableStateOwnerV1::predecessor_for_snapshot(path.as_ref(), &self.state.snapshot())?;
        let mut candidate = self.clone();
        let receipt = candidate.tombstone(reason_digest)?;
        self.persist_candidate(path, candidate, expected_snapshot)?;
        Ok(receipt)
    }

    fn validate_receipt(
        &self,
        receipt: &StateCommitReceiptV1,
    ) -> Result<(), DurableMemoryReadStateOwnerErrorV1> {
        if receipt.cell_id != self.definition.cell_id
            || receipt.generation != self.definition.generation
            || receipt.state_schema_digest != self.definition.state_schema_digest
        {
            return Err(DurableMemoryReadStateOwnerErrorV1::Binding("state receipt"));
        }
        Ok(())
    }

    fn validate_step(
        &self,
        step: &CellStepReceiptV1,
        state_bytes: &[u8],
    ) -> Result<(), DurableMemoryReadStateOwnerErrorV1> {
        step.validate()
            .map_err(|_| DurableMemoryReadStateOwnerErrorV1::Binding("step contract"))?;
        if step.role != CellRoleV1::MemoryRead
            || step.cell_id != self.definition.cell_id
            || step.generation != self.definition.generation
            || step.scope_digest != self.definition.scope_digest
            || step.capability_digest
                != self
                    .definition
                    .capability_digest()
                    .map_err(|_| DurableMemoryReadStateOwnerErrorV1::Binding("capability"))?
            || Digest32::of_bytes(state_bytes) != step.state_successor_digest
        {
            return Err(DurableMemoryReadStateOwnerErrorV1::Binding("typed step"));
        }
        if state_bytes.is_empty() || step.authority.grants_any() {
            return Err(DurableMemoryReadStateOwnerErrorV1::Binding(
                "state authority",
            ));
        }
        Ok(())
    }
}
