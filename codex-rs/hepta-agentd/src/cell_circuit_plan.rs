//! Frozen interpretation of one observed Cell state and one action readout.
//! The policy chooses a first maximum logit or the explicit abstention edge.
//! It never converts logits into probabilities or grants an effect capability.

use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitNodeRoleV2;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::IdProfileV1;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::cell_circuit_runtime::CellCircuitErrorV1;

pub const CELL_CIRCUIT_PROFILE_V1: &str = "agentd-witnessed-cell-action-circuit-v1";

/// Supplied by the host together with an independently admitted Cell owner and
/// a concrete cold-loaded action head. All routes enter the frozen policy hash.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellCircuitRoutePlanV1 {
    pub source_scope: CellScopeV1,
    pub observe_node_id: String,
    pub decide_node_id: String,
    pub observe_edge_id: String,
    /// In exactly the same order as the head binding's candidate IDs.
    pub action_edge_ids: Vec<String>,
    pub abstain_edge_id: String,
}

impl CellCircuitRoutePlanV1 {
    pub fn policy_digest(
        &self,
        binding: &CellActionHeadBindingV1,
    ) -> Result<Sha256Digest, CellCircuitErrorV1> {
        if self.source_scope.principal_digest.is_zero()
            || self.observe_node_id == self.decide_node_id
            || self.action_edge_ids.len() != binding.spec.candidate_ids.len()
            || !(1..=16).contains(&self.action_edge_ids.len())
        {
            return Err(CellCircuitErrorV1::Invalid("Cell Circuit route dimensions"));
        }
        let names = [
            &self.observe_node_id,
            &self.decide_node_id,
            &self.observe_edge_id,
            &self.abstain_edge_id,
        ];
        if names.into_iter().chain(&self.action_edge_ids).any(|name| {
            name.is_empty() || name.len() > 256 || name.trim() != name || name.contains('\0')
        }) || self
            .action_edge_ids
            .iter()
            .enumerate()
            .any(|(index, edge)| {
                edge == &self.abstain_edge_id || self.action_edge_ids[..index].contains(edge)
            })
        {
            return Err(CellCircuitErrorV1::Invalid("Cell Circuit route identities"));
        }
        let bytes = serde_json::to_vec(&(
            CELL_CIRCUIT_PROFILE_V1,
            "first-maximum-q24-or-explicit-abstain",
            self.source_scope.agent_id.as_str(),
            self.source_scope.cell_id.as_str(),
            self.source_scope.run_id.as_str(),
            self.source_scope.principal_digest.into_array(),
            &self.observe_node_id,
            &self.decide_node_id,
            &self.observe_edge_id,
            &self.action_edge_ids,
            &self.abstain_edge_id,
            binding.binding_digest.into_array(),
        ))
        .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit route encoding"))?;
        Ok(Sha256Digest::for_bytes(&bytes))
    }

    pub(crate) fn validate_definition(
        &self,
        binding: &CellActionHeadBindingV1,
        definition: &CircuitDefinitionV2,
    ) -> Result<(), CellCircuitErrorV1> {
        definition.validate()?;
        if definition.route_policy_digest != self.policy_digest(binding)?
            || definition.parameter_bundle_digest != sha(binding.spec.artifact_digest)?
        {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit frozen policy/head",
            ));
        }
        for (id, role) in [
            (&self.observe_node_id, CircuitNodeRoleV2::Observe),
            (&self.decide_node_id, CircuitNodeRoleV2::Decide),
        ] {
            if !definition
                .nodes
                .iter()
                .any(|node| &node.node_id == id && node.role == role)
            {
                return Err(CellCircuitErrorV1::Invalid("Cell Circuit node role"));
            }
        }
        let Some(observe) = definition
            .edges
            .iter()
            .find(|edge| edge.edge_id == self.observe_edge_id)
        else {
            return Err(CellCircuitErrorV1::Invalid("Cell Circuit Observe edge"));
        };
        if observe.from_node != self.observe_node_id
            || observe.to_node != self.decide_node_id
            || observe.feedback_round_delay.is_some()
            || observe.condition_digest.is_some()
        {
            return Err(CellCircuitErrorV1::Invalid("Cell Circuit Observe flow"));
        }
        for id in self
            .action_edge_ids
            .iter()
            .chain(std::iter::once(&self.abstain_edge_id))
        {
            if !definition.edges.iter().any(|edge| {
                &edge.edge_id == id
                    && edge.from_node == self.decide_node_id
                    && edge.condition_digest.is_none()
            }) {
                return Err(CellCircuitErrorV1::Invalid("Cell Circuit action route"));
            }
        }
        let abstention = definition
            .edges
            .iter()
            .find(|edge| edge.edge_id == self.abstain_edge_id)
            .ok_or(CellCircuitErrorV1::Invalid("Cell Circuit abstention route"))?;
        if !definition.nodes.iter().any(|node| {
            node.node_id == abstention.to_node && node.role == CircuitNodeRoleV2::ExitAbstain
        }) {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit abstention must terminate without an effect",
            ));
        }
        Ok(())
    }
}

/// A lookup of an exact committed checkpoint, never an instruction to query
/// whichever Cell state happens to be latest after a restart.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CellCircuitObserveRequestV1 {
    pub operation_id: String,
    pub semantic_request_digest: [u8; 32],
    pub checkpoint_digest: [u8; 32],
}

impl CellCircuitObserveRequestV1 {
    /// Use these exact bytes as the entry activation's input commitment.
    pub fn input_digest(&self) -> Result<Sha256Digest, CellCircuitErrorV1> {
        Ok(Sha256Digest::for_bytes(&self.to_bytes()?))
    }

    pub(crate) fn to_bytes(&self) -> Result<Vec<u8>, CellCircuitErrorV1> {
        StableId::with_profile(&self.operation_id, IdProfileV1::Stable)
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit source operation"))?;
        if self.semantic_request_digest == [0; 32] || self.checkpoint_digest == [0; 32] {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit source commitment",
            ));
        }
        serde_json::to_vec(&(CELL_CIRCUIT_PROFILE_V1, self))
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit source encoding"))
    }

    pub(crate) fn from_bytes(bytes: &[u8]) -> Result<Self, CellCircuitErrorV1> {
        if bytes.len() > 1024 {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit source request byte limit",
            ));
        }
        let (profile, value): (String, Self) = serde_json::from_slice(bytes)
            .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit source request decoding"))?;
        if profile != CELL_CIRCUIT_PROFILE_V1 || value.to_bytes()? != bytes {
            return Err(CellCircuitErrorV1::Invalid(
                "Cell Circuit source request is not canonical",
            ));
        }
        Ok(value)
    }
}

pub(super) fn sha(digest: Digest32) -> Result<Sha256Digest, CellCircuitErrorV1> {
    Sha256Digest::parse(digest.to_string())
        .map_err(|_| CellCircuitErrorV1::Invalid("Cell Circuit digest"))
}
