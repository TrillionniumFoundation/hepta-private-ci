//! One actual NDU prefix consumes one same-call witnessed neuron publication.
use super::*;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::PreparedNeuronFeatureRequestV1;
use codex_hepta_neuron::PublishedNeuronTickV1;
use std::sync::Weak;

/// Host-only continuation identity. It cannot be cloned, reconstructed from
/// its descriptive input, or transferred to another otherwise identical run.
#[must_use]
pub struct CanonicalNeuralRequestV1 {
    owner: Weak<()>,
    input: CanonicalPortInputV1,
    deadline: Instant,
    prepared: PreparedNeuronFeatureRequestV1,
}

impl CanonicalNeuralRequestV1 {
    pub fn input(&self) -> &CanonicalPortInputV1 {
        &self.input
    }
    pub fn deadline(&self) -> Instant {
        self.deadline
    }
}

impl<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1> CanonicalNduPrefixV1<'_, P, O> {
    /// Issue once from the actual Objective/NDU receipts. While acquiring and
    /// immediately before dispatch, the host must call revalidate_neural_input
    /// again and use this original cutoff for the actual worker/owner call.
    pub fn prepare_neural_request(
        &mut self,
        prepared: PreparedNeuronFeatureRequestV1,
    ) -> Result<CanonicalNeuralRequestV1, CanonicalIntelligenceError> {
        if self.neural_request_issued {
            return Err(CanonicalIntelligenceError::ContinuationAlreadyPrepared);
        }
        let input = self.revalidate_neural_input()?;
        if prepared.input().objective_digest != input.objective_digest
            || prepared.input().ndu_snapshot_digest != input.predecessor_digest
            || prepared.input().body_generation
                != Some(self.prefix.request.snapshot.body_generation().get())
        {
            return Err(CanonicalIntelligenceError::ContinuationBinding);
        }
        self.neural_request_issued = true;
        Ok(CanonicalNeuralRequestV1 {
            owner: Arc::downgrade(&self.incarnation),
            input,
            deadline: self.window.neural,
            prepared,
        })
    }

    /// Continue from the real live neuron's witnessed publication. The original
    /// neural port is not rerun and cannot substitute another sparse tick. All
    /// remaining ports, receipt checks and independent evaluation stay intact.
    pub fn resume_with_neuron<W: AnchorWitnessStore>(
        mut self,
        published: PublishedNeuronTickV1<CanonicalNeuralRequestV1>,
        runtime: &NeuronRuntime<W>,
    ) -> Result<CanonicalRunOutcomeV1, CanonicalIntelligenceError> {
        if !self.neural_request_issued
            || !Weak::ptr_eq(
                &published.context().owner,
                &Arc::downgrade(&self.incarnation),
            )
            || published.context().deadline != self.window.neural
        {
            return Err(CanonicalIntelligenceError::ContinuationBinding);
        }
        let input = self.revalidate_neural_input()?;
        validate_binding(&input, &published)?;
        let result = finish(
            self.prefix,
            self.ports,
            self.oracle,
            Some(self.window),
            |_, actual| {
                validate_binding(actual, &published).map_err(|_| failure("prefix binding"))?;
                runtime
                    .validate_feature_publication_request(&published, &published.context().prepared)
                    .map_err(|_| failure("exact current neuron publication"))?;
                let output = published.output();
                if output.signal.authority.grants_any() {
                    return Err(failure("neuron authority"));
                }
                if output.tick.abstain
                    || output.signal.abstain
                    || output.tick.checkpoint_after.is_zero()
                {
                    return Err(failure("neuron abstained"));
                }
                Ok(CanonicalPortReceiptV1 {
                    stage: actual.stage,
                    producer: StableId::new("neuron.runtime")
                        .map_err(|_| failure("neuron identity"))?,
                    snapshot_digest: actual.snapshot_digest,
                    predecessor_digest: actual.predecessor_digest,
                    output_digest: output.tick.checkpoint_after,
                    decision: CanonicalPortDecisionV1::Continue,
                    authority: AuthorityPosture::DENY_ALL,
                })
            },
        )?;
        runtime
            .validate_feature_publication_request(&published, &published.context().prepared)
            .map_err(|_| CanonicalIntelligenceError::PortFailure {
                stage: CanonicalStageV1::NeuralSignalCollected,
                class: CanonicalPortFailureClassV1::Rejected,
                evidence_digest: failure("publication changed before handoff").evidence_digest,
            })?;
        let final_stage = match &result {
            CanonicalRunOutcomeV1::Ready(_) => CanonicalStageV1::EvaluationAdmitted,
            CanonicalRunOutcomeV1::Abstained(_) | CanonicalRunOutcomeV1::SlowPath(_) => {
                CanonicalStageV1::IntuitionDecided
            }
        };
        remaining(self.window.overall, final_stage)?;
        Ok(result)
    }
}

fn validate_binding(
    input: &CanonicalPortInputV1,
    published: &PublishedNeuronTickV1<CanonicalNeuralRequestV1>,
) -> Result<(), CanonicalIntelligenceError> {
    let expected = &published.context().input;
    let tick = published.input();
    if input.run_id != expected.run_id
        || input.snapshot_digest != expected.snapshot_digest
        || input.candidate_set_digest != expected.candidate_set_digest
        || input.objective_digest != expected.objective_digest
        || input.predecessor_digest != expected.predecessor_digest
        || input.stage != CanonicalStageV1::NeuralSignalCollected
        || expected.stage != input.stage
        || input.budget_micros > expected.budget_micros
        || tick.objective_digest != input.objective_digest
        || tick.ndu_snapshot_digest != input.predecessor_digest
    {
        return Err(CanonicalIntelligenceError::ContinuationBinding);
    }
    Ok(())
}

fn failure(label: &str) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class: CanonicalPortFailureClassV1::Rejected,
        evidence_digest: Digest32::of_parts(&[
            b"hepta.canonical-neural-publication.v1",
            label.as_bytes(),
        ]),
    }
}
