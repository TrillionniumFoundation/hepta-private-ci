//! Crate-private projection of a physically verified Complete owner view.

use super::*;

pub(crate) struct ReadProvenance {
    pub(crate) withdrawal_head: Digest32,
    pub(crate) expires_at: Option<u64>,
    pub(crate) datasets: BTreeMap<StableId, BTreeSet<Digest32>>,
    pub(crate) ineligible: BTreeSet<StableId>,
}

impl VerifiedCurrentRegistryViewV1 {
    pub(crate) fn complete_read_provenance(
        &self,
    ) -> Result<ReadProvenance, crate::ArtifactOwnerHostError> {
        let withdrawal_head = self
            .provenance_withdrawal_head
            .ok_or(crate::ArtifactOwnerHostError::ProvenanceMismatch)?;
        let window = self
            .use_window
            .as_ref()
            .ok_or(crate::ArtifactOwnerHostError::ProvenanceMismatch)?;
        let registered = self
            .registry
            .records()
            .iter()
            .filter_map(|record| match &record.event {
                crate::ArtifactEvent::Register { manifest, .. } => Some(&manifest.artifact_id),
                crate::ArtifactEvent::Quarantine(_) | crate::ArtifactEvent::Revoke(_) => None,
            })
            .collect::<BTreeSet<_>>();
        if registered.len() != self.source_datasets.len()
            || registered
                .iter()
                .any(|id| !self.source_datasets.contains_key(*id))
        {
            return Err(crate::ArtifactOwnerHostError::ProvenanceMismatch);
        }
        Ok(ReadProvenance {
            withdrawal_head,
            expires_at: window.provenance_expires_at(),
            datasets: self.source_datasets.clone(),
            ineligible: self.ineligible_artifacts.clone(),
        })
    }
}
