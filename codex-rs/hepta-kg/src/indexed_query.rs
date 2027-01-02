//! Query indexes for the lifetime of one already selected source cut.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::StableId;

use super::KnowledgeGenerationErrorV2;
use super::KnowledgeGenerationV2;
use super::KnowledgeQueryAdmissionErrorV2;
use super::KnowledgeRelationKindV2;
use super::KnowledgeRelationQueryV2;
use super::KnowledgeRelationQueryWorkV2;
use super::KnowledgeRelationResultV2;
use super::SupportWorkBudget;
use super::admit_external_query_shape;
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
        self.query::<false>(query, SupportWorkBudget::default())
            .map(|(result, _work)| result)
            .map_err(KnowledgeQueryAdmissionErrorV2::into_generation_error)
    }

    /// Reports per-query work; generation validation happened at construction.
    pub fn query_relations_with_work(
        &self,
        query: KnowledgeRelationQueryV2,
    ) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeGenerationErrorV2>
    {
        self.query::<true>(query, SupportWorkBudget::default())
            .map_err(KnowledgeQueryAdmissionErrorV2::into_generation_error)
    }

    /// Budgeted indexed query with the existing generation error surface.
    pub fn query_relations_with_work_budget(
        &self,
        query: KnowledgeRelationQueryV2,
        maximum_support_work: u64,
    ) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeGenerationErrorV2>
    {
        self.query_relations_external(query, Some(maximum_support_work))
            .map_err(KnowledgeQueryAdmissionErrorV2::into_generation_error)
    }

    /// Budgeted external query. Exhaustion returns no partial receipt.
    /// Generation validation and index construction remain separate owner work.
    /// Result hashing is also separate; the support budget does not bound total CPU
    /// time or memory use.
    pub fn query_relations_external(
        &self,
        query: KnowledgeRelationQueryV2,
        maximum_support_work: Option<u64>,
    ) -> Result<
        (KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2),
        KnowledgeQueryAdmissionErrorV2,
    > {
        let budget = SupportWorkBudget::external(maximum_support_work)?;
        admit_external_query_shape(&query)?;
        self.query::<true>(query, budget)
    }

    fn query<const MEASURE_WORK: bool>(
        &self,
        query: KnowledgeRelationQueryV2,
        mut budget: SupportWorkBudget,
    ) -> Result<
        (KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2),
        KnowledgeQueryAdmissionErrorV2,
    > {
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
            &mut budget,
            |identity, work, budget| {
                if !selection.relation_kinds.is_empty()
                    && !selection.relation_kinds.contains(&identity.relation)
                {
                    return Ok(false);
                }
                let Some(at) = query.valid_at_unix_seconds else {
                    return Ok(true);
                };
                for id in [&identity.source_node_id, &identity.target_node_id] {
                    let is_visible = match visibility.get(id) {
                        Some(&cached) => cached,
                        None => {
                            if MEASURE_WORK {
                                work.visibility_nodes_scanned =
                                    work.visibility_nodes_scanned.saturating_add(1);
                            }
                            let nodes = &self.generation.nodes;
                            let mut visible = false;
                            if let Ok(index) = nodes.binary_search_by(|node| node.node_id.cmp(id)) {
                                for support in &nodes[index].supports {
                                    budget.charge(/*amount*/ 1)?;
                                    if MEASURE_WORK {
                                        work.visibility_supports_inspected =
                                            work.visibility_supports_inspected.saturating_add(1);
                                    }
                                    if support.try_visible_at(at)? {
                                        visible = true;
                                        break;
                                    }
                                }
                            }
                            visibility.insert(id, visible);
                            visible
                        }
                    };
                    if !is_visible {
                        return Ok(false);
                    }
                }
                Ok(true)
            },
        )?;
        let result = relation_query_result(query, selection.request_digest, edges, omitted_count);
        Ok((result, work))
    }
}
