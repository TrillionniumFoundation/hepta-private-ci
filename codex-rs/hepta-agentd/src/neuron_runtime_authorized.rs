//! Explicit host-installed signed admission. Ordinary Current owners retain
//! their existing host-managed prepare/commit lifecycle.

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::InferenceControlModelPort;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::NduSnapshotRefV1;
use codex_hepta_types::StableId;

use super::AgentdNeuronOwner;
use crate::neuron_ndu_read::NduReadVerifierV1;
use crate::neuron_ndu_read::SignedNduSnapshotReadV1;

pub(super) struct NeuronAuthorizationV1 {
    final_use: FinalUseAuthority,
    neuron_owner_id: StableId,
    ndu_read_verifier: NduReadVerifierV1,
}

/// The kernel-authority issuer signs this exact complete binding after
/// independently verifying the NDU owner and selected immutable snapshot.
pub fn neuron_ndu_final_use_binding_v1(
    neuron_owner_id: &StableId,
    input: &NeuronTickInputV1,
    snapshot: &NduSnapshotRefV1,
    authenticated_read_receipt_digest: Digest32,
) -> Result<FinalUseBinding, NeuronRuntimeError> {
    codex_hepta_neuron::neuron_tick_final_use_binding_v1(
        neuron_owner_id,
        input,
        snapshot,
        authenticated_read_receipt_digest,
    )
}

impl<W, P> AgentdNeuronOwner<W, P>
where
    W: AnchorWitnessStore,
    P: NeuronInferenceControlPort,
{
    /// Install independent issuer trust, durable nonce state, protected time
    /// and a live NDU verifier supplied by the embedding host. This constructor
    /// does not activate daemon startup or provide CNS publication authority.
    /// The installed profile cannot use the unsigned prepare/commit entries.
    pub fn new_authorized(
        runtime: NeuronRuntime<W>,
        inference_control: P,
        neuron_owner_id: StableId,
        final_use: FinalUseAuthority,
        ndu_read_verifier: NduReadVerifierV1,
    ) -> Self {
        Self {
            runtime,
            inference_control,
            authorization: Some(NeuronAuthorizationV1 {
                final_use,
                neuron_owner_id,
                ndu_read_verifier,
            }),
        }
    }

    /// Verify the complete original binding before the current typed model
    /// adapter. A successful durable claim is never refunded after a stale
    /// second read or a refused effect entry. Control-required authorities
    /// continue to reject a legacy grant without a Control envelope.
    pub fn tick_bound(
        &mut self,
        input: NeuronTickInputV1,
        signed_read: &SignedNduSnapshotReadV1,
        signed_grant: &SignedFinalUseGrant,
    ) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
        let authorization = self
            .authorization
            .as_ref()
            .ok_or(NeuronRuntimeError::InvalidInput)?;
        let read_verifier = &authorization.ndu_read_verifier;
        let authenticated_read_receipt_digest = read_verifier
            .verify(signed_read)
            .map_err(|_| NeuronRuntimeError::InvalidInput)?;
        let snapshot = &signed_read.snapshot;
        let authority = &authorization.final_use;
        let owner_id = &authorization.neuron_owner_id;
        if signed_grant.grant.authority_epoch != snapshot.revocation_epoch {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        let binding = neuron_ndu_final_use_binding_v1(
            owner_id,
            &input,
            snapshot,
            authenticated_read_receipt_digest,
        )?;
        if signed_grant.grant.binding != binding {
            return Err(NeuronRuntimeError::InvalidInput);
        }
        let mut model = InferenceControlModelPort::new(&mut self.inference_control);
        self.runtime.tick_with_ndu_snapshot(
            &mut model,
            input,
            snapshot,
            authenticated_read_receipt_digest,
            owner_id,
            authority,
            signed_grant,
            || {
                read_verifier
                    .verify(signed_read)
                    .map_err(|_| NeuronRuntimeError::InvalidInput)
            },
        )
    }
}
