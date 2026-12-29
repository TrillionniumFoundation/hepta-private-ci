//! Owned suspension for an asynchronous neural owner between the actual prefix
//! and its continuation. This capsule cannot replace either original owner set.

use super::*;

/// Non-cloneable continuation retaining the original ports, oracle and windows.
pub struct CanonicalOwnedNduPrefixV1<P, O> {
    prefix: Prefix,
    ports: P,
    oracle: O,
    window: Window,
}

impl<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1> CanonicalOwnedNduPrefixV1<P, O> {
    pub fn neural_deadline(&self) -> Instant {
        self.window.neural
    }

    /// Recheck the frozen owners before an asynchronous neural host is called.
    /// This exposes the actual Objective/NDU binding, not a new prefix.
    pub fn neural_input(&mut self) -> Result<CanonicalPortInputV1, CanonicalIntelligenceError> {
        remaining(self.window.neural, CanonicalStageV1::NeuralSignalCollected)?;
        validate_current_snapshot(&self.prefix.request.snapshot, &mut self.oracle)?;
        self.prefix
            .input(CanonicalStageV1::NeuralSignalCollected, Some(self.window))
    }

    /// Consume one neural port result and continue the original prefix. Receipt
    /// validation remains in the ordinary stage gate. This orchestration value
    /// does not authenticate a Cell writer; the host must obtain the result from
    /// its actual owner before calling this method.
    pub fn resume_with_neural(
        mut self,
        receipt: CanonicalPortReceiptV1,
    ) -> Result<CanonicalRunOutcomeV1, CanonicalIntelligenceError> {
        remaining(self.window.neural, CanonicalStageV1::NeuralSignalCollected)?;
        validate_current_snapshot(&self.prefix.request.snapshot, &mut self.oracle)?;
        let mut ports = CommittedNeuralPorts {
            original: self.ports,
            neural: Some(receipt),
        };
        finish(self.prefix, &mut ports, &mut self.oracle, Some(self.window))
    }
}

/// Run Objective and NDU once, then move their original ports and oracle into a
/// non-cloneable continuation. The existing absolute cutoff includes admission
/// and queueing; moving between workers never renews either deadline.
pub fn suspend_after_ndu_owned<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1>(
    request: CanonicalIntelligenceRunRequestV1,
    mut ports: P,
    mut oracle: O,
    overall_deadline: Instant,
) -> Result<CanonicalOwnedNduPrefixV1<P, O>, CanonicalIntelligenceError> {
    let CanonicalNduPrefixV1 { prefix, window, .. } =
        suspend_after_ndu(request, &mut ports, &mut oracle, overall_deadline)?;
    Ok(CanonicalOwnedNduPrefixV1 {
        prefix,
        ports,
        oracle,
        window,
    })
}

struct CommittedNeuralPorts<P> {
    original: P,
    neural: Option<CanonicalPortReceiptV1>,
}

impl<P: CanonicalOwnerPortsV1> CanonicalOwnerPortsV1 for CommittedNeuralPorts<P> {
    fn validate_objective(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.original.validate_objective(input)
    }

    fn evaluate_utility(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.original.evaluate_utility(input)
    }

    fn collect_neural_signal(
        &mut self,
        _input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.neural.take().ok_or(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: Digest32::of_bytes(b"hepta.canonical.neural-result-consumed.v1"),
        })
    }

    fn build_prompt_portfolio(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.original.build_prompt_portfolio(input)
    }

    fn decide_intuition(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.original.decide_intuition(input)
    }

    fn compile_context(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.original.compile_context(input)
    }

    fn evaluate_candidate(
        &mut self,
        input: &CanonicalPortInputV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalPortFailureV1> {
        self.original.evaluate_candidate(input)
    }
}

#[path = "canonical_neural_request.rs"]
mod neural_request;
pub use neural_request::CanonicalNeuralRequestV1;
