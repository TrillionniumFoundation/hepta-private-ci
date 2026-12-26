//! Opt-in original NDU snapshot admission over the current Neuron lifecycle.
//! No default feature, issuer, clock, frontier, or model callback is supplied.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use codex_hepta_types::NduSnapshotRefV1;
use codex_hepta_types::StableId;

use super::NeuronRuntime;
use crate::AnchorWitnessStore;
use crate::InferenceControlModelPort;
use crate::NeuronRuntimeError;
use crate::NeuronRuntimeOutputV1;
use crate::NeuronTickInputV1;

/// Canonical issuer binding shared by the Agentd verifier and the physical
/// neuron runtime. A caller-supplied binding is never accepted in place of
/// recomputing it from the exact request and selected NDU snapshot.
pub fn neuron_tick_final_use_binding_v1(
    neuron_owner_id: &StableId,
    input: &NeuronTickInputV1,
    snapshot: &NduSnapshotRefV1,
    authenticated_read_receipt_digest: Digest32,
) -> Result<FinalUseBinding, NeuronRuntimeError> {
    if snapshot.scope_id != input.subject_id
        || snapshot.snapshot_digest != input.ndu_snapshot_digest
        || authenticated_read_receipt_digest.is_zero()
    {
        return Err(NeuronRuntimeError::InvalidInput);
    }
    let tick_digest = input.semantic_digest()?;
    let snapshot_ref_digest = snapshot
        .semantic_digest()
        .map_err(|_| NeuronRuntimeError::InvalidInput)?;
    let mut payload = b"hepta.agentd.neuron-final-use.v1".to_vec();
    payload.extend_from_slice(tick_digest.as_array());
    payload.extend_from_slice(snapshot_ref_digest.as_array());
    payload.extend_from_slice(authenticated_read_receipt_digest.as_array());
    let owner = neuron_owner_id.as_str().as_bytes();
    payload.extend_from_slice(&(owner.len() as u64).to_be_bytes());
    payload.extend_from_slice(owner);
    Ok(FinalUseBinding {
        subject_id: input.subject_id.to_string(),
        destination_id: neuron_owner_id.to_string(),
        request_sha256: *tick_digest.as_array(),
        scope_sha256: *snapshot_ref_digest.as_array(),
        payload_sha256: *Digest32::of_bytes(&payload).as_array(),
    })
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Opt-in signed snapshot admission through the current inference-control
    /// receipt adapter. The embedding host still supplies issuer trust, protected
    /// time, revocation state and an independently verified NDU/Control frontier.
    /// This commits the local Neuron journal/witness; it does not publish a CNS
    /// route or replace the independent Control B/effect/C coordinator.
    #[allow(clippy::too_many_arguments)]
    pub fn tick_with_ndu_snapshot(
        &mut self,
        model: &mut InferenceControlModelPort<'_, impl crate::NeuronInferenceControlPort>,
        input: NeuronTickInputV1,
        snapshot: &NduSnapshotRefV1,
        admitted_read_receipt_digest: Digest32,
        neuron_owner_id: &StableId,
        authority: &FinalUseAuthority,
        signed_grant: &SignedFinalUseGrant,
        verify_live_ndu_read: impl FnOnce() -> Result<Digest32, NeuronRuntimeError>,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        if signed_grant.grant.authority_epoch != snapshot.revocation_epoch {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        let tick_digest = input.semantic_digest()?;
        crate::bind_ndu_snapshot_stage_v1(
            &input.subject_id,
            self.config.generation,
            input.ndu_snapshot_digest,
            tick_digest,
            snapshot,
            admitted_read_receipt_digest,
        )
        .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        let binding = neuron_tick_final_use_binding_v1(
            neuron_owner_id,
            &input,
            snapshot,
            admitted_read_receipt_digest,
        )?;
        let token = FinalUseAuthority::claim(authority, signed_grant, &binding)
            .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        // A durable nonce claim may outlive the protected NDU read. Consume
        // the grant, but fail closed before any model effect if the receipt
        // expires, Control changes generation/fence, or the witness vanishes.
        // The verifier must be owned by the independent NDU/Control boundary.
        if verify_live_ndu_read()? != admitted_read_receipt_digest {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        authority
            .with_verified_effect(token, &binding, || self.apply_tick(model, input))
            .map_err(|_| NeuronRuntimeError::InvalidInput)?
    }
}
