//! Read-only preference selection and binding for the original owner.
//! Final-use token claim and entry remain in the registered owner.rs consumer.
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_types::Digest32;

use super::NduAuthenticatedOwnerV1;
use super::NduOwnerError;
use super::owner_scope_digest;
use crate::NduProjectionArtifactKindV2;
use crate::NduProjectionKindV1;
use crate::preference_artifact::NduPreferenceAdoptionErrorV1 as E;
use crate::preference_artifact::NduPreferenceIntentV1;

impl NduAuthenticatedOwnerV1 {
    pub(crate) fn preference_owner_scope(
        &self,
        intent: &NduPreferenceIntentV1,
    ) -> Result<Digest32, E> {
        if self.context.principal_id.as_str().len() > 256
            || self.context.owner_id.as_str().len() > 256
        {
            return Err(E::Binding("owner id bound"));
        }
        let original = owner_scope_digest(
            &self.context,
            self.production_policy_digest,
            intent.payload.objective_digest,
            intent.payload.subject_digest,
            /*mutation_tag*/ 3,
        );
        Ok(Digest32::of_parts(&[
            b"hepta.ndu.preference-owner.v1\0",
            original.as_array(),
        ]))
    }

    pub(crate) fn selected_preference_entry(
        &self,
        intent: &NduPreferenceIntentV1,
    ) -> Result<Digest32, E> {
        let artifact = &intent.artifact;
        artifact.validate().map_err(E::Read)?;
        let bytes = intent.payload.canonical_bytes()?;
        if intent.identity.is_zero()
            || artifact.projection_kind() != NduProjectionArtifactKindV2::Preference
            || artifact.schema_revision() != 1
            || artifact.policy_digest() != self.production_policy_digest
            || artifact.size_bytes() != bytes.len() as u64
            || artifact.projection_digest() != Digest32::of_bytes(&bytes)
        {
            return Err(E::Binding("artifact kind/schema/policy/content"));
        }
        let p = &intent.payload;
        let selected = self
            .store
            .selected_projection_digest(p.objective_digest, p.subject_digest)
            .map_err(|e| E::Owner(NduOwnerError::Store(e)))?;
        if selected != Some(artifact.projection_digest()) {
            return Err(E::Binding("not current selected projection"));
        }
        let entries = self
            .store
            .entries()
            .map_err(|e| E::Owner(NduOwnerError::Store(e)))?;
        let mut preference = false;
        let mut selection = None;
        for entry in entries.iter().filter(|entry| {
            entry.objective_digest == p.objective_digest
                && entry.subject_digest == p.subject_digest
                && entry.payload_digest == artifact.projection_digest()
        }) {
            match entry.kind {
                NduProjectionKindV1::Preference => preference = true,
                NduProjectionKindV1::Utility => return Err(E::Binding("wrong or ambiguous kind")),
                NduProjectionKindV1::SelectedProjection => selection = Some(entry.entry_digest),
                NduProjectionKindV1::Revocation => return Err(E::Binding("revoked preference")),
            }
        }
        if !preference {
            return Err(E::Binding("preference record absent"));
        }
        selection.ok_or(E::Binding("selection record absent"))
    }

    pub(crate) fn preference_use_binding(
        &self,
        boundary: Digest32,
        intent: &NduPreferenceIntentV1,
    ) -> Result<FinalUseBinding, E> {
        if boundary.is_zero()
            || self.context.principal_id.as_str().len() > 256
            || self.context.owner_id.as_str().len() > 256
        {
            return Err(E::Binding("consumer boundary or owner id"));
        }
        let selected = self.selected_preference_entry(intent)?;
        let owner = self.preference_owner_scope(intent)?;
        let scope = Digest32::of_parts(&[
            b"hepta.ndu.preference-adoption-scope.v1\0",
            owner.as_array(),
            boundary.as_array(),
            selected.as_array(),
        ]);
        let artifact = intent.artifact.binding_digest();
        let payload = Digest32::of_parts(&[
            b"hepta.ndu.preference-adoption-payload.v1\0",
            artifact.as_array(),
            intent.artifact.projection_digest().as_array(),
            boundary.as_array(),
        ]);
        Ok(FinalUseBinding {
            subject_id: self.context.principal_id.to_string(),
            destination_id: self.context.owner_id.to_string(),
            request_sha256: *intent.identity.as_array(),
            scope_sha256: *scope.as_array(),
            payload_sha256: *payload.as_array(),
        })
    }
}
