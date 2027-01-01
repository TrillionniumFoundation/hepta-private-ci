//! Selected immutable model bytes used at the original Cell dispatch boundary.

use std::sync::Arc;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::load_selected_candidate;
use codex_hepta_neuron::CellEncodedInputV1;
use codex_hepta_neuron::CellEncodingRequestV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::MemoryCellModelPortV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_types::Digest32;

use super::AgentdMemoryCellClockV1;
use super::AgentdMemoryCellPlanV1;
use super::AgentdMemoryCellRunBindingV1;
use super::AgentdSelectedMemoryCellV1;
use super::failure;
use crate::AgentdError;
use crate::CurrentCognitiveRegistry;

pub(super) struct Encoder(pub Box<dyn CellInputEncoderV1 + Send>);

impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.encode(request)
    }
}

pub(super) struct SelectedControl {
    pub encoder: Encoder,
    pub selection_digest: Digest32,
    pub dispatch_window: Option<(Instant, u64)>,
    candidate: RevalidatingCandidate,
    model: MemoryCellModelPortV1,
    current: Arc<dyn CurrentCognitiveRegistry>,
    clock: Arc<dyn AgentdMemoryCellClockV1>,
    clock_epoch: Digest32,
    run_deadline_micros: u64,
    authentication_expires_at_ms: u64,
    input_start_micros: u64,
    input_deadline_micros: u64,
}

impl SelectedControl {
    pub fn load(
        selected: AgentdSelectedMemoryCellV1,
        plan: &AgentdMemoryCellPlanV1,
        binding: &AgentdMemoryCellRunBindingV1,
        clock: Arc<dyn AgentdMemoryCellClockV1>,
    ) -> Result<Self, AgentdError> {
        if selected.payload.metadata().map_err(failure)?.len() > 1024 * 1024
            || selected.native_manifest.len() > 64 * 1024
            || selected.selection.authority().grants_any()
        {
            return Err(failure("selected model exceeds bounded read profile"));
        }
        let selection_digest = selected.selection.selection_digest();
        // Consume the actual opaque token from the original verifier.
        let mut candidate = load_selected_candidate(
            selected.registry_snapshot,
            selected.payload,
            selected.selection,
        )
        .map_err(failure)?;
        let manifest = &candidate.spec().manifest;
        if manifest.kind != ArtifactKind::Model
            || manifest.generation != plan.definition.runtime.generation
            || manifest.content_digest != plan.definition.runtime.weights_digest
            || manifest.objective_digest != binding.record.snapshot.objective_digest
            || manifest.support_digest != binding.support_digest()
            || manifest.compatibility_digest
                != plan.definition.semantic_digest().map_err(failure)?
        {
            return Err(failure(
                "independent selection does not bind the exact run/table/model",
            ));
        }
        let model = candidate
            .with_current_result(
                selected
                    .current
                    .current()
                    .map_err(|_| PinnedCandidateLoadError::Unavailable),
                |bytes| {
                    MemoryCellModelPortV1::from_bytes(
                        bytes,
                        &selected.native_manifest,
                        &plan.definition.runtime,
                    )
                },
            )
            .map_err(failure)?
            .map_err(failure)?;
        Ok(Self {
            encoder: Encoder(selected.encoder),
            selection_digest,
            dispatch_window: None,
            candidate,
            model,
            current: selected.current,
            clock,
            clock_epoch: binding.clock_epoch,
            run_deadline_micros: binding.record.admission.deadline_unix_micros,
            authentication_expires_at_ms: binding.record.authentication.expires_at_ms,
            input_start_micros: plan.input.monotonic_micros,
            input_deadline_micros: plan.input.deadline_micros,
        })
    }

    pub fn require_current(&mut self) -> Result<(), AgentdError> {
        self.candidate
            .with_current_result(
                self.current
                    .current()
                    .map_err(|_| PinnedCandidateLoadError::Unavailable),
                |_| (),
            )
            .map_err(failure)
    }
}

impl NeuronInferenceControlPort for SelectedControl {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.execute_feature_view(&NeuronFeatureRequestViewV1::from(request))
    }

    fn execute_feature_view(
        &mut self,
        request: &NeuronFeatureRequestViewV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let (started, budget) = self.dispatch_window.ok_or(NeuronModelError::Rejected)?;
        let unix = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| NeuronModelError::Rejected)?
            .as_micros();
        let now = self.clock.now_micros();
        if self.clock.epoch() != self.clock_epoch
            || now < self.input_start_micros
            || now >= self.input_deadline_micros
            || unix >= u128::from(self.run_deadline_micros)
            || unix >= u128::from(self.authentication_expires_at_ms) * 1_000
            || started.elapsed().as_micros() > u128::from(budget)
        {
            return Err(NeuronModelError::Rejected);
        }
        let model = &mut self.model;
        // Only the numerical read occurs inside the original current-view
        // closure. Cell admission/cost/commit writes stay with its original owner.
        self.candidate
            .with_current_result(
                self.current
                    .current()
                    .map_err(|_| PinnedCandidateLoadError::Unavailable),
                |_| model.execute_feature_view(request),
            )
            .map_err(|_| NeuronModelError::Rejected)?
    }
}
