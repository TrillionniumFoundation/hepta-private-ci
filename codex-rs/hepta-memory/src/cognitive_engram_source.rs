//! Engram CURRENT derived from the existing Memory/KG owner's durable cut.
//!
//! Publication uses the original Memory/KG transaction and immutable generation
//! receipts. Revocation remains `CognitiveStore::forget_with_kg`: it never calls
//! this projection and cannot be blocked by an Engram limit or conversion error.
//! No database, CURRENT file, signing authority, or second writer is introduced.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_cognitive_types::RecordState;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_kg::publish_generation;
use codex_hepta_memory_retrieval::EngramNodeV1;
use codex_hepta_memory_retrieval::EngramPopulationV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_memory_retrieval::EngramSupportV1;
use codex_hepta_memory_retrieval::SynapseRelationV1;
use codex_hepta_memory_retrieval::SynapseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::CognitiveWriteReceipt;
use crate::DurableCognitiveSnapshot;
use crate::KgFactSetDraft;
use crate::MemoryDraft;
use crate::MemoryRevisionDraft;
use crate::SourceDraft;
use crate::StableMemoryId;
use crate::cognitive_intelligence_writer::CorrectionTarget;
use crate::cognitive_kg_store::load_canonical_generation_tx;
use crate::cognitive_kg_store::load_canonical_projection_tx;
use crate::cognitive_store::unavailable;

// Explicit product policy, not trained weights. Each live KG occurrence is a
// semantic node with its exact Memory revision support. V2 uses zero threshold
// so an admitted positive query drive can seed the original dynamics. A unit
// threshold made every node remain zero: direct drive is clamped to one and
// recurrent activation starts at zero. The original retrieval score/risk gates,
// dynamics minimum activation, sparsity and resource bounds remain in force.
// Confidence is one. Edges are unit weight (negative for contradictions and
// inhibition). Unknown KG predicates retain associative meaning; grouped edges
// bind every original relation/occurrence in their support digest. The version
// binds this policy into source_digest and invalidates retained V1 projections.
const PROFILE: &[u8] = b"hepta.sqlite.engram.kg-occurrences:v2:threshold=0:confidence=1:weight=unit:unknown=associative";

/// An explicit Engram publication may create or CAS-correct real Memory facts.
/// The original `forget_with_kg` is the unconditional source-revocation path.
pub enum CognitiveEngramMutationV1<'a> {
    Remember {
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    },
    Correct {
        memory_id: &'a StableMemoryId,
        expected_revision: u64,
        source: &'a SourceDraft,
        draft: &'a MemoryRevisionDraft,
        facts: &'a KgFactSetDraft,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CognitiveEngramPublicationV1 {
    pub write: CognitiveWriteReceipt,
    pub source: CurrentCognitiveEngramSourceV1,
}

/// One coherent, owner-observed source cut. A retained value is historical;
/// `revalidate_current_engram_source` rereads the real owner before reuse.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CurrentCognitiveEngramSourceV1 {
    cut: DurableCognitiveSnapshot,
    generation: u64,
    publication_digest: Digest32,
    source_digest: Digest32,
    graph: EngramSnapshotV1,
}

// Only these projection outcomes may be unavailable without invalidating the
// attached owner. Storage, ledger and KG receipt errors remain the original Err.
enum EngramProjectionUnavailable {
    NotPublished,
    Unrepresentable(String),
}

type EngramSourceProjection = Result<CurrentCognitiveEngramSourceV1, EngramProjectionUnavailable>;

impl CurrentCognitiveEngramSourceV1 {
    pub fn cut(&self) -> &DurableCognitiveSnapshot {
        &self.cut
    }

    pub fn generation(&self) -> u64 {
        self.generation
    }

    pub fn publication_digest(&self) -> Digest32 {
        self.publication_digest
    }

    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }

    /// Bind only the five owner-observed components of the caller's full
    /// context. The other owners' fields remain the host's responsibility.
    /// This never manufactures a complete current sixteen-field provider.
    pub fn bind_context(
        &self,
        vector: LaneCGenerationVectorV1,
        acquired_at_unix_ms: u64,
        lease_expires_unix_ms: u64,
    ) -> Result<EngramSnapshotV1, CognitiveStoreError> {
        let bound = self
            .cut
            .bind_context(vector, acquired_at_unix_ms, lease_expires_unix_ms)
            .map_err(|error| CognitiveStoreError::Conflict(error.to_string()))?;
        let digest = bound.snapshot_key().vector_digest;
        let mut nodes = self.graph.nodes.clone();
        let mut synapses = self.graph.synapses.clone();
        for node in &mut nodes {
            node.generation_vector_digest = digest;
        }
        for edge in &mut synapses {
            edge.generation_vector_digest = digest;
        }
        EngramSnapshotV1::new(digest, self.source_digest, nodes, synapses)
            .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))
    }
}

impl CognitiveStore {
    /// Explicitly publish a representable Engram source in the same original
    /// Memory/KG transaction. A stale owner cut or projection failure rolls this
    /// new API back. The existing Memory writer APIs and their error order are
    /// unchanged and do not depend on Engram availability.
    pub async fn publish_engram_source(
        &self,
        access: &CognitiveAccess,
        expected: &DurableCognitiveSnapshot,
        mutation: CognitiveEngramMutationV1<'_>,
        now_unix_seconds: i64,
    ) -> Result<CognitiveEngramPublicationV1, CognitiveStoreError> {
        let scope = match &mutation {
            CognitiveEngramMutationV1::Remember { draft, .. } => draft.revision.scope.clone(),
            CognitiveEngramMutationV1::Correct { draft, .. } => draft.scope.clone(),
        };
        self.authorize(access, &scope)?;
        if now_unix_seconds < 0 {
            return Err(CognitiveStoreError::Invalid(
                "negative snapshot time".to_string(),
            ));
        }
        if now_unix_seconds < expected.observed_at_unix_seconds() {
            return Err(CognitiveStoreError::Invalid(
                "snapshot clock regressed".to_string(),
            ));
        }
        let mut transaction = self.begin_write_transaction().await?;
        let result: Result<_, CognitiveStoreError> = async {
            let current = self
                .lane_c_snapshot_tx(transaction.transaction(), &scope, now_unix_seconds)
                .await?;
            if current.cut_digest() != expected.cut_digest() {
                return Err(CognitiveStoreError::Conflict(
                    "Engram source predecessor changed".to_string(),
                ));
            }
            let write = match mutation {
                CognitiveEngramMutationV1::Remember {
                    source,
                    draft,
                    facts,
                } => {
                    self.remember_with_kg_tx(
                        transaction.transaction(),
                        access,
                        source,
                        draft,
                        facts,
                    )
                    .await?
                }
                CognitiveEngramMutationV1::Correct {
                    memory_id,
                    expected_revision,
                    source,
                    draft,
                    facts,
                } => {
                    self.correct_with_kg_tx(
                        transaction.transaction(),
                        access,
                        CorrectionTarget {
                            memory_id,
                            expected_revision,
                        },
                        source,
                        draft,
                        facts,
                    )
                    .await?
                }
            };
            let source = self
                .current_engram_source_tx(transaction.transaction(), &scope, now_unix_seconds)
                .await?;
            Ok(CognitiveEngramPublicationV1 { write, source })
        }
        .await;
        transaction.finish(result).await
    }

    /// Reconstruct CURRENT from actual owner rows and publication receipts in
    /// one read transaction. A missing/invalid/unrepresentable source is an
    /// error; no cached graph or empty bootstrap is substituted.
    pub async fn read_current_engram_source(
        &self,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        now_unix_seconds: i64,
    ) -> Result<CurrentCognitiveEngramSourceV1, CognitiveStoreError> {
        self.authorize(access, scope)?;
        if now_unix_seconds < 0 {
            return Err(CognitiveStoreError::Invalid(
                "negative snapshot time".to_string(),
            ));
        }
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let source = self
            .current_engram_source_tx(&mut transaction, scope, now_unix_seconds)
            .await?;
        transaction.commit().await.map_err(unavailable)?;
        Ok(source)
    }

    /// Read an optional projection while retaining the original owner error
    /// boundary. `None` means no publication or a valid KG cut that cannot be
    /// represented as Engram. Storage, ledger, receipt and I/O failures are Err.
    /// The source and its durable cut are observed in one read transaction.
    pub async fn read_current_engram_source_if_available(
        &self,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        now_unix_seconds: i64,
    ) -> Result<Option<CurrentCognitiveEngramSourceV1>, CognitiveStoreError> {
        self.authorize(access, scope)?;
        if now_unix_seconds < 0 {
            return Err(CognitiveStoreError::Invalid(
                "negative snapshot time".to_string(),
            ));
        }
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let projection = self
            .project_current_engram_source_tx(&mut transaction, scope, now_unix_seconds)
            .await?;
        transaction.commit().await.map_err(unavailable)?;
        Ok(projection.ok())
    }

    /// Fail closed after any actual correction, revocation, expiry or scope
    /// change. A historical graph alone can never satisfy this reread.
    pub async fn revalidate_current_engram_source(
        &self,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        expected: &CurrentCognitiveEngramSourceV1,
        now_unix_seconds: i64,
    ) -> Result<CurrentCognitiveEngramSourceV1, CognitiveStoreError> {
        if now_unix_seconds < expected.cut.observed_at_unix_seconds() {
            return Err(CognitiveStoreError::Invalid(
                "snapshot clock regressed".to_string(),
            ));
        }
        let current = self
            .read_current_engram_source(access, scope, now_unix_seconds)
            .await?;
        if current.source_digest != expected.source_digest {
            return Err(CognitiveStoreError::Conflict(
                "Engram CURRENT changed".to_string(),
            ));
        }
        Ok(current)
    }

    async fn current_engram_source_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        scope: &CognitiveScope,
        now_unix_seconds: i64,
    ) -> Result<CurrentCognitiveEngramSourceV1, CognitiveStoreError> {
        match self
            .project_current_engram_source_tx(transaction, scope, now_unix_seconds)
            .await?
        {
            Ok(source) => Ok(source),
            Err(EngramProjectionUnavailable::NotPublished) => Err(
                CognitiveStoreError::Unavailable("no committed KG source publication".to_string()),
            ),
            Err(EngramProjectionUnavailable::Unrepresentable(message)) => {
                Err(CognitiveStoreError::Unavailable(message))
            }
        }
    }

    async fn project_current_engram_source_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        scope: &CognitiveScope,
        now_unix_seconds: i64,
    ) -> Result<EngramSourceProjection, CognitiveStoreError> {
        let cut = self
            .lane_c_snapshot_tx(transaction, scope, now_unix_seconds)
            .await?;
        let generation = cut.frontiers().knowledge_graph.get() - 1;
        if generation == 0 {
            return Ok(Err(EngramProjectionUnavailable::NotPublished));
        }
        let projection_scope = scope.projection_key();
        let number = i64::try_from(generation)
            .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
        let (canonical, raw_nodes, raw_edges) =
            load_canonical_projection_tx(transaction, &projection_scope, number).await?;
        let predecessor = if number == 1 {
            None
        } else {
            Some(load_canonical_generation_tx(transaction, &projection_scope, number - 1).await?)
        };
        let publication = publish_generation(predecessor.as_ref(), &canonical)
            .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
        let stored: String = sqlx::query_scalar(
            "SELECT publication_sha256 FROM kg_projection_generation_semantics WHERE projection_scope = ? AND generation = ?",
        ).bind(&projection_scope).bind(number).fetch_one(&mut **transaction).await.map_err(unavailable)?;
        if stored != publication.publication_digest.to_string() {
            return Err(CognitiveStoreError::Corrupt(
                "Engram KG publication receipt mismatch".to_string(),
            ));
        }
        let mut identity = PROFILE.to_vec();
        identity.extend_from_slice(cut.cut_digest().as_array());
        identity.extend_from_slice(canonical.generation_digest.as_array());
        identity.extend_from_slice(publication.publication_digest.as_array());
        let source_digest = Digest32::of_bytes(&identity);
        let live: BTreeSet<_> = cut
            .snapshot()
            .records
            .iter()
            .filter(|record| record.state == RecordState::Live)
            .map(|record| (record.record_id.as_str(), record.revision.get()))
            .collect();
        let mut visible = BTreeSet::new();
        let mut nodes = Vec::new();
        for node in raw_nodes {
            let revision = u64::try_from(node.memory_revision)
                .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
            if !live.contains(&(node.memory_id.as_str(), revision))
                || node.valid_from > now_unix_seconds
                || node.valid_to.is_some_and(|until| now_unix_seconds >= until)
            {
                continue;
            }
            visible.insert(node.node_id.clone());
            nodes.push(EngramNodeV1 {
                node_id: StableId::new(node.node_id)
                    .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
                population: EngramPopulationV1::SemanticConcept,
                support: vec![EngramSupportV1 {
                    record_id: StableId::new(node.memory_id)
                        .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
                    record_revision: Revision::new(revision)
                        .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
                }],
                threshold: FixedQ32::ZERO,
                confidence: ProbabilityQ32::ONE,
                generation_vector_digest: source_digest,
            });
        }
        let mut groups = BTreeMap::<(String, String, SynapseRelationV1), Vec<u8>>::new();
        for edge in raw_edges {
            let revision = u64::try_from(edge.memory_revision)
                .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
            if !live.contains(&(edge.memory_id.as_str(), revision))
                || edge.valid_from > now_unix_seconds
                || edge.valid_to.is_some_and(|until| now_unix_seconds >= until)
            {
                continue;
            }
            if !visible.contains(&edge.from_node_id) || !visible.contains(&edge.to_node_id) {
                return Err(CognitiveStoreError::Corrupt(
                    "Engram live relation has no live endpoint".to_string(),
                ));
            }
            let relation = match edge.relation.as_str() {
                "causes" => SynapseRelationV1::Causal,
                "procedure_step" => SynapseRelationV1::Procedural,
                "contradicts" => SynapseRelationV1::Contradicts,
                "supports" => SynapseRelationV1::Supports,
                "temporal_before" => SynapseRelationV1::Temporal,
                "predicts" => SynapseRelationV1::Predictive,
                "inhibits" => SynapseRelationV1::Inhibitory,
                _ => SynapseRelationV1::Associative,
            };
            let bytes = groups
                .entry((edge.from_node_id, edge.to_node_id, relation))
                .or_default();
            for part in [
                edge.edge_id.as_bytes(),
                edge.relation.as_bytes(),
                edge.source_id.as_bytes(),
            ] {
                bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
                bytes.extend_from_slice(part);
            }
            bytes.extend_from_slice(&edge.source_revision.to_be_bytes());
        }
        let mut synapses = Vec::with_capacity(groups.len());
        for ((source, target, relation), mut support) in groups {
            support.extend_from_slice(source_digest.as_array());
            synapses.push(SynapseV1 {
                source_node_id: StableId::new(source)
                    .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
                target_node_id: StableId::new(target)
                    .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
                relation,
                weight: if matches!(
                    relation,
                    SynapseRelationV1::Contradicts | SynapseRelationV1::Inhibitory
                ) {
                    FixedQ32::from_raw(-FixedQ32::ONE.raw())
                } else {
                    FixedQ32::ONE
                },
                support_digest: Digest32::of_bytes(&support),
                generation_vector_digest: source_digest,
            });
        }
        let graph = match EngramSnapshotV1::new(source_digest, source_digest, nodes, synapses) {
            Ok(graph) => graph,
            Err(error) => {
                return Ok(Err(EngramProjectionUnavailable::Unrepresentable(
                    error.to_string(),
                )));
            }
        };
        Ok(Ok(CurrentCognitiveEngramSourceV1 {
            cut,
            generation,
            publication_digest: publication.publication_digest,
            source_digest,
            graph,
        }))
    }
}

#[cfg(test)]
#[path = "cognitive_engram_source_tests.rs"]
mod tests;
