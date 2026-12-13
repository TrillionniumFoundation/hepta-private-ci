//! Constructor inputs for a validated V1 neural-circuit candidate.

use codex_hepta_contracts::Sha256Digest;

use crate::CircuitEdgeV1;
use crate::CircuitNodeV1;

/// Unvalidated inputs consumed by NeuralCircuitCandidateV1::new.
///
/// This is only an in-process argument bundle. The candidate keeps its existing
/// serialized fields, canonical ordering, validation and digest representation.
pub struct NeuralCircuitCandidateInputV1 {
    pub circuit_id: String,
    pub version: u32,
    pub predecessor_digest: Option<Sha256Digest>,
    pub entry_node: String,
    pub nodes: Vec<CircuitNodeV1>,
    pub edges: Vec<CircuitEdgeV1>,
    pub capability_set: Vec<String>,
    pub route_policy_digest: Sha256Digest,
    pub parameter_bundle_digest: Sha256Digest,
    pub resource_profile_digest: Sha256Digest,
}
