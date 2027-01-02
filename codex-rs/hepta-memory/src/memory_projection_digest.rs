//! The shared write/reopen projection digest boundary.

use codex_hepta_contracts::Sha256Digest;

use crate::CognitiveStoreError;
use crate::cognitive_kg_store::ProjectionEdge;
use crate::cognitive_kg_store::ProjectionHead;
use crate::cognitive_kg_store::ProjectionNode;

#[cfg(feature = "hia-native")]
#[path = "memory_projection_digest_native.rs"]
mod native;

pub(crate) fn input_heads_digest(
    scope: &str,
    heads: &[ProjectionHead],
) -> Result<Sha256Digest, CognitiveStoreError> {
    #[cfg(feature = "hia-native")]
    {
        native::input_heads_digest(scope, heads)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        Ok(crate::cognitive_kg_store::input_heads_digest(scope, heads))
    }
}

pub(crate) fn output_digest(
    scope: &str,
    nodes: &[ProjectionNode],
    edges: &[ProjectionEdge],
) -> Result<Sha256Digest, CognitiveStoreError> {
    #[cfg(feature = "hia-native")]
    {
        native::output_digest(scope, nodes, edges)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        Ok(crate::cognitive_kg_store::output_digest(
            scope, nodes, edges,
        ))
    }
}
