//! Optional local forecast calculation; no owner, state write, or model dispatch.

use std::fmt;
use std::time::Instant;

use codex_utils_hia_native::NativeAbiError;

use crate::GAUSSIAN_PAIRWISE_FORECAST_OUTPUT_BYTES_V1;
use crate::GaussianPairwiseForecastIdentityV1;
use crate::GaussianPairwiseForecastRequestV1;
use crate::GaussianPairwiseForecastV1;
use crate::GaussianPairwiseFrameErrorV1;

/// Attribute deterministic local work separately from external model dispatch.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianPairwiseForecastPurposeV1 {
    FreshRead,
    DeterministicReplay,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum GaussianPairwiseForecastNativeErrorV1 {
    Native(NativeAbiError),
    Output(GaussianPairwiseFrameErrorV1),
}

impl fmt::Display for GaussianPairwiseForecastNativeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Native(error) => fmt::Display::fmt(error, formatter),
            Self::Output(error) => fmt::Display::fmt(error, formatter),
        }
    }
}

impl std::error::Error for GaussianPairwiseForecastNativeErrorV1 {}

/// Facts about a normally returned local call, including rejected output.
/// Wall time includes this method only, not worker preparation, CPU or billing.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GaussianPairwiseForecastLocalAttemptV1 {
    pub purpose: GaussianPairwiseForecastPurposeV1,
    pub identity: GaussianPairwiseForecastIdentityV1,
    pub admitted_archive_sha256: &'static str,
    pub elapsed_nanos: u128,
    pub result: Result<GaussianPairwiseForecastV1, GaussianPairwiseForecastNativeErrorV1>,
}

impl GaussianPairwiseForecastRequestV1 {
    /// Invoke the separately admitted static module. A future owner must use the
    /// isolated worker: allocator failure can trap before an attempt is returned.
    /// Successful numeric computation does not renew a lease or admit a checkpoint.
    pub fn execute_local_forecast_native(
        &self,
        purpose: GaussianPairwiseForecastPurposeV1,
    ) -> GaussianPairwiseForecastLocalAttemptV1 {
        let started = Instant::now();
        let mut output = [0; GAUSSIAN_PAIRWISE_FORECAST_OUTPUT_BYTES_V1];
        let result = codex_utils_hia_native::gaussian_pairwise_forecast(
            self.as_bytes(),
            &mut output,
            &mut [],
        )
        .map_err(GaussianPairwiseForecastNativeErrorV1::Native)
        .and_then(|written| {
            if written as usize != output.len() {
                return Err(GaussianPairwiseForecastNativeErrorV1::Native(
                    NativeAbiError::InvalidResult(u64::from(written)),
                ));
            }
            self.decode_output(&output)
                .map_err(GaussianPairwiseForecastNativeErrorV1::Output)
        });
        GaussianPairwiseForecastLocalAttemptV1 {
            purpose,
            identity: self.identity().clone(),
            admitted_archive_sha256:
                codex_utils_hia_native::GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256,
            elapsed_nanos: started.elapsed().as_nanos(),
            result,
        }
    }
}

#[cfg(test)]
#[path = "gaussian_pairwise_forecast_native_tests.rs"]
mod tests;
