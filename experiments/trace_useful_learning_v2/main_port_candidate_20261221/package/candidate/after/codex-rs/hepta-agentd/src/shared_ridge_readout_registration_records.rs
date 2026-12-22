//! Bounded historical registration/adoption records, never native capabilities.
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1 as Error;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct RegistrationRecordV1 {
    pub(super) namespace_digest: Digest32,
    pub(super) ledger_identity_digest: Digest32,
    pub(super) selector_trust_digest: Digest32,
    pub(super) artifact_trust_digest: Digest32,
    pub(super) artifact_storage_binding: Digest32,
}
impl RegistrationRecordV1 {
    pub(super) fn put(&self, bytes: &mut Vec<u8>) -> Result<(), Error> {
        for value in [
            self.namespace_digest,
            self.ledger_identity_digest,
            self.selector_trust_digest,
            self.artifact_trust_digest,
            self.artifact_storage_binding,
        ] {
            value.put(bytes)?;
        }
        Ok(())
    }
    pub(super) fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        let value = Self {
            namespace_digest: Digest32::get(input)?,
            ledger_identity_digest: Digest32::get(input)?,
            selector_trust_digest: Digest32::get(input)?,
            artifact_trust_digest: Digest32::get(input)?,
            artifact_storage_binding: Digest32::get(input)?,
        };
        if [
            value.namespace_digest,
            value.ledger_identity_digest,
            value.selector_trust_digest,
            value.artifact_trust_digest,
            value.artifact_storage_binding,
        ]
        .iter()
        .copied()
        .any(Digest32::is_zero)
        {
            return Err(Error::Binding("registered readout zero identity"));
        }
        Ok(value)
    }
    pub(super) fn initial_active_digest(
        &self,
        binding: &RidgeReadoutBindingV1,
    ) -> Result<Digest32, Error> {
        Ok(Digest32::of_parts(&[
            b"hepta.readout.registered-active.g2.v1",
            self.namespace_digest.as_array(),
            binding.digest()?.as_array(),
        ]))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct G3AdoptionRecordV1 {
    pub(super) operation_id: StableId,
    pub(super) namespace_digest: Digest32,
    pub(super) expected_active_digest: Digest32,
    pub(super) captured_epoch: u64,
    pub(super) captured_anchor: JournalAnchor,
    pub(super) selection: SignedArtifactSelectionV1,
}
impl G3AdoptionRecordV1 {
    pub(super) fn selection_digest(&self) -> Digest32 {
        let mut bytes = self.selection.signing_bytes();
        bytes.extend_from_slice(&self.selection.signature);
        Digest32::of_bytes(&bytes)
    }
    pub(super) fn active_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.readout.registered-active.g3.v1",
            self.namespace_digest.as_array(),
            self.selection_digest().as_array(),
            self.selection.support_digest.as_array(),
            self.selection.content_digest.as_array(),
        ])
    }
    pub(super) fn put(&self, bytes: &mut Vec<u8>) -> Result<(), Error> {
        if self.selection.artifact_kind != ArtifactKind::Parameters
            || self.selection.artifact_generation.get() != 3
        {
            return Err(Error::Binding(
                "registered readout selection kind/generation",
            ));
        }
        self.operation_id.put(bytes)?;
        self.namespace_digest.put(bytes)?;
        self.expected_active_digest.put(bytes)?;
        self.captured_epoch.put(bytes)?;
        self.captured_anchor.sequence.put(bytes)?;
        self.captured_anchor.checkpoint_digest.put(bytes)?;
        put_selection(&self.selection, bytes)?;
        Ok(())
    }
    pub(super) fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Ok(Self {
            operation_id: StableId::get(input)?,
            namespace_digest: Digest32::get(input)?,
            expected_active_digest: Digest32::get(input)?,
            captured_epoch: u64::get(input)?,
            captured_anchor: JournalAnchor {
                sequence: u64::get(input)?,
                checkpoint_digest: Digest32::get(input)?,
            },
            selection: get_selection(input)?,
        })
    }
}

// Parameters/g3 are implicit in this codec. The original signature is retained;
// this module has no signer and replay does not manufacture a current grant.
pub(super) fn put_selection(v: &SignedArtifactSelectionV1, bytes: &mut Vec<u8>) -> Result<(), Error> {
    v.selection_id.put(bytes)?;
    v.artifact_id.put(bytes)?;
    v.registry_id.put(bytes)?;
    v.withdrawal_scope_digest.put(bytes)?;
    v.registry_head_digest.put(bytes)?;
    v.current_witness_digest.put(bytes)?;
    v.current_trust_digest.put(bytes)?;
    v.predecessor_id.put(bytes)?;
    v.content_digest.put(bytes)?;
    v.objective_digest.put(bytes)?;
    v.support_digest.put(bytes)?;
    v.compatibility_digest.put(bytes)?;
    v.encoded_size_bytes.put(bytes)?;
    v.selector_id.put(bytes)?;
    v.selector_credential_digest.put(bytes)?;
    v.signing_key_digest.put(bytes)?;
    v.authority_epoch.put(bytes)?;
    v.issued_at.put(bytes)?;
    v.expires_at.put(bytes)?;
    bytes.extend_from_slice(&v.signature);
    Ok(())
}
fn get_selection(input: &mut Reader<'_>) -> Result<SignedArtifactSelectionV1, Error> {
    Ok(SignedArtifactSelectionV1 {
        selection_id: StableId::get(input)?,
        artifact_id: StableId::get(input)?,
        registry_id: StableId::get(input)?,
        withdrawal_scope_digest: Digest32::get(input)?,
        registry_head_digest: Digest32::get(input)?,
        current_witness_digest: Digest32::get(input)?,
        current_trust_digest: Digest32::get(input)?,
        artifact_kind: ArtifactKind::Parameters,
        artifact_generation: Generation::new(/*value*/ 3)
            .map_err(|_| Error::Binding("registered readout g3"))?,
        predecessor_id: Option::<StableId>::get(input)?,
        content_digest: Digest32::get(input)?,
        objective_digest: Digest32::get(input)?,
        support_digest: Digest32::get(input)?,
        compatibility_digest: Digest32::get(input)?,
        encoded_size_bytes: u64::get(input)?,
        selector_id: StableId::get(input)?,
        selector_credential_digest: Digest32::get(input)?,
        signing_key_digest: Digest32::get(input)?,
        authority_epoch: u64::get(input)?,
        issued_at: u64::get(input)?,
        expires_at: u64::get(input)?,
        signature: input
            .take(64)?
            .try_into()
            .map_err(|_| Error::Binding("registered readout selection signature"))?,
    })
}
