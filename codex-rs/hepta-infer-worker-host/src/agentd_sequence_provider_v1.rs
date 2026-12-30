//! Upper-host composition of a published Objective and the real Q24 Reader.
//!
//! This implements the existing Agentd provider seam. The supplied owner-input
//! provider runs AFTER numerical execution and reads the same control journal;
//! its returned neural input must exactly consume that original receipt. Other
//! owners, independent evaluation and policy gates remain their dependencies.
//! There is no default signer, reservation, source, model or synthetic output.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_agentd::AgentdCanonicalObjectiveMaterialV1;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AgentdIntelligenceInvocationProviderV1;
use codex_hepta_agentd::AgentdIntelligenceInvocationV1;
use codex_hepta_agentd::AuthBusObjectiveBody;
use codex_hepta_agentd::RunStartRecordV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_types::Digest32;
use tokio::runtime::Handle;

use crate::CellSequenceReaderV1;
use crate::CellSequenceReadoutV1;
use crate::SequenceReaderHostOutcomeV2;
use crate::SequenceReaderHostV2;
use crate::SequenceReaderPlanContextV1;
use crate::SequenceReaderProviderV1;
use crate::neuron_microbatch::NeuronHostResourceSampleV1;
use crate::sequence_reader_runtime_v1::unix_ms;

#[path = "agentd_sequence_source_v1.rs"]
mod source;

/// Explicit host selections for ONE signed body and its admitted numeric source.
/// Source JSON uses `hepta.agentd.source.q24.v1`: rows, width, values_q24, mask,
/// coordinates[{x,y,time_micros}] and expires_at_ms. It is not a new daemon wire.
pub struct AgentdSequenceReadoutBindingV1 {
    pub body: AuthBusObjectiveBody,
    pub source_bytes: Vec<u8>,
    pub readout: CellSequenceReadoutV1,
    pub context: SequenceReaderPlanContextV1,
    /// A caller's existing resource sample, not a new permission or whole-run metric.
    pub resources: NeuronHostResourceSampleV1,
}

struct HostUse {
    host: SequenceReaderHostV2,
    attempt: Option<File>,
}

/// Install through AgentdConfig::with_intelligence_invocation_provider. Agentd's
/// existing bounded blocking worker calls this synchronous provider; its same
/// permit remains held while the original issuer/worker operation actually runs.
/// This composition creates no Cell journal or neural checkpoint owner.
pub struct AgentdSequenceReadoutProviderV1 {
    delegate: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
    reader: SequenceReaderProviderV1,
    control: Arc<Mutex<DurableInferenceControl>>,
    host: Mutex<HostUse>,
    executor: Handle,
    body: AuthBusObjectiveBody,
    body_digest: Digest32,
    source_digest: Digest32,
    readout: CellSequenceReadoutV1,
    context: SequenceReaderPlanContextV1,
    resources: NeuronHostResourceSampleV1,
}

impl AgentdSequenceReadoutProviderV1 {
    /// Data/handle binding only. The caller supplies the original Assigned
    /// control owner, qualified selection, independent authorizer host and a
    /// separately opened stable attempt file. No reservation/grant is created.
    pub fn new(
        reader: SequenceReaderProviderV1,
        host: SequenceReaderHostV2,
        control: Arc<Mutex<DurableInferenceControl>>,
        attempt: File,
        executor: Handle,
        delegate: Arc<dyn AgentdIntelligenceInvocationProviderV1>,
        binding: AgentdSequenceReadoutBindingV1,
    ) -> Result<Self, AgentdError> {
        let sequence = reader.sequence();
        let source_digest = source::require_source(&binding.source_bytes, sequence)?;
        let identity = &sequence.identity().base;
        if binding.body.spawn_generation.checked_add(1) != Some(identity.generation.get())
            || binding.body.authority_epoch != identity.authority_epoch
            || binding.body.run_id != identity.purpose_id.as_str()
        {
            return Err(invalid("source_run_binding"));
        }
        let model = CellSequenceReaderV1::bind(
            &reader,
            binding.readout.clone(),
            identity.source_frontier_digest,
        )
        .map_err(|_| invalid("readout"))?;
        let request = model.source_request(binding.context.request_id.clone());
        model
            .freeze_cell_plan(&request, &binding.context)
            .map_err(|_| invalid("plan"))?;
        let body_bytes = serde_json::to_vec(&binding.body).map_err(|_| invalid("body"))?;
        Ok(Self {
            delegate,
            reader,
            control,
            host: Mutex::new(HostUse {
                host,
                attempt: Some(attempt),
            }),
            executor,
            body: binding.body,
            body_digest: Digest32::of_bytes(&body_bytes),
            source_digest,
            readout: binding.readout,
            context: binding.context,
            resources: binding.resources,
        })
    }

    fn require_material(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<(), AgentdError> {
        let source = &self.reader.sequence().identity().base;
        if objective.signed_body() != &self.body
            || identity.spawn_generation != self.body.spawn_generation
            || identity.agent_id.as_str() != source.principal_id.as_str()
            || record.snapshot.run_id.as_str() != self.body.run_id
            || record.snapshot.generation != source.generation.get()
            || record.snapshot.authority_epoch != source.authority_epoch
            || record.authentication.signed_body_digest != self.body_digest
            || record.admission.supplied_source_digest != self.source_digest
            || objective
                .objective_envelope()
                .structured_intent
                .provenance
                .source_digest
                != self.source_digest
            || objective.objective_envelope().principal_scope_digest != self.context.scope_digest
            || self.context.deadline_unix_ms > record.authentication.expires_at_ms
            || self.context.deadline_unix_ms > record.admission.deadline_unix_micros / 1_000
            || unix_ms().map_err(|_| invalid("clock"))? >= self.context.deadline_unix_ms
        {
            return Err(invalid("published_binding"));
        }
        Ok(())
    }

    fn observe(&self) -> Result<NeuronFeatureReceiptV1, AgentdError> {
        let model = CellSequenceReaderV1::bind(
            &self.reader,
            self.readout.clone(),
            self.reader
                .sequence()
                .identity()
                .base
                .source_frontier_digest,
        )
        .map_err(|_| invalid("readout"))?;
        let mut owner = self
            .host
            .try_lock()
            .map_err(|_| invalid("host_busy_or_poisoned"))?;
        let mut control = self
            .control
            .try_lock()
            .map_err(|_| invalid("control_busy_or_poisoned"))?;
        if let Some(attempt) = owner.attempt.take() {
            // Ordinary Agentd invokes this inside its existing spawn_blocking
            // owner worker. No second executor, signer or authority is created.
            let result = self
                .executor
                .block_on(owner.host.run_existing_readout(
                    &model,
                    &self.context,
                    &mut control,
                    attempt,
                    self.resources,
                ))
                .map_err(|_| invalid("feature_execution"))?;
            match result {
                SequenceReaderHostOutcomeV2::Executed(receipt)
                | SequenceReaderHostOutcomeV2::Recovered(receipt) => Ok(*receipt),
                SequenceReaderHostOutcomeV2::ReconcileOnly => Err(invalid("reconcile_only")),
            }
        } else {
            // Re-entry can only read the original two durable numerical facts.
            owner
                .host
                .recover_existing_readout(&model, &self.context, &control)
                .map_err(|_| invalid("readback"))?
                .ok_or_else(|| invalid("reconcile_only"))
        }
    }

    fn require_returned_neural_input(
        &self,
        invocation: &AgentdIntelligenceInvocationV1,
        receipt: &NeuronFeatureReceiptV1,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        let inputs = &invocation.inputs;
        let config = &inputs.neural_config;
        let tick = &inputs.neural_tick;
        let expected_body: Digest32 = self
            .body
            .runtime_body_digest
            .parse()
            .map_err(|_| invalid("runtime_body"))?;
        if receipt.status != NeuronFeatureTerminalStatusV1::Succeeded
            || receipt.authority.grants_any()
            || config.model_digest != receipt.head_digest
            || config.normalization_digest
                != self.reader.sequence().identity().base.normalizer_digest
            || config.generation != self.reader.sequence().identity().base.generation
            || config.width != receipt.drive_q24.len()
            || tick.input_digest != receipt.receipt_digest
            || tick.body_digest != expected_body
            || tick.scope_digest != self.context.scope_digest
            || tick.ndu_digest != self.context.ndu_snapshot_digest
            || tick.objective_digest != record.snapshot.objective_digest
            || tick.drive_q24 != receipt.drive_q24
            || tick.prediction_q24 != receipt.prediction_q24
        {
            return Err(invalid("returned_neural_input"));
        }
        let (_, signal) = sparse_tick(config, tick, inputs.neural_previous.as_ref())
            .map_err(|_| invalid("neural_state"))?;
        if inputs.intuition_request.state_digest != signal.checkpoint_after {
            return Err(invalid("returned_neural_state"));
        }
        Ok(())
    }
}

impl AgentdIntelligenceInvocationProviderV1 for AgentdSequenceReadoutProviderV1 {
    fn build(
        &self,
        _: &AgentdIdentity,
        _: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(invalid("published_material_required"))
    }

    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.require_material(identity, record, objective)?;
        let receipt = self.observe()?;
        // The original control lock is released before the other provider reads
        // its existing owners. No mutable observation slot or new trait is used.
        let invocation = self.delegate.build_published(identity, record, objective)?;
        self.require_material(identity, record, objective)?;
        invocation.validate(identity, record)?;
        if &invocation.inputs.objective_envelope != objective.objective_envelope()
            || &invocation.inputs.objective_profile != objective.objective_profile()
            || &invocation.inputs.objective_context != objective.objective_context()
        {
            return Err(invalid("returned_objective"));
        }
        self.require_returned_neural_input(&invocation, &receipt, record)?;
        Ok(invocation)
    }
}

fn invalid(reason: &str) -> AgentdError {
    AgentdError::Invalid(format!("agentd.sequence.{reason}"))
}
