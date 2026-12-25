//! Original SequenceReader owners consumed by the ordinary Agentd Cell stage.
//! No reservation, assignment, source admission, grant or scorer qualification
//! is created here. Reopen must retain the original files, definitions and clock.

use std::fs::File;

use codex_hepta_agentd::AgentdCellParameterErrorV1;
use codex_hepta_agentd::AgentdCellParameterNextUseV1;
use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_agentd::AgentdCellScoringPortV1;
use codex_hepta_agentd::AgentdCellStageCompletionV1;
use codex_hepta_agentd::AgentdCellStageExecutionV1;
use codex_hepta_agentd::AgentdCellStageV1;
use codex_hepta_agentd::AgentdCellStepBindingV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellDeferredPreparationV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellPopulationRunV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStepInputV1;
use codex_hepta_types::Digest32;

use crate::CellSequenceBridgeErrorV1;
use crate::CellSequenceDispatchV1;
use crate::CellSequenceReaderV1;
use crate::CellSequenceReadoutV1;
use crate::SequenceReaderHostV2;
use crate::SequenceReaderPlanContextV1;
use crate::SequenceReaderProviderV1;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;
use crate::sequence_reader_provider_v1::SequenceParameterSourceV1;

/// Explicit host-selected original owners. The definition must be the one
/// already committed in the population table. The clock must retain its
/// original Cell epoch across reopen; this type never starts a replacement clock.
/// The attempt file follows the original independent-open/stable-path contract.
pub struct AgentdSequenceCellOwnersV1<W: AnchorWitnessStore, K, S> {
    pub run: CellPopulationRunV1<W>,
    pub definition: CellDefinitionV1,
    pub provider: SequenceReaderProviderV1,
    pub readout: CellSequenceReadoutV1,
    pub host: SequenceReaderHostV2,
    pub control: DurableInferenceControl,
    pub context: SequenceReaderPlanContextV1,
    pub attempt_file: File,
    pub resources: NeuronHostResourceSampleV1,
    pub step: CellStepInputV1,
    pub clock_micros: K,
    pub scorer: S,
}

/// A single persistent Sparse slot backed by the original real Reader host.
/// No borrowed Reader escapes a call; no self-referential or leaked owner exists.
pub struct AgentdSequenceCellStageV1<W: AnchorWitnessStore, K, S> {
    run: CellPopulationRunV1<W>,
    provider: SequenceReaderProviderV1,
    readout: CellSequenceReadoutV1,
    host: SequenceReaderHostV2,
    control: DurableInferenceControl,
    context: SequenceReaderPlanContextV1,
    attempt_file: Option<File>,
    resources: NeuronHostResourceSampleV1,
    step: CellStepInputV1,
    clock_micros: K,
    scorer: S,
    parameters: Option<SequenceParameterSourceV1>,
}

impl<W: AnchorWitnessStore, K, S> AgentdSequenceCellStageV1<W, K, S> {
    pub fn new(
        owners: AgentdSequenceCellOwnersV1<W, K, S>,
    ) -> Result<Self, CellSequenceBridgeErrorV1> {
        let AgentdSequenceCellOwnersV1 {
            run,
            definition,
            provider,
            readout,
            host,
            control,
            context,
            attempt_file,
            resources,
            step,
            clock_micros,
            scorer,
        } = owners;
        let reader = CellSequenceReaderV1::bind(&provider, readout.clone(), step.source_frontier)
            .map_err(CellSequenceBridgeErrorV1::Provider)?;
        let definition_digest = definition
            .semantic_digest()
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        let snapshot = run
            .snapshot(&step.scope)
            .map_err(CellSequenceBridgeErrorV1::Cell)?;
        let runtime = &definition.runtime;
        let selected = NeuronModelRuntimeTupleV1 {
            model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest,
            weights_digest: runtime.weights_digest,
            tokenizer_digest: runtime.tokenizer_digest,
            preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest,
            runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_digest,
        };
        if run.version_vector().len() != 1
            || run.version_vector()[0] != (definition.cell_id.clone(), definition_digest)
            || snapshot.definition_digest != definition_digest
            || snapshot.source_frontier != step.source_frontier
            || context.scope_digest != step.scope.digest()
            || context.ndu_snapshot_digest != step.ndu_snapshot_digest
            || reader.observation_bytes() != step.observation
            || &selected != reader.runtime()
            || runtime.head_digest != reader.head_digest()
            || runtime.state_width != reader.output_width()
        {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        Ok(Self {
            run,
            provider,
            readout,
            host,
            control,
            context,
            attempt_file: Some(attempt_file),
            resources,
            step,
            clock_micros,
            scorer,
            parameters: None,
        })
    }

    pub(crate) fn new_with_parameters(
        owners: AgentdSequenceCellOwnersV1<W, K, S>,
        parameters: AgentdCellParameterReaderV1,
    ) -> Result<Self, CellSequenceBridgeErrorV1> {
        if parameters.definition() != &owners.definition || parameters.scope() != &owners.step.scope
        {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        let mut stage = Self::new(owners)?;
        stage.parameters = Some(SequenceParameterSourceV1::Origin(Box::new(parameters)));
        Ok(stage)
    }

    pub(crate) fn new_with_next_use_parameters(
        owners: AgentdSequenceCellOwnersV1<W, K, S>,
        parameters: AgentdCellParameterNextUseV1,
    ) -> Result<Self, CellSequenceBridgeErrorV1> {
        if parameters.origin().definition() != &owners.definition
            || parameters.target_use_scope() != &owners.step.scope
        {
            return Err(CellSequenceBridgeErrorV1::Cell(
                CellExecutionError::ScopeMismatch,
            ));
        }
        // Self::new also checks the target run's actual population snapshot,
        // version vector, source frontier and target-scoped Reader context.
        let mut stage = Self::new(owners)?;
        stage.parameters = Some(SequenceParameterSourceV1::NextUse(Box::new(parameters)));
        Ok(stage)
    }
}

impl<W, K, S> AgentdCellStageV1 for AgentdSequenceCellStageV1<W, K, S>
where
    W: AnchorWitnessStore + Send,
    K: FnMut() -> u64 + Send,
    S: AgentdCellScoringPortV1,
{
    fn scope(&self) -> &CellScopeV1 {
        &self.step.scope
    }

    fn complete(
        &mut self,
        _: &CanonicalPortInputV1,
        _: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        Err(failure(
            "SequenceReader requires managed Cell worker",
            CanonicalPortFailureClassV1::Rejected,
        ))
    }

    fn complete_in_worker(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: AgentdCellStageExecutionV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        let now = (self.clock_micros)();
        let mut binding =
            AgentdCellStepBindingV1::new(&mut self.run, input, &self.step, template, now)?;
        let reader = CellSequenceReaderV1::bind(
            &self.provider,
            self.readout.clone(),
            self.step.source_frontier,
        )
        .map_err(|error| owner_failure(CellSequenceBridgeErrorV1::Provider(error)))?;
        let run = binding.population();
        let host = &mut self.host;
        let control = &mut self.control;
        let context = &self.context;
        let step = &self.step;
        let clock = &mut self.clock_micros;
        let attempt = &mut self.attempt_file;
        let resources = self.resources;
        let parameters = &mut self.parameters;
        let receipt = execution.drive(async {
            let expired = now >= step.deadline_micros;
            let result = if expired {
                host.recover_cell_step(run, &reader, context, control, step.clone(), &mut *clock)
            } else {
                match run.prepare_deferred_step(&reader, step.clone(), now) {
                    Ok(CellDeferredPreparationV1::Replayed(receipt)) => Ok(*receipt),
                    Ok(CellDeferredPreparationV1::Ready(prepared)) => {
                        // Preparation is read-only. A failed original-owner
                        // refresh consumes neither admission nor the attempt.
                        if let Some(parameters) = parameters {
                            parameters.require_current().map_err(parameter_failure)?;
                        }
                        let attempt_file = attempt.take().ok_or_else(|| {
                            failure(
                                "original Cell attempt already moved",
                                CanonicalPortFailureClassV1::Indeterminate,
                            )
                        })?;
                        host.dispatch_prepared_cell(
                            run,
                            CellSequenceDispatchV1 {
                                reader: &reader,
                                context,
                                control,
                                attempt_file,
                                resources,
                                prepared: *prepared,
                            },
                            &mut *clock,
                        )
                        .await
                    }
                    Err(CellExecutionError::InferencePending) => host.recover_cell_step(
                        run,
                        &reader,
                        context,
                        control,
                        step.clone(),
                        &mut *clock,
                    ),
                    Err(error) => Err(CellSequenceBridgeErrorV1::Cell(error)),
                }
            };
            let result = match result {
                Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::CommitUncertain)) => {
                    run.recover_journal()
                        .map_err(|error| owner_failure(CellSequenceBridgeErrorV1::Cell(error)))?;
                    host.recover_cell_step(
                        run,
                        &reader,
                        context,
                        control,
                        step.clone(),
                        &mut *clock,
                    )
                }
                result => result,
            };
            match result {
                Err(CellSequenceBridgeErrorV1::Cell(CellExecutionError::InferenceNotAdmitted))
                    if expired =>
                {
                    Err(failure(
                        "expired unadmitted SequenceReader Cell",
                        CanonicalPortFailureClassV1::TimedOut,
                    ))
                }
                result => result.map_err(owner_failure),
            }
        })?;
        // Pending/replayed work above uses the original readback even after a
        // withdrawal. Preserve that receipt, but do not score stale parameters.
        if let Some(parameters) = self.parameters.as_mut() {
            parameters.require_current().map_err(parameter_failure)?;
        }
        binding.finish(receipt, (self.clock_micros)(), &mut self.scorer)
    }
}

fn parameter_failure(error: AgentdCellParameterErrorV1) -> CanonicalPortFailureV1 {
    failure(
        &format!("original parameter owner: {error}"),
        CanonicalPortFailureClassV1::Rejected,
    )
}

fn owner_failure(error: CellSequenceBridgeErrorV1) -> CanonicalPortFailureV1 {
    failure(
        &format!("original SequenceReader Cell owner: {error}"),
        CanonicalPortFailureClassV1::Indeterminate,
    )
}
fn failure(label: &str, class: CanonicalPortFailureClassV1) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class,
        evidence_digest: Digest32::of_bytes(label.as_bytes()),
    }
}
