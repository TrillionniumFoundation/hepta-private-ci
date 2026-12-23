//! Structural replay of the original digest framing. Historical receipts are
//! not current owner observations, effect permissions or evidence of a send.

use super::*;

impl IntelligenceHostEnvelopeV1 {
    /// Check the original seven-stage digest chain without calling any owner.
    /// The caller must supply the historical Objective port's actual output;
    /// a snapshot's Objective identity is not generally that port's receipt.
    /// This check neither authenticates the supplied history nor revalidates
    /// freshness, and cannot authorize replay, dispatch or learning.
    pub fn verify_historical_identity(
        &self,
        snapshot: &CanonicalIntelligenceSnapshotV1,
        objective_receipt_digest: Digest32,
    ) -> Result<(), CanonicalIntelligenceError> {
        if self.authority.grants_any() || self.decision.authority.grants_any() {
            return Err(CanonicalIntelligenceError::AuthorityWidening);
        }
        if self.snapshot_digest != snapshot.digest()
            || self.objective_digest != snapshot.objective_digest()
            || self.decision.run_id != self.run_id
            || self.decision.candidate_set_digest != self.candidate_set_digest
        {
            return Err(CanonicalIntelligenceError::SnapshotMismatch);
        }
        let AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } = &self.decision.decision
        else {
            return Err(CanonicalIntelligenceError::UnexpectedDecision);
        };
        if propensity.raw() == 0 {
            return Err(CanonicalIntelligenceError::InvalidCandidateSet(
                "selected propensity is zero",
            ));
        }
        let intuition = CanonicalPortReceiptV1 {
            stage: CanonicalStageV1::IntuitionDecided,
            producer: StableId::new("intuition.policy")
                .map_err(|_| CanonicalIntelligenceError::Arithmetic)?,
            snapshot_digest: self.snapshot_digest,
            predecessor_digest: self.prompt_receipt_digest,
            output_digest: self.decision.intuition_receipt_digest,
            decision: CanonicalPortDecisionV1::Selected {
                candidate_id: candidate_id.clone(),
                propensity: *propensity,
            },
            authority: AuthorityPosture::DENY_ALL,
        };
        if decide_boundary(&self.run_id, self.candidate_set_digest, &intuition)? != self.decision {
            return Err(CanonicalIntelligenceError::PredecessorMismatch);
        }
        let context = CanonicalPortReceiptV1 {
            stage: CanonicalStageV1::ContextCompiled,
            producer: StableId::new("context.compiler")
                .map_err(|_| CanonicalIntelligenceError::Arithmetic)?,
            snapshot_digest: self.snapshot_digest,
            predecessor_digest: self.decision.intuition_receipt_digest,
            output_digest: self.context_receipt_digest,
            decision: CanonicalPortDecisionV1::Continue,
            authority: AuthorityPosture::DENY_ALL,
        };
        if assemble_context(&self.decision, &context)?.assembly_digest
            != self.context_binding_digest
        {
            return Err(CanonicalIntelligenceError::PredecessorMismatch);
        }
        let outputs = [
            (
                CanonicalStageV1::ObjectiveValidated,
                objective_receipt_digest,
            ),
            (
                CanonicalStageV1::UtilityEvaluated,
                self.utility_receipt_digest,
            ),
            (
                CanonicalStageV1::NeuralSignalCollected,
                self.neural_receipt_digest,
            ),
            (
                CanonicalStageV1::PromptPortfolioBuilt,
                self.prompt_receipt_digest,
            ),
            (
                CanonicalStageV1::IntuitionDecided,
                self.decision.intuition_receipt_digest,
            ),
            (
                CanonicalStageV1::ContextCompiled,
                self.context_receipt_digest,
            ),
            (
                CanonicalStageV1::EvaluationAdmitted,
                self.evaluation_receipt_digest,
            ),
        ];
        let mut predecessor = self.candidate_set_digest;
        let mut traces = Vec::with_capacity(outputs.len());
        for (stage, output) in outputs {
            if predecessor.is_zero() || output.is_zero() {
                return Err(CanonicalIntelligenceError::EmptyDigest("historical stage"));
            }
            traces.push(CanonicalStageTraceV1 {
                stage,
                producer: StableId::new(stage.owner())
                    .map_err(|_| CanonicalIntelligenceError::Arithmetic)?,
                predecessor_digest: predecessor,
                output_digest: output,
            });
            predecessor = output;
        }
        if digest_trace(
            &self.run_id,
            self.snapshot_digest,
            self.candidate_set_digest,
            &traces,
        )? != self.trace_digest
            || digest_host_envelope(
                &self.run_id,
                [
                    self.snapshot_digest,
                    self.objective_digest,
                    self.candidate_set_digest,
                    self.utility_receipt_digest,
                    self.neural_receipt_digest,
                    self.prompt_receipt_digest,
                    self.decision.decision_digest,
                    self.context_receipt_digest,
                    self.context_binding_digest,
                    self.evaluation_receipt_digest,
                    self.trace_digest,
                ],
            )? != self.envelope_digest
        {
            return Err(CanonicalIntelligenceError::PredecessorMismatch);
        }
        Ok(())
    }
}

fn digest_host_envelope(
    run_id: &StableId,
    digests: [Digest32; 11],
) -> Result<Digest32, CanonicalIntelligenceError> {
    let mut bytes = b"hepta.intelligence.host-envelope.v1\0".to_vec();
    push_id(&mut bytes, run_id)?;
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(Digest32::of_bytes(&bytes))
}
