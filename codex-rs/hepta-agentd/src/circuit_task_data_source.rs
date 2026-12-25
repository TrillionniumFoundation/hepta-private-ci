//! Explicit host source pins. Registration does not prove human consent or
//! authenticate an external teacher; those remain the upstream source owner's work.

use std::collections::BTreeMap;

use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateMaskV1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::json;

use crate::AgentdIdentity;
use crate::CircuitCellErrorV1;
use crate::CircuitTaskErrorV1 as Error;

#[derive(Clone, Debug)]
pub struct CircuitTaskRunSourceV1 {
    pub run_id: StableId,
    pub issuer_id: StableId,
    pub authenticated_scope: Digest32,
    pub principal_digest: Digest32,
    /// This profile uses the original RunStart admitted-source digest as its frontier.
    pub source_frontier: Digest32,
    pub objective_digest: Digest32,
    pub ndu_snapshot_digest: Digest32,
    pub observation: Vec<u8>,
    pub lease_duration_ms: u64,
}

#[derive(Clone, Debug)]
pub enum CircuitTaskDataSourceV1 {
    Root,
    /// The original driver must supply the committed producer result. Joined
    /// inputs and implicit text-to-latent conversions are not part of this profile.
    Predecessor {
        cell_id: StableId,
        bundle_digest: Digest32,
        state_schema_digest: Digest32,
    },
}

#[derive(Clone, Debug)]
pub struct CircuitTaskNodeSourceV1 {
    pub program_id: String,
    pub node_id: String,
    pub cell: CellDefinitionV1,
    pub candidates: Vec<CellCandidateMaskV1>,
    pub source: CircuitTaskDataSourceV1,
}

impl CircuitTaskRunSourceV1 {
    pub(super) fn scope(
        &self,
        identity: &AgentdIdentity,
        cell_id: &StableId,
    ) -> Result<CellScopeV1, Error> {
        Ok(CellScopeV1 {
            agent_id: StableId::new(identity.agent_id.as_str())
                .map_err(|_| Error::InvalidBinding)?,
            cell_id: cell_id.clone(),
            run_id: self.run_id.clone(),
            principal_digest: self.principal_digest,
        })
    }
}

type Sources = (
    BTreeMap<StableId, CircuitTaskRunSourceV1>,
    BTreeMap<(String, String), CircuitTaskNodeSourceV1>,
    Digest32,
);

pub(super) fn validate_sources(
    identity: &AgentdIdentity,
    runs: Vec<CircuitTaskRunSourceV1>,
    nodes: Vec<CircuitTaskNodeSourceV1>,
) -> Result<Sources, Error> {
    if identity.spawn_generation == 0
        || !(1..=64).contains(&runs.len())
        || !(1..=256).contains(&nodes.len())
    {
        return Err(Error::InvalidBinding);
    }
    let mut run_map = BTreeMap::new();
    for run in runs {
        if run.run_id.as_str().len() > 128
            || run.observation.len() > 65_536
            || !(1..=3_600_000).contains(&run.lease_duration_ms)
            || [
                run.authenticated_scope,
                run.principal_digest,
                run.source_frontier,
                run.objective_digest,
                run.ndu_snapshot_digest,
            ]
            .iter()
            .any(|pin| pin.is_zero())
            || run_map.insert(run.run_id.clone(), run).is_some()
        {
            return Err(Error::InvalidBinding);
        }
    }
    let mut node_map = BTreeMap::new();
    for node in nodes {
        node.cell
            .semantic_digest()
            .map_err(CircuitCellErrorV1::from)?;
        if [&node.program_id, &node.node_id]
            .iter()
            .any(|id| id.is_empty() || id.len() > 128 || id.chars().any(char::is_control))
            || node.candidates.len() != node.cell.candidates.len()
            || node
                .candidates
                .iter()
                .zip(&node.cell.candidates)
                .any(|(mask, candidate)| {
                    mask.candidate_id != candidate.candidate_id
                        || (candidate.kind == CellCandidateKindV1::Abstain && !mask.allowed)
                })
            || node_map
                .insert((node.program_id.clone(), node.node_id.clone()), node)
                .is_some()
        {
            return Err(Error::InvalidBinding);
        }
    }
    for node in node_map.values() {
        if let CircuitTaskDataSourceV1::Predecessor {
            cell_id,
            bundle_digest,
            state_schema_digest,
        } = &node.source
            && !node_map.values().any(|producer| {
                producer.cell.cell_id == *cell_id
                    && producer.cell.bundle_digest == *bundle_digest
                    && producer.cell.state_schema_digest == *state_schema_digest
            })
        {
            return Err(Error::InvalidBinding);
        }
    }
    let run_pins = run_map.values().map(|run| json!({
        "run": run.run_id.to_string(), "issuer": run.issuer_id.to_string(), "authenticated_scope": run.authenticated_scope.to_string(),
        "principal": run.principal_digest.to_string(), "frontier": run.source_frontier.to_string(),
        "objective": run.objective_digest.to_string(), "ndu": run.ndu_snapshot_digest.to_string(),
        "observation": Digest32::of_bytes(&run.observation).to_string(), "lease_ms": run.lease_duration_ms,
    })).collect::<Vec<_>>();
    let node_pins = node_map.values().map(|node| {
        let definition = node.cell.semantic_digest().map_err(CircuitCellErrorV1::from)?;
        let source = match &node.source {
            CircuitTaskDataSourceV1::Root => json!({"kind": "root"}),
            CircuitTaskDataSourceV1::Predecessor { cell_id, bundle_digest, state_schema_digest } => json!({
                "kind": "predecessor", "cell": cell_id.to_string(), "bundle": bundle_digest.to_string(), "state": state_schema_digest.to_string(),
            }),
        };
        Ok(json!({"program": node.program_id, "node": node.node_id, "definition": definition.to_string(),
            "masks": node.candidates.iter().map(|m| (m.candidate_id.to_string(), m.allowed)).collect::<Vec<_>>(),
            "source": source,
        }))
    }).collect::<Result<Vec<_>, Error>>()?;
    let encoded = serde_json::to_vec(&json!({"schema": "hepta.circuit.task-data-profile.v1",
        "agent": identity.agent_id.as_str(), "spawn_generation": identity.spawn_generation,
        "runs": run_pins, "nodes": node_pins,
    }))
    .map_err(|_| Error::InvalidBinding)?;
    Ok((run_map, node_map, Digest32::of_bytes(&encoded)))
}
