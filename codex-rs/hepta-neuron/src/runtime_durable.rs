//! Durable business-tick fencing around the existing prepared runtime.
//!
//! The independently owned effect journal is not a grant. Product callers
//! must retain its exact owner path and use this entry for every tick in this
//! scope/generation. Existing non-durable entry points do not acquire this
//! cross-restart guarantee.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::NduSnapshotRefV1;
use codex_hepta_types::StableId;

use super::AnchorWitnessStore;
use super::InferenceControlModelPort;
use super::NeuronRuntime;
use super::NeuronRuntimeError;
use super::NeuronRuntimeOutputV1;
use super::NeuronTickInputV1;
use super::neuron_tick_final_use_binding_v1;
use crate::DurableNeuronEffectIntentV1;
use crate::JournalScope;

/// The exact request and externally issued authority for one durable tick.
/// Constructing this tuple grants no authority; every field is checked against
/// the current runtime, signed grant and independent live NDU verifier.
pub struct NeuronDurableTickAdmissionV1<'a> {
    pub input: NeuronTickInputV1,
    pub snapshot: &'a NduSnapshotRefV1,
    pub admitted_read_receipt_digest: Digest32,
    pub neuron_owner_id: &'a StableId,
    pub authority: &'a FinalUseAuthority,
    pub signed_grant: &'a SignedFinalUseGrant,
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// The generation of this runtime's actual owned journal configuration.
    pub fn generation(&self) -> Generation {
        self.config.generation
    }

    /// The scope read from the actual journal, not caller admission metadata.
    pub fn journal_scope(&self) -> JournalScope {
        self.journal.scope()
    }

    /// Execute an exact signed tick with a separately durable Prepare/Resolve.
    ///
    /// The host must own and bind the effect journal's private pathname before
    /// calling. Its live verifier must recheck the independent Control/NDU
    /// frontier; the publication callback must perform the existing Control CAS
    /// for this tick, predecessor and committed checkpoint. Neither callback
    /// may manufacture trust from these input digests.
    ///
    /// Every failure after Prepare leaves the tick unresolved. A new grant
    /// cannot replay it, including after reopening the same effect journal.
    /// This method never resolves recovered uncertainty or retries the model.
    /// Mandatory-control authorities retain their rejection of grant-only
    /// claims; there is no unsigned or arbitrary model callback fallback.
    pub fn tick_with_durable_ndu_snapshot(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        effect_intent: &mut DurableNeuronEffectIntentV1,
        admission: NeuronDurableTickAdmissionV1<'_>,
        mut verify_live_ndu_read: impl FnMut() -> Result<Digest32, NeuronRuntimeError>,
        publish_control_checkpoint: impl FnOnce(
            Digest32,
            Digest32,
            Digest32,
        ) -> Result<(), NeuronRuntimeError>,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let NeuronDurableTickAdmissionV1 {
            input,
            snapshot,
            admitted_read_receipt_digest,
            neuron_owner_id,
            authority,
            signed_grant,
        } = admission;
        if signed_grant.grant.authority_epoch != snapshot.revocation_epoch {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        let tick_digest = input.semantic_digest()?;
        let previous_checkpoint = input.checkpoint_digest;
        crate::bind_ndu_snapshot_stage_v1(
            &input.subject_id,
            self.config.generation,
            input.ndu_snapshot_digest,
            tick_digest,
            snapshot,
            admitted_read_receipt_digest,
        )
        .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        #[cfg(unix)]
        effect_intent
            .verify_bound_owner_path()
            .map_err(|_| NeuronRuntimeError::PendingReconciliation)?;
        if !effect_intent.matches_tick_scope(
            &input.subject_id,
            input.objective_digest,
            self.config.generation,
        ) || effect_intent.can_prepare(tick_digest).is_err()
        {
            return Err(NeuronRuntimeError::PendingReconciliation);
        }
        // Preserve all current sequence, clock, scope, capacity and witness
        // checks before consuming a nonce or writing the independent WAL.
        self.preflight(&input)?;
        let binding = neuron_tick_final_use_binding_v1(
            neuron_owner_id,
            &input,
            snapshot,
            admitted_read_receipt_digest,
        )?;
        let token = FinalUseAuthority::claim(authority, signed_grant, &binding)
            .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        if verify_live_ndu_read()? != admitted_read_receipt_digest {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        FinalUseAuthority::with_verified_effect(authority, token, &binding, || {
            effect_intent
                .prepare(tick_digest, previous_checkpoint)
                .map_err(|_| NeuronRuntimeError::PendingReconciliation)?;
            if verify_live_ndu_read()? != admitted_read_receipt_digest {
                return Err(NeuronRuntimeError::NduStaleAfterEffect);
            }
            let prepared = self.prepare_with_inference_control(model, input)?;
            // Preparation performed the model work but did not publish it.
            // A stale read drops the private token and retains the durable
            // unresolved intent instead of calling the model again.
            if verify_live_ndu_read()? != admitted_read_receipt_digest {
                return Err(NeuronRuntimeError::NduStaleAfterEffect);
            }
            let outcome = self.commit_prepared(prepared)?;
            if verify_live_ndu_read()? != admitted_read_receipt_digest {
                return Err(NeuronRuntimeError::NduStaleAfterEffect);
            }
            publish_control_checkpoint(
                tick_digest,
                previous_checkpoint,
                outcome.tick.checkpoint_after,
            )?;
            effect_intent
                .resolve(tick_digest, outcome.tick.checkpoint_after)
                .map_err(|_| NeuronRuntimeError::PendingReconciliation)?;
            Ok(outcome)
        })
        .map_err(|_| NeuronRuntimeError::InvalidInput)?
    }
}
