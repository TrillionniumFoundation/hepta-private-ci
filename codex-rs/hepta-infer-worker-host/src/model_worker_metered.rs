//! Optional observed-token telemetry for the existing single-feature Worker.
//!
//! This layer shares the current Worker admission and resource checks. It
//! creates no reservation, dispatch claim, signed grant or production owner.
//! The original typed receipt encoding is unchanged.

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use super::DriverModelHandle;
use super::DriverNeuronFeatureObservation;
use super::Error;
use super::ExecutionStatus;
use super::InferenceWorker;
use super::MAX_TOKENS;
use super::NeuronFeatureDriver;
use super::NeuronFeatureRequest;
use super::project_neuron_feature_receipt_v1;
use super::validate_identity;

const USAGE_DOMAIN: &[u8] = b"hepta.infer-worker.current-neuron-usage.diagnostic.v1\0";

/// One return from the physical feature invocation, with its observed usage.
/// The count is not a token limit, feature width, reservation or billing proof.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverMeteredNeuronFeatureObservation {
    pub feature: DriverNeuronFeatureObservation,
    pub consumed_tokens: u32,
}

/// Explicit opt-in for drivers that can report usage from the same invocation.
///
/// Implementations must invoke the feature backend once, return that call's
/// observation and actual token count together, and retain ModelDriver's
/// unknown-effect error contract. There is deliberately no default that
/// substitutes a quota, feature length, zero or an unavailable measurement.
/// Drivers without a token measurement continue using NeuronFeatureDriver.
pub trait MeteredNeuronFeatureDriver: NeuronFeatureDriver {
    fn run_neuron_features_metered(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverMeteredNeuronFeatureObservation, Error>;
}

/// Receipt-bound, owner-local diagnostic, never independent usage authority.
///
/// worker_generation retains the current Worker's physical generation. The
/// receipt request digest has the current projection's generation semantics;
/// this type does not establish a separate logical Neuron generation or restore
/// the historical single-use WorkerNeuronControlPort.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronObservedTokenDiagnosticV1 {
    pub request_id: String,
    pub reservation_id: String,
    pub worker_id: String,
    pub worker_generation: u64,
    pub request_digest: Digest32,
    pub receipt_digest: Digest32,
    pub status: NeuronFeatureTerminalStatusV1,
    pub consumed_tokens: u32,
    pub diagnostic_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl NeuronObservedTokenDiagnosticV1 {
    #[must_use]
    pub fn computed_digest(&self) -> Digest32 {
        let mut bytes = USAGE_DOMAIN.to_vec();
        for id in [&self.request_id, &self.reservation_id, &self.worker_id] {
            bytes.extend_from_slice(&(id.len() as u64).to_be_bytes());
            bytes.extend_from_slice(id.as_bytes());
        }
        bytes.extend_from_slice(&self.worker_generation.to_be_bytes());
        bytes.extend_from_slice(self.request_digest.as_array());
        bytes.extend_from_slice(self.receipt_digest.as_array());
        bytes.push(match self.status {
            NeuronFeatureTerminalStatusV1::Succeeded => 1,
            NeuronFeatureTerminalStatusV1::Failed => 2,
            NeuronFeatureTerminalStatusV1::Cancelled => 3,
            NeuronFeatureTerminalStatusV1::Indeterminate => 4,
        });
        bytes.extend_from_slice(&self.consumed_tokens.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }

    /// Checks self-consistency only. Public fields and an unkeyed digest cannot
    /// authenticate a dishonest driver or authorize settlement or another call.
    #[must_use]
    pub fn validate_integrity(&self) -> bool {
        self.authority == AuthorityPosture::DENY_ALL
            && validate_identity(&self.request_id, "request").is_ok()
            && validate_identity(&self.reservation_id, "reservation").is_ok()
            && validate_identity(&self.worker_id, "worker").is_ok()
            && self.worker_generation != 0
            && self.consumed_tokens <= MAX_TOKENS
            && !self.request_digest.is_zero()
            && !self.receipt_digest.is_zero()
            && self.diagnostic_digest == self.computed_digest()
    }
}

/// A fresh per-call result, with no cached meter from an earlier invocation.
///
/// diagnostic is None only when the current Worker returned its known
/// pre-dispatch Cancelled receipt without calling the driver. A metered driver
/// must supply a count on every Ok observation; errors produce no result.
/// Indeterminate receipts may carry observed usage, never successful terminality.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureMeteredReceiptV1 {
    pub receipt: NeuronFeatureReceiptV1,
    pub diagnostic: Option<NeuronObservedTokenDiagnosticV1>,
}

impl<D: MeteredNeuronFeatureDriver> InferenceWorker<D> {
    /// Uses the same admission, payload, memory, terminality and poison checks
    /// as run_neuron_features_receipt, plus the actual observed-token ceilings.
    /// It does not grant additional authority or supply durable single-use
    /// semantics missing from the current generic Worker API.
    pub fn run_neuron_features_receipt_metered(
        &mut self,
        now_ms: u64,
        model_id: &str,
        request: NeuronFeatureRequest,
    ) -> Result<NeuronFeatureMeteredReceiptV1, Error> {
        let (observed, consumed_tokens) = self.run_neuron_features_observed(
            now_ms,
            model_id,
            &request,
            |driver, handle, feature| {
                driver
                    .run_neuron_features_metered(handle, feature)
                    .map(|result| (result.feature, Some(result.consumed_tokens)))
            },
        )?;
        let dispatched = observed.status != ExecutionStatus::Cancelled;
        let request_id = observed.request_id.clone();
        let reservation_id = observed.reservation_id.clone();
        // The existing projection builds and independently verifies the exact
        // current V1 receipt before returning it.
        let receipt = project_neuron_feature_receipt_v1(request, observed).inspect_err(|_| {
            if dispatched {
                self.poisoned = true;
            }
        })?;
        let diagnostic = consumed_tokens.map(|consumed_tokens| {
            let mut diagnostic = NeuronObservedTokenDiagnosticV1 {
                request_id,
                reservation_id,
                worker_id: self.worker_id.clone(),
                worker_generation: self.generation,
                request_digest: receipt.request_digest,
                receipt_digest: receipt.receipt_digest,
                status: receipt.status,
                consumed_tokens,
                diagnostic_digest: Digest32::ZERO,
                authority: AuthorityPosture::DENY_ALL,
            };
            diagnostic.diagnostic_digest = diagnostic.computed_digest();
            diagnostic
        });
        Ok(NeuronFeatureMeteredReceiptV1 {
            receipt,
            diagnostic,
        })
    }
}

#[cfg(test)]
#[path = "model_worker_metered_tests.rs"]
mod tests;
