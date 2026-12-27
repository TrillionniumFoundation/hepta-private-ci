//! Same-call publication with a host's opaque continuation context.
use std::sync::Arc;
use std::sync::Weak;

use super::*;

/// A real journal/witness publication, never constructible from a wire DTO or
/// a checkpoint digest. This envelope has no Clone implementation. The host
/// context keeps its own type semantics; canonical continuation uses a private,
/// non-cloneable context with no interior mutation surface.
#[must_use]
pub struct PublishedNeuronTickV1<C> {
    prepared: PreparedNeuronFeatureRequestV1,
    output: NeuronRuntimeOutputV1,
    anchor: JournalAnchor,
    context: C,
}

impl<C> PublishedNeuronTickV1<C> {
    pub fn input(&self) -> &NeuronTickInputV1 {
        self.prepared.input()
    }
    pub fn output(&self) -> &NeuronRuntimeOutputV1 {
        &self.output
    }
    pub fn context(&self) -> &C {
        &self.context
    }
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Carry the host's original continuation through this actual publication.
    /// Reconciliation of an older publication cannot manufacture this token.
    pub fn tick_prepared_feature_with_context<C>(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        prepared: PreparedNeuronFeatureRequestV1,
        context: C,
    ) -> Result<PublishedNeuronTickV1<C>, NeuronRuntimeError> {
        self.validate_feature_request(&prepared)?;
        let output = self.apply_deferred_feature(model, prepared.input().clone())?;
        let anchor = JournalAnchor {
            sequence: prepared.input().logical_sequence,
            checkpoint_digest: output.tick.checkpoint_after,
        };
        Ok(PublishedNeuronTickV1 {
            prepared,
            output,
            anchor,
            context,
        })
    }

    /// Admission of a published fact still requires this live owner and its
    /// current independent witness. A later tick, reopen or witness drift fails.
    pub fn validate_feature_publication<C>(
        &self,
        published: &PublishedNeuronTickV1<C>,
    ) -> Result<(), NeuronRuntimeError> {
        if !Weak::ptr_eq(
            &published.prepared.owner,
            &Arc::downgrade(&self.owner_incarnation),
        ) || published.prepared.config != self.config
            || self.binding.is_none()
            || self.pending.is_some()
            || self.current_anchor()? != Some(published.anchor)
            || self.witness.current()? != Some(published.anchor)
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        Ok(())
    }

    /// Match the exact request retained before work, including its live owner,
    /// complete input/configuration, runtime model request and old frontier.
    pub fn validate_feature_publication_request<C>(
        &self,
        published: &PublishedNeuronTickV1<C>,
        expected: &PreparedNeuronFeatureRequestV1,
    ) -> Result<(), NeuronRuntimeError> {
        let actual = &published.prepared;
        if !Weak::ptr_eq(&actual.owner, &expected.owner)
            || actual.config != expected.config
            || actual.input != expected.input
            || actual.request != expected.request
            || actual.anchor != expected.anchor
            || actual.scope != expected.scope
        {
            return Err(NeuronRuntimeError::CheckpointMismatch);
        }
        self.validate_feature_publication(published)
    }
}
