//! Source-aware read-only Circuit composition over the existing owners.
//! The shared encoder runs once per input; only the selected child runs.
//! All heads retain the first-hop generation-2 and native uncertainty rules.

use std::collections::BTreeSet;

use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CellCircuitBranchV1;
use codex_hepta_intelligence::CellCircuitRoutePolicyV1;
use codex_hepta_intelligence::LoadedCellRidgeArtifactV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::LoadedSharedRidgeModelV1;
use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeCircuitErrorV1;
use crate::shared_ridge_circuit_binding;
use crate::shared_ridge_source::SharedRidgeSourceV1;

/// An already loaded model and its actual Replay host. No raw head or logits
/// can be supplied to this composition.
pub struct SharedRidgeCircuitMemberV1 {
    pub replay: AgentdSharedReplayHostV1,
    pub model: LoadedSharedRidgeModelV1,
}

/// Branch order and IDs equal the router action IDs after removing its unique
/// literal `abstain` output. That learned stop output has no child.
pub struct SharedRidgeCircuitBranchV1 {
    pub edge_id: StableId,
    pub member: SharedRidgeCircuitMemberV1,
}

/// Borrow the existing current owners, keyed by the actual Cell identity.
pub struct SharedRidgeCircuitOwnersV1<'a> {
    pub cell_id: StableId,
    pub ledger: &'a LedgerWriter,
    pub artifacts: &'a LearningArtifactOwnerService,
}

/// A capability-free, one-round numerical graph. The caller's existing Fleet
/// composition still owns admission of the resource profile and lease.
pub struct SharedRidgeCircuitConfigV1 {
    pub circuit_id: String,
    pub version: u32,
    pub abstain_edge: StableId,
    pub abstain_node: StableId,
    pub resource_profile_digest: Sha256Digest,
    pub minimum_margin_q24: i64,
}

/// These are explicit fixed-time library checks, not a dynamic native clock.
#[derive(Clone, Copy, Debug)]
pub struct SharedRidgeCircuitTimeV1 {
    pub model_now: u64,
    pub automation_now_ms: u64,
}

/// An immutable request created by the fixed encoder, with a complete roster.
/// This is data, not permission to read a model or dispatch a child.
pub struct SharedRidgeCircuitInputV1 {
    pub(crate) circuit_binding: Digest32,
    pub(crate) digest: Sha256Digest,
    pub(crate) batch: SharedFeatureBatchV1,
}

impl SharedRidgeCircuitInputV1 {
    pub fn input_digest(&self) -> &Sha256Digest {
        &self.digest
    }
}

/// Any attempted use takes state before its first await. Errors and cancelled
/// futures permanently close this consumer; fresh owner loading is required.
pub struct LoadedSharedRidgeCircuitV1 {
    pub(crate) definition: CircuitDefinitionV2,
    pub(crate) binding: Digest32,
    pub(crate) consumer: FederationConsumerAccess,
    pub(crate) state: Option<SharedRidgeCircuitStateV1>,
}

pub(crate) struct SharedRidgeCircuitStateV1 {
    pub(crate) members: Vec<SharedRidgeCircuitMemberStateV1>,
    pub(crate) policy: CellCircuitRoutePolicyV1,
    pub(crate) roster: Vec<StableId>,
    pub(crate) generation: Generation,
    pub(crate) output_actions: Vec<StableId>,
}

pub(crate) struct SharedRidgeCircuitMemberStateV1 {
    pub(crate) replay: AgentdSharedReplayHostV1,
    pub(crate) source: SharedRidgeSourceV1,
    loaded: LoadedCellRidgeArtifactV2,
    pub(crate) head_digest: Digest32,
    pub(crate) artifact_binding: Digest32,
}

impl SharedRidgeCircuitMemberStateV1 {
    fn from_loaded(member: SharedRidgeCircuitMemberV1) -> Result<Self, SharedRidgeCircuitErrorV1> {
        let (source, loaded, artifact_binding) = member.model.into_circuit_parts()?;
        Ok(Self {
            replay: member.replay,
            source,
            loaded,
            head_digest: Digest32::ZERO,
            artifact_binding,
        })
    }
}

impl LoadedSharedRidgeCircuitV1 {
    /// Consume only models admitted by the source-aware loader, reread their
    /// actual owners, then freeze a native policy and its exact source bundle.
    pub async fn bind(
        config: SharedRidgeCircuitConfigV1,
        router: SharedRidgeCircuitMemberV1,
        branches: Vec<SharedRidgeCircuitBranchV1>,
        owners: &[SharedRidgeCircuitOwnersV1<'_>],
        now: u64,
    ) -> Result<Self, SharedRidgeCircuitErrorV1> {
        if !(1..=16).contains(&branches.len()) {
            return Err(SharedRidgeCircuitErrorV1::Binding("branch count"));
        }
        let mut members = vec![SharedRidgeCircuitMemberStateV1::from_loaded(router)?];
        let edges = branches
            .iter()
            .map(|branch| branch.edge_id.clone())
            .collect::<Vec<_>>();
        let actions = members[0].source.profile.action_ids();
        let abstain_indices = actions
            .iter()
            .enumerate()
            .filter_map(|(index, action)| (action.as_str() == "abstain").then_some(index))
            .collect::<Vec<_>>();
        let [learned_abstain_index] = abstain_indices.as_slice() else {
            return Err(SharedRidgeCircuitErrorV1::Binding(
                "router explicit abstain",
            ));
        };
        let learned_abstain_index = *learned_abstain_index;
        let expected_edges = actions
            .iter()
            .enumerate()
            .filter(|(index, _)| *index != learned_abstain_index)
            .map(|(_, action)| action.clone())
            .collect::<Vec<_>>();
        if edges != expected_edges {
            return Err(SharedRidgeCircuitErrorV1::Binding(
                "router action/edge order",
            ));
        }
        for branch in branches {
            members.push(SharedRidgeCircuitMemberStateV1::from_loaded(branch.member)?);
        }
        validate_owner_set(&members, owners)?;
        let consumer = members[0].source.original.consumer().clone();
        let input_profile = members[0].source.profile.clone();
        let output_actions = members[1].source.profile.action_ids().to_vec();
        for member in &members {
            if member.source.original.consumer() != &consumer
                || member.source.profile.feature_ids() != input_profile.feature_ids()
                || member.source.profile.encoder_digest() != input_profile.encoder_digest()
                || member.source.profile.normalization_digest()
                    != input_profile.normalization_digest()
            {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "consumer/shared input schema",
                ));
            }
        }
        if members[1..]
            .iter()
            .any(|member| member.source.profile.action_ids() != output_actions.as_slice())
        {
            return Err(SharedRidgeCircuitErrorV1::Binding("child action schema"));
        }
        let mut heads = Vec::<CellHeadV1>::with_capacity(members.len());
        for member in &mut members {
            let owner = member_owner(member, owners)?;
            member
                .replay
                .revalidate_ridge_source(&member.source, owner.ledger, now)
                .await?;
            let head = member
                .loaded
                .with_head(owner.artifacts, now, Clone::clone)
                .map_err(SharedRidgeCellErrorV1::from)?;
            member
                .replay
                .revalidate_ridge_source(&member.source, owner.ledger, now)
                .await?;
            if head.generation().get() != 2 || head.cell_id() != member.source.profile.cell_id() {
                return Err(SharedRidgeCircuitErrorV1::Binding(
                    "first-hop head generation/Cell",
                ));
            }
            member.head_digest = head.head_digest();
            heads.push(head);
        }
        let generation = heads[0].generation();
        let router = heads.remove(0);
        let native_branches = edges
            .into_iter()
            .zip(heads)
            .map(|(edge_id, head)| CellCircuitBranchV1 { edge_id, head })
            .collect();
        let policy = CellCircuitRoutePolicyV1::with_learned_abstain(
            router,
            native_branches,
            config.abstain_edge.clone(),
            learned_abstain_index,
            input_profile.feature_schema_digest(),
            members[1].source.profile.action_schema_digest(),
            config.minimum_margin_q24,
        )?;
        let definition =
            shared_ridge_circuit_binding::definition(config, &members, &policy, &consumer)?;
        let binding = shared_ridge_circuit_binding::circuit_binding(&definition, &consumer);
        let roster = members
            .iter()
            .map(|member| member.source.profile.cell_id().clone())
            .collect();
        Ok(Self {
            definition,
            binding,
            consumer,
            state: Some(SharedRidgeCircuitStateV1 {
                members,
                policy,
                roster,
                generation,
                output_actions,
            }),
        })
    }

    pub fn definition(&self) -> &CircuitDefinitionV2 {
        &self.definition
    }

    /// Encode once with the complete fixed roster. Starting an Automation run
    /// must use this input_digest; the completion path checks it again.
    pub fn prepare_input(
        &self,
        request_id: StableId,
        features_q24: &[i64],
    ) -> Result<SharedRidgeCircuitInputV1, SharedRidgeCircuitErrorV1> {
        let state = self
            .state
            .as_ref()
            .ok_or(SharedRidgeCircuitErrorV1::Binding("consumer closed"))?;
        let batch = state.members[0].source.profile.features_for_roster(
            state.generation,
            request_id,
            features_q24,
            &state.roster,
        )?;
        Ok(SharedRidgeCircuitInputV1 {
            circuit_binding: self.binding,
            digest: shared_ridge_circuit_binding::input_digest(self.binding, &batch),
            batch,
        })
    }
}

impl SharedRidgeCircuitStateV1 {
    pub(crate) async fn revalidate(
        &mut self,
        owners: &[SharedRidgeCircuitOwnersV1<'_>],
        now: u64,
    ) -> Result<(), SharedRidgeCircuitErrorV1> {
        validate_owner_set(&self.members, owners)?;
        for member in &mut self.members {
            let owner = member_owner(member, owners)?;
            member
                .replay
                .revalidate_ridge_source(&member.source, owner.ledger, now)
                .await?;
            let digest = member
                .loaded
                .with_head(owner.artifacts, now, CellHeadV1::head_digest)
                .map_err(SharedRidgeCellErrorV1::from)?;
            if digest != member.head_digest {
                return Err(SharedRidgeCircuitErrorV1::Binding("current artifact head"));
            }
        }
        Ok(())
    }
}

fn validate_owner_set(
    members: &[SharedRidgeCircuitMemberStateV1],
    owners: &[SharedRidgeCircuitOwnersV1<'_>],
) -> Result<(), SharedRidgeCircuitErrorV1> {
    let expected = members
        .iter()
        .map(|member| member.source.profile.cell_id())
        .collect::<BTreeSet<_>>();
    let actual = owners
        .iter()
        .map(|owner| &owner.cell_id)
        .collect::<BTreeSet<_>>();
    if expected.len() != members.len() || actual.len() != owners.len() || expected != actual {
        return Err(SharedRidgeCircuitErrorV1::Binding("exact owner roster"));
    }
    Ok(())
}

fn member_owner<'a, 'b>(
    member: &SharedRidgeCircuitMemberStateV1,
    owners: &'a [SharedRidgeCircuitOwnersV1<'b>],
) -> Result<&'a SharedRidgeCircuitOwnersV1<'b>, SharedRidgeCircuitErrorV1> {
    owners
        .iter()
        .find(|owner| owner.cell_id == *member.source.profile.cell_id())
        .ok_or(SharedRidgeCircuitErrorV1::Binding("missing Cell owner"))
}
