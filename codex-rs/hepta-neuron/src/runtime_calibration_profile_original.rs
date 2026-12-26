//! Exact original full calibration-profile validation for differential tests.
use super::*;

struct NeuronCalibrationProfileV1(super::NeuronCalibrationProfileV1);

impl std::ops::Deref for NeuronCalibrationProfileV1 {
    type Target = super::NeuronCalibrationProfileV1;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

include!("../../../hia/tests/fixtures/neuron_calibration_profile/original_q24.rs.txt");
include!("../../../hia/tests/fixtures/neuron_calibration_profile/original_maximum_error.rs.txt");
include!("../../../hia/tests/fixtures/neuron_calibration_profile/original_ppm.rs.txt");
include!("../../../hia/tests/fixtures/neuron_calibration_profile/original_impl.rs.txt");

pub(crate) fn validate(
    profile: &super::NeuronCalibrationProfileV1,
    generation: Generation,
) -> Result<(), NeuronRuntimeError> {
    NeuronCalibrationProfileV1(profile.clone()).validate(generation)
}
