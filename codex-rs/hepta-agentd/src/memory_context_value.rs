//! Read-only selected calibration artifact and original CURRENT authorities.
//! This owner produces bounded Context values; it has no artifact writer,
//! signer, default candidate, fallback value or activation-by-metadata path.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::CurrentCognitiveRegistry;
use super::CurrentCognitiveSelectionTrust;

#[path = "memory_context_value_calibration.rs"]
mod calibration;
pub use calibration::MemoryContextValueCalibrationPinV1;
pub use calibration::MemoryContextValueCalibrationRowV1;
pub use calibration::MemoryContextValueCalibrationV1;
pub use calibration::encode_memory_context_value_calibration_v1;
pub use calibration::memory_context_value_semantics_v1;

struct CurrentValueSelection {
    selection: VerifiedSelfEvolutionSelectionV1,
    current: Weak<dyn CurrentCognitiveSelectionTrust>,
}

impl CurrentValueSelection {
    fn require_current(&self) -> Result<(), String> {
        let owner = self
            .current
            .upgrade()
            .ok_or("the original calibration selection authority retired")?;
        let trust = owner.current()?;
        let now = codex_hepta_intelligence_eval::SelfEvolutionSelectionClockV1::from_system_time(
            std::time::SystemTime::now(),
        )
        .map_err(|error| error.to_string())?;
        self.selection
            .revalidate_current(trust.verifier(), now.evidence_unix_micros())
            .map_err(|error| error.to_string())
    }
}

/// A host explicitly installs this selected artifact alongside its actual model.
/// Keeping an observation does not keep this owner or either authority alive.
pub struct PinnedMemoryContextValueOwnerV1 {
    owner: AgentId,
    body_generation: u64,
    pin: MemoryContextValueCalibrationPinV1,
    calibration: MemoryContextValueCalibrationV1,
    current: Weak<dyn CurrentCognitiveRegistry>,
    selection: CurrentValueSelection,
    cache: Mutex<Option<RevalidatingCandidate>>,
}

/// The original candidate remains absent on CURRENT/selection errors or panic.
/// A later cached view cannot revive a failed owner; explicit reload is required.
fn with_value_candidate<T>(
    cache: &Mutex<Option<RevalidatingCandidate>>,
    current: impl FnOnce() -> Result<VerifiedCurrentRegistryViewV1, String>,
    consume: impl FnOnce() -> Result<T, String>,
) -> Result<T, String> {
    let mut slot = cache
        .lock()
        .map_err(|_| "calibration cache poisoned".to_string())?;
    let mut candidate = slot
        .take()
        .ok_or("calibration unavailable; explicit reload required")?;
    let result = candidate
        .with_current(current()?, |_| consume())
        .map_err(|error| error.to_string())??;
    *slot = Some(candidate);
    Ok(result)
}

impl PinnedMemoryContextValueOwnerV1 {
    /// The original independently verified selector must admit this calibration
    /// artifact itself, not just its raw Bellman model. The retained current
    /// authorities must outlive their weak references; this never installs them.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated_for_config(
        config: &crate::AgentdConfig,
        snapshot: File,
        payload: File,
        selected: PinnedCandidateSpec,
        pin: MemoryContextValueCalibrationPinV1,
        current: &Arc<dyn CurrentCognitiveRegistry>,
        selection: VerifiedSelfEvolutionSelectionV1,
        selection_trust: &Arc<dyn CurrentCognitiveSelectionTrust>,
    ) -> Result<Arc<Self>, String> {
        let receipt = selection.receipt();
        let manifest = &selected.manifest;
        if config.identity().spawn_generation == 0
            || manifest.kind != ArtifactKind::Parameters
            || manifest.content_digest != pin.payload_digest
            || manifest.objective_digest != pin.model_pin.objective_digest
            || manifest.support_digest != pin.calibration_dataset_digest
            || manifest.generation != pin.generation
            || manifest.compatibility_digest != memory_context_value_semantics_v1()
            || manifest.artifact_id != receipt.candidate_id
            || manifest.generation != receipt.candidate_generation
            || manifest.content_digest != receipt.candidate_artifact_digest
            || manifest.objective_digest != receipt.objective_digest
            || manifest.support_digest != receipt.dataset_digest
        {
            return Err(
                "calibration differs from the explicit host pin or independent selection"
                    .to_string(),
            );
        }
        let authority = CurrentValueSelection {
            selection,
            current: Arc::downgrade(selection_trust),
        };
        authority.require_current()?;
        let candidate = load_pinned_candidate(snapshot, payload, selected)
            .map_err(|error| error.to_string())?;
        let calibration = MemoryContextValueCalibrationV1::decode(candidate.bytes(), &pin)?;
        if calibration.artifact_id != candidate.spec().manifest.artifact_id {
            return Err(
                "calibration identity differs from the selected registry artifact".to_string(),
            );
        }
        let value = Arc::new(Self {
            owner: config.identity().agent_id.clone(),
            body_generation: config.identity().spawn_generation,
            pin,
            calibration,
            current: Arc::downgrade(current),
            selection: authority,
            cache: Mutex::new(Some(RevalidatingCandidate::new(candidate))),
        });
        value.revalidate()?;
        Ok(value)
    }

    /// The native loader uses the existing microsecond selection clock. This
    /// projects its original bound only; it never checks a fabricated future now.
    pub(crate) fn selection_deadline_unix_micros(&self) -> u64 {
        self.selection.selection.validity_deadline()
    }

    #[must_use]
    pub fn pin(&self) -> &MemoryContextValueCalibrationPinV1 {
        &self.pin
    }

    pub(crate) fn require_identity(&self, owner: &AgentId, generation: u64) -> Result<(), String> {
        if owner != &self.owner || generation != self.body_generation {
            return Err("calibration belongs to another original Agentd generation".to_string());
        }
        Ok(())
    }

    fn with_current<T>(&self, consume: impl FnOnce() -> Result<T, String>) -> Result<T, String> {
        with_value_candidate(
            &self.cache,
            || {
                self.current
                    .upgrade()
                    .ok_or("the original calibration registry reader retired")?
                    .current()
            },
            || {
                self.selection.require_current()?;
                let result = consume()?;
                self.selection.require_current()?;
                Ok(result)
            },
        )
    }

    pub(crate) fn revalidate(&self) -> Result<(), String> {
        self.with_current(|| Ok(()))
    }

    pub(crate) fn observe_values(
        &self,
        owner: &AgentId,
        generation: u64,
        task: Digest32,
        model_pin: &TabularPayloadPinV1,
        predictions: &[TabularOperatorPredictionV1],
    ) -> Result<Vec<FixedQ32>, String> {
        self.require_identity(owner, generation)?;
        if task != self.pin.task_digest || model_pin != &self.pin.model_pin {
            return Err(
                "calibration names another signed task or complete original model pin".to_string(),
            );
        }
        // Unsupported input rejects the whole request without a partial/default
        // vector. It does not itself revoke an otherwise current artifact.
        self.with_current(|| Ok(self.calibration.values(predictions)))?
    }
}

#[cfg(test)]
#[path = "memory_context_value_tests.rs"]
mod tests;
