//! Post-commit Cell features and host-owned scoring for the ordinary runner.
//! This adapter grants no model, signer or effect authority. Hosts must supply
//! the original admitted control/readback, encoder, clock and evidence owners.

use codex_hepta_intelligence::CanonicalPortDecisionV1;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::decide_calibrated_v4;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_neuron::CellWitnessedCheckpointV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdIntuitionProductInvocationV1;

/// Actual values from the current witnessed commit, not a proposed checkpoint.
/// Only the Cell population adapter can construct this token.
pub struct AgentdCommittedCellFeaturesV1 {
    checkpoint: CellWitnessedCheckpointV1,
    feature_snapshot_digest: Digest32,
}

impl AgentdCommittedCellFeaturesV1 {
    pub fn checkpoint(&self) -> &CellWitnessedCheckpointV1 {
        &self.checkpoint
    }

    pub fn feature_snapshot_digest(&self) -> Digest32 {
        self.feature_snapshot_digest
    }

    pub(crate) fn binds(&self, input: &CanonicalPortInputV1) -> bool {
        input.stage == CanonicalStageV1::NeuralSignalCollected
            && self.feature_snapshot_digest == feature_digest(input, &self.checkpoint)
    }
}

/// Complete post-commit material. Generator completeness currently also binds
/// score fields: changed scores need new Generator AND Observer evidence. The
/// existing V3 host still authenticates every independent role before use.
pub struct AgentdCellScoredPolicyV1 {
    pub request: CalibratedDecisionRequestV1,
    pub product: AgentdIntuitionProductInvocationV1,
}

impl AgentdCellScoredPolicyV1 {
    pub(crate) fn decide(
        &self,
        request: CalibratedDecisionRequestV1,
    ) -> Result<(Digest32, CanonicalPortDecisionV1), CanonicalPortFailureV1> {
        let receipt = decide_calibrated_v4(request, &self.product.profile).map_err(|_| {
            failure(
                "Cell profile decision",
                CanonicalPortFailureClassV1::Rejected,
            )
        })?;
        if receipt.authority.grants_any() {
            return Err(failure(
                "Cell policy authority",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        let decision = match &receipt.disposition {
            ProductionDispositionV1::Selected(candidate_id) => {
                let propensity = receipt
                    .propensities
                    .iter()
                    .find(|row| &row.candidate_id == candidate_id)
                    .map(|row| row.probability)
                    .filter(|value| value.raw() > 0)
                    .ok_or_else(|| {
                        failure("Cell propensity", CanonicalPortFailureClassV1::Rejected)
                    })?;
                CanonicalPortDecisionV1::Selected {
                    candidate_id: candidate_id.clone(),
                    propensity,
                }
            }
            ProductionDispositionV1::Abstained(_) => CanonicalPortDecisionV1::Abstained,
            ProductionDispositionV1::SlowPath(_) => CanonicalPortDecisionV1::SlowPath,
        };
        Ok((receipt.receipt_digest, decision))
    }
}

/// Host-owned scorer/evidence composition invoked after durable Cell commit.
/// Implementations score the actual features under their qualified contract and
/// obtain matching evidence. Old signatures over precomputed scores cannot be
/// reused. This port cannot be supplied by a wire request.
pub trait AgentdCellScoringPortV1: Send {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1>;
}

/// Opaque completion after a witnessed commit and bound scoring material.
pub struct AgentdCellStageCompletionV1 {
    pub(crate) features: AgentdCommittedCellFeaturesV1,
    pub(crate) policy: AgentdCellScoredPolicyV1,
    template_digest: Digest32,
}

impl AgentdCellStageCompletionV1 {
    pub(crate) fn binds(
        &self,
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
    ) -> bool {
        self.features.binds(input)
            && canonical_calibrated_request_digest_v1(template)
                .is_ok_and(|digest| digest == self.template_digest)
    }
}

/// Persist the canonical context in the existing V1 operation identity. Budget
/// decreases and clock samples are excluded so an exact retry keeps its ID.
/// A different snapshot/candidate set/NDU/source needs a new admitted operation;
/// an existing Cell commit cannot be relabelled with that context.
pub fn canonical_agentd_cell_operation_id_v1(
    input: &CanonicalPortInputV1,
    scope: &CellScopeV1,
    source_frontier: Digest32,
) -> Result<StableId, CellExecutionError> {
    let digests = [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        scope.digest(),
        source_frontier,
    ];
    if input.stage != CanonicalStageV1::NeuralSignalCollected
        || input.run_id != scope.run_id
        || digests.into_iter().any(Digest32::is_zero)
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut bytes = b"hepta.agentd.cell-operation.v1\0".to_vec();
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    StableId::new(format!("agentd-cell.{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| CellExecutionError::InvalidInput)
}

/// Host-selected session for the canonical neural stage; no effect authority.
pub trait AgentdCellStageV1: Send {
    fn scope(&self) -> &codex_hepta_neuron::CellScopeV1;

    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1>;
}

/// One persistent slot with its original inference/readback port. Reopen must
/// preserve journal, witness, fixed table and Cell clock epoch. No caller drive
/// vectors, replacement cohort or caller checkpoint enter this adapter.
pub struct AgentdCellPopulationStageV1<W: AnchorWitnessStore, E, C, K, S> {
    run: CellPopulationRunV1<W>,
    encoder: E,
    control: C,
    clock: K,
    step: CellStepInputV1,
    scorer: S,
}

impl<W: AnchorWitnessStore, E, C, K, S> AgentdCellPopulationStageV1<W, E, C, K, S> {
    pub fn new(
        run: CellPopulationRunV1<W>,
        encoder: E,
        control: C,
        clock: K,
        step: CellStepInputV1,
        scorer: S,
    ) -> Result<Self, CellExecutionError> {
        if run.version_vector().len() != 1 {
            return Err(CellExecutionError::ScopeMismatch);
        }
        run.snapshot(&step.scope)?;
        Ok(Self {
            run,
            encoder,
            control,
            clock,
            step,
            scorer,
        })
    }
}

impl<W, E, C, K, S> AgentdCellStageV1 for AgentdCellPopulationStageV1<W, E, C, K, S>
where
    W: AnchorWitnessStore + Send,
    E: CellInputEncoderV1 + Send,
    C: NeuronInferenceControlPort + CellInferenceReadbackPortV1 + Send,
    K: FnMut() -> u64 + Send,
    S: AgentdCellScoringPortV1,
{
    fn scope(&self) -> &codex_hepta_neuron::CellScopeV1 {
        &self.step.scope
    }

    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        let template_digest = canonical_calibrated_request_digest_v1(&template)
            .map_err(|_| failure("Cell template", CanonicalPortFailureClassV1::Rejected))?;
        let now = (self.clock)();
        if input.stage != CanonicalStageV1::NeuralSignalCollected
            || input.run_id != self.step.scope.run_id
            || input.objective_digest != self.step.objective_digest
            || template.objective_digest != input.objective_digest
            || input.predecessor_digest != self.step.ndu_snapshot_digest
            || canonical_agentd_cell_operation_id_v1(
                input,
                &self.step.scope,
                self.step.source_frontier,
            ) != Ok(self.step.operation_id.clone())
            || (self.step.deadline_micros > now
                && self.step.deadline_micros - now > input.budget_micros)
        {
            return Err(failure(
                "cell input/deadline binding",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        // Expiry can only read/reconcile the original request. A fresh expired
        // step has no admission and cannot dispatch; an on-time completed retry
        // is readable only while the enclosing RunStart/auth window is live.
        let expired = now >= self.step.deadline_micros;
        let result = if expired {
            self.run.recover_step(
                &self.encoder,
                &mut self.control,
                self.step.clone(),
                &mut self.clock,
            )
        } else {
            self.run.step(
                &self.encoder,
                &mut self.control,
                self.step.clone(),
                &mut self.clock,
            )
        };
        let receipt = match result {
            Ok(receipt) => receipt,
            Err(CellExecutionError::InferenceNotAdmitted) if expired => {
                return Err(failure(
                    "expired unadmitted Cell",
                    CanonicalPortFailureClassV1::TimedOut,
                ));
            }
            Err(CellExecutionError::InferencePending) if !expired => self
                .run
                .recover_step(
                    &self.encoder,
                    &mut self.control,
                    self.step.clone(),
                    &mut self.clock,
                )
                .map_err(cell_failure)?,
            Err(CellExecutionError::CommitUncertain) => {
                self.run.recover_journal().map_err(cell_failure)?;
                self.run
                    .recover_step(
                        &self.encoder,
                        &mut self.control,
                        self.step.clone(),
                        &mut self.clock,
                    )
                    .map_err(cell_failure)?
            }
            Err(error) => return Err(cell_failure(error)),
        };
        if receipt.deadline_exceeded {
            return Err(failure(
                "late Cell commit",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        let checkpoint = self
            .run
            .witnessed_checkpoint(
                &self.step.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )
            .map_err(cell_failure)?;
        if checkpoint.receipt != receipt {
            return Err(failure(
                "Cell current receipt",
                CanonicalPortFailureClassV1::Indeterminate,
            ));
        }
        let feature_snapshot_digest = feature_digest(input, &checkpoint);
        let features = AgentdCommittedCellFeaturesV1 {
            checkpoint,
            feature_snapshot_digest,
        };
        let original = template.clone();
        let policy = self.scorer.score_committed(&features, template)?;
        let mut identity = policy.request.clone();
        identity.candidates = original.candidates.clone();
        identity.completeness = original.completeness.clone();
        identity.state_digest = original.state_digest;
        if identity != original
            || policy.request.state_digest != features.checkpoint.receipt.checkpoint_after
            || canonical_candidate_identity_digest_v2(&policy.request.candidates)
                != canonical_candidate_identity_digest_v2(&original.candidates)
            || canonical_assignment_distribution_digest_v2(&policy.request)
                != canonical_assignment_distribution_digest_v2(&original)
            || policy.product.scoring.feature_snapshot_digest != features.feature_snapshot_digest
            || canonical_runtime_commitment_payload_v2(
                &policy.request,
                &policy.product.profile,
                &policy.product.scoring,
                &policy.product.assignment,
            )
            .is_err()
        {
            return Err(failure(
                "post-commit scoring binding",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        Ok(AgentdCellStageCompletionV1 {
            features,
            policy,
            template_digest,
        })
    }
}

fn feature_digest(
    input: &CanonicalPortInputV1,
    checkpoint: &CellWitnessedCheckpointV1,
) -> Digest32 {
    let mut bytes = b"hepta.agentd.committed-cell-features.v1\0".to_vec();
    bytes.extend_from_slice(input.run_id.as_str().as_bytes());
    let receipt = &checkpoint.receipt;
    for digest in [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        checkpoint.journal_header_digest,
        checkpoint.shared_frame_anchor.checkpoint_digest,
        checkpoint.partition_snapshot.definition_digest,
        receipt.scope.digest(),
        receipt.source_frontier,
        receipt.operation_digest,
        receipt.checkpoint_after,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn cell_failure(error: CellExecutionError) -> CanonicalPortFailureV1 {
    // Backend refusal can leave a durable admission; no fallback or new request.
    failure(
        &format!("Cell owner: {error}"),
        CanonicalPortFailureClassV1::Indeterminate,
    )
}

fn failure(label: &str, class: CanonicalPortFailureClassV1) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class,
        evidence_digest: Digest32::of_bytes(label.as_bytes()),
    }
}
