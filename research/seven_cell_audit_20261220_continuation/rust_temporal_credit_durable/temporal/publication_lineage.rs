use super::*;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

pub(super) struct Lineage {
    pub parent: ValidatedArtifactManifestV2,
    manifests: Vec<ValidatedArtifactManifestV2>,
    pub datasets: Vec<Digest32>,
    pub digests: Vec<Digest32>,
}
impl Lineage {
    pub fn bind(
        pins: &TemporalActionPublicationPinsV1,
        material: &FrozenScalarCreditMaterialV1,
        binding: &CellActionHeadBindingV1,
        handoff: &ScalarCreditHeadHandoffV1,
    ) -> Result<Self, Error> {
        if pins.predecessor_closure.is_empty() || pins.predecessor_closure.len() > 32 {
            return Err(Error::Binding("bounded complete predecessor closure"));
        }
        let mut map = BTreeMap::new();
        for node in &pins.predecessor_closure {
            if node.manifest.artifact_id == pins.artifact_id
                || validate_artifact_manifest_v2(node.manifest.clone(), node.manifest.created_at)
                    .map_err(Error::Manifest)?
                    != *node
                || map
                    .insert(node.manifest.artifact_id.clone(), node.clone())
                    .is_some()
            {
                return Err(Error::Binding("canonical distinct predecessor manifests"));
            }
        }
        let parent = map
            .values()
            .find(|node| node.manifest_digest == material.source.source_manifest_digest)
            .ok_or(Error::Binding("original parent manifest"))?
            .clone();
        let p = &parent.manifest;
        if p.kind != ArtifactKind::Policy
            || p.generation != material.request.from_generation
            || p.schema_profile_digest != scalar_credit_head_schema_v1()
            || p.bytes_digest != material.source.source_payload_digest
            || p.encoded_size_bytes != material.payload.len() as u64
            || p.compatibility_digest != binding.binding_digest
            || p.normalization_digest != binding.spec.source_profile_digest
        {
            return Err(Error::Binding(
                "prebound original HEPTACH1 action interpretation",
            ));
        }
        let mut visited = BTreeSet::new();
        let mut pending = vec![p.artifact_id.clone()];
        while let Some(id) = pending.pop() {
            if !visited.insert(id.clone()) {
                continue;
            }
            let node = map.get(&id).ok_or(Error::Binding("missing predecessor"))?;
            if node.manifest.predecessor_ids.is_empty() && node.manifest.generation.get() != 1 {
                return Err(Error::Binding("non-genesis predecessor leaf"));
            }
            for predecessor in &node.manifest.predecessor_ids {
                let old = map
                    .get(predecessor)
                    .ok_or(Error::Binding("missing ancestor"))?;
                if old.manifest.generation.get() >= node.manifest.generation.get() {
                    return Err(Error::Binding("predecessor generation"));
                }
                pending.push(predecessor.clone());
            }
        }
        if visited.len() != map.len() {
            return Err(Error::Binding("unconnected predecessor"));
        }
        let manifests: Vec<_> = map.into_values().collect();
        let mut datasets = vec![material.request.dataset_digest];
        let mut digests = vec![
            handoff.training_use_digest,
            handoff.material_canonical_digest,
            handoff.completion_canonical_digest,
            handoff.source_payload_digest,
            handoff.source_head_digest,
            handoff.candidate_payload_digest,
            handoff.native_payload_digest,
            handoff.semantic_head_digest,
            handoff.evaluation.binding.evaluation_digest,
            material.request.base_bundle_digest,
            material.request.source_frontier,
            material.request.credit_profile_digest,
            material.request.trainable_mask_digest,
        ];
        for node in &manifests {
            datasets.extend(&node.manifest.source_dataset_digests);
            digests.push(node.manifest_digest);
            digests.extend(&node.manifest.lineage_digests);
        }
        datasets.sort_unstable();
        datasets.dedup();
        digests.sort_unstable();
        digests.dedup();
        if datasets.len() > 64 || digests.len() > 1024 {
            return Err(Error::Binding("inherited lineage capacity"));
        }
        Ok(Self {
            parent,
            manifests,
            datasets,
            digests,
        })
    }
    pub fn require_current(
        &self,
        owner: &LearningArtifactOwnerService,
        current: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), Error> {
        for node in &self.manifests {
            if current.registry().manifest(&node.manifest.artifact_id) != Some(&projection(node))
                || !current.registry().is_eligible(&node.manifest.artifact_id)
                || owner
                    .withdrawal_registry()
                    .admit_manifest(node.manifest.clone(), now)
                    .map_err(Error::Manifest)?
                    != *node
            {
                return Err(Error::Binding("current complete predecessor closure"));
            }
        }
        Ok(())
    }
}
pub(super) fn projection(node: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let v = &node.manifest;
    ArtifactManifest {
        artifact_id: v.artifact_id.clone(),
        kind: v.kind,
        generation: v.generation,
        predecessor_id: if v.predecessor_ids.len() == 1 {
            v.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: v.bytes_digest,
        objective_digest: v.objective_class_digest,
        support_digest: node.manifest_digest,
        producer_id: v.producer_id.clone(),
        compatibility_digest: v.compatibility_digest,
        encoded_size_bytes: v.encoded_size_bytes,
    }
}
