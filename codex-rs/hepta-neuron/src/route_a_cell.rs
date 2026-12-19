//! Same-input recurrent features and a real local scalar-head call inside Cell dispatch.
//! This freezes a numeric bundle, not producer or model authority. Hosts must admit
//! the derived definition. Scalar observations are transient and never authorize retry.

use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use crate::CellDecisionReceiptV1;
use crate::CellDefinitionV1;
use crate::CellEncodedInputV1;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::CellHeadV1;
use crate::CellInferenceReadbackPortV1;
use crate::CellInputEncoderV1;
use crate::CellStateOwnerV1;
use crate::CellStepEntryV1;
use crate::CellStepInputV1;
use crate::F32WordCellInputV1;
use crate::F32WordCellProfileV1;
use crate::F32WordCellStateV1;
use crate::F32WordStemOutputV1;
use crate::NeuronInferenceControlPort;
use crate::NeuronModelError;
use crate::NeuronModelRequestV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAFrameProfileV1 {
    base: F32WordCellProfileV1,
    state_width: usize,
    width: usize,
    digest: Digest32,
}

impl RouteAFrameProfileV1 {
    pub fn new(base: F32WordCellProfileV1, state_width: usize) -> Result<Self, CellExecutionError> {
        if !(5..=256).contains(&state_width) {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let width = base.feature_width() + 5 * state_width + 9;
        if width > 512 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let digest = Digest32::of_parts(&[
            b"hepta.route-a.frame.v1;base;presence;temporal;activation;activity;threshold;eligibility;u64be24x2;u32be24",
            base.encoder_digest().as_array(), &(state_width as u32).to_be_bytes(),
        ]);
        Ok(Self { base, state_width, width, digest })
    }

    pub fn encoder_digest(&self) -> Digest32 { self.digest }
    pub fn feature_width(&self) -> usize { self.width }
    pub fn state_schema_digest(&self) -> Digest32 {
        Digest32::of_parts(&[b"hepta.route-a.state.v1", self.digest.as_array()])
    }
}

/// Host-owned frozen drive definition and scalar role; construction grants nothing.
/// The returned definition must be admitted by the real owner before any execution.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteACellBundleV1 {
    profile: RouteAFrameProfileV1,
    definition: CellDefinitionV1,
    head: CellHeadV1,
}

impl RouteACellBundleV1 {
    pub fn new(
        profile: RouteAFrameProfileV1, mut definition: CellDefinitionV1, head: CellHeadV1,
    ) -> Result<Self, CellExecutionError> {
        if definition.native.width != profile.state_width
            || definition.runtime.state_width != profile.state_width
            || definition.runtime.input_feature_dimension != profile.width
            || definition.runtime.encoder_digest != profile.encoder_digest()
            || definition.state_schema_digest != profile.state_schema_digest()
            || head.cell_id() != &definition.cell_id
            || head.generation() != definition.runtime.generation
            || head.encoder_digest() != profile.encoder_digest()
            || head.input_width() != profile.width
            || head.action_width() != definition.candidates.len()
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        // Profile -> scalar head -> derived bundle: no encoder/head digest cycle.
        let drive_definition = definition.semantic_digest()?;
        definition.bundle_digest = Digest32::of_parts(&[
            b"hepta.route-a.drive-and-scalar.bundle.v1",
            drive_definition.as_array(), head.head_digest().as_array(),
        ]);
        definition.semantic_digest()?;
        Ok(Self { profile, definition, head })
    }

    pub fn definition(&self) -> &CellDefinitionV1 { &self.definition }

    pub fn bind(
        &self, stem: &F32WordStemOutputV1, template: &CellStepInputV1,
        state: &F32WordCellStateV1,
    ) -> Result<RouteACellInputV1, CellExecutionError> {
        if stem.profile().projection().generation() != self.definition.runtime.generation
            || template.candidates.len() != self.definition.candidates.len()
            || template.candidates.iter().zip(&self.definition.candidates)
                .any(|(mask, candidate)| mask.candidate_id != candidate.candidate_id)
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let base = self.profile.base.bind(stem, template, state)?;
        Ok(RouteACellInputV1 { bundle: self.clone(), base })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteACellInputV1 {
    bundle: RouteACellBundleV1,
    base: F32WordCellInputV1,
}

impl RouteACellInputV1 {
    pub fn original(&self) -> &F32WordCellInputV1 { &self.base }

    /// Actual enter -> durable admission -> head/control -> decide -> commit.
    /// Replay returns only the original decision, never a recomputed scalar.
    pub fn execute(
        &self, owner: &mut impl CellStateOwnerV1, control: &mut impl NeuronInferenceControlPort,
        mut clock_micros: impl FnMut() -> u64,
    ) -> RouteACellAttemptV1 {
        let entry = crate::enter_cell_step(
            &self.bundle.definition, owner, &RouteAEncoder(self),
            self.base.step_input().clone(), clock_micros(),
        );
        let prepared = match entry {
            Ok(CellStepEntryV1::Replayed(receipt)) => {
                return RouteACellAttemptV1 { result: Ok(*receipt), observation: None, replayed: true };
            }
            Err(error) => {
                return RouteACellAttemptV1 { result: Err(error), observation: None, replayed: false };
            }
            Ok(CellStepEntryV1::Ready(prepared)) => *prepared,
        };
        let expected = feature_request(&prepared.model_request);
        let mut adapter = BoundHeadControl {
            bundle: &self.bundle, expected, control, observation: None,
        };
        let result = crate::infer_cell_with_clock(prepared, owner, &mut adapter, &mut clock_micros)
            .and_then(|inferred| crate::decide_cell(inferred, clock_micros()))
            .and_then(|proposal| crate::commit_cell_step(owner, proposal, clock_micros()));
        RouteACellAttemptV1 { result, observation: adapter.observation, replayed: false }
    }

    /// Read the same pending native request using a retained original scalar.
    /// No scalar is recomputed. Loss of this transient observation is unresolved;
    /// a durable scalar store is a separate host obligation, not synthesized here.
    pub fn recover(
        &self, owner: &mut impl CellStateOwnerV1, readback: &mut impl CellInferenceReadbackPortV1,
        original: &RouteAHeadObservationV1, mut clock_micros: impl FnMut() -> u64,
    ) -> RouteACellAttemptV1 {
        let mut matched = false;
        let result = (|| {
            let pending = owner.pending_inference(&self.base.step_input().scope)?
                .ok_or(CellExecutionError::InferenceNotAdmitted)?;
            if original.bundle_digest != self.bundle.definition.bundle_digest
                || original.request.as_ref() != &feature_request(&pending.model_request)
                || original.scalar.is_err() || original.native.is_none()
            {
                return Err(CellExecutionError::ModelBindingMismatch);
            }
            matched = true;
            let inferred = crate::recover_cell_inference(
                &self.bundle.definition, owner, &RouteAEncoder(self),
                self.base.step_input().clone(), readback, clock_micros(),
            )?;
            let proposal = crate::decide_cell(inferred, clock_micros())?;
            crate::commit_cell_step(owner, proposal, clock_micros())
        })();
        RouteACellAttemptV1 {
            result, observation: matched.then(|| original.clone()), replayed: false,
        }
    }
}

fn feature_request(r: &NeuronModelRequestV1) -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: r.request_id.clone(), generation: r.generation, model_id: r.model_id.clone(),
        encoder_digest: r.encoder_digest, head_digest: r.head_digest,
        weights_digest: r.weights_digest, input_digest: r.input_digest,
        feature_vector_q24: r.feature_vector_q24.clone(), expected_output_width: r.expected_output_width,
    }
}

struct RouteAEncoder<'a>(&'a RouteACellInputV1);

impl CellInputEncoderV1 for RouteAEncoder<'_> {
    fn encode(&self, request: &CellEncodingRequestV1<'_>) -> Result<CellEncodedInputV1, CellExecutionError> {
        let bound = self.0;
        let profile = &bound.bundle.profile;
        let input = bound.base.step_input();
        if request.scope != &input.scope || request.source_frontier != input.source_frontier
            || request.encoder_digest != profile.digest || request.observation != input.observation.as_slice()
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let mut features = bound.base.feature_vector_q24().to_vec();
        match request.checkpoint {
            Some(checkpoint) => checkpoint.append_route_a_state(&mut features, profile.state_width)
                .map_err(|_| CellExecutionError::StateTransitionRejected)?,
            None => features.resize(profile.width, 0),
        }
        if features.len() != profile.width {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: profile.digest, feature_vector_q24: features,
            consumed_bytes: request.observation.len(), truncated_bytes: 0,
        })
    }
}

/// Only an observation from this in-process call. Neither it nor an absent value
/// proves durable scalar readback, complete CPU/memory cost, or permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteAHeadObservationV1 {
    bundle_digest: Digest32,
    request: Arc<NeuronFeatureRequestV1>,
    scalar: Result<CellHeadOutputV1, CellHeadError>,
    scalar_elapsed: Duration,
    native: Option<Arc<Result<NeuronFeatureReceiptV1, NeuronModelError>>>,
}

impl RouteAHeadObservationV1 {
    pub fn bundle_digest(&self) -> Digest32 { self.bundle_digest }
    pub fn request(&self) -> &NeuronFeatureRequestV1 { &self.request }
    pub fn scalar(&self) -> &Result<CellHeadOutputV1, CellHeadError> { &self.scalar }
    /// Monotonic elapsed time for scalar arithmetic and binding only; not CPU or RSS.
    pub fn scalar_elapsed(&self) -> Duration { self.scalar_elapsed }
    /// None here means scalar rejection prevented this adapter's native call.
    pub fn native(&self) -> Option<&Result<NeuronFeatureReceiptV1, NeuronModelError>> {
        self.native.as_deref()
    }
    pub const fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

/// The Cell result and scalar observation survive separately; recover retains its
/// supplied original observation. A completed replay never recomputes a scalar.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RouteACellAttemptV1 {
    result: Result<CellDecisionReceiptV1, CellExecutionError>,
    observation: Option<RouteAHeadObservationV1>,
    replayed: bool,
}

impl RouteACellAttemptV1 {
    pub fn result(&self) -> &Result<CellDecisionReceiptV1, CellExecutionError> { &self.result }
    pub fn observation(&self) -> Option<&RouteAHeadObservationV1> { self.observation.as_ref() }
    pub fn replayed(&self) -> bool { self.replayed }
}

struct BoundHeadControl<'a, P> {
    bundle: &'a RouteACellBundleV1,
    expected: NeuronFeatureRequestV1,
    control: &'a mut P,
    observation: Option<RouteAHeadObservationV1>,
}

impl<P: NeuronInferenceControlPort> NeuronInferenceControlPort for BoundHeadControl<'_, P> {
    fn execute_feature(
        &mut self, request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if self.observation.is_some() || request != &self.expected {
            return Err(NeuronModelError::Rejected);
        }
        let request_digest = neuron_feature_request_digest_v1(request)
            .map_err(|_| NeuronModelError::Rejected)?;
        let started = Instant::now();
        let head = &self.bundle.head;
        let scalar = (|| {
            let scores = head.scores_q24(&request.feature_vector_q24)?;
            let value_q24 = scores[head.action_width()];
            let uncertainty_q24 = scores[head.action_width() + 1];
            if uncertainty_q24 < 0 {
                return Err(CellHeadError::OutputRangeViolation);
            }
            let abstain = uncertainty_q24 > head.abstain_threshold_q24();
            let mut digest = Digest32Builder::default();
            digest.update(b"hepta.route-a.same-request.scalar.v1");
            for value in [self.bundle.definition.bundle_digest, request_digest, head.head_digest()] {
                digest.update(value.as_array());
            }
            for value in &scores { digest.update(&value.to_be_bytes()); }
            digest.update(&[u8::from(abstain)]);
            Ok(CellHeadOutputV1 {
                cell_id: head.cell_id().clone(), head_digest: head.head_digest(),
                action_digest: digest.finish(),
                action_logits_q24: Arc::from(scores[..head.action_width()].to_vec()),
                value_q24, uncertainty_q24, abstain,
            })
        })();
        let scalar_elapsed = started.elapsed();
        // The real control still checks its native deadline after this scalar work.
        // Its returned receipt/error is never rewritten to include unmeasured costs.
        let native = if scalar.is_ok() { Some(self.control.execute_feature(request)) } else { None };
        let result = native.clone().unwrap_or(Err(NeuronModelError::Rejected));
        self.observation = Some(RouteAHeadObservationV1 {
            bundle_digest: self.bundle.definition.bundle_digest, request: Arc::new(request.clone()),
            scalar, scalar_elapsed, native: native.map(Arc::new),
        });
        result
    }
}

#[cfg(test)]
#[path = "route_a_cell_tests.rs"]
mod tests;
