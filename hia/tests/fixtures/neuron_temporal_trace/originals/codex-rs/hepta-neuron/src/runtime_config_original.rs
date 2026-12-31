//! Exact original complete validation method, compiled only for differential tests.
use super::*;

struct NeuronRuntimeConfigV1(super::NeuronRuntimeConfigV1);

impl std::ops::Deref for NeuronRuntimeConfigV1 {
    type Target = super::NeuronRuntimeConfigV1;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

include!("../../../hia/tests/fixtures/neuron_runtime_config/original_constants.rs.txt");
include!("../../../hia/tests/fixtures/neuron_runtime_config/original_impl.rs.txt");

pub(crate) fn validate(
    config: &super::NeuronRuntimeConfigV1,
    native: &SparseConfig,
) -> Result<(), NeuronRuntimeError> {
    NeuronRuntimeConfigV1(config.clone()).validate_native(native)
}
