//! Exact one-hop Replay target. A target describes a request, never a grant.
use std::sync::Arc;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;

use crate::AgentdSharedReplayHostV1;
use crate::CurrentPublishedRidgeParent;
use crate::SharedRidgeCellErrorV1;

/// The original g1 objective and one actual published g2 parent, with successor
/// fixed to g3. Only current real-owner reconstruction creates this descriptor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FixedAnchorRidgeTargetV2 {
    digest: Digest32,
    parent_binding: Digest32,
    parameter_scope: String,
}

impl FixedAnchorRidgeTargetV2 {
    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn parameter_scope(&self) -> &str {
        &self.parameter_scope
    }

    pub fn successor_generation(&self) -> u64 {
        3
    }

    pub(crate) fn require_parent(
        &self,
        parent: &CurrentPublishedRidgeParent,
    ) -> Result<(), SharedRidgeCellErrorV1> {
        if self.parent_binding != parent_binding(parent)? {
            return Err(SharedRidgeCellErrorV1::Binding(
                "descendant exact parent/owner",
            ));
        }
        Ok(())
    }
}

/// Two immutable purposes on the same native Memory/consumer composition.
/// The old purpose continues to validate g2; the new purpose requires explicit
/// new grants and exact original Generator relations for every retained member.
pub struct DescendantRidgeReplayHostV2 {
    pub(crate) original: AgentdSharedReplayHostV1,
    pub(crate) descendant: AgentdSharedReplayHostV1,
    pub(crate) target: FixedAnchorRidgeTargetV2,
}

impl DescendantRidgeReplayHostV2 {
    pub fn target(&self) -> &FixedAnchorRidgeTargetV2 {
        &self.target
    }
}

impl AgentdSharedReplayHostV1 {
    /// Describe one target after current owner checks. No grant is issued here,
    /// and this interface neither fits a successor nor proves installation.
    pub async fn ridge_descendant_target_v2(
        &self,
        parent: &mut CurrentPublishedRidgeParent,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<DescendantRidgeReplayHostV2, SharedRidgeCellErrorV1> {
        let mut loaded = parent
            .loaded
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("published parent closed"))?;
        if !Arc::ptr_eq(self.ridge_memory_owner(), &parent.memory_owner) {
            return Err(SharedRidgeCellErrorV1::Binding("descendant Memory owner"));
        }
        self.check_ridge_parent_current(parent, &mut loaded, ledger, owner, now)
            .await?;
        let parent_binding = parent_binding(parent)?;
        let digest = Digest32::of_parts(&[
            b"hepta.shared-ridge.fixed-anchor.exact-g2-to-g3-target.v2",
            parent_binding.as_array(),
            &3_u64.to_be_bytes(),
        ]);
        let target = FixedAnchorRidgeTargetV2 {
            digest,
            parent_binding,
            parameter_scope: format!("hepta.ridge.fixed-anchor.g2g3.v2:{digest}"),
        };
        let result = DescendantRidgeReplayHostV2 {
            original: self.ridge_host_with_scope(parent.source.profile.parameter_scope()?)?,
            descendant: self.ridge_host_with_scope(target.parameter_scope.clone())?,
            target,
        };
        self.check_ridge_parent_current(parent, &mut loaded, ledger, owner, now)
            .await?;
        parent.loaded = Some(loaded);
        Ok(result)
    }
}

fn append(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

pub(crate) fn parent_binding(
    parent: &CurrentPublishedRidgeParent,
) -> Result<Digest32, SharedRidgeCellErrorV1> {
    let profile = &parent.source.profile;
    let anchor = profile.prior_head()?;
    if parent.head.generation().get() != 2
        || anchor.generation().get() != 1
        || parent.genesis_manifest.manifest.generation.get() != 1
    {
        return Err(SharedRidgeCellErrorV1::Binding(
            "descendant exact g1/g2 generations",
        ));
    }
    let mut ids = Vec::new();
    for value in [
        parent.artifact_id().as_str(),
        parent.genesis_manifest.manifest.artifact_id.as_str(),
        profile.cell_id().as_str(),
        parent.source.original.consumer().agent_id().as_str(),
        parent
            .source
            .original
            .consumer()
            .workspace_sha256()
            .as_str(),
    ] {
        append(&mut ids, value.as_bytes());
    }
    // This version permits every action affine coefficient, and no auxiliary
    // coefficient or threshold. Ordered schemas also bind the exact positions.
    let mask = Digest32::of_parts(&[
        b"hepta.fixed-anchor.all-action-weights-and-bias.only.v2",
        &(profile.feature_ids().len() as u64).to_be_bytes(),
        &(profile.action_ids().len() as u64).to_be_bytes(),
    ]);
    Ok(Digest32::of_parts(&[
        b"hepta.shared-ridge.descendant-parent-and-objective.v2",
        &ids,
        parent.ledger.digest().as_array(),
        parent.principal.as_array(),
        parent.manifest.manifest_digest.as_array(),
        parent.manifest.manifest.bytes_digest.as_array(),
        parent.head_digest().as_array(),
        parent.genesis_manifest.manifest_digest.as_array(),
        anchor.head_digest().as_array(),
        profile.contract()?.digest()?.as_array(),
        profile.feature_schema_digest().as_array(),
        profile.action_schema_digest().as_array(),
        profile.normalization_digest().as_array(),
        &profile.regularization_q24().to_be_bytes(),
        mask.as_array(),
    ]))
}
