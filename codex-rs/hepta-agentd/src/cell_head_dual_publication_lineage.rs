//! Bounded complete predecessor closure, authenticated by the real CURRENT.
//! Completeness is relative to the issuer's signed manifests, not attestation
//! that a producer disclosed every outside source of its initial parameters.

use super::CellHeadPublicationPinsV1;
use super::Error;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadDualFeatureBindingV1;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[derive(Clone)]
pub(super) struct Lineage {
    manifests: Vec<ValidatedArtifactManifestV2>,
    pub(super) datasets: Vec<Digest32>,
    pub(super) digests: Vec<Digest32>,
}

impl Lineage {
    pub(super) fn bind(
        pins: &CellHeadPublicationPinsV1,
        parent: &CellHeadArtifactV1,
        binding: &CellHeadDualFeatureBindingV1,
        dataset: Digest32,
    ) -> Result<Self, Error> {
        if pins.predecessor_closure.is_empty() || pins.predecessor_closure.len() > 32 {
            return Err(Error::Binding("bounded complete predecessor closure"));
        }
        let mut manifests = BTreeMap::new();
        for validated in &pins.predecessor_closure {
            let value = &validated.manifest;
            if value.artifact_id == pins.artifact_id
                || validate_artifact_manifest_v2(value.clone(), value.created_at)? != *validated
                || manifests
                    .insert(value.artifact_id.clone(), validated.clone())
                    .is_some()
            {
                return Err(Error::Binding("canonical distinct predecessor manifests"));
            }
        }
        let original = manifests
            .get(&pins.predecessor_artifact_id)
            .ok_or(Error::Binding("original predecessor manifest missing"))?;
        let value = &original.manifest;
        if value.kind != ArtifactKind::Policy
            || value.generation != parent.head().generation()
            || value.bytes_digest != binding.spec.artifact_digest
            || value.encoded_size_bytes
                != parent
                    .to_bytes()
                    .map_err(|_| Error::Binding("parent encoding"))?
                    .len() as u64
            || value.compatibility_digest != binding.binding_digest
            || value.normalization_digest != binding.spec.source_profile_digest
            || value.objective_class_digest != pins.objective_class_digest
        {
            return Err(Error::Binding("original parent interpretation"));
        }
        let mut visited = BTreeSet::new();
        let mut pending = vec![pins.predecessor_artifact_id.clone()];
        while let Some(id) = pending.pop() {
            if !visited.insert(id.clone()) {
                continue;
            }
            let node = manifests
                .get(&id)
                .ok_or(Error::Binding("missing predecessor closure node"))?;
            if node.manifest.predecessor_ids.is_empty() && node.manifest.generation.get() != 1 {
                return Err(Error::Binding("unproved non-genesis leaf"));
            }
            for predecessor in &node.manifest.predecessor_ids {
                let older = manifests
                    .get(predecessor)
                    .ok_or(Error::Binding("missing predecessor closure edge"))?;
                // Strict decrease rules out every cycle, including rollback edges.
                // The original V2 validator requires rollback to be a listed edge.
                if older.manifest.generation.get() >= node.manifest.generation.get() {
                    return Err(Error::Binding("predecessor generation or cycle"));
                }
                pending.push(predecessor.clone());
            }
        }
        if visited.len() != manifests.len() {
            return Err(Error::Binding("unconnected predecessor declaration"));
        }
        let manifests: Vec<_> = manifests.into_values().collect();
        let mut datasets = vec![dataset];
        let mut digests = Vec::new();
        for node in &manifests {
            datasets.extend(&node.manifest.source_dataset_digests);
            digests.push(node.manifest_digest);
            digests.extend(&node.manifest.lineage_digests);
        }
        datasets.sort_unstable();
        datasets.dedup();
        digests.sort_unstable();
        digests.dedup();
        if datasets.len() > 64 || digests.len() > 1014 {
            return Err(Error::Binding("dual inherited provenance capacity"));
        }
        Ok(Self {
            manifests,
            datasets,
            digests,
        })
    }

    pub(super) fn require_current(
        &self,
        owner: &LearningArtifactOwnerService,
        current: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), Error> {
        for node in &self.manifests {
            let id = &node.manifest.artifact_id;
            if current.registry().manifest(id) != Some(&projection(node))
                || !current.registry().is_eligible(id)
                || validate_artifact_manifest_v2(node.manifest.clone(), now)? != *node
                || owner
                    .withdrawal_registry()
                    .admit_manifest(node.manifest.clone(), now)?
                    != *node
            {
                return Err(Error::Binding("current complete predecessor closure"));
            }
        }
        Ok(())
    }
}

/// The stable registry commits the full V2 digest in support_digest.
pub(super) fn projection(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let value = &validated.manifest;
    ArtifactManifest {
        artifact_id: value.artifact_id.clone(),
        kind: value.kind,
        generation: value.generation,
        predecessor_id: if value.predecessor_ids.len() == 1 {
            value.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: value.bytes_digest,
        objective_digest: value.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: value.producer_id.clone(),
        compatibility_digest: value.compatibility_digest,
        encoded_size_bytes: value.encoded_size_bytes,
    }
}
