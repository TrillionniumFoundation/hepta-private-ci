//! Private dispatch between explicit, durably distinct shadow profiles.

use codex_hepta_memory::MemoryCellSourceBindingV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronShadowConfigV1;
use codex_hepta_neuron::NeuronShadowOutputV1;
use codex_hepta_neuron::NeuronShadowRuntime;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::legacy_native_shadow_v1::NeuronShadowRuntimeV1 as LegacyShadowRuntime;
use codex_hepta_types::Digest32;

use crate::NativeMemoryError;
use crate::NativeMemoryModelConfigV1;
use crate::NativeMemoryShadowFilesV1;
use crate::NativeMemoryShadowProfileV1;
use crate::native_memory_legacy_shadow_namespace;
use crate::native_memory_shadow_namespace;
use crate::native_memory_shadow_namespace::NativeMemoryJournalContext;

#[derive(Clone, Copy)]
pub(crate) enum NativeMemoryShadowFormat {
    TypedInference,
    LegacyNativeV1,
}

pub(super) enum NativeShadowRuntime {
    TypedInference(NeuronShadowRuntime<FileAnchorWitnessStore>),
    LegacyNativeV1(LegacyShadowRuntime<FileAnchorWitnessStore>),
}

impl NativeMemoryShadowFormat {
    pub(super) fn open_runtime(
        self,
        files: NativeMemoryShadowFilesV1,
        profile: NativeMemoryShadowProfileV1,
        model: &NativeMemoryModelConfigV1,
        source: &MemoryCellSourceBindingV1,
        owner: &str,
        context: NativeMemoryJournalContext<'_>,
    ) -> Result<(NativeShadowRuntime, Digest32), NativeMemoryError> {
        match self {
            Self::TypedInference => native_memory_shadow_namespace::open_runtime(
                files, profile, model, source, owner, context,
            )
            .map(|(runtime, namespace)| (NativeShadowRuntime::TypedInference(runtime), namespace)),
            Self::LegacyNativeV1 => native_memory_legacy_shadow_namespace::open_runtime(
                files, profile, model, source, owner, context,
            )
            .map(|(runtime, namespace)| (NativeShadowRuntime::LegacyNativeV1(runtime), namespace)),
        }
    }
}

impl NativeShadowRuntime {
    pub(super) fn model_request(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<NeuronModelRequestV1, NeuronRuntimeError> {
        match self {
            Self::TypedInference(runtime) => runtime.model_request(input),
            Self::LegacyNativeV1(runtime) => runtime.model_request(input),
        }
    }

    pub(super) fn current_anchor(&self) -> Result<Option<JournalAnchor>, NeuronRuntimeError> {
        match self {
            Self::TypedInference(runtime) => runtime.current_anchor(),
            Self::LegacyNativeV1(runtime) => runtime.current_anchor(),
        }
    }

    pub(super) fn shadow_profile(&self) -> Result<&NeuronShadowConfigV1, NeuronRuntimeError> {
        match self {
            Self::TypedInference(runtime) => Ok(runtime.shadow_profile()),
            Self::LegacyNativeV1(runtime) => runtime.shadow_profile(),
        }
    }

    // NativeCurrentModel retains the exact live query/source/owner guard for
    // both branches. Only the selected receipt representation differs.
    pub(super) fn tick_shadow(
        &mut self,
        model: &mut (impl NeuronModelPort + NeuronInferenceControlPort),
        input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        match self {
            Self::TypedInference(runtime) => runtime.tick_shadow_with_inference_control(
                &mut InferenceControlModelPort::new(model),
                input,
            ),
            Self::LegacyNativeV1(runtime) => runtime.tick_shadow(model, input),
        }
    }
}
