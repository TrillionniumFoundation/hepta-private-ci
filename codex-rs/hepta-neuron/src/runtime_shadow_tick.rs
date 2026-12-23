//! Versioned compatibility owner over the existing shadow transaction.
//!
//! The wrapper owns exactly one qualified runtime. Its model-use checks,
//! journal publication and witness recovery are shared with that runtime.

use std::fs::File;

use super::NeuronShadowRuntime;
use crate::InferenceControlModelPort;
use crate::JournalAnchor;
use crate::JournalScope;
use crate::MemoryCellModelPortV1;
use crate::NeuronShadowConfigV1;
use crate::NeuronShadowOutputV1;
use crate::SparseConfig;
use crate::runtime_types::*;

pub struct NeuronShadowRuntimeV1<W: AnchorWitnessStore> {
    inner: NeuronShadowRuntime<W>,
}

impl<W: AnchorWitnessStore> From<NeuronShadowRuntime<W>> for NeuronShadowRuntimeV1<W> {
    fn from(inner: NeuronShadowRuntime<W>) -> Self {
        Self { inner }
    }
}

impl<W: AnchorWitnessStore> NeuronShadowRuntimeV1<W> {
    pub fn bootstrap_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronShadowConfigV1,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        NeuronShadowRuntime::bootstrap(file, native, scope, max_records, config, witness)
            .map(Self::from)
    }

    pub fn recover_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronShadowConfigV1,
        anchor: JournalAnchor,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        NeuronShadowRuntime::recover(file, native, scope, max_records, config, anchor, witness)
            .map(Self::from)
    }

    pub fn shadow_profile(&self) -> Result<&NeuronShadowConfigV1, NeuronRuntimeError> {
        Ok(self.inner.shadow_profile())
    }

    pub fn current_anchor(&self) -> Result<Option<JournalAnchor>, NeuronRuntimeError> {
        self.inner.current_anchor()
    }

    pub fn model_request(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<NeuronModelRequestV1, NeuronRuntimeError> {
        self.inner.model_request(input)
    }

    pub fn tick(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        self.inner.tick(model, input)
    }

    /// Preserve the production requirement for a typed final-use port.
    pub fn tick_shadow(
        &mut self,
        model: &mut impl NeuronModelPort,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        self.inner.tick_shadow(model, input)
    }

    pub fn tick_shadow_with_inference_control(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        self.inner.tick_shadow_with_inference_control(model, input)
    }

    pub fn tick_shadow_reference_memory(
        &mut self,
        model: &mut MemoryCellModelPortV1,
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        self.inner.tick_shadow_reference_memory(model, input)
    }
}
