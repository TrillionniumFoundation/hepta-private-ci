//! An actual runtime's non-transferable request for deferred feature dispatch.

use std::sync::Arc;
use std::sync::Weak;

use super::*;

#[path = "runtime_publication.rs"]
mod publication;
pub use publication::PublishedNeuronTickV1;

/// A read-only preparation bound to the live runtime, exact input and frontier.
/// It grants no dispatch authority and cannot be cloned or decoded from a wire.
#[must_use]
pub struct PreparedNeuronFeatureRequestV1 {
    owner: Weak<()>,
    config: NeuronRuntimeConfigV1,
    input: NeuronTickInputV1,
    request: NeuronModelRequestV1,
    anchor: Option<JournalAnchor>,
    scope: JournalScope,
}

impl PreparedNeuronFeatureRequestV1 {
    pub fn input(&self) -> &NeuronTickInputV1 {
        &self.input
    }

    pub fn request(&self) -> &NeuronModelRequestV1 {
        &self.request
    }

    pub fn configuration(&self) -> &NeuronRuntimeConfigV1 {
        &self.config
    }

    pub fn scope(&self) -> JournalScope {
        self.scope
    }
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Prepare the existing model request after journal/witness preflight.
    /// Only a persisted full V2 runtime binding can enter this new profile.
    pub fn prepare_feature_request(
        &self,
        input: NeuronTickInputV1,
    ) -> Result<PreparedNeuronFeatureRequestV1, NeuronRuntimeError> {
        if self.binding.is_none() {
            return Err(crate::NeuronRuntimeBindingErrorV2::Missing.into());
        }
        let (request, anchor) = self.preflight(&input)?;
        let scope = JournalScope {
            scope_digest: subject_scope_digest(&input.subject_id)?,
            objective_digest: input.objective_digest,
        };
        Ok(PreparedNeuronFeatureRequestV1 {
            owner: Arc::downgrade(&self.owner_incarnation),
            config: self.config.clone(),
            input,
            request,
            anchor,
            scope,
        })
    }

    /// Recheck this same live owner immediately before external dispatch/use.
    pub fn validate_feature_request(
        &self,
        prepared: &PreparedNeuronFeatureRequestV1,
    ) -> Result<(), NeuronRuntimeError> {
        if !Weak::ptr_eq(&prepared.owner, &Arc::downgrade(&self.owner_incarnation))
            || prepared.config != self.config
            || self.binding.is_none()
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        let (request, anchor) = self.preflight(&prepared.input)?;
        if request != prepared.request || anchor != prepared.anchor {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        Ok(())
    }

    /// Consume a deferred request through the original receipt adapter. The
    /// control port must read the original durable feature result, never dispatch
    /// here. Original model latency is added to local receipt/kernel/journal work;
    /// async admission/issuer queue time remains the enclosing host's measurement.
    pub fn tick_prepared_feature(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        prepared: PreparedNeuronFeatureRequestV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.validate_feature_request(&prepared)?;
        self.apply_deferred_feature(model, prepared.input)
    }
}
