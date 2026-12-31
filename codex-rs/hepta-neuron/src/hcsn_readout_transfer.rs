//! Readout-only successor profiles, with unchanged numerical core and transport.
//! Selection, calibration and capability approval remain external host owners.

use crate::CellExecutionError;
use crate::CellJournalPartitionV1;
use crate::CellKernelV1;
use crate::HcsnLeasedCheckpointV1;
use crate::HcsnLeasedConfigV1;
use crate::HcsnProjectedNumeric32KernelV1;

mod sealed {
    pub trait Readout {}
}
impl sealed::Readout for HcsnLeasedConfigV1 {}
impl sealed::Readout for HcsnProjectedNumeric32KernelV1 {}

/// Built-in leased profiles eligible for exact state transfer after a readout
/// change. Implementations retain the entire core and input transport; this
/// sealed trait neither selects a candidate nor approves its calibration.
pub trait HcsnReadoutKernelV1:
    sealed::Readout + CellKernelV1<Checkpoint = HcsnLeasedCheckpointV1>
{
    fn leased_config(&self) -> &HcsnLeasedConfigV1;
    fn validate_readout_successor(&self, successor: &Self) -> Result<(), CellExecutionError>;
}

fn check_core(
    source: &HcsnLeasedConfigV1,
    target: &HcsnLeasedConfigV1,
) -> Result<(), CellExecutionError> {
    if source.generation().get().checked_add(1) != Some(target.generation().get())
        || source.model().core_digest() != target.model().core_digest()
        || source.model().width() != target.model().width()
        || source.model().layers() != target.model().layers()
        || source.model().readout_digest() == target.model().readout_digest()
    {
        return Err(CellExecutionError::IncompatibleBundle);
    }
    Ok(())
}

impl HcsnReadoutKernelV1 for HcsnLeasedConfigV1 {
    fn leased_config(&self) -> &HcsnLeasedConfigV1 { self }
    fn validate_readout_successor(&self, successor: &Self) -> Result<(), CellExecutionError> {
        check_core(self, successor)
    }
}

impl HcsnReadoutKernelV1 for HcsnProjectedNumeric32KernelV1 {
    fn leased_config(&self) -> &HcsnLeasedConfigV1 { self.recurrent_kernel() }
    fn validate_readout_successor(&self, successor: &Self) -> Result<(), CellExecutionError> {
        check_core(self.recurrent_kernel(), successor.recurrent_kernel())?;
        if self.projection() != successor.projection() {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(())
    }
}

pub(crate) fn validate_readout_definitions<K: HcsnReadoutKernelV1>(
    source: &CellJournalPartitionV1<K>,
    target: &CellJournalPartitionV1<K>,
) -> Result<(), CellExecutionError> {
    let old = &source.definition;
    let new = &target.definition;
    old.semantic_digest()?;
    new.semantic_digest()?;
    old.native.validate_readout_successor(&new.native)?;
    let a = &old.runtime;
    let b = &new.runtime;
    if source.scope.cell_id != old.cell_id
        || target.scope.cell_id != new.cell_id
        || source.scope.agent_id != target.scope.agent_id
        || source.scope.cell_id != target.scope.cell_id
        || source.scope.principal_digest != target.scope.principal_digest
        || source.scope.principal_digest.is_zero()
        || source.scope.run_id == target.scope.run_id
        || old.bundle_digest == new.bundle_digest
        || old.state_schema_digest != new.state_schema_digest
        || old.candidates != new.candidates
        || old.max_input_bytes != new.max_input_bytes
        || old.max_queue_age_micros != new.max_queue_age_micros
        || old.max_resident_bytes != new.max_resident_bytes
        || a.resource_envelope != b.resource_envelope
        || a.model_id != b.model_id
        || a.encoder_digest != b.encoder_digest
        || a.tokenizer_digest != b.tokenizer_digest
        || a.preprocessor_digest != b.preprocessor_digest
        || a.quantization_digest != b.quantization_digest
        || a.runtime_digest != b.runtime_digest
        || a.device_digest != b.device_digest
        || a.normalization_digest != b.normalization_digest
        || a.input_feature_dimension != b.input_feature_dimension
        || a.state_width != b.state_width
        || a.modulator_dimension != b.modulator_dimension
    {
        return Err(CellExecutionError::IncompatibleBundle);
    }
    Ok(())
}
