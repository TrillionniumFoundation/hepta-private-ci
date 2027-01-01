//! Local numeric execution only. Neither path dispatches an external model.

use std::fmt;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_utils_hia_native::NativeAbiError;

use crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1;
use crate::GaussianPairwiseFrameErrorV1;
use crate::GaussianPairwiseFrameV1;
use crate::GaussianPairwiseRequestV1;

/// Attribution of local numeric work, independent of external-model dispatch.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianPairwiseLocalPurposeV1 {
    FreshTransition,
    DeterministicReplay,
}

/// Local monotonic wall cost, not a scheduler receipt, CPU cost or dispatch permit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GaussianPairwiseLocalCostV1 {
    pub purpose: GaussianPairwiseLocalPurposeV1,
    pub request_digest: Digest32,
    pub elapsed_nanos: u128,
}

/// A normally returned attempt preserves its measured cost, including numeric rejection.
/// Allocation failure can trap the process before this value exists.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GaussianPairwiseLocalAttemptV1 {
    pub cost: GaussianPairwiseLocalCostV1,
    pub result: Result<GaussianPairwiseFrameV1, GaussianPairwiseNativeErrorV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum GaussianPairwiseNativeErrorV1 {
    Native(NativeAbiError),
    Output(GaussianPairwiseFrameErrorV1),
}

impl fmt::Display for GaussianPairwiseNativeErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Native(error) => fmt::Display::fmt(error, formatter),
            Self::Output(error) => fmt::Display::fmt(error, formatter),
        }
    }
}

impl std::error::Error for GaussianPairwiseNativeErrorV1 {}

impl GaussianPairwiseRequestV1 {
    /// Execute only the admitted local numeric module; the caller retains the
    /// original owner and must charge this cost before final current/deadline checks.
    /// Replay must not reuse a previous external dispatch charge or issue a new one.
    pub fn execute_local_native(
        &self,
        purpose: GaussianPairwiseLocalPurposeV1,
    ) -> GaussianPairwiseLocalAttemptV1 {
        let start = Instant::now();
        let request_digest = Digest32::of_bytes(self.as_bytes());
        let mut output = vec![0; GAUSSIAN_PAIRWISE_FRAME_BYTES_V1];
        let result =
            codex_utils_hia_native::gaussian_pairwise_frame(self.as_bytes(), &mut output, &mut [])
                .map_err(GaussianPairwiseNativeErrorV1::Native)
                .and_then(|written| {
                    if written as usize != output.len() {
                        return Err(GaussianPairwiseNativeErrorV1::Native(
                            NativeAbiError::InvalidResult(u64::from(written)),
                        ));
                    }
                    self.decode_output(&output)
                        .map_err(GaussianPairwiseNativeErrorV1::Output)
                });
        GaussianPairwiseLocalAttemptV1 {
            cost: GaussianPairwiseLocalCostV1 {
                purpose,
                request_digest,
                elapsed_nanos: start.elapsed().as_nanos(),
            },
            result,
        }
    }
}

#[cfg(test)]
#[path = "gaussian_pairwise_native_tests.rs"]
mod tests;
