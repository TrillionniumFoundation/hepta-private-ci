//! Read-only access to the actual retained parameter owner under its own lock.
use std::sync::Mutex;

use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_neuron::AnchorWitnessStore;

use super::AgentdCellParameterErrorV1;
use super::lock_error;
use crate::AgentdCellParameterJournalV1;

mod sealed {
    /// Only the original memory and durable owner mutexes implement this port.
    pub trait Sealed {}
    impl Sealed for std::sync::Mutex<codex_hepta_learning_artifacts::CellParameterBundleOwnerV1> {}
    impl<W: codex_hepta_neuron::AnchorWitnessStore + Send> Sealed
        for std::sync::Mutex<crate::AgentdCellParameterJournalV1<W>>
    {
    }
}

/// Sealed to the two existing owner mechanisms. Implementations borrow the
/// actual owner exactly once while holding its original mutex. No mutable
/// owner, replacement Arc, reconstructed history or execution grant is returned.
/// The durable implementation additionally checks its own live witness both
/// before the read and before accepting the result.
pub trait AgentdCellParameterReadPortV1: sealed::Sealed + Send + Sync {
    fn with_current(
        &self,
        read: &mut dyn FnMut(&CellParameterBundleOwnerV1) -> Result<(), AgentdCellParameterErrorV1>,
    ) -> Result<(), AgentdCellParameterErrorV1>;
}

impl AgentdCellParameterReadPortV1 for Mutex<CellParameterBundleOwnerV1> {
    fn with_current(
        &self,
        read: &mut dyn FnMut(&CellParameterBundleOwnerV1) -> Result<(), AgentdCellParameterErrorV1>,
    ) -> Result<(), AgentdCellParameterErrorV1> {
        let owner = self.try_lock().map_err(lock_error)?;
        read(&owner)
    }
}

impl<W: AnchorWitnessStore + Send> AgentdCellParameterReadPortV1
    for Mutex<AgentdCellParameterJournalV1<W>>
{
    fn with_current(
        &self,
        read: &mut dyn FnMut(&CellParameterBundleOwnerV1) -> Result<(), AgentdCellParameterErrorV1>,
    ) -> Result<(), AgentdCellParameterErrorV1> {
        let mut owner = self.try_lock().map_err(lock_error)?;
        read(owner.owner().map_err(AgentdCellParameterErrorV1::Durable)?)?;
        owner.owner().map_err(AgentdCellParameterErrorV1::Durable)?;
        Ok(())
    }
}
