use crate::training::TemporalCreditPermitV1;
use crate::*;
use codex_hepta_head_candidate_research::ScalarCreditInputsV1;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::CellUpdatePortV1;
use codex_hepta_source_admission_research::ScalarCreditOperationV1;
use codex_hepta_source_admission_research::ScalarCreditSourceOwnersV1;
use codex_hepta_source_admission_research::with_admitted_scalar_credit_v1;

impl<W: AnchorWitnessStore, A: TemporalCreditAuthorizationOwnerV1>
    TemporalCreditPermitV1<'_, W, A>
{
    /// Consumes the sole live permit on every return. A3 only encloses bounded
    /// local computation; completion persistence happens after its callback
    /// returns, still within the actual model owner's fresh consume boundary.
    pub fn run(
        self,
        sources: ScalarCreditSourceOwnersV1<'_>,
        loaded: &mut RevalidatingCandidate,
        now: u64,
    ) -> Result<ScalarCreditCompletionV1, TemporalCreditRunFailureV1> {
        let mut observed_completion = None;
        let (mut model_entries, mut source_entries, mut proposal_entries) = (0, 0, 0);
        let result = (|| -> Result<ScalarCreditCompletionV1, TemporalCreditTrainingErrorV1> {
            let admission = match self.journal.store.readback()? {
                TemporalCreditStatusV1::AdmittedUnknown(a) => a.clone(),
                _ => return Err(E::AttemptAlreadyAdmitted.into()),
            };
            let owners = self.journal.owners.clone();
            let usage = TemporalCreditUseV1 {
                owners: &owners,
                material: &admission.material,
                digest: admission.use_digest,
            };
            let source_observation = self.authorization.read_source_use(&usage)?;
            if source_observation != admission.source_use {
                return Err(E::AuthorizationChanged.into());
            }
            self.authorization.with_model_update(&usage, |update| {
                model_entries += 1;
                if update != admission.model_update {
                    return Err(E::AuthorizationChanged.into());
                }
                let m = &admission.material;
                let operation = ScalarCreditOperationV1 {
                    scope: &m.request.scope,
                    source_frontier: m.request.source_frontier,
                    contract: m.contract,
                    parameter: m.parameter,
                    rows: &m.rows,
                };
                let completion = with_admitted_scalar_credit_v1(
                    sources,
                    loaded,
                    operation,
                    now,
                    |source, port| {
                        source_entries += 1;
                        let ScalarCreditInputsV1 {
                            source_payload,
                            contract,
                            parameter,
                            rows,
                            ..
                        } = port.borrowed_inputs();
                        let actual = FrozenScalarCreditMaterialV1 {
                            request: m.request.clone(),
                            source: source.clone(),
                            payload: source_payload.to_vec(),
                            contract: *contract,
                            parameter: *parameter,
                            rows: rows.to_vec(),
                        };
                        if actual != *m {
                            return Err(E::ContextMismatch);
                        }
                        proposal_entries += 1;
                        let outcome = port.propose(&m.request);
                        let attempt = match port.attempt() {
                            Some(a) => a.clone(),
                            None => {
                                return Err(match outcome {
                                    Err(error) => E::Learner(error),
                                    Ok(_) => E::ContextMismatch,
                                });
                            }
                        };
                        let completion = ScalarCreditCompletionV1 {
                            attempt,
                            candidate_payload: port.candidate().map(|c| c.payload().to_vec()),
                        };
                        observed_completion = Some(Box::new(completion.clone()));
                        if completion.attempt.result != outcome {
                            return Err(E::ContextMismatch);
                        }
                        Ok(completion)
                    },
                )
                .map_err(TemporalCreditTrainingErrorV1::Source)??;
                let bytes = completion.to_bytes(&admission.material)?;
                // No source CURRENT callback or hidden training recomputation
                // encloses the original two-frame persist/witness/ACK operation.
                self.journal.store.append(&bytes)?;
                Ok(completion)
            })
        })();
        result.map_err(|error| TemporalCreditRunFailureV1 {
            error,
            observed_completion,
            model_consumer_entries: model_entries,
            source_consumer_entries: source_entries,
            proposal_entries,
        })
    }
}
