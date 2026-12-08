//! Complete population-state inspection through real Artifact and Memory owners.
//! This returns data and exact intents only, never CURRENT, ModelUpdate, selection
//! or an operation permit. A dispatch boundary must obtain those independently.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellCapsuleArtifactErrorV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_types::Digest32;

use crate::current_artifact_replay_source::CurrentArtifactReplayEntryV1;
use crate::current_artifact_replay_source::CurrentArtifactReplayErrorV1;

pub(crate) type Result<T> = std::result::Result<T, PopulationCapsuleSourceErrorV1>;

#[derive(Debug, thiserror::Error)]
pub(crate) enum PopulationCapsuleSourceErrorV1 {
    #[error("population capsule source binding: {0}")]
    Binding(&'static str),
    #[error(transparent)]
    Current(#[from] CurrentArtifactReplayErrorV1),
    #[error(transparent)]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error(transparent)]
    Manifest(#[from] ArtifactClosureError),
    #[error(transparent)]
    Capsule(#[from] CellCapsuleArtifactErrorV1),
    #[error(transparent)]
    Request(#[from] CellExecutionError),
}

/// Caller declarations, authenticated against the independently opened owners.
/// Complete closure is relative to signed manifests; it does not attest that a
/// historical producer disclosed every source of its original trained weights.
pub(crate) struct PopulationCapsulePublicationV1 {
    pub(crate) manifest: LearningArtifactManifestV2,
    pub(crate) predecessors: Vec<LearningArtifactManifestV2>,
    pub(crate) sources: Vec<SharedExperienceUseV1>,
}

fn owner_view(
    entry: &CurrentArtifactReplayEntryV1<'_>,
    owner: &LearningArtifactOwnerService,
) -> Result<(VerifiedCurrentRegistryViewV1, u64)> {
    let observed = entry.current_observation()?;
    let now = observed.observed_at().0 / 1_000;
    if !owner.status(now).ready {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "actual Artifact owner unavailable",
        ));
    }
    let current = owner.current_registry_view(now)?;
    owner.revalidate_current_registry_view(&current, now)?;
    if (
        observed.receipt(),
        observed.trust_digest(),
        observed.witness_digest(),
    ) != (
        current.receipt(),
        current.trust_digest(),
        current.witness_digest(),
    ) {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "different Artifact owner observation",
        ));
    }
    Ok((current, now))
}

fn projection(node: &ValidatedArtifactManifestV2) -> ArtifactManifest {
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

fn closure(
    publication: &PopulationCapsulePublicationV1,
    owner: &LearningArtifactOwnerService,
    current: &VerifiedCurrentRegistryViewV1,
    now: u64,
) -> Result<ValidatedArtifactManifestV2> {
    if publication.predecessors.len() > 32 {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "predecessor closure capacity",
        ));
    }
    let leaf = owner
        .withdrawal_registry()
        .admit_manifest(publication.manifest.clone(), now)?;
    if leaf.manifest.kind != ArtifactKind::Model
        || leaf.manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
    {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "registered DatasetDerived model required",
        ));
    }
    let mut nodes = BTreeMap::new();
    for value in std::iter::once(&publication.manifest).chain(&publication.predecessors) {
        let node = owner
            .withdrawal_registry()
            .admit_manifest(value.clone(), now)?;
        if current.registry().manifest(&value.artifact_id) != Some(&projection(&node))
            || !current.registry().is_eligible(&value.artifact_id)
            || nodes.insert(value.artifact_id.clone(), node).is_some()
        {
            return Err(PopulationCapsuleSourceErrorV1::Binding(
                "current registered complete manifest",
            ));
        }
    }
    let mut visited = BTreeSet::new();
    let mut pending = vec![leaf.manifest.artifact_id.clone()];
    while let Some(id) = pending.pop() {
        if !visited.insert(id.clone()) {
            continue;
        }
        let node = nodes
            .get(&id)
            .ok_or(PopulationCapsuleSourceErrorV1::Binding(
                "missing predecessor",
            ))?;
        if node.manifest.predecessor_ids.is_empty() && node.manifest.generation.get() != 1 {
            return Err(PopulationCapsuleSourceErrorV1::Binding("non-genesis leaf"));
        }
        for parent in &node.manifest.predecessor_ids {
            let older = nodes
                .get(parent)
                .ok_or(PopulationCapsuleSourceErrorV1::Binding(
                    "missing predecessor edge",
                ))?;
            if older.manifest.generation.get() >= node.manifest.generation.get() {
                return Err(PopulationCapsuleSourceErrorV1::Binding(
                    "predecessor generation or cycle",
                ));
            }
            pending.push(parent.clone());
        }
        if node
            .manifest
            .source_dataset_digests
            .iter()
            .any(|d| !leaf.manifest.source_dataset_digests.contains(d))
        {
            return Err(PopulationCapsuleSourceErrorV1::Binding(
                "omitted inherited Dataset",
            ));
        }
    }
    if visited.len() != nodes.len() {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "unconnected predecessor declaration",
        ));
    }
    Ok(leaf)
}

fn frame(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

fn frontier(
    entry: &CurrentArtifactReplayEntryV1<'_>,
    current: &VerifiedCurrentRegistryViewV1,
    expected: &[SharedExperienceUseV1],
) -> Result<(Digest32, String)> {
    if expected.is_empty() || entry.memory_sources().len() != expected.len() {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "complete Replay source roster",
        ));
    }
    let mut bytes = b"hepta.population-capsule.current-source.v1".to_vec();
    let receipt = current.receipt();
    for digest in [
        receipt.binding,
        receipt.head_digest,
        receipt.file_digest,
        current.trust_digest(),
        current.witness_digest(),
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    let agent = expected[0].consumer().agent_id().as_str();
    for (evidence, usage) in entry.memory_sources().iter().zip(expected) {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = usage.purpose()
        else {
            return Err(PopulationCapsuleSourceErrorV1::Binding(
                "Replay purpose required",
            ));
        };
        if evidence.usage() != usage
            || usage.consumer() != expected[0].consumer()
            || usage.purpose() != expected[0].purpose()
        {
            return Err(PopulationCapsuleSourceErrorV1::Binding(
                "current exact Replay use",
            ));
        }
        let support = usage.source_support_digest();
        for value in [
            usage.owner_id().as_str(),
            usage.policy_id().as_str(),
            agent,
            usage.consumer().workspace_sha256().as_str(),
            parameter_scope.as_str(),
            artifact_consumer.as_str(),
            support.as_str(),
            evidence.citations_digest().as_str(),
        ] {
            frame(&mut bytes, value.as_bytes());
        }
        bytes.extend_from_slice(&usage.policy_revision().to_be_bytes());
        bytes.extend_from_slice(&usage.expires_at_unix_seconds().to_be_bytes());
    }
    Ok((Digest32::of_bytes(&bytes), agent.to_owned()))
}

/// Signed-owner observations only; these values confer no operation permission.
#[derive(PartialEq, Eq)]
pub(crate) struct PopulationCapsuleSourceEvidenceV1 {
    pub(crate) manifest: ValidatedArtifactManifestV2,
    pub(crate) frontier: Digest32,
    pub(crate) consumer_agent: String,
}

pub(crate) fn validate_population_capsule_publication(
    entry: &CurrentArtifactReplayEntryV1<'_>,
    owner: &LearningArtifactOwnerService,
    publication: &PopulationCapsulePublicationV1,
) -> Result<PopulationCapsuleSourceEvidenceV1> {
    let (current, now) = owner_view(entry, owner)?;
    let manifest = closure(publication, owner, &current, now)?;
    if entry.spec().manifest != projection(&manifest) {
        return Err(PopulationCapsuleSourceErrorV1::Binding(
            "different pinned candidate",
        ));
    }
    let (frontier, consumer_agent) = frontier(entry, &current, &publication.sources)?;
    Ok(PopulationCapsuleSourceEvidenceV1 {
        manifest,
        frontier,
        consumer_agent,
    })
}
