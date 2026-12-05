/// Ordered durable execution phases for one split operation.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CellSplitPhaseV1 {
    Prepared,
    ArtifactDurable,
    StateSnapshotted,
    StateMigrated,
    RoutePublished,
    GenerationFenced,
    LedgerCommitted,
    Completed,
    Quarantined,
    /// Durable intent written before executing a potentially non-idempotent
    /// migration. Recovery must reconcile the original native effect.
    MigrationInFlight,
}

impl CellSplitPhaseV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Prepared => 0,
            Self::ArtifactDurable => 1,
            Self::StateSnapshotted => 2,
            Self::StateMigrated => 3,
            Self::RoutePublished => 4,
            Self::GenerationFenced => 5,
            Self::LedgerCommitted => 6,
            Self::Completed => 7,
            Self::Quarantined => 8,
            Self::MigrationInFlight => 9,
        }
    }

    const fn terminal(self) -> bool {
        matches!(self, Self::Completed | Self::Quarantined)
    }
}

/// Exact identity and generation binding for one split operation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitPlanV1 {
    pub operation_id: StableId,
    pub source_cell: StableId,
    pub child_cell: StableId,
    pub source_generation: Generation,
    pub child_generation: Generation,
    pub artifact_digest: Digest32,
    pub state_schema_digest: Digest32,
    /// Exact source→child partition/range map owned by the state domain.
    pub state_partition_digest: Digest32,
    /// Independent semantic/invariant verification of the migrated child.
    pub migration_verification_digest: Digest32,
    pub baseline_route_digest: Digest32,
    pub candidate_route_digest: Digest32,
    pub authority_epoch: u64,
}

impl CellSplitPlanV1 {
    /// Validate the split contract and derive the immutable intent digest.
    pub fn validate(&self) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id == self.source_cell || self.operation_id == self.child_cell {
            return Err(CellSplitExecutionErrorV1::InvalidPlan);
        }
        if self.source_cell == self.child_cell
            || self.source_generation.next().ok() != Some(self.child_generation)
            || self.authority_epoch == 0
            || self.baseline_route_digest == self.candidate_route_digest
        {
            return Err(CellSplitExecutionErrorV1::InvalidPlan);
        }
        if [
            self.artifact_digest,
            self.state_schema_digest,
            self.state_partition_digest,
            self.migration_verification_digest,
            self.baseline_route_digest,
            self.candidate_route_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
        {
            return Err(CellSplitExecutionErrorV1::InvalidPlan);
        }
        let mut bytes = b"hepta.cell-split.intent.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        push_id(&mut bytes, &self.source_cell);
        push_id(&mut bytes, &self.child_cell);
        bytes.extend_from_slice(&self.source_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.child_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.authority_epoch.to_be_bytes());
        for digest in [
            self.artifact_digest,
            self.state_schema_digest,
            self.state_partition_digest,
            self.migration_verification_digest,
            self.baseline_route_digest,
            self.candidate_route_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Receipt returned after bytes were actually written and synced to the CAS.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitArtifactCasReceiptV1 {
    pub operation_id: StableId,
    pub artifact_digest: Digest32,
    pub bytes_len: u64,
    pub cas_path_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl CellSplitArtifactCasReceiptV1 {
    fn validate_for(
        &self,
        plan: &CellSplitPlanV1,
        actual_bytes_len: usize,
    ) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.artifact_digest != plan.artifact_digest
            || self.bytes_len != actual_bytes_len as u64
            || self.cas_path_digest.is_zero()
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt("artifact CAS"));
        }
        Ok(self.digest())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell-split.artifact-receipt.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        bytes.extend_from_slice(self.artifact_digest.as_array());
        bytes.extend_from_slice(&self.bytes_len.to_be_bytes());
        bytes.extend_from_slice(self.cas_path_digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

/// Receipt containing the exact state bytes observed before migration.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitSnapshotReceiptV1 {
    pub operation_id: StableId,
    pub source_generation: Generation,
    pub schema_digest: Digest32,
    pub snapshot_digest: Digest32,
    pub bytes: Vec<u8>,
    pub authority: AuthorityPosture,
}

impl CellSplitSnapshotReceiptV1 {
    fn validate_for(&self, plan: &CellSplitPlanV1) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.source_generation != plan.source_generation
            || self.schema_digest != plan.state_schema_digest
            || self.bytes.len() > MAX_STATE_SNAPSHOT_BYTES
            || Digest32::of_bytes(&self.bytes) != self.snapshot_digest
            || self.snapshot_digest.is_zero()
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt("state snapshot"));
        }
        Ok(self.digest())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell-split.snapshot-receipt.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        bytes.extend_from_slice(&self.source_generation.get().to_be_bytes());
        bytes.extend_from_slice(self.schema_digest.as_array());
        bytes.extend_from_slice(self.snapshot_digest.as_array());
        bytes.extend_from_slice(&(self.bytes.len() as u64).to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Receipt returned after the child state owner commits the migrated state.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitMigrationReceiptV1 {
    pub operation_id: StableId,
    pub source_generation: Generation,
    pub child_generation: Generation,
    pub snapshot_digest: Digest32,
    pub state_partition_digest: Digest32,
    pub verification_digest: Digest32,
    pub child_state_digest: Digest32,
    pub committed: bool,
    pub authority: AuthorityPosture,
}

impl CellSplitMigrationReceiptV1 {
    fn validate_for(
        &self,
        plan: &CellSplitPlanV1,
        snapshot: &CellSplitSnapshotReceiptV1,
    ) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.source_generation != plan.source_generation
            || self.child_generation != plan.child_generation
            || self.snapshot_digest != snapshot.snapshot_digest
            || self.state_partition_digest != plan.state_partition_digest
            || self.verification_digest != plan.migration_verification_digest
            || self.child_state_digest.is_zero()
            || !self.committed
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt("state migration"));
        }
        Ok(self.digest())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell-split.migration-receipt.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        bytes.extend_from_slice(&self.source_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.child_generation.get().to_be_bytes());
        bytes.extend_from_slice(self.snapshot_digest.as_array());
        bytes.extend_from_slice(self.state_partition_digest.as_array());
        bytes.extend_from_slice(self.verification_digest.as_array());
        bytes.extend_from_slice(self.child_state_digest.as_array());
        bytes.push(u8::from(self.committed));
        Digest32::of_bytes(&bytes)
    }
}

/// A separate durable rollback receipt. A migration-commit receipt must not
/// masquerade as proof that the original state was restored.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitRollbackReceiptV1 {
    pub operation_id: StableId,
    pub source_generation: Generation,
    pub child_generation: Generation,
    pub snapshot_digest: Digest32,
    pub restored_state_digest: Digest32,
    pub durable: bool,
    pub verified: bool,
    pub authority: AuthorityPosture,
}

impl CellSplitRollbackReceiptV1 {
    fn validate_for(
        &self,
        plan: &CellSplitPlanV1,
        snapshot: &CellSplitSnapshotReceiptV1,
    ) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.source_generation != plan.source_generation
            || self.child_generation != plan.child_generation
            || self.snapshot_digest != snapshot.snapshot_digest
            || self.restored_state_digest.is_zero()
            || !self.durable
            || !self.verified
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt("state rollback"));
        }
        let mut bytes = b"hepta.cell-split.rollback-receipt.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        bytes.extend_from_slice(&self.source_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.child_generation.get().to_be_bytes());
        bytes.extend_from_slice(self.snapshot_digest.as_array());
        bytes.extend_from_slice(self.restored_state_digest.as_array());
        bytes.push(u8::from(self.durable));
        bytes.push(u8::from(self.verified));
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Receipt returned only after the CNS route is published for the child.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitRouteCutoverReceiptV1 {
    pub operation_id: StableId,
    pub source_generation: Generation,
    pub child_generation: Generation,
    pub predecessor_route_digest: Digest32,
    pub published_route_digest: Digest32,
    pub published: bool,
    pub authority: AuthorityPosture,
}

impl CellSplitRouteCutoverReceiptV1 {
    fn validate_for(&self, plan: &CellSplitPlanV1) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.source_generation != plan.source_generation
            || self.child_generation != plan.child_generation
            || self.predecessor_route_digest != plan.baseline_route_digest
            || self.published_route_digest != plan.candidate_route_digest
            || !self.published
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "CNS route cutover",
            ));
        }
        Ok(self.digest())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell-split.route-receipt.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        bytes.extend_from_slice(&self.source_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.child_generation.get().to_be_bytes());
        bytes.extend_from_slice(self.predecessor_route_digest.as_array());
        bytes.extend_from_slice(self.published_route_digest.as_array());
        bytes.push(u8::from(self.published));
        Digest32::of_bytes(&bytes)
    }
}

/// Receipt returned by the supervisor generation fence after admission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitGenerationFenceReceiptV1 {
    pub operation_id: StableId,
    pub predecessor_generation: Generation,
    pub fenced_generation: Generation,
    pub fence_digest: Digest32,
    pub admitted: bool,
    pub authority: AuthorityPosture,
}

impl CellSplitGenerationFenceReceiptV1 {
    fn validate_for(&self, plan: &CellSplitPlanV1) -> Result<Digest32, CellSplitExecutionErrorV1> {
        if self.operation_id != plan.operation_id
            || self.predecessor_generation != plan.source_generation
            || self.fenced_generation != plan.child_generation
            || self.fence_digest.is_zero()
            || !self.admitted
            || self.authority != AuthorityPosture::DENY_ALL
        {
            return Err(CellSplitExecutionErrorV1::InvalidReceipt(
                "generation fence",
            ));
        }
        Ok(self.digest())
    }

    fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell-split.fence-receipt.v1\0".to_vec();
        push_id(&mut bytes, &self.operation_id);
        bytes.extend_from_slice(&self.predecessor_generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.fenced_generation.get().to_be_bytes());
        bytes.extend_from_slice(self.fence_digest.as_array());
        bytes.push(u8::from(self.admitted));
        Digest32::of_bytes(&bytes)
    }
}

/// The phase receipt returned to a caller after a durable ledger append.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitLedgerReceiptV1 {
    pub operation_id: StableId,
    pub sequence: u64,
    pub phase: CellSplitPhaseV1,
    pub previous_record_digest: Digest32,
    pub record_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Recoverable owner error. Callback failures carry only bounded diagnostic
/// text; raw state and artifact bytes never enter the execution ledger.
#[derive(Debug)]
pub enum CellSplitExecutionErrorV1 {
    Io(io::ErrorKind),
    Busy,
    CorruptJournal,
    JournalTooLarge,
    RecordTooLarge,
    InvalidPlan,
    PlanMismatch,
    InvalidTransition {
        from: CellSplitPhaseV1,
        to: CellSplitPhaseV1,
    },
    InvalidReceipt(&'static str),
    ArtifactDigestMismatch,
    ArtifactTooLarge,
    /// Native migration outcome cannot be proven; do not invoke Execute again.
    MigrationReconciliationRequired,
    /// The real native owner lives in canonical operator acceptance; this
    /// supervisor reference implementation must not dispatch production effects.
    CanonicalOwnerRequired,
    Callback {
        stage: &'static str,
        message: String,
    },
}

impl fmt::Display for CellSplitExecutionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellSplitExecutionErrorV1 {}

impl From<io::Error> for CellSplitExecutionErrorV1 {
    fn from(value: io::Error) -> Self {
        Self::Io(value.kind())
    }
}

