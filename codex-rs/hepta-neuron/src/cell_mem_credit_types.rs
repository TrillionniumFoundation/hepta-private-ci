//! Fixed public inputs for the opt-in direct-quarter MEM credit owner.
//! Source traits are trusted host boundaries, not authority created by a digest.
use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::cell_mem_credit_parameters::CREDIT_Q24;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Original monotonic clock retained for the companion journal lifetime.
pub trait CellMemCreditClockV1 {
    fn epoch(&self) -> Digest32;
    fn now_micros(&mut self) -> Result<u64, CellExecutionError>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellMemCreditWindowV1 {
    pub(crate) epoch: Digest32,
    pub(crate) not_before: u64,
    pub(crate) deadline: u64,
}
impl CellMemCreditWindowV1 {
    pub fn new(
        epoch: Digest32,
        not_before: u64,
        deadline: u64,
    ) -> Result<Self, CellExecutionError> {
        if epoch.is_zero() || deadline <= not_before {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(Self {
            epoch,
            not_before,
            deadline,
        })
    }
    pub fn clock_epoch(&self) -> Digest32 {
        self.epoch
    }
    pub fn not_before_micros(&self) -> u64 {
        self.not_before
    }
    pub fn deadline_micros(&self) -> u64 {
        self.deadline
    }
}

/// Classification of the retained capture sample, not proof that fsync, ACK or
/// process exit completed before the deadline. The live API checks again after
/// persistence; cold completion never replaces the original window.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellMemCreditCompletionV1 {
    CapturedWithinWindow,
    CapturedAfterDeadline,
}
impl CellMemCreditCompletionV1 {
    pub(crate) fn classify(
        window: CellMemCreditWindowV1,
        observed_at: u64,
    ) -> Result<Self, CellExecutionError> {
        if observed_at < window.not_before {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        Ok(if observed_at < window.deadline {
            Self::CapturedWithinWindow
        } else {
            Self::CapturedAfterDeadline
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditOperationV1 {
    pub(crate) id: StableId,
    pub(crate) sequence: u64,
    pub(crate) window: CellMemCreditWindowV1,
}
impl CellMemCreditOperationV1 {
    pub fn new(
        id: StableId,
        sequence: u64,
        window: CellMemCreditWindowV1,
    ) -> Result<Self, CellExecutionError> {
        check_id(&id)?;
        if sequence == 0 || sequence > i64::MAX as u64 {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(Self {
            id,
            sequence,
            window,
        })
    }
    pub fn operation_id(&self) -> &StableId {
        &self.id
    }
    pub fn macro_sequence(&self) -> u64 {
        self.sequence
    }
    pub fn window(&self) -> CellMemCreditWindowV1 {
        self.window
    }
}

/// Bind one actual READ slot to one future independently sourced loss.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditReadRequestV1 {
    pub(crate) operation: CellMemCreditOperationV1,
    pub(crate) slot: usize,
    pub(crate) use_id: StableId,
    pub(crate) consumer: Digest32,
    pub(crate) context: Digest32,
    pub(crate) loss_id: StableId,
    pub(crate) outcome_source: Digest32,
}
impl CellMemCreditReadRequestV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        operation: CellMemCreditOperationV1,
        slot: usize,
        use_id: StableId,
        consumer: Digest32,
        context: Digest32,
        loss_id: StableId,
        outcome_source: Digest32,
    ) -> Result<Self, CellExecutionError> {
        check_id(&use_id)?;
        check_id(&loss_id)?;
        if slot > 1 || consumer.is_zero() || context.is_zero() || outcome_source.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(Self {
            operation,
            slot,
            use_id,
            consumer,
            context,
            loss_id,
            outcome_source,
        })
    }
    pub fn operation(&self) -> &CellMemCreditOperationV1 {
        &self.operation
    }
    pub fn slot(&self) -> usize {
        self.slot
    }
    pub fn use_id(&self) -> &StableId {
        &self.use_id
    }
    pub fn consumer_digest(&self) -> Digest32 {
        self.consumer
    }
    pub fn context_digest(&self) -> Digest32 {
        self.context
    }
    pub fn loss_id(&self) -> &StableId {
        &self.loss_id
    }
    pub fn outcome_source(&self) -> Digest32 {
        self.outcome_source
    }
}

/// Bounded reported outcome. The retained outcome source establishes provenance.
/// This is not a gradient; the owner derives g from the actual READ value.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditOutcomeV1 {
    pub(crate) use_id: StableId,
    pub(crate) loss_id: StableId,
    pub(crate) source: Digest32,
    pub(crate) observed_at: u64,
    pub(crate) target: i32,
}
impl CellMemCreditOutcomeV1 {
    pub fn new(
        use_id: StableId,
        loss_id: StableId,
        source: Digest32,
        observed_at: u64,
        target_q24: i32,
    ) -> Result<Self, CellExecutionError> {
        check_id(&use_id)?;
        check_id(&loss_id)?;
        if source.is_zero() || !(-CREDIT_Q24 / 4..=CREDIT_Q24 / 4).contains(&target_q24) {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(Self {
            use_id,
            loss_id,
            source,
            observed_at,
            target: target_q24,
        })
    }
    pub fn use_id(&self) -> &StableId {
        &self.use_id
    }
    pub fn loss_id(&self) -> &StableId {
        &self.loss_id
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source
    }
    pub fn observed_at_micros(&self) -> u64 {
        self.observed_at
    }
    pub fn target_q24(&self) -> i32 {
        self.target
    }
}

/// Retain the original independent outcome source and complete selected value.
/// A currentness check must not substitute a value or renew the original window.
pub trait CellMemCreditOutcomeSourceV1 {
    fn outcome(&self) -> &CellMemCreditOutcomeV1;
    fn require_current(&mut self) -> Result<(), CellExecutionError>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellMemCreditLibrariesV1 {
    pub(crate) memory: Digest32,
    pub(crate) forward: Digest32,
    pub(crate) trace: Digest32,
}
impl CellMemCreditLibrariesV1 {
    pub fn new(
        memory: Digest32,
        forward: Digest32,
        trace: Digest32,
    ) -> Result<Self, CellExecutionError> {
        if memory.is_zero() || forward.is_zero() || trace.is_zero() {
            return Err(CellExecutionError::InvalidDefinition);
        }
        Ok(Self {
            memory,
            forward,
            trace,
        })
    }
    pub fn memory(&self) -> Digest32 {
        self.memory
    }
    pub fn forward(&self) -> Digest32 {
        self.forward
    }
    pub fn trace(&self) -> Digest32 {
        self.trace
    }
}

/// Logical retained bytes and actual attempts, not a hard wall/RSS guarantee.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellMemCreditBudgetV1 {
    pub(crate) journal_bytes: u64,
    pub(crate) material_bytes: u64,
    pub(crate) records: usize,
    pub(crate) native_calls: u64,
}
impl CellMemCreditBudgetV1 {
    pub fn new(
        journal_bytes: u64,
        material_bytes: u64,
        records: usize,
        native_calls: u64,
    ) -> Result<Self, CellExecutionError> {
        if !(40..=64 * 1024 * 1024).contains(&journal_bytes)
            || !(40..=64 * 1024 * 1024).contains(&material_bytes)
            || !(1..=4096).contains(&records)
            || !(1..=4096).contains(&native_calls)
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(Self {
            journal_bytes,
            material_bytes,
            records,
            native_calls,
        })
    }
    pub fn journal_bytes(&self) -> u64 {
        self.journal_bytes
    }
    pub fn material_bytes(&self) -> u64 {
        self.material_bytes
    }
    pub fn records(&self) -> usize {
        self.records
    }
    pub fn native_calls(&self) -> u64 {
        self.native_calls
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditProfileV1 {
    pub(crate) scope: CellScopeV1,
    pub(crate) clock_epoch: Digest32,
    pub(crate) libraries: CellMemCreditLibrariesV1,
    pub(crate) eta: u32,
    pub(crate) budget: CellMemCreditBudgetV1,
}
impl CellMemCreditProfileV1 {
    pub fn new(
        scope: CellScopeV1,
        clock_epoch: Digest32,
        libraries: CellMemCreditLibrariesV1,
        eta_q24: u32,
        budget: CellMemCreditBudgetV1,
    ) -> Result<Self, CellExecutionError> {
        for id in [&scope.agent_id, &scope.cell_id, &scope.run_id] {
            check_id(id)?;
        }
        if scope.principal_digest.is_zero() || clock_epoch.is_zero() || eta_q24 > CREDIT_Q24 as u32
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        Ok(Self {
            scope,
            clock_epoch,
            libraries,
            eta: eta_q24,
            budget,
        })
    }
    pub fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    pub fn clock_epoch(&self) -> Digest32 {
        self.clock_epoch
    }
    pub fn libraries(&self) -> CellMemCreditLibrariesV1 {
        self.libraries
    }
    pub fn eta_q24(&self) -> u32 {
        self.eta
    }
    pub fn budget(&self) -> CellMemCreditBudgetV1 {
        self.budget
    }
}
pub(crate) fn check_id(id: &StableId) -> Result<(), CellExecutionError> {
    if id.as_str().len() > 256 {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(())
}
