//! Concrete current-head + semantic + Cell-state owner composition.
//! This holds the actual supplied owners, not another forwarding provider trait.
//! It produces candidates only; independent evaluation, durable publication,
//! active-head adoption and final-use permission remain separate operations.

use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::Instant;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::CellParameterBundleOwnerV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellHeadLearningDeclarationV1;
use codex_hepta_neuron::CellHeadRidgeUpdatePortV1;
use codex_hepta_neuron::CellHeadUpdateBindingV1;
use codex_hepta_neuron::CellHeadUpdateAttemptCostV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellUpdatePortV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::PreparedCellHeadUpdateV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::propose_cell_update;

use crate::LoadedCellHeadSemanticRecordV1;
use crate::LoadedPublishedCellHeadV1;
#[path = "cell_head_observation_types.rs"]
mod types;
pub use types::CellHeadActionRowV1;
pub use types::CellHeadObservationHostConfigV1;
pub use types::CellHeadObservationHostErrorV1;
pub use types::CellHeadObservedProposalV1;
pub use types::CellHeadObservedTrainingV1;
use CellHeadObservationHostErrorV1 as E;
#[path = "cell_head_observation_gate.rs"]
mod gate;
use gate::SourceWindowPort;

/// An explicitly configured host owns this borrowing context. CURRENT and
/// selection are revalidated at each entry; this is not a global cross-owner
/// lock, durable deployment, or proof that an arbitrary backend executed bytes.
pub struct CellHeadObservationHostV1<'a> {
    artifacts: &'a LearningArtifactOwnerService,
    bundles: &'a CellParameterBundleOwnerV1,
    head: &'a mut LoadedPublishedCellHeadV1,
    semantics: &'a mut LoadedCellHeadSemanticRecordV1,
    selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
    config: CellHeadObservationHostConfigV1,
    retained: Option<PreparedCellHeadUpdateV1>,
    require_strict_q24_decrease: bool,
    require_runtime_q24_decrease: bool,
}

impl<'a> CellHeadObservationHostV1<'a> {
    pub fn new(
        artifacts: &'a LearningArtifactOwnerService,
        bundles: &'a CellParameterBundleOwnerV1,
        current: (&'a mut LoadedPublishedCellHeadV1, &'a mut LoadedCellHeadSemanticRecordV1),
        selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
        config: CellHeadObservationHostConfigV1,
    ) -> Result<Self, E> {
        if config.scope.agent_id.as_str() != config.consumer.agent_id().as_str()
            || config.scope.principal_digest.is_zero()
            || config.replay_parameter_scope.trim().is_empty()
            || config.replay_parameter_scope.len() > 128
            || config.replay_parameter_scope.as_bytes().contains(&0)
            || config.encoder_input_profile_digest.is_zero()
            || config.credit_profile_digest.is_zero()
            || config.action_rows.is_empty()
            || config.action_rows.len() > 16
            || config.action_rows.iter().map(|row| &row.action_id).collect::<BTreeSet<_>>().len()
                != config.action_rows.len()
            || config.action_rows.iter().map(|row| &row.parameter_id).collect::<BTreeSet<_>>().len()
                != config.action_rows.len()
        {
            return Err(E::Binding("explicit host scope/row configuration"));
        }
        Ok(Self { artifacts, bundles, head: current.0, semantics: current.1, selection, config, retained: None,
            require_strict_q24_decrease: false, require_runtime_q24_decrease: false })
    }

    /// Explicit finite-learning mode: the same real owners and source gates,
    /// with an exact Q24 original-objective decrease required for a candidate.
    /// NoUpdate and numerical capacity failures retain the incurred check cost.
    pub fn new_strict_q24(
        artifacts: &'a LearningArtifactOwnerService,
        bundles: &'a CellParameterBundleOwnerV1,
        current: (&'a mut LoadedPublishedCellHeadV1, &'a mut LoadedCellHeadSemanticRecordV1),
        selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
        config: CellHeadObservationHostConfigV1,
    ) -> Result<Self, E> {
        let mut host = Self::new(artifacts, bundles, current, selection, config)?;
        host.require_strict_q24_decrease = true;
        Ok(host)
    }

    /// The same actual owners/source path with both represented and actual-output
    /// objectives checked. Retained rows are observations, not a new source grant.
    pub fn new_dual_q24(
        artifacts: &'a LearningArtifactOwnerService,
        bundles: &'a CellParameterBundleOwnerV1,
        current: (&'a mut LoadedPublishedCellHeadV1, &'a mut LoadedCellHeadSemanticRecordV1),
        selection: (&'a ArtifactSelectionVerifierV1, &'a SignedArtifactSelectionV1),
        config: CellHeadObservationHostConfigV1,
    ) -> Result<Self, E> {
        let mut host = Self::new_strict_q24(artifacts, bundles, current, selection, config)?;
        host.require_runtime_q24_decrease = true;
        Ok(host)
    }

    pub fn config(&self) -> &CellHeadObservationHostConfigV1 { &self.config }

    /// Report this host's explicit mode; this does not grant any source or
    /// Cell authority. New bounded adapters can require both actual gates.
    pub fn requires_dual_q24(&self) -> bool {
        self.require_strict_q24_decrease && self.require_runtime_q24_decrease
    }


    /// Revalidate the actual owners before a caller performs an Encoder forward.
    /// No old batch or generation is manufactured to satisfy this contract.
    pub fn current_contract(&mut self) -> Result<HeadLearningContractV1, E> {
        let contract = self.semantics.current_contract(
            self.artifacts, self.bundles, self.head, self.selection, now_ms()?,
        )?;
        self.require_rows(&contract)?;
        Ok(contract)
    }

    /// Source admission authenticates the exact revision/purpose. The caller
    /// must additionally establish the dataset's original observation relation.
    /// The Native worker bridge does that from its sealed process-local capture.
    pub async fn propose<K: CellKernelV1, O: CellStateOwnerV1<K>>(
        &mut self,
        source_owner: &CognitiveStore,
        source: &SharedExperienceUseV1,
        input: CellHeadObservedTrainingV1<'_, K, O>,
    ) -> Result<CellHeadObservedProposalV1, E> {
        self.require_source(source_owner, source)?;
        source_owner.revalidate_shared_experience(source).await?;
        let declaration = self.declaration(input.features)?;
        self.require_training(&declaration, &input)?;
        let head = self.head.with_current_head(self.artifacts, now_ms()?,
            |head, _, _| head.clone()).map_err(crate::CellHeadSemanticErrorV1::from)?;
        if input.definition.runtime.head_digest != head.head_digest()
            || input.definition.runtime.encoder_digest != head.encoder_digest()
            || input.definition.runtime.generation != head.generation()
            || input.definition.cell_id != *head.cell_id()
            || input.definition.runtime.input_feature_dimension != head.input_width()
        {
            return Err(E::Binding("actual Cell definition and selected numeric head"));
        }
        let request = input.request;
        input.state_owner.require_writable(&request.scope)?;
        let before_owner = input.state_owner.snapshot(&request.scope)?;
        let binding = CellHeadUpdateBindingV1 {
            scope: request.scope.clone(),
            base_bundle_digest: request.base_bundle_digest,
            source_frontier: request.source_frontier,
            dataset_digest: request.dataset_digest,
            dataset_bytes: request.dataset_bytes,
            credit_profile_digest: request.credit_profile_digest,
            action_row_parameters: self.config.action_rows.iter()
                .map(|row| row.parameter_id.clone()).collect(),
        };
        source.revalidate_time_window(now_seconds()?)?;
        let began = Instant::now();
        // Reuse only the exact prior request, source contract and statistics.
        // Both source and real writable-owner checks still run on every reuse.
        let (outcome, prepared, cost) = if let Some(previous) = self.retained.as_ref()
            .filter(|previous| previous.request().proposal_id == request.proposal_id)
        {
            if previous.q24_objective_change().is_some() != self.require_strict_q24_decrease
                || previous.runtime_objective_change().is_some() != self.require_runtime_q24_decrease
                || previous.request() != request
                || previous.candidate().declaration() != &declaration
                || previous.candidate().solution().statistics_digest
                    != input.trajectories.statistics().digest()
                        .map_err(|_| E::Binding("retained statistics"))?
            {
                return Err(E::Binding("same proposal identity changed admitted input"));
            }
            let mut replay = RetainedProposal(previous);
            let mut guarded = SourceWindowPort::new(source, &mut replay);
            let attempted = propose_cell_update(
                input.definition, input.state_owner, &mut guarded, request,
            );
            let invoked = guarded.invoked();
            let source_error = guarded.take_error();
            let cost = Some(CellHeadUpdateAttemptCostV1 {
                proposal_id: request.proposal_id.clone(),
                solver_invocations: 0,
                elapsed_micros: u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX),
                working_bytes_upper_bound: previous.receipt().peak_working_bytes,
                replayed_receipt: invoked,
                objective_checks: 0,
                objective_check: previous.q24_objective_change().cloned().map(Ok),
                runtime_objective: previous.runtime_objective_attempt().map(
                    codex_hepta_neuron::CellHeadRuntimeObjectiveAttemptV1::for_receipt_replay),
            });
            if let Some(source) = source_error {
                return Err(E::AfterUpdate { cost, source: Box::new(source) });
            }
            let outcome = attempted.map_err(|source| E::AfterUpdate {
                cost: cost.clone(), source: Box::new(E::Update(source)),
            })?;
            (outcome, Some(previous.clone()), cost)
        } else {
            let mut port = if self.require_runtime_q24_decrease {
                CellHeadRidgeUpdatePortV1::new_dual_q24(
                    &head, &declaration, input.trajectories,
                    binding, self.config.solver.clone(),
                )
            } else if self.require_strict_q24_decrease {
                CellHeadRidgeUpdatePortV1::new_strict_q24(
                    &head, &declaration, input.trajectories.statistics(),
                    binding, self.config.solver.clone(),
                )
            } else {
                CellHeadRidgeUpdatePortV1::new(
                    &head, &declaration, input.trajectories.statistics(),
                    binding, self.config.solver.clone(),
                )
            }?;
            // Original owner/role/mask/frontier/budget path, not a permission
            // inferred from the independent semantic loading selection.
            let mut guarded = SourceWindowPort::new(source, &mut port);
            let attempted = propose_cell_update(
                input.definition, input.state_owner, &mut guarded, request,
            );
            let source_error = guarded.take_error();
            drop(guarded);
            let cost = port.last_attempt_cost().cloned();
            if let Some(source) = source_error {
                return Err(E::AfterUpdate { cost, source: Box::new(source) });
            }
            let outcome = attempted.map_err(|source| E::AfterUpdate {
                cost: cost.clone(), source: Box::new(E::Update(source)),
            })?;
            let prepared = match &outcome {
                CellUpdateOutcomeV1::NoUpdate => None,
                CellUpdateOutcomeV1::Candidate(receipt) => Some(port.retained_candidate(receipt)
                    .ok_or_else(|| E::AfterUpdate {
                        cost: cost.clone(),
                        source: Box::new(E::Binding("complete retained candidate receipt")),
                    })?.clone()),
            };
            (outcome, prepared, cost)
        };
        let final_check = async {
            source_owner.revalidate_shared_experience(source).await?;
            if self.declaration(input.features)? != declaration {
                return Err(E::Binding("current declaration changed during proposal"));
            }
            input.state_owner.require_writable(&request.scope)?;
            let after_owner = input.state_owner.snapshot(&request.scope)?;
            if after_owner.scope != before_owner.scope
                || after_owner.definition_digest != before_owner.definition_digest
                || after_owner.source_frontier != before_owner.source_frontier
                || after_owner.writer_epoch != before_owner.writer_epoch
            {
                return Err(E::Binding("Cell owner changed during final source/current readback"));
            }
            source.revalidate_time_window(now_seconds()?)?;
            Ok::<_, E>(())
        }.await;
        final_check.map_err(|source| E::AfterUpdate {
            cost: cost.clone(), source: Box::new(source),
        })?;
        if let Some(value) = &prepared {
            self.retained = Some(value.clone());
        }
        Ok(CellHeadObservedProposalV1 { outcome, prepared, cost })
    }

    fn declaration(
        &mut self, features: &SharedFeatureBatchV1,
    ) -> Result<CellHeadLearningDeclarationV1, E> {
        let declaration = self.semantics.declaration_for_features(
            self.artifacts, self.bundles, self.head, self.selection, features, now_ms()?,
        )?;
        self.require_rows(&declaration.contract)?;
        Ok(declaration)
    }

    fn require_rows(&self, contract: &HeadLearningContractV1) -> Result<(), E> {
        if !self.config.action_rows.iter().map(|row| &row.action_id).eq(&contract.action_ids) {
            return Err(E::Binding("declared complete action-row order"));
        }
        Ok(())
    }

    fn require_source(
        &self, owner: &CognitiveStore, source: &SharedExperienceUseV1,
    ) -> Result<(), E> {
        if owner.owner_agent_id() != source.owner_id()
            || source.consumer() != &self.config.consumer
            || !matches!(source.purpose(), SharedExperiencePurposeV1::Replay {
                parameter_scope, artifact_consumer,
            } if parameter_scope == &self.config.replay_parameter_scope
                && artifact_consumer == self.config.consumer.agent_id())
        {
            return Err(E::Binding("source owner/consumer/workspace/Replay parameter scope"));
        }
        Ok(())
    }

    fn require_training<K: CellKernelV1, O: CellStateOwnerV1<K>>(
        &self,
        declaration: &CellHeadLearningDeclarationV1,
        input: &CellHeadObservedTrainingV1<'_, K, O>,
    ) -> Result<(), E> {
        let request = input.request;
        let current_bundle = self.bundles.current()
            .ok_or(E::Binding("no current parameter bundle"))?;
        if request.scope != self.config.scope
            || request.scope.cell_id != current_bundle.identity.cell_id
            || request.base_bundle_digest != current_bundle.bundle_digest
            || request.base_bundle_digest != input.definition.bundle_digest
            || request.dataset_digest != input.trajectories.digest()
            || request.credit_profile_digest != self.config.credit_profile_digest
            || input.trajectories.statistics().contract() != &declaration.contract
            || input.features.features_for_cell(&request.scope.cell_id).is_none()
        {
            return Err(E::Binding("actual admitted training dataset/bundle/scope"));
        }
        Ok(())
    }
}


/// A retained numeric candidate is not a new solver or permission. The original
/// propose_cell_update still validates owner fences before/after this readback.
struct RetainedProposal<'a>(&'a PreparedCellHeadUpdateV1);
impl CellUpdatePortV1 for RetainedProposal<'_> {
    fn propose(&mut self, request: &CellUpdateRequestV1) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        if self.0.request() != request {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(self.0.receipt().clone())))
    }
}

fn now_ms() -> Result<u64, E> {
    let value = SystemTime::now().duration_since(UNIX_EPOCH).map_err(|_| E::Clock)?.as_millis();
    u64::try_from(value).map_err(|_| E::Clock)
}

fn now_seconds() -> Result<i64, E> {
    i64::try_from(now_ms()? / 1000).map_err(|_| E::Clock)
}
