//! Admitted native Cell feature work on the original durable inference owner.
//! The state owner is shared as one instance. This port gets only a private
//! pending read view, never a second journal writer or an admission capability.

use std::sync::Arc;
use std::time::Duration;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;

use crate::CELL_Q24_FEATURE_PROFILE_V1;
use crate::CellBackendManifestV2;
use crate::CellCostStageV2;
use crate::CellDefinitionV1;
use crate::CellFeatureBudgetV1;
use crate::CellFeatureInputV1;
use crate::CellFeatureResultV1;
use crate::CellGenerationControlPortV2;
use crate::CellGenerationDispositionV2;
use crate::CellGenerationErrorV2;
use crate::CellGenerationProposalV2;
use crate::CellGenerationRequestV2;
use crate::CellGenerationScopeV2;
use crate::CellGenerationWorkerV2;
use crate::CellInferenceReadbackPortV1;
use crate::CellJournalPartitionV1;
use crate::CellLearningBindingV2;
use crate::CellRuntimeSnapshotV2;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::ControlledCellGenerationConfigV2;
use crate::ControlledCellGenerationPortV2;
use crate::DurableInferenceControl;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronInferenceControlPort;
use crate::NeuronModelError;
use crate::SharedCellStateOwnerV1;
use crate::cell_inference::feature_request;
use crate::cell_q24_feature_manifest_v1;
use crate::cell_shared_owner::PendingView;
use crate::cell_shared_owner::share;

/// All files/models are selected by the host before task input is consumed.
/// Each registered partition has its own original inference-control file owner.
pub struct CellFeatureBackendV1 {
    pub partition: CellJournalPartitionV1,
    pub manifest: CellBackendManifestV2,
    pub control: DurableInferenceControl,
    pub worker: Arc<dyn CellGenerationWorkerV2>,
    pub clock: Arc<dyn Fn() -> u64 + Send + Sync>,
}

struct Entry {
    partition: CellJournalPartitionV1,
    manifest: CellBackendManifestV2,
    control: ControlledCellGenerationPortV2,
}

/// This long-lived P is callable by the existing Cell/Circuit owner. It binds
/// each request from the already durable pending record immediately before use.
pub struct ControlledCellFeaturePortV1<O: CellStateOwnerV1> {
    pending: PendingView<O>,
    entries: Vec<Entry>,
}

/// Transfer the unique Cell owner into one mutex; return the complete mutation
/// facade and a separate feature port with only a pending read view. Admission
/// releases the mutex before dispatch. This function opens no paths, claims no
/// Circuit work, and grants no publication/effect rights.
pub fn shared_cell_feature_owner_v1<O: CellStateOwnerV1>(
    owner: O,
    backends: Vec<CellFeatureBackendV1>,
) -> Result<(SharedCellStateOwnerV1<O>, ControlledCellFeaturePortV1<O>), CellGenerationErrorV2> {
    if backends.is_empty() || backends.len() > 64 {
        return Err(CellGenerationErrorV2::Capacity);
    }
    for (index, backend) in backends.iter().enumerate() {
        validate(&backend.partition.definition, &backend.manifest)?;
        let snapshot = owner
            .snapshot(&backend.partition.scope)
            .map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
        if snapshot.scope != backend.partition.scope
            || backend.partition.scope.cell_id != backend.partition.definition.cell_id
            || snapshot.definition_digest
                != backend
                    .partition
                    .definition
                    .semantic_digest()
                    .map_err(|_| CellGenerationErrorV2::InvalidBinding)?
            || snapshot.source_frontier != backend.partition.source_frontier
            || snapshot.writer_epoch != backend.partition.writer_epoch
            || backends[..index]
                .iter()
                .any(|b| b.partition.scope == backend.partition.scope)
        {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
    }
    let mut entries = Vec::new();
    for backend in backends {
        let scope = generation_scope(&backend.partition.scope);
        let control = ControlledCellGenerationPortV2::spawn(
            backend.control,
            ControlledCellGenerationConfigV2 {
                scope,
                manifest: backend.manifest.clone(),
                worker_generation: backend.partition.definition.runtime.generation.get(),
                queue_capacity: 1,
                rpc_timeout: Duration::from_secs(/*secs*/ 1),
            },
            backend.worker,
            backend.clock,
        )?;
        entries.push(Entry {
            partition: backend.partition,
            manifest: backend.manifest,
            control,
        });
    }
    let (owner, pending) = share(owner);
    Ok((owner, ControlledCellFeaturePortV1 { pending, entries }))
}

impl<O: CellStateOwnerV1> ControlledCellFeaturePortV1<O> {
    /// Cancellation refers only to an original admitted request. It does not
    /// remove unknown work or permit the Cell/Circuit reservation to be reused.
    pub fn cancel(&mut self, request: &NeuronFeatureRequestV1) -> Result<(), NeuronModelError> {
        let (index, generation) = self.admitted(request)?;
        self.entries[index]
            .control
            .cancel_generation(&generation)
            .map_err(model_error)
    }

    pub fn shutdown(&mut self) -> Result<(), CellGenerationErrorV2> {
        let mut outcome = Ok(());
        for entry in &mut self.entries {
            if let Err(error) = entry.control.shutdown() {
                outcome = Err(error);
            }
        }
        outcome
    }

    fn admitted(
        &self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<(usize, CellGenerationRequestV2), NeuronModelError> {
        let mut found = None;
        for (index, entry) in self.entries.iter().enumerate() {
            let Some(admission) = self
                .pending
                .read(&entry.partition.scope)
                .map_err(|_| NeuronModelError::Indeterminate)?
            else {
                continue;
            };
            if admission.model_request.request_id != request.request_id {
                continue;
            }
            if found.is_some() || feature_request(&admission.model_request) != *request {
                return Err(NeuronModelError::Rejected);
            }
            let definition = &entry.partition.definition;
            let runtime = &definition.runtime;
            if admission.snapshot.definition_digest
                != definition
                    .semantic_digest()
                    .map_err(|_| NeuronModelError::Rejected)?
                || admission.snapshot.scope != entry.partition.scope
                || admission.snapshot.source_frontier != entry.partition.source_frontier
                || admission.snapshot.writer_epoch != entry.partition.writer_epoch
                || admission.model_request.config_id != runtime.config_id
                || request.generation != runtime.generation
                || request.model_id != runtime.model_id
                || request.encoder_digest != runtime.encoder_digest
                || request.head_digest != runtime.head_digest
                || request.weights_digest != runtime.weights_digest
                || request.feature_vector_q24.len() != runtime.input_feature_dimension
                || request.expected_output_width != runtime.state_width
            {
                return Err(NeuronModelError::Rejected);
            }
            let budget = CellFeatureBudgetV1 {
                maximum_process_resident_bytes: definition.max_resident_bytes,
                maximum_numerical_heap_allocation_bytes: runtime
                    .resource_envelope
                    .transient_allocation_bytes,
            };
            let generation = CellGenerationRequestV2 {
                operation_id: request.request_id.to_string(),
                task_digest: admission.semantic_request_digest.into_array(),
                source_frontier: admission.snapshot.source_frontier.into_array(),
                predecessor: CellRuntimeSnapshotV2 {
                    scope: generation_scope(&admission.snapshot.scope),
                    manifest_digest: entry.manifest.digest().map_err(model_error)?,
                    generation: runtime.generation.get(),
                    writer_epoch: admission.snapshot.writer_epoch,
                    revision: admission.snapshot.revision,
                    state: Vec::new(),
                    prefix: Vec::new(),
                    stopped: false,
                },
                input: CellFeatureInputV1::encode(request, budget, runtime).map_err(model_error)?,
                admitted_at_micros: admission.admitted_at_micros,
                deadline_micros: admission.deadline_micros,
            };
            generation.digest().map_err(model_error)?;
            found = Some((index, generation));
        }
        found.ok_or(NeuronModelError::Rejected)
    }
}

impl<O: CellStateOwnerV1> NeuronInferenceControlPort for ControlledCellFeaturePortV1<O> {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let (index, generation) = self.admitted(request)?;
        let entry = &mut self.entries[index];
        let proposal = entry
            .control
            .execute_generation(&entry.manifest, &generation)
            .map_err(model_error)?;
        receipt(&entry.partition.definition, request, proposal)
    }
}

impl<O: CellStateOwnerV1> CellInferenceReadbackPortV1 for ControlledCellFeaturePortV1<O> {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        let (index, generation) = self.admitted(request)?;
        let entry = &mut self.entries[index];
        entry
            .control
            .read_generation(&generation)
            .map_err(model_error)?
            .map(|proposal| receipt(&entry.partition.definition, request, proposal))
            .transpose()
    }
}

fn validate(
    definition: &CellDefinitionV1,
    manifest: &CellBackendManifestV2,
) -> Result<(), CellGenerationErrorV2> {
    let runtime = &definition.runtime;
    definition
        .semantic_digest()
        .map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
    if manifest.profile != CELL_Q24_FEATURE_PROFILE_V1
        || cell_q24_feature_manifest_v1(manifest.clone()) != *manifest
        || manifest.bundle_digest != definition.bundle_digest.into_array()
        || manifest.digest()? != runtime.model_manifest_digest.into_array()
        || manifest.encoder != Some(runtime.encoder_digest.into_array())
        || manifest.head != Some(runtime.head_digest.into_array())
        || manifest.runtime_digest != runtime.runtime_digest.into_array()
        || manifest.device_digest != runtime.device_digest.into_array()
        || manifest.learning
            != (CellLearningBindingV2::Frozen {
                weights: runtime.weights_digest.into_array(),
            })
        || manifest.memory.is_some()
        || manifest.world_model.is_some()
        || manifest.decoder.is_some()
        || manifest.max_state_bytes != 1
    {
        return Err(CellGenerationErrorV2::InvalidBinding);
    }
    Ok(())
}

fn generation_scope(scope: &CellScopeV1) -> CellGenerationScopeV2 {
    CellGenerationScopeV2 {
        principal_digest: scope.principal_digest.into_array(),
        agent_id: scope.agent_id.to_string(),
        cell_id: scope.cell_id.to_string(),
        run_id: scope.run_id.to_string(),
    }
}

fn receipt(
    definition: &CellDefinitionV1,
    request: &NeuronFeatureRequestV1,
    proposal: CellGenerationProposalV2,
) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
    match proposal.disposition {
        CellGenerationDispositionV2::Stopped => {}
        CellGenerationDispositionV2::Advanced
        | CellGenerationDispositionV2::Cancelled
        | CellGenerationDispositionV2::DeadlineExceeded
        | CellGenerationDispositionV2::Rejected
        | CellGenerationDispositionV2::Failed => return Err(NeuronModelError::Rejected),
    }
    let result = CellFeatureResultV1::decode(&proposal.output_delta).map_err(model_error)?;
    let runtime = &definition.runtime;
    if result.process_resident_bytes > definition.max_resident_bytes
        || result.numerical_heap_allocation_bytes
            > runtime.resource_envelope.transient_allocation_bytes
    {
        return Err(NeuronModelError::Rejected);
    }
    let mut queue_age_micros = 0_u64;
    for entry in proposal.cost.entries() {
        if matches!(
            entry.stage,
            CellCostStageV2::Queue | CellCostStageV2::Persistence
        ) {
            queue_age_micros = queue_age_micros
                .checked_add(
                    entry
                        .metrics
                        .wall_micros
                        .ok_or(NeuronModelError::Indeterminate)?,
                )
                .ok_or(NeuronModelError::Rejected)?;
        }
    }
    build_neuron_feature_receipt_v1(
        request,
        NeuronModelRuntimeTupleV1 {
            model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest,
            weights_digest: runtime.weights_digest,
            tokenizer_digest: runtime.tokenizer_digest,
            preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest,
            runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_digest,
        },
        NeuronFeatureObservationV1 {
            encoder_digest: runtime.encoder_digest,
            head_digest: runtime.head_digest,
            drive_q24: result.drive_q24,
            prediction_q24: result.prediction_q24,
            observed_memory_bytes: result.process_resident_bytes,
            transient_allocation_bytes: result.numerical_heap_allocation_bytes,
            queue_age_micros,
            latency_micros: result.latency_micros,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        },
    )
    .map_err(|_| NeuronModelError::Rejected)
}

fn model_error(error: CellGenerationErrorV2) -> NeuronModelError {
    match error {
        CellGenerationErrorV2::Pending
        | CellGenerationErrorV2::CommitUncertain
        | CellGenerationErrorV2::Unavailable => NeuronModelError::Indeterminate,
        CellGenerationErrorV2::InvalidBinding
        | CellGenerationErrorV2::Capacity
        | CellGenerationErrorV2::Conflict
        | CellGenerationErrorV2::Draining
        | CellGenerationErrorV2::Stopped
        | CellGenerationErrorV2::Deadline
        | CellGenerationErrorV2::Corrupt
        | CellGenerationErrorV2::AcknowledgedHistoryMissing => NeuronModelError::Rejected,
    }
}
