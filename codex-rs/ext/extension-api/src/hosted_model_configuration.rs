//! Live configuration observations owned by a model client, not model weights.
//!
//! The host retains the writer privately and attaches an observation to an
//! actual request. An observation cannot be deserialized or refreshed by its
//! reader. It does not establish an exact tokenizer or a Lane-C model profile.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;

use crate::ModelProviderPolicyError;
use crate::ModelProviderRequestKind;
use crate::ModelProviderSha256Digest;

#[path = "hosted_generation_selection.rs"]
mod generation;
pub use generation::HostedGenerationConfigurationObservationV1;
pub use generation::HostedGenerationSelectionObservationV1;
pub use generation::HostedGenerationSelectionV1;
pub use generation::HostedGenerationTokenizerIdentityV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HostedModelRequestEncodingV1 {
    ResponsesJson,
    ResponsesLiteJson,
}

/// Non-secret configuration projected from the actual host request builder.
///
/// Digests identify the named configuration values only. In particular,
/// `model_info_sha256` identifies catalog metadata, not loaded model weights;
/// `instructions_sha256` identifies actual base instructions, not a tokenizer.
/// Request input, history, ephemeral memory and attempt metadata are excluded.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostedModelConfigurationV1 {
    pub provider_id: String,
    pub model: String,
    /// The real provider-policy purpose, when the host has one. Missing stays
    /// missing; this observation does not invent a default purpose.
    pub purpose: Option<ModelProviderRequestKind>,
    pub encoding: HostedModelRequestEncodingV1,
    pub model_info_sha256: ModelProviderSha256Digest,
    pub instructions_sha256: ModelProviderSha256Digest,
    pub tools_sha256: ModelProviderSha256Digest,
    pub request_settings_sha256: ModelProviderSha256Digest,
}

#[derive(Debug, Default)]
struct CurrentConfiguration {
    generation_selection: generation::CurrentGenerationSelection,
    incarnation: u64,
    selected: Option<Arc<HostedModelConfigurationV1>>,
    exhausted: bool,
}

/// The single in-memory writer retained by one actual ModelClient instance.
///
/// Clones share the same owner. Rebuilding a ModelClient creates another owner,
/// which cannot adopt an old observation, even when its configuration matches.
/// The state retains one current value and a checked, non-wrapping incarnation.
#[derive(Clone, Debug, Default)]
pub struct HostedModelConfigurationOwnerV1 {
    current: Arc<Mutex<CurrentConfiguration>>,
}

/// Read-only, process-local observation of one real host selection.
///
/// A weak owner reference prevents retained observations from keeping a retired
/// ModelClient alive. Equality of serialized fields is never owner authority.
#[derive(Clone, Debug)]
pub struct HostedModelConfigurationObservationV1 {
    owner: Weak<Mutex<CurrentConfiguration>>,
    incarnation: u64,
    configuration: Arc<HostedModelConfigurationV1>,
}

fn unavailable() -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "hosted_model_configuration_unavailable",
        "the actual model-client configuration owner is unavailable",
    )
}

fn changed() -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "hosted_model_configuration_changed",
        "the actual model-client configuration changed before request dispatch",
    )
}

impl HostedModelConfigurationOwnerV1 {
    pub fn current_observation(
        &self,
    ) -> Result<HostedModelConfigurationObservationV1, ModelProviderPolicyError> {
        let current = self.current.lock().map_err(|_| unavailable())?;
        if current.exhausted {
            return Err(unavailable());
        }
        Ok(HostedModelConfigurationObservationV1 {
            owner: Arc::downgrade(&self.current),
            incarnation: current.incarnation,
            configuration: Arc::clone(current.selected.as_ref().ok_or_else(unavailable)?),
        })
    }

    /// Called only by the host after constructing the actual selected request.
    pub fn observe(
        &self,
        configuration: HostedModelConfigurationV1,
    ) -> Result<HostedModelConfigurationObservationV1, ModelProviderPolicyError> {
        let mut current = self.current.lock().map_err(|_| unavailable())?;
        if current.exhausted {
            return Err(unavailable());
        }
        if current.selected.as_deref() != Some(&configuration) {
            let Some(incarnation) = current.incarnation.checked_add(1) else {
                current.selected = None;
                current.exhausted = true;
                return Err(unavailable());
            };
            current.incarnation = incarnation;
            current.selected = Some(Arc::new(configuration));
        }
        Ok(HostedModelConfigurationObservationV1 {
            owner: Arc::downgrade(&self.current),
            incarnation: current.incarnation,
            configuration: Arc::clone(current.selected.as_ref().ok_or_else(unavailable)?),
        })
    }

    /// A retry may verify its original selection, but may not publish it anew.
    pub fn revalidate(
        &self,
        observation: &HostedModelConfigurationObservationV1,
        configuration: &HostedModelConfigurationV1,
    ) -> Result<(), ModelProviderPolicyError> {
        if !Weak::ptr_eq(&observation.owner, &Arc::downgrade(&self.current))
            || observation.configuration.as_ref() != configuration
        {
            return Err(changed());
        }
        observation.revalidate()
    }
}

impl HostedModelConfigurationObservationV1 {
    pub fn configuration(&self) -> &HostedModelConfigurationV1 {
        &self.configuration
    }

    pub fn incarnation(&self) -> u64 {
        self.incarnation
    }

    pub fn revalidate(&self) -> Result<(), ModelProviderPolicyError> {
        let owner = self.owner.upgrade().ok_or_else(unavailable)?;
        let current = owner.lock().map_err(|_| unavailable())?;
        if current.exhausted
            || current.incarnation != self.incarnation
            || current.selected.as_deref() != Some(self.configuration.as_ref())
        {
            return Err(changed());
        }
        Ok(())
    }

    /// Checks the selected provider/model before a real contributor uses it.
    pub fn revalidate_for_request(
        &self,
        provider_id: &str,
        model: &str,
        purpose: Option<ModelProviderRequestKind>,
    ) -> Result<(), ModelProviderPolicyError> {
        if self.configuration.provider_id != provider_id
            || self.configuration.model != model
            || self.configuration.purpose != purpose
        {
            return Err(changed());
        }
        self.revalidate()
    }

    /// A caller-supplied observation from another owner is not a replacement
    /// for the observation that the actual request builder retained.
    pub fn require_same_observation(&self, other: &Self) -> Result<(), ModelProviderPolicyError> {
        self.revalidate()?;
        if !Weak::ptr_eq(&self.owner, &other.owner)
            || self.incarnation != other.incarnation
            || self.configuration != other.configuration
        {
            return Err(changed());
        }
        Ok(())
    }
}
