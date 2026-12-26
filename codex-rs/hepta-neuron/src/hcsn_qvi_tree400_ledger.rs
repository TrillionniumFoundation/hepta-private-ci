//! Calls entered and calls returning successfully, independent of state commits.

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnQviTree400CallCountV1 {
    pub attempted: usize,
    pub completed: usize,
}

/// This is a receipt, not a caller-supplied execution token.
/// No public setter or constructor accepts nonzero counts.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnQviTree400CallLedgerV1 {
    pub(crate) initialization: HcsnQviTree400CallCountV1,
    pub(crate) ticks: HcsnQviTree400CallCountV1,
    pub(crate) paired_head: HcsnQviTree400CallCountV1,
    pub(crate) predicates: HcsnQviTree400CallCountV1,
    /// Test-only transaction-failure seam, after a real successful kernel call.
    #[cfg(test)]
    pub(crate) injected_error_after_ticks: Option<usize>,
}

impl HcsnQviTree400CallLedgerV1 {
    pub fn initialization(&self) -> HcsnQviTree400CallCountV1 {
        self.initialization
    }
    pub fn ticks(&self) -> HcsnQviTree400CallCountV1 {
        self.ticks
    }
    pub fn paired_head(&self) -> HcsnQviTree400CallCountV1 {
        self.paired_head
    }
    pub fn predicates(&self) -> HcsnQviTree400CallCountV1 {
        self.predicates
    }

    /// Price every entered operation, including one that returned an error.
    /// Tree validation, input checks, hashes and allocation have no abstract fee.
    /// This price is not a hardware-time or memory-use measurement.
    pub fn attempted_units(&self) -> usize {
        self.initialization.attempted
            + self.ticks.attempted
            + 2 * self.paired_head.attempted
            + self.predicates.attempted
    }

    /// Successful calls can exceed committed ticks after transaction rollback.
    pub fn completed_units(&self) -> usize {
        self.initialization.completed
            + self.ticks.completed
            + 2 * self.paired_head.completed
            + self.predicates.completed
    }
}
