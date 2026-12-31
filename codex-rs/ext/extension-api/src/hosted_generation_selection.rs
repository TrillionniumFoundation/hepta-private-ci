//! Explicit generation selections of the original model-client configuration
//! writer. Digest equality alone does not create this capability. Readers keep
//! only weak owner observations and never select, refresh or renew a value.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use super::CurrentConfiguration;
use super::HostedModelConfigurationObservationV1;
use super::HostedModelConfigurationOwnerV1;
use super::HostedModelRequestEncodingV1;
use crate::ModelProviderPolicyError;
use crate::ModelProviderRequestKind;
use crate::ModelProviderSha256Digest;

/// Complete independently selected tokenizer metadata, never catalog metadata.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostedGenerationTokenizerIdentityV1 {
    pub provider_id: String,
    pub model: String,
    pub tokenizer_version: String,
    pub tokenizer_binary_sha256: ModelProviderSha256Digest,
    pub vocabulary_sha256: ModelProviderSha256Digest,
    pub normalization_policy_sha256: ModelProviderSha256Digest,
    pub identity_sha256: ModelProviderSha256Digest,
}

/// Explicit host configuration. The caller supplies every selected value and
/// original expiry; no provider-name lookup or default manifest is performed.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostedGenerationSelectionV1 {
    pub provider_id: String,
    pub model: String,
    pub purpose: ModelProviderRequestKind,
    pub encoding: HostedModelRequestEncodingV1,
    pub revision: String,
    pub manifest_sha256: ModelProviderSha256Digest,
    pub counting_profile_sha256: ModelProviderSha256Digest,
    pub model_profile_sha256: ModelProviderSha256Digest,
    pub tokenizer: HostedGenerationTokenizerIdentityV1,
    pub expires_unix_ms: u64,
}

#[derive(Debug, Default)]
pub(super) struct CurrentGenerationSelection {
    generation: u64,
    selected: Option<Arc<HostedGenerationSelectionV1>>,
    selected_unix_ms: u64,
    exhausted: bool,
}

/// No public constructor or deserializer can manufacture an owner's selection.
#[derive(Clone, Debug)]
pub struct HostedGenerationSelectionObservationV1 {
    owner: Weak<Mutex<CurrentConfiguration>>,
    generation: u64,
    selected: Arc<HostedGenerationSelectionV1>,
    selected_unix_ms: u64,
}

/// One readonly association with an actual request-builder observation. It does
/// not keep the model client alive or adopt a later configuration incarnation.
#[derive(Clone, Debug)]
pub struct HostedGenerationConfigurationObservationV1 {
    selection: HostedGenerationSelectionObservationV1,
    configuration: HostedModelConfigurationObservationV1,
}

fn unavailable() -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "hosted_generation_selection_unavailable",
        "the original explicit generation selection is absent, changed or retired",
    )
}

fn now_ms() -> Result<u64, ModelProviderPolicyError> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .ok()
        .and_then(|value| u64::try_from(value.as_millis()).ok())
        .ok_or_else(unavailable)
}

fn bounded_text(value: &str, maximum: usize) -> bool {
    !value.is_empty()
        && value.len() <= maximum
        && !value.bytes().any(|value| value.is_ascii_control())
}

impl HostedGenerationSelectionV1 {
    fn validate(&self, now: u64) -> Result<(), ModelProviderPolicyError> {
        if !bounded_text(&self.provider_id, 256)
            || !bounded_text(&self.model, 512)
            || !bounded_text(&self.tokenizer.tokenizer_version, 512)
            || self.tokenizer.provider_id != self.provider_id
            || self.tokenizer.model != self.model
            || self.revision.len() != 40
            || !self
                .revision
                .bytes()
                .all(|value| value.is_ascii_digit() || (b'a'..=b'f').contains(&value))
            || self.revision.bytes().all(|value| value == b'0')
            || self.expires_unix_ms <= now
        {
            return Err(unavailable());
        }
        for digest in [
            &self.manifest_sha256,
            &self.counting_profile_sha256,
            &self.model_profile_sha256,
            &self.tokenizer.tokenizer_binary_sha256,
            &self.tokenizer.vocabulary_sha256,
            &self.tokenizer.normalization_policy_sha256,
            &self.tokenizer.identity_sha256,
        ] {
            if digest.as_str().bytes().all(|value| value == b'0') {
                return Err(unavailable());
            }
        }
        Ok(())
    }
}

impl HostedModelConfigurationOwnerV1 {
    /// Explicit writer operation, separate from observe() and all currentness
    /// callbacks. Even reselecting equal fields retires the previous generation.
    pub fn select_generation(
        &self,
        selection: HostedGenerationSelectionV1,
    ) -> Result<HostedGenerationSelectionObservationV1, ModelProviderPolicyError> {
        let mut current = self.current.lock().map_err(|_| unavailable())?;
        let now = now_ms()?;
        selection.validate(now)?;
        if current.exhausted || current.generation_selection.exhausted {
            return Err(unavailable());
        }
        let selected = &mut current.generation_selection;
        let Some(generation) = selected.generation.checked_add(1) else {
            selected.selected = None;
            selected.exhausted = true;
            return Err(unavailable());
        };
        selected.generation = generation;
        selected.selected = Some(Arc::new(selection));
        selected.selected_unix_ms = now;
        Ok(HostedGenerationSelectionObservationV1 {
            owner: Arc::downgrade(&self.current),
            generation,
            selected: Arc::clone(selected.selected.as_ref().ok_or_else(unavailable)?),
            selected_unix_ms: now,
        })
    }

    /// Read the already selected value; absence is not repaired by this method.
    pub fn generation_selection(
        &self,
    ) -> Result<HostedGenerationSelectionObservationV1, ModelProviderPolicyError> {
        let current = self.current.lock().map_err(|_| unavailable())?;
        let now = now_ms()?;
        let selected = &current.generation_selection;
        let observed = HostedGenerationSelectionObservationV1 {
            owner: Arc::downgrade(&self.current),
            generation: selected.generation,
            selected: Arc::clone(selected.selected.as_ref().ok_or_else(unavailable)?),
            selected_unix_ms: selected.selected_unix_ms,
        };
        observed.require_locked(&current, now)?;
        Ok(observed)
    }

    /// Explicit retirement never resets the counter or preserves an old token.
    pub fn retire_generation_selection(&self) -> Result<(), ModelProviderPolicyError> {
        let mut current = self.current.lock().map_err(|_| unavailable())?;
        let selected = &mut current.generation_selection;
        selected.selected = None;
        let Some(generation) = selected.generation.checked_add(1) else {
            selected.exhausted = true;
            return Err(unavailable());
        };
        selected.generation = generation;
        if selected.exhausted {
            return Err(unavailable());
        }
        Ok(())
    }
}

impl HostedGenerationSelectionObservationV1 {
    pub fn selection(&self) -> &HostedGenerationSelectionV1 {
        &self.selected
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn selected_unix_ms(&self) -> u64 {
        self.selected_unix_ms
    }

    fn require_locked(
        &self,
        current: &CurrentConfiguration,
        now: u64,
    ) -> Result<(), ModelProviderPolicyError> {
        let original = &current.generation_selection;
        if current.exhausted
            || original.exhausted
            || original.generation != self.generation
            || original.selected_unix_ms != self.selected_unix_ms
            || now < self.selected_unix_ms
            || original
                .selected
                .as_ref()
                .is_none_or(|value| !Arc::ptr_eq(value, &self.selected))
        {
            return Err(unavailable());
        }
        self.selected.validate(now)
    }

    pub fn revalidate(&self) -> Result<(), ModelProviderPolicyError> {
        let owner = self.owner.upgrade().ok_or_else(unavailable)?;
        let current = owner.lock().map_err(|_| unavailable())?;
        self.require_locked(&current, now_ms()?)
    }

    pub fn require_same_selection(&self, other: &Self) -> Result<(), ModelProviderPolicyError> {
        if !Weak::ptr_eq(&self.owner, &other.owner)
            || self.generation != other.generation
            || !Arc::ptr_eq(&self.selected, &other.selected)
            || self.selected_unix_ms != other.selected_unix_ms
        {
            return Err(unavailable());
        }
        self.revalidate()
    }

    /// Bind the actual request observation under the same original owner's
    /// mutex. There is no selection write, refresh or borrowed-owner fallback.
    pub fn bind_configuration(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
    ) -> Result<HostedGenerationConfigurationObservationV1, ModelProviderPolicyError> {
        if !Weak::ptr_eq(&self.owner, &configuration.owner) {
            return Err(unavailable());
        }
        let owner = self.owner.upgrade().ok_or_else(unavailable)?;
        let current = owner.lock().map_err(|_| unavailable())?;
        self.require_locked(&current, now_ms()?)?;
        let actual = configuration.configuration.as_ref();
        if current.incarnation != configuration.incarnation
            || current.selected.as_deref() != Some(actual)
            || actual.provider_id != self.selected.provider_id
            || actual.model != self.selected.model
            || actual.purpose != Some(self.selected.purpose)
            || actual.encoding != self.selected.encoding
        {
            return Err(unavailable());
        }
        Ok(HostedGenerationConfigurationObservationV1 {
            selection: self.clone(),
            configuration: configuration.clone(),
        })
    }
}

impl HostedGenerationConfigurationObservationV1 {
    pub fn selection(&self) -> &HostedGenerationSelectionObservationV1 {
        &self.selection
    }
    pub fn configuration(&self) -> &HostedModelConfigurationObservationV1 {
        &self.configuration
    }
    pub fn revalidate(&self) -> Result<(), ModelProviderPolicyError> {
        self.selection
            .bind_configuration(&self.configuration)
            .map(|_| ())
    }
}
