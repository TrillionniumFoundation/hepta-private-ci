//! Full V2 dependency readback under the existing signed CURRENT owner.
//! This is a read-only eligibility view, not selection or serving adoption.
use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use crate::ArtifactClosureError;
use crate::ArtifactEvent;
use crate::ArtifactManifest;
use crate::ArtifactState;
use crate::LearningArtifactOwnerHost;
use crate::PinnedCandidateSpec;
use crate::RegistrySnapshotReceipt;
use crate::ValidatedArtifactManifestV2;
use crate::VerifiedCurrentRegistryViewV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
const MAX_DEPENDENCY_NODES: usize = 256;
const MAX_DEPENDENCY_EDGES: usize = 4_096;

/// An exact target and its full artifact ancestry read from the original owner.
/// Every canonical body is bound to signed CURRENT and its original checkpoint.
/// Every artifact ancestor must remain Candidate, with strictly increasing
/// generations, earlier parent registration, and matching kind/objective per edge.
/// These are version-ancestry edges under the existing V1 registry rules, not
/// arbitrary encoder/head/parameter data-flow or neural-circuit connections.
///
/// Dataset withdrawal checks only sources actually retained by the target.
/// A rebuilt anchor-only target may retain historical artifact parents without
/// inheriting removed datasets; revoking those artifacts still rejects it.
/// Source completeness and training provenance remain duties of the original
/// trainer/source owner, not facts established by a nonzero digest.
///
/// At most 256 nodes, 4,096 edges and 16 MiB of encoded bodies (64 KiB per node).
/// This is a point-in-time observation. The trusted host must refresh/revalidate
/// it after waits and before read-only consumption.
pub struct VerifiedCurrentArtifactViewV2 {
    current: VerifiedCurrentRegistryViewV1,
    manifest: ValidatedArtifactManifestV2,
    compatibility: ArtifactManifest,
    withdrawal_head: Digest32,
    node_digests: BTreeMap<StableId, Digest32>,
}

impl VerifiedCurrentArtifactViewV2 {
    #[must_use]
    pub fn manifest(&self) -> &ValidatedArtifactManifestV2 {
        &self.manifest
    }
    #[must_use]
    pub fn registry_receipt(&self) -> RegistrySnapshotReceipt {
        self.current.receipt()
    }
    #[must_use]
    pub fn trust_digest(&self) -> Digest32 {
        self.current.trust_digest()
    }
    #[must_use]
    pub fn node_count(&self) -> usize {
        self.node_digests.len()
    }
    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    pub(crate) fn pinned_spec(&self) -> PinnedCandidateSpec {
        PinnedCandidateSpec {
            registry_receipt: self.current.receipt(),
            manifest: self.compatibility.clone(),
        }
    }
    pub(crate) fn registry_view(&self) -> &VerifiedCurrentRegistryViewV1 {
        &self.current
    }
    pub(crate) fn into_registry_view(self) -> VerifiedCurrentRegistryViewV1 {
        self.current
    }
}

impl fmt::Debug for VerifiedCurrentArtifactViewV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("VerifiedCurrentArtifactViewV2")
            .field("artifact_id", &self.manifest.manifest.artifact_id)
            .field("manifest_digest", &self.manifest.manifest_digest)
            .field("current", &self.current)
            .field("withdrawal_head", &self.withdrawal_head)
            .field("node_count", &self.node_digests.len())
            .finish_non_exhaustive()
    }
}

pub(super) fn read(
    owner: &LearningArtifactOwnerService,
    artifact_id: &StableId,
    now: u64,
) -> Result<VerifiedCurrentArtifactViewV2, LearningArtifactOwnerServiceError> {
    let current = owner.current_registry_view(now)?;
    owner.revalidate_current_registry_view(&current, now)?;
    let nodes = read_graph(&owner.host, &current, artifact_id)?;
    let manifest = nodes
        .get(artifact_id)
        .ok_or_else(|| ArtifactDependencyErrorV2::MissingArtifact(artifact_id.clone()))?
        .clone();
    let admitted = owner
        .withdrawal_registry
        .admit_manifest(manifest.manifest.clone(), now)
        .map_err(ArtifactDependencyErrorV2::Manifest)?;
    if admitted != manifest {
        return Err(ArtifactDependencyErrorV2::ManifestMismatch.into());
    }
    let compatibility = current
        .registry()
        .manifest(artifact_id)
        .ok_or_else(|| ArtifactDependencyErrorV2::MissingArtifact(artifact_id.clone()))?
        .clone();
    let view = VerifiedCurrentArtifactViewV2 {
        current,
        manifest,
        compatibility,
        withdrawal_head: owner.withdrawal_registry.head_digest(),
        node_digests: nodes
            .into_iter()
            .map(|(id, value)| (id, value.manifest_digest))
            .collect(),
    };
    revalidate(owner, &view, now)?;
    Ok(view)
}

pub(super) fn revalidate(
    owner: &LearningArtifactOwnerService,
    view: &VerifiedCurrentArtifactViewV2,
    now: u64,
) -> Result<(), LearningArtifactOwnerServiceError> {
    owner.revalidate_current_registry_view(&view.current, now)?;
    if owner.withdrawal_registry.head_digest() != view.withdrawal_head {
        return Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict);
    }
    // Historical ancestor datasets are not silently unioned into target data.
    let admitted = owner
        .withdrawal_registry
        .admit_manifest(view.manifest.manifest.clone(), now)
        .map_err(ArtifactDependencyErrorV2::Manifest)?;
    if admitted != view.manifest {
        return Err(ArtifactDependencyErrorV2::ManifestMismatch.into());
    }
    Ok(())
}

enum Visit {
    Enter,
    Leave,
}

/// Internal verification of original owner or signed read-only proxy state.
/// Returns declarations, not a publicly constructible eligibility view.
pub(super) fn read_graph(
    host: &LearningArtifactOwnerHost,
    current: &VerifiedCurrentRegistryViewV1,
    artifact_id: &StableId,
) -> Result<BTreeMap<StableId, ValidatedArtifactManifestV2>, LearningArtifactOwnerServiceError> {
    let registrations = current
        .registry()
        .records()
        .iter()
        .enumerate()
        .filter_map(|(index, record)| match &record.event {
            ArtifactEvent::Register { manifest, .. } => {
                Some((manifest.artifact_id.clone(), (index, record.sequence.get())))
            }
            ArtifactEvent::Quarantine(_) | ArtifactEvent::Revoke(_) => None,
        })
        .collect::<BTreeMap<_, _>>();
    let mut nodes = BTreeMap::<StableId, ValidatedArtifactManifestV2>::new();
    let mut visiting = BTreeSet::new();
    let mut finished = BTreeSet::new();
    let mut pending = vec![(artifact_id.clone(), Visit::Enter)];
    let mut edges = 0usize;
    while let Some((id, visit)) = pending.pop() {
        match visit {
            Visit::Enter => {
                if finished.contains(&id) {
                    continue;
                }
                if !visiting.insert(id.clone()) {
                    return Err(ArtifactDependencyErrorV2::Cycle(id).into());
                }
                if nodes.len() >= MAX_DEPENDENCY_NODES {
                    return Err(ArtifactDependencyErrorV2::Capacity.into());
                }
                match current.registry().state(&id) {
                    Some(ArtifactState::Candidate) => {}
                    Some(ArtifactState::Quarantined | ArtifactState::Revoked) => {
                        return Err(ArtifactDependencyErrorV2::IneligibleArtifact(id).into());
                    }
                    None => return Err(ArtifactDependencyErrorV2::MissingArtifact(id).into()),
                }
                let (registration_index, _) = registrations
                    .get(&id)
                    .ok_or(ArtifactDependencyErrorV2::ManifestMismatch)?;
                let body = host.read_current_manifest_record(current, &id, *registration_index)?;
                let manifest = body.intent.admission.validated_manifest;
                edges = edges
                    .checked_add(manifest.manifest.predecessor_ids.len())
                    .ok_or(ArtifactDependencyErrorV2::Capacity)?;
                if edges > MAX_DEPENDENCY_EDGES {
                    return Err(ArtifactDependencyErrorV2::Capacity.into());
                }
                let parents = manifest.manifest.predecessor_ids.clone();
                nodes.insert(id.clone(), manifest);
                pending.push((id, Visit::Leave));
                pending.extend(
                    parents
                        .into_iter()
                        .rev()
                        .map(|parent| (parent, Visit::Enter)),
                );
            }
            Visit::Leave => {
                let child = &nodes
                    .get(&id)
                    .ok_or(ArtifactDependencyErrorV2::ManifestMismatch)?
                    .manifest;
                let (_, child_sequence) = registrations
                    .get(&id)
                    .ok_or(ArtifactDependencyErrorV2::ManifestMismatch)?;
                for parent_id in &child.predecessor_ids {
                    let (_, parent_sequence) = registrations
                        .get(parent_id)
                        .ok_or(ArtifactDependencyErrorV2::ManifestMismatch)?;
                    let parent = &nodes
                        .get(parent_id)
                        .ok_or_else(|| {
                            ArtifactDependencyErrorV2::MissingArtifact(parent_id.clone())
                        })?
                        .manifest;
                    if parent_sequence >= child_sequence
                        || child.generation <= parent.generation
                        || child.kind != parent.kind
                        || child.objective_class_digest != parent.objective_class_digest
                    {
                        return Err(ArtifactDependencyErrorV2::InvalidEdge {
                            child: id,
                            parent: parent_id.clone(),
                        }
                        .into());
                    }
                }
                visiting.remove(&id);
                finished.insert(id);
            }
        }
    }
    Ok(nodes)
}

#[derive(Debug)]
pub enum ArtifactDependencyErrorV2 {
    MissingArtifact(StableId),
    IneligibleArtifact(StableId),
    InvalidEdge { child: StableId, parent: StableId },
    Cycle(StableId),
    Capacity,
    ManifestMismatch,
    Manifest(ArtifactClosureError),
}

impl fmt::Display for ArtifactDependencyErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for ArtifactDependencyErrorV2 {}
impl From<ArtifactDependencyErrorV2> for LearningArtifactOwnerServiceError {
    fn from(value: ArtifactDependencyErrorV2) -> Self {
        Self::Dependency(value)
    }
}
