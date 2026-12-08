//! Exact complete signed ancestry, checked against the original Artifact owner.

use super::ObservedGoalErrorModelV1;
use super::artifact::ObservedGoalErrorPublicationPinsV1;
use super::artifact_payload;
use crate::SemanticPredictionResultV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

pub(super) struct Lineage {
    manifests: Vec<ValidatedArtifactManifestV2>,
    pub datasets: Vec<Digest32>,
    pub digests: Vec<Digest32>,
}

impl Lineage {
    pub fn bind(
        pins: &ObservedGoalErrorPublicationPinsV1,
        parent: &ObservedGoalErrorModelV1,
        dataset: Digest32,
    ) -> SemanticPredictionResultV1<Self> {
        if pins.predecessor_closure.is_empty() || pins.predecessor_closure.len() > 32 {
            return Err("bounded complete GoalError predecessor closure required".into());
        }
        let mut manifests = BTreeMap::new();
        for node in &pins.predecessor_closure {
            if node.manifest.artifact_id == pins.artifact_id
                || validate_artifact_manifest_v2(node.manifest.clone(), node.manifest.created_at)?
                    != *node
                || manifests
                    .insert(node.manifest.artifact_id.clone(), node.clone())
                    .is_some()
            {
                return Err("canonical distinct GoalError predecessors required".into());
            }
        }
        let original = &manifests
            .get(&pins.parent_artifact_id)
            .ok_or("original GoalError parent absent")?
            .manifest;
        let bytes = artifact_payload::observed_goal_error_artifact_bytes_v1(parent)?;
        if original.kind != ArtifactKind::Model
            || original.generation.get() != parent.generation()
            || original.bytes_digest != Digest32::of_bytes(&bytes)
            || original.encoded_size_bytes != bytes.len() as u64
            || original.compatibility_digest != artifact_payload::compatibility(parent)?
            || original.normalization_digest != artifact_payload::normalization(parent)
            || original.schema_profile_digest
                != Digest32::of_bytes(
                    artifact_payload::OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1.as_bytes(),
                )
            || original.objective_class_digest != pins.objective_class_digest
        {
            return Err("original GoalError predecessor interpretation changed".into());
        }
        let mut visited = BTreeSet::new();
        let mut pending = vec![pins.parent_artifact_id.clone()];
        while let Some(id) = pending.pop() {
            if !visited.insert(id.clone()) {
                continue;
            }
            let node = manifests.get(&id).ok_or("GoalError ancestor omitted")?;
            if node.manifest.predecessor_ids.is_empty() && node.manifest.generation.get() != 1 {
                return Err("non-genesis GoalError ancestry leaf".into());
            }
            for predecessor in &node.manifest.predecessor_ids {
                if manifests
                    .get(predecessor)
                    .ok_or("GoalError ancestor edge omitted")?
                    .manifest
                    .generation
                    .get()
                    >= node.manifest.generation.get()
                {
                    return Err("GoalError ancestry generation or cycle".into());
                }
                pending.push(predecessor.clone());
            }
        }
        if visited.len() != manifests.len() {
            return Err("unconnected GoalError ancestry".into());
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
        if datasets.len() > 64 || digests.len() > 1016 {
            return Err("GoalError ancestry capacity".into());
        }
        Ok(Self {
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
    ) -> SemanticPredictionResultV1<()> {
        for node in &self.manifests {
            require_manifest(owner, current, node, now)?;
        }
        Ok(())
    }
}

pub(super) fn require_manifest(
    owner: &LearningArtifactOwnerService,
    current: &VerifiedCurrentRegistryViewV1,
    node: &ValidatedArtifactManifestV2,
    now: u64,
) -> SemanticPredictionResultV1<()> {
    if validate_artifact_manifest_v2(node.manifest.clone(), now)? != *node
        || owner
            .withdrawal_registry()
            .admit_manifest(node.manifest.clone(), now)?
            != *node
        || current.registry().manifest(&node.manifest.artifact_id) != Some(&projection(node))
        || !current.registry().is_eligible(&node.manifest.artifact_id)
    {
        return Err("current GoalError manifest or source withdrawal refused".into());
    }
    owner.revalidate_current_registry_view(current, now)?;
    Ok(())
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
