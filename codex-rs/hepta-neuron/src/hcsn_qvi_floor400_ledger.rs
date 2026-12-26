//! Entered calls are billed once, including failed attempts and rolled-back ticks.
use crate::HcsnQviTree400CallCountV1;
use crate::HcsnQviTree400CallLedgerV1;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnQviFloor400CallLedgerV1 {
    pub(crate) physical: HcsnQviTree400CallLedgerV1,
    pub(crate) controller: HcsnQviTree400CallCountV1,
    pub(crate) innovation: HcsnQviTree400CallCountV1,
}

impl HcsnQviFloor400CallLedgerV1 {
    pub fn initialization(&self) -> HcsnQviTree400CallCountV1 {
        self.physical.initialization()
    }
    pub fn ticks(&self) -> HcsnQviTree400CallCountV1 {
        self.physical.ticks()
    }
    pub fn paired_head(&self) -> HcsnQviTree400CallCountV1 {
        self.physical.paired_head()
    }
    /// Completed means the bound reply was accepted. Actual ELF entry/return
    /// counts belong to the independent bridge journal, not this IPC receipt.
    pub fn controller(&self) -> HcsnQviTree400CallCountV1 {
        self.controller
    }
    pub fn innovation(&self) -> HcsnQviTree400CallCountV1 {
        self.innovation
    }
    pub fn attempted_units(&self) -> usize {
        self.physical.attempted_units() + self.controller.attempted + self.innovation.attempted
    }
    pub fn completed_units(&self) -> usize {
        self.physical.completed_units() + self.controller.completed + self.innovation.completed
    }
}
