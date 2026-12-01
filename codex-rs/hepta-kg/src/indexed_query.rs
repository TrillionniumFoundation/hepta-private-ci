//! Query indexes for the lifetime of one already selected source cut.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::StableId;

use super::KnowledgeGenerationErrorV2;
use super::KnowledgeGenerationV2;
use super::KnowledgeRelationKindV2;
use super::KnowledgeRelationQueryV2;
use super::KnowledgeRelationQueryWorkV2;
use super::KnowledgeRelationResultV2;
use super::collect_relation_query_edges;
use super::relation_query_result;
use super::select_relation_query;

/// An immutable, validated generation that can serve repeated sparse queries.
///
/// The index does not establish that a source cut is still current, and it
/// grants no authority. The owner is responsible for choosing the generation
/// at its read boundary. Time-dependent support is evaluated for every query.
#[derive(Debug)]
pub struct VerifiedKnowledgeGenerationV2 {
    generation: KnowledgeGenerationV2,
    positions_by_endpoint: BTreeMap<StableId, Vec<usize>>,
    relation_kinds: BTreeSet<KnowledgeRelationKindV2>,
}

impl VerifiedKnowledgeGenerationV2 {
    pub fn new(generation: KnowledgeGenerationV2) -> Result<Self, KnowledgeGenerationErrorV2> {
        generation.validate()?;
        let mut positions_by_endpoint = BTreeMap::<StableId, Vec<usize>>::new();
        let mut relation_kinds = BTreeSet::new();
        for (position, edge) in generation.edges.iter().enumerate() {
            let identity = &edge.identity;
            positions_by_endpoint
                .entry(identity.source_node_id.clone())
                .or_default()
                .push(position);
            if identity.target_node_id != identity.source_node_id {
                positions_by_endpoint
                    .entry(identity.target_node_id.clone())
                    .or_default()
                    .push(position);
            }
            relation_kinds.insert(identity.relation.clone());
        }
        Ok(Self {
            generation,
            positions_by_endpoint,
            relation_kinds,
        })
    }

    pub fn generation(&self) -> &KnowledgeGenerationV2 {
        &self.generation
    }

    pub fn relation_kinds(&self) -> &BTreeSet<KnowledgeRelationKindV2> {
        &self.relation_kinds
    }

    pub fn query_relations(
        &self,
        query: KnowledgeRelationQueryV2,
    ) -> Result<KnowledgeRelationResultV2, KnowledgeGenerationErrorV2> {
        self.query::<false>(query).map(|(result, _work)| result)
    }

    /// Reports per-query work; generation validation happened at construction.
    pub fn query_relations_with_work(
        &self,
        query: KnowledgeRelationQueryV2,
    ) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeGenerationErrorV2>
    {
        self.query::<true>(query)
    }

    fn query<const MEASURE_WORK: bool>(
        &self,
        query: KnowledgeRelationQueryV2,
    ) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeGenerationErrorV2>
    {
        let selection = select_relation_query(&self.generation, &query)?;
        // Sorted positions deduplicate edges reached from multiple seeds while
        // keeping the full-scan ordering, including its omission receipts.
        let positions = selection
            .seeds
            .iter()
            .filter_map(|seed| self.positions_by_endpoint.get(seed))
            .flat_map(|positions| positions.iter().copied())
            .collect::<BTreeSet<_>>();
        let mut work = KnowledgeRelationQueryWorkV2::default();
        let mut visibility = BTreeMap::<&StableId, bool>::new();
        let (edges, omitted_count) = collect_relation_query_edges::<MEASURE_WORK>(
            positions
                .into_iter()
                .map(|index| &self.generation.edges[index]),
            query.valid_at_unix_seconds,
            selection.maximum_edges,
            &mut work,
            |identity, work| {
                if !selection.relation_kinds.is_empty()
                    && !selection.relation_kinds.contains(&identity.relation)
                {
                    return false;
                }
                query.valid_at_unix_seconds.is_none_or(|at| {
                    [&identity.source_node_id, &identity.target_node_id]
                        .into_iter()
                        .all(|id| {
                            *visibility.entry(id).or_insert_with(|| {
                                if MEASURE_WORK {
                                    work.visibility_nodes_scanned =
                                        work.visibility_nodes_scanned.saturating_add(1);
                                }
                                let nodes = &self.generation.nodes;
                                nodes
                                    .binary_search_by(|node| node.node_id.cmp(id))
                                    .ok()
                                    .is_some_and(|index| {
                                        nodes[index].supports.iter().any(|support| {
                                            if MEASURE_WORK {
                                                work.visibility_supports_inspected = work
                                                    .visibility_supports_inspected
                                                    .saturating_add(1);
                                            }
                                            support.visible_at(at)
                                        })
                                    })
                            })
                        })
                })
            },
        );
        let result = relation_query_result(query, selection.request_digest, edges, omitted_count);
        Ok((result, work))
    }
}
