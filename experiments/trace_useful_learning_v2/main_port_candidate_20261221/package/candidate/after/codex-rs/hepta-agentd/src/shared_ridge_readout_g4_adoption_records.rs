//! Additional generation-four history; the original generation-three codec is unchanged.
use super::RidgeReadoutErrorV1 as Error;
use super::registration_records::put_selection;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct G4AdoptionRecordV1 {
    pub(super) operation_id: StableId,
    pub(super) namespace_digest: Digest32,
    pub(super) expected_active_digest: Digest32,
    pub(super) captured_epoch: u64,
    pub(super) captured_anchor: JournalAnchor,
    pub(super) selection: SignedArtifactSelectionV1,
}
impl G4AdoptionRecordV1 {
    pub(super) fn selection_digest(&self) -> Digest32 {
        let mut bytes = self.selection.signing_bytes();
        bytes.extend_from_slice(&self.selection.signature);
        Digest32::of_bytes(&bytes)
    }
    pub(super) fn active_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.readout.registered-active.g4.v1",
            self.namespace_digest.as_array(),
            self.selection_digest().as_array(),
            self.selection.support_digest.as_array(),
            self.selection.content_digest.as_array(),
        ])
    }
    pub(super) fn put(&self, bytes: &mut Vec<u8>) -> Result<(), Error> {
        if self.selection.artifact_kind != ArtifactKind::Parameters
            || self.selection.artifact_generation.get() != 4
        {
            return Err(Error::Binding("registered g4 selection kind/generation"));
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
        let operation_id = StableId::get(input)?;
        let namespace_digest = Digest32::get(input)?;
        let expected_active_digest = Digest32::get(input)?;
        let captured_epoch = u64::get(input)?;
        let captured_anchor = JournalAnchor {
            sequence: u64::get(input)?,
            checkpoint_digest: Digest32::get(input)?,
        };
        // A distinct tag fixes Parameters/g4. Never reinterpret a g3 record.
        let selection = SignedArtifactSelectionV1 {
            selection_id: StableId::get(input)?,
            artifact_id: StableId::get(input)?,
            registry_id: StableId::get(input)?,
            withdrawal_scope_digest: Digest32::get(input)?,
            registry_head_digest: Digest32::get(input)?,
            current_witness_digest: Digest32::get(input)?,
            current_trust_digest: Digest32::get(input)?,
            artifact_kind: ArtifactKind::Parameters,
            artifact_generation: Generation::new(4)
                .map_err(|_| Error::Binding("registered readout g4"))?,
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
            signature: input.take(64)?.try_into()
                .map_err(|_| Error::Binding("registered g4 selection signature"))?,
        };
        Ok(Self { operation_id, namespace_digest, expected_active_digest,
            captured_epoch, captured_anchor, selection })
    }
}
