//! Test observations keep the original journal lock and restore its cursor.
//! No duplicate descriptor or separate pathname read is used for live owners.

use codex_hepta_neuron::AnchorWitnessStore;

use super::CellQ24TrainingOwnerV1;
use super::Error;

impl<W: AnchorWitnessStore> CellQ24TrainingOwnerV1<W> {
    pub(crate) fn qualification_file_bytes(
        &mut self,
        maximum_bytes: u64,
    ) -> Result<Vec<u8>, Error> {
        Ok(self.journal.qualification_file_bytes(maximum_bytes)?)
    }
}
