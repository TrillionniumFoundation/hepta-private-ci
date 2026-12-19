//! Uncalibrated observations on a distinct journal owner.
//!
//! Calibrated runtimes keep their existing V2 binding and prepared-tick path.
//! This owner never constructs a calibrated signal or canonical checkpoint.

use std::fs::File;

use codex_hepta_types::Digest32;

use super::NeuronRuntime;
use crate::JournalAnchor;
use crate::JournalError;
use crate::JournalScope;
use crate::SparseConfig;
use crate::SparseJournal;
use crate::runtime_shadow_types::NeuronShadowConfigV1;
use crate::runtime_shadow_types::NeuronShadowOutputV1;
use crate::runtime_types::*;

#[path = "runtime_shadow_output.rs"]
mod output;
#[path = "runtime_shadow_tick.rs"]
mod tick;

#[derive(Clone)]
struct PendingShadowWitness {
    input_digest: Digest32,
    expected: Option<JournalAnchor>,
    next: JournalAnchor,
    output: NeuronShadowOutputV1,
}

/// A private journal/witness owner whose output always abstains and denies effects.
/// It has no calibrated publication or V2 export conversion.
pub struct NeuronShadowRuntimeV1<W: AnchorWitnessStore> {
    config: NeuronShadowConfigV1,
    journal: SparseJournal,
    witness: W,
    pending: Option<PendingShadowWitness>,
}

impl<W: AnchorWitnessStore> NeuronShadowRuntimeV1<W> {
    #[cfg(test)]
    pub(super) fn snapshot_journal_bytes(&mut self) -> std::io::Result<Vec<u8>> {
        self.journal.snapshot_bytes()
    }

    pub fn bootstrap_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronShadowConfigV1,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        if file.metadata().map_err(JournalError::from)?.len() != 0 {
            return Err(NeuronRuntimeError::BootstrapRequiresEmptyJournal);
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let journal = SparseJournal::open(file, native, scope, max_records)?;
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
        })
    }

    /// The host authenticates the source/profile namespace and supplies an
    /// independently retained anchor before this journal is opened.
    pub fn recover_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronShadowConfigV1,
        anchor: JournalAnchor,
        mut witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        config.validate_native(&native)?;
        if witness.current()? != Some(anchor) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let journal = SparseJournal::open_anchored(file, native, scope, max_records, anchor)?;
        let recovered = journal
            .current()?
            .map(|checkpoint| JournalAnchor {
                sequence: checkpoint.sequence(),
                checkpoint_digest: checkpoint.digest(),
            })
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if recovered.sequence < anchor.sequence {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        if recovered != anchor {
            witness.compare_and_swap(Some(anchor), recovered)?;
        }
        Ok(Self {
            config,
            journal,
            witness,
            pending: None,
        })
    }

    pub fn model_request(
        &self,
        input: &NeuronTickInputV1,
    ) -> Result<NeuronModelRequestV1, NeuronRuntimeError> {
        let input_digest = input.semantic_digest()?;
        if input.feature_vector_q24.len() != self.config.input_feature_dimension {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        Ok(NeuronModelRequestV1 {
            request_id: input.tick_id.clone(),
            config_id: self.config.config_id.clone(),
            generation: self.config.generation,
            model_id: self.config.model_id.clone(),
            encoder_digest: self.config.encoder_digest,
            head_digest: self.config.head_digest,
            weights_digest: self.config.weights_digest,
            input_digest,
            feature_vector_q24: input.feature_vector_q24.clone(),
            expected_output_width: self.config.state_width,
        })
    }

    pub fn current_anchor(&self) -> Result<Option<JournalAnchor>, NeuronRuntimeError> {
        Ok(self.journal.current()?.map(|checkpoint| JournalAnchor {
            sequence: checkpoint.sequence(),
            checkpoint_digest: checkpoint.digest(),
        }))
    }

    pub fn shadow_profile(&self) -> Result<&NeuronShadowConfigV1, NeuronRuntimeError> {
        Ok(&self.config)
    }

    /// An uncalibrated owner cannot execute the calibrated tick API.
    pub fn tick(
        &mut self,
        _model: &mut impl NeuronModelPort,
        _input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        Err(NeuronRuntimeError::InvalidCalibration)
    }
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    pub fn bootstrap_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronShadowConfigV1,
        witness: W,
    ) -> Result<NeuronShadowRuntimeV1<W>, NeuronRuntimeError> {
        NeuronShadowRuntimeV1::bootstrap_shadow(file, native, scope, max_records, config, witness)
    }

    pub fn recover_shadow(
        file: File,
        native: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        config: NeuronShadowConfigV1,
        anchor: JournalAnchor,
        witness: W,
    ) -> Result<NeuronShadowRuntimeV1<W>, NeuronRuntimeError> {
        NeuronShadowRuntimeV1::recover_shadow(
            file,
            native,
            scope,
            max_records,
            config,
            anchor,
            witness,
        )
    }

    /// Existing calibrated owners cannot be relabelled as shadow owners.
    pub fn tick_shadow(
        &mut self,
        _model: &mut impl NeuronModelPort,
        _input: NeuronTickInputV1,
    ) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
        Err(NeuronRuntimeError::InvalidConfig)
    }
}
