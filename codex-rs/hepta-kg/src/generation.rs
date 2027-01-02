//! Complete-generation knowledge projection with support lineage.
//!
//! Knowledge graph state is rebuildable and never source truth. A selectable
//! generation must be complete for one source cut, bind the Lane C generation
//! vector, retain every non-revoked support, drop unsupported relations and be
//! published against an exact predecessor. Full and incremental builders share
//! the same canonicalization function so their semantic digests are comparable.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

#[cfg(any(feature = "hia-native", test))]
#[path = "query_rules.rs"]
mod query_rules;

#[path = "generation_digest_memo.rs"]
mod generation_digest_memo;

#[cfg(feature = "hia-native")]
#[path = "support_normalization_native.rs"]
mod support_normalization_native;

#[path = "indexed_query.rs"]
mod indexed_query;
pub use indexed_query::VerifiedKnowledgeGenerationV2;

pub const MAX_KNOWLEDGE_NODES_V2: usize = 65_536;
pub const MAX_KNOWLEDGE_EDGES_V2: usize = 262_144;
/// Hard cap for retained explicit supports on one canonical node or edge.
///
/// The composed cognitive SQLite owner admits at most 50,000 edge occurrences
/// per scope. Keeping the kernel ceiling at least that large prevents the
/// canonical adapter from introducing a stricter hidden production limit while
/// still bounding sort/digest work and retained lineage.
pub const MAX_SUPPORTS_PER_RELATION_V2: usize = 50_000;
const GENERATION_DOMAIN: &[u8] = b"hepta.knowledge-generation.v2";
const PUBLICATION_DOMAIN: &[u8] = b"hepta.knowledge-publication.v2";
const QUERY_REQUEST_DOMAIN: &[u8] = b"hepta.knowledge-query-request.v2";
const QUERY_DOMAIN: &[u8] = b"hepta.knowledge-query-result.v2";

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum KnowledgeRelationKindV2 {
    Supports,
    Contradicts,
    TemporalBefore,
    TemporalAfter,
    Causes,
    Enables,
    ProcedureStep,
    PromptComplements,
    PromptSubstitutes,
    PromptConflicts,
    /// Product-owned relation identity that does not fit one of the closed
    /// semantic classes above. The identifier must already be canonical and
    /// stable for the source graph profile.
    Custom(StableId),
    PromptRequires,
    PromptDominates,
    PromptRedundant,
    PromptSupersedes,
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct KnowledgeSupportV2 {
    pub source_id: StableId,
    pub source_revision: Revision,
    pub source_fact_digest: Digest32,
    pub validity_digest: Digest32,
    /// Inclusive temporal visibility bound when this support is time-scoped.
    /// `None` means the source contract does not impose a clock lower bound.
    pub valid_from_unix_seconds: Option<i64>,
    /// Exclusive temporal visibility bound. `None` means no time expiry.
    pub valid_to_unix_seconds: Option<i64>,
    pub tombstoned: bool,
}

impl KnowledgeSupportV2 {
    #[cfg(not(feature = "hia-native"))]
    fn validate(&self) -> Result<(), KnowledgeGenerationErrorV2> {
        ensure_digest("support_fact", self.source_fact_digest)?;
        ensure_digest("support_validity", self.validity_digest)?;
        if self
            .valid_from_unix_seconds
            .zip(self.valid_to_unix_seconds)
            .is_some_and(|(valid_from, valid_to)| valid_to <= valid_from)
        {
            return Err(KnowledgeGenerationErrorV2::InvalidValidityWindow);
        }
        Ok(())
    }

    #[cfg(not(feature = "hia-native"))]
    fn visible_at(&self, unix_seconds: i64) -> bool {
        self.valid_from_unix_seconds
            .is_none_or(|valid_from| valid_from <= unix_seconds)
            && self
                .valid_to_unix_seconds
                .is_none_or(|valid_to| unix_seconds < valid_to)
    }
    #[cfg(feature = "hia-native")]
    fn validate(&self) -> Result<(), KnowledgeGenerationErrorV2> {
        query_rules::validate(self)
    }

    #[cfg(not(feature = "hia-native"))]
    fn try_visible_at(&self, unix_seconds: i64) -> Result<bool, KnowledgeGenerationErrorV2> {
        Ok(self.visible_at(unix_seconds))
    }

    #[cfg(feature = "hia-native")]
    fn try_visible_at(&self, unix_seconds: i64) -> Result<bool, KnowledgeGenerationErrorV2> {
        query_rules::try_visible_at(self, unix_seconds)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeNodeV2 {
    pub node_id: StableId,
    pub node_kind_id: StableId,
    pub payload_digest: Digest32,
    pub supports: Vec<KnowledgeSupportV2>,
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct KnowledgeEdgeIdentityV2 {
    pub source_node_id: StableId,
    pub relation: KnowledgeRelationKindV2,
    pub target_node_id: StableId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeEdgeV2 {
    pub identity: KnowledgeEdgeIdentityV2,
    pub confidence: ProbabilityQ32,
    pub validity_digest: Digest32,
    pub supports: Vec<KnowledgeSupportV2>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeProjectionInputV2 {
    pub source_snapshot_digest: Digest32,
    pub generation_vector_digest: Digest32,
    pub graph_profile_digest: Digest32,
    pub complete_source_cut: bool,
    pub nodes: Vec<KnowledgeNodeV2>,
    pub edges: Vec<KnowledgeEdgeV2>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeGenerationV2 {
    pub generation: Generation,
    pub source_snapshot_digest: Digest32,
    pub generation_vector_digest: Digest32,
    pub graph_profile_digest: Digest32,
    pub nodes: Vec<KnowledgeNodeV2>,
    pub edges: Vec<KnowledgeEdgeV2>,
    pub generation_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl KnowledgeGenerationV2 {
    pub fn validate(&self) -> Result<(), KnowledgeGenerationErrorV2> {
        self.validate_fields_and_authority()?;
        if self.generation_digest != compute_generation_digest(self) {
            return Err(KnowledgeGenerationErrorV2::DigestMismatch("generation"));
        }
        Ok(())
    }

    fn validate_fields_and_authority(&self) -> Result<(), KnowledgeGenerationErrorV2> {
        validate_generation_fields(
            self.source_snapshot_digest,
            self.generation_vector_digest,
            self.graph_profile_digest,
            &self.nodes,
            &self.edges,
        )?;
        if self.authority.grants_any() {
            return Err(KnowledgeGenerationErrorV2::AuthorityGranted);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeProjectionDeltaV2 {
    pub expected_predecessor_digest: Digest32,
    pub source_snapshot_digest: Digest32,
    pub generation_vector_digest: Digest32,
    pub graph_profile_digest: Digest32,
    pub remove_node_ids: Vec<StableId>,
    pub upsert_nodes: Vec<KnowledgeNodeV2>,
    pub remove_edge_identities: Vec<KnowledgeEdgeIdentityV2>,
    pub upsert_edges: Vec<KnowledgeEdgeV2>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum KnowledgePublicationDispositionV2 {
    Published,
    Unchanged,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgePublicationReceiptV2 {
    pub generation: Generation,
    pub predecessor_generation: Option<Generation>,
    pub predecessor_digest: Option<Digest32>,
    pub generation_digest: Digest32,
    pub disposition: KnowledgePublicationDispositionV2,
    pub publication_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl KnowledgePublicationReceiptV2 {
    pub fn validate(&self) -> Result<(), KnowledgeGenerationErrorV2> {
        ensure_digest("published_generation", self.generation_digest)?;
        match (self.predecessor_generation, self.predecessor_digest) {
            (None, None) if self.generation.get() == 1 => {}
            (Some(generation), Some(digest)) if generation.next().ok() == Some(self.generation) => {
                ensure_digest("publication_predecessor", digest)?;
            }
            _ => {
                return Err(KnowledgeGenerationErrorV2::InvalidPredecessor);
            }
        }
        if self.authority.grants_any() {
            return Err(KnowledgeGenerationErrorV2::AuthorityGranted);
        }
        if self.publication_digest != compute_publication_digest(self) {
            return Err(KnowledgeGenerationErrorV2::DigestMismatch("publication"));
        }
        Ok(())
    }
}

pub fn build_complete_generation(
    generation: Generation,
    input: KnowledgeProjectionInputV2,
) -> Result<KnowledgeGenerationV2, KnowledgeGenerationErrorV2> {
    if !input.complete_source_cut {
        return Err(KnowledgeGenerationErrorV2::IncompleteSourceCut);
    }
    canonicalize_generation(
        generation,
        input.source_snapshot_digest,
        input.generation_vector_digest,
        input.graph_profile_digest,
        input.nodes,
        input.edges,
    )
}

pub fn apply_incremental_delta(
    predecessor: &KnowledgeGenerationV2,
    generation: Generation,
    delta: KnowledgeProjectionDeltaV2,
) -> Result<KnowledgeGenerationV2, KnowledgeGenerationErrorV2> {
    predecessor.validate()?;
    if delta.expected_predecessor_digest != predecessor.generation_digest {
        return Err(KnowledgeGenerationErrorV2::DigestMismatch(
            "delta_predecessor",
        ));
    }
    if predecessor.generation.next().ok() != Some(generation) {
        return Err(KnowledgeGenerationErrorV2::InvalidPredecessor);
    }
    if delta.graph_profile_digest != predecessor.graph_profile_digest {
        return Err(KnowledgeGenerationErrorV2::ProfileChangedInDelta);
    }
    ensure_unique_ids("remove_node", &delta.remove_node_ids)?;
    ensure_unique_edge_ids("remove_edge", &delta.remove_edge_identities)?;
    let mut upsert_node_ids = BTreeSet::new();
    if delta
        .upsert_nodes
        .iter()
        .any(|node| !upsert_node_ids.insert(node.node_id.clone()))
    {
        return Err(KnowledgeGenerationErrorV2::DuplicateDeltaIdentity);
    }
    let mut upsert_edge_ids = BTreeSet::new();
    if delta
        .upsert_edges
        .iter()
        .any(|edge| !upsert_edge_ids.insert(edge.identity.clone()))
    {
        return Err(KnowledgeGenerationErrorV2::DuplicateDeltaIdentity);
    }

    let mut nodes = predecessor
        .nodes
        .iter()
        .cloned()
        .map(|node| (node.node_id.clone(), node))
        .collect::<BTreeMap<_, _>>();
    let mut edges = predecessor
        .edges
        .iter()
        .cloned()
        .map(|edge| (edge.identity.clone(), edge))
        .collect::<BTreeMap<_, _>>();

    if !delta.remove_node_ids.is_empty() {
        let removed_nodes: BTreeSet<_> = delta.remove_node_ids.iter().collect();
        for node_id in &removed_nodes {
            nodes.remove(*node_id);
        }
        edges.retain(|identity, _| {
            !removed_nodes.contains(&identity.source_node_id)
                && !removed_nodes.contains(&identity.target_node_id)
        });
    }
    for node in delta.upsert_nodes {
        nodes.insert(node.node_id.clone(), node);
    }
    for identity in delta.remove_edge_identities {
        edges.remove(&identity);
    }
    for edge in delta.upsert_edges {
        edges.insert(edge.identity.clone(), edge);
    }

    canonicalize_generation(
        generation,
        delta.source_snapshot_digest,
        delta.generation_vector_digest,
        delta.graph_profile_digest,
        nodes.into_values().collect(),
        edges.into_values().collect(),
    )
}

pub fn publish_generation(
    predecessor: Option<&KnowledgeGenerationV2>,
    candidate: &KnowledgeGenerationV2,
) -> Result<KnowledgePublicationReceiptV2, KnowledgeGenerationErrorV2> {
    candidate.validate()?;
    let (predecessor_generation, predecessor_digest, disposition) = match predecessor {
        None => {
            if candidate.generation.get() != 1 {
                return Err(KnowledgeGenerationErrorV2::InvalidPredecessor);
            }
            (None, None, KnowledgePublicationDispositionV2::Published)
        }
        Some(predecessor) => {
            predecessor.validate()?;
            if predecessor.generation.next().ok() != Some(candidate.generation) {
                return Err(KnowledgeGenerationErrorV2::InvalidPredecessor);
            }
            let semantic_unchanged = predecessor.generation_vector_digest
                == candidate.generation_vector_digest
                && predecessor.graph_profile_digest == candidate.graph_profile_digest
                && predecessor.nodes == candidate.nodes
                && predecessor.edges == candidate.edges;
            (
                Some(predecessor.generation),
                Some(predecessor.generation_digest),
                if semantic_unchanged {
                    KnowledgePublicationDispositionV2::Unchanged
                } else {
                    KnowledgePublicationDispositionV2::Published
                },
            )
        }
    };
    let mut receipt = KnowledgePublicationReceiptV2 {
        generation: candidate.generation,
        predecessor_generation,
        predecessor_digest,
        generation_digest: candidate.generation_digest,
        disposition,
        publication_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.publication_digest = compute_publication_digest(&receipt);
    receipt.validate()?;
    Ok(receipt)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeRelationQueryV2 {
    pub query_id: StableId,
    pub generation_digest: Digest32,
    pub seed_node_ids: Vec<StableId>,
    pub relation_kinds: Vec<KnowledgeRelationKindV2>,
    /// Optional query-time validity cut. `None` performs a structural query;
    /// `Some(t)` returns only nodes/edge supports visible at `t`.
    pub valid_at_unix_seconds: Option<i64>,
    pub maximum_edges: u32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct KnowledgeRelationResultV2 {
    pub query_id: StableId,
    pub generation_digest: Digest32,
    pub valid_at_unix_seconds: Option<i64>,
    /// Canonical digest of the complete request, including seeds, relation
    /// filters, temporal cut and edge bound.
    pub request_digest: Digest32,
    pub edges: Vec<KnowledgeEdgeV2>,
    pub omitted_count: u32,
    pub result_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Deterministic work counters for one accepted relation query.
///
/// The validation fields count records in the generation that is fully checked
/// before selection. The visibility and relation fields count the actual
/// selection-loop inspections. This is diagnostic evidence only and grants no
/// authority or host-independent latency claim.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct KnowledgeRelationQueryWorkV2 {
    pub validated_nodes: u64,
    pub validated_edges: u64,
    pub validated_supports: u64,
    pub visibility_nodes_scanned: u64,
    pub visibility_supports_inspected: u64,
    pub relation_edges_scanned: u64,
    pub relation_supports_inspected: u64,
    pub matching_edges: u64,
    pub selected_edges_cloned: u64,
    pub selected_supports_cloned: u64,
    pub omitted_edges: u64,
}

/// Default support records inspected or copied by a bounded external query.
pub const DEFAULT_QUERY_SUPPORT_WORK_V2: u64 = 1_000_000;
/// Maximum support work an external caller can request.
pub const MAX_QUERY_SUPPORT_WORK_V2: u64 = DEFAULT_QUERY_SUPPORT_WORK_V2;

/// A bounded query either provides an exact result or fails without partial data.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum KnowledgeQueryAdmissionErrorV2 {
    InvalidBudget {
        requested_support_work: u64,
        maximum_support_work: u64,
    },
    BudgetExceeded {
        maximum_support_work: u64,
        attempted_support_work: u64,
    },
    Query(KnowledgeGenerationErrorV2),
}

impl KnowledgeQueryAdmissionErrorV2 {
    fn into_generation_error(self) -> KnowledgeGenerationErrorV2 {
        match self {
            Self::Query(error) => error,
            Self::InvalidBudget { .. } | Self::BudgetExceeded { .. } => {
                KnowledgeGenerationErrorV2::InvalidQueryLimit
            }
        }
    }
}

impl From<KnowledgeGenerationErrorV2> for KnowledgeQueryAdmissionErrorV2 {
    fn from(error: KnowledgeGenerationErrorV2) -> Self {
        Self::Query(error)
    }
}

impl fmt::Display for KnowledgeQueryAdmissionErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidBudget {
                requested_support_work,
                maximum_support_work,
            } => write!(
                formatter,
                "invalid query support-work budget {requested_support_work}; maximum is {maximum_support_work}"
            ),
            Self::BudgetExceeded {
                maximum_support_work,
                attempted_support_work,
            } => write!(
                formatter,
                "query support-work budget {maximum_support_work} exhausted at {attempted_support_work}"
            ),
            Self::Query(error) => error.fmt(formatter),
        }
    }
}

impl StdError for KnowledgeQueryAdmissionErrorV2 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Query(error) => Some(error),
            Self::InvalidBudget { .. } | Self::BudgetExceeded { .. } => None,
        }
    }
}

#[derive(Default)]
struct SupportWorkBudget {
    maximum: Option<u64>,
    used: u64,
}

impl SupportWorkBudget {
    #[cfg(not(feature = "hia-native"))]
    fn external(maximum: Option<u64>) -> Result<Self, KnowledgeQueryAdmissionErrorV2> {
        let maximum = maximum.unwrap_or(DEFAULT_QUERY_SUPPORT_WORK_V2);
        if maximum == 0 || maximum > MAX_QUERY_SUPPORT_WORK_V2 {
            return Err(KnowledgeQueryAdmissionErrorV2::InvalidBudget {
                requested_support_work: maximum,
                maximum_support_work: MAX_QUERY_SUPPORT_WORK_V2,
            });
        }
        Ok(Self {
            maximum: Some(maximum),
            used: 0,
        })
    }

    #[cfg(not(feature = "hia-native"))]
    fn charge(&mut self, amount: usize) -> Result<(), KnowledgeQueryAdmissionErrorV2> {
        let Some(maximum) = self.maximum else {
            return Ok(());
        };
        let attempted = self.used.saturating_add(saturating_u64(amount));
        if attempted > maximum {
            return Err(KnowledgeQueryAdmissionErrorV2::BudgetExceeded {
                maximum_support_work: maximum,
                attempted_support_work: attempted,
            });
        }
        self.used = attempted;
        Ok(())
    }
    #[cfg(feature = "hia-native")]
    fn external(maximum: Option<u64>) -> Result<Self, KnowledgeQueryAdmissionErrorV2> {
        query_rules::external(maximum)
    }

    #[cfg(feature = "hia-native")]
    fn charge(&mut self, amount: usize) -> Result<(), KnowledgeQueryAdmissionErrorV2> {
        query_rules::charge(self, amount)
    }
}

/// Unbounded reference query for already trusted generation owners.
pub fn query_relations(
    generation: &KnowledgeGenerationV2,
    query: KnowledgeRelationQueryV2,
) -> Result<KnowledgeRelationResultV2, KnowledgeGenerationErrorV2> {
    query_relations_impl::<false>(generation, query, SupportWorkBudget::default())
        .map(|(result, _work)| result)
        .map_err(KnowledgeQueryAdmissionErrorV2::into_generation_error)
}

pub fn query_relations_with_work(
    generation: &KnowledgeGenerationV2,
    query: KnowledgeRelationQueryV2,
) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeGenerationErrorV2> {
    query_relations_impl::<true>(generation, query, SupportWorkBudget::default())
        .map_err(KnowledgeQueryAdmissionErrorV2::into_generation_error)
}

/// Bounded support traversal and copying for a borrowed source cut without an index.
/// Generation validation and result hashing are separate work; this support budget
/// is not a bound on total query CPU time or memory use.
pub fn query_relations_external(
    generation: &KnowledgeGenerationV2,
    query: KnowledgeRelationQueryV2,
    maximum_support_work: Option<u64>,
) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeQueryAdmissionErrorV2>
{
    let budget = SupportWorkBudget::external(maximum_support_work)?;
    admit_external_query_shape(&query)?;
    query_relations_impl::<true>(generation, query, budget)
}

#[cfg(not(feature = "hia-native"))]
fn admit_external_query_shape(
    query: &KnowledgeRelationQueryV2,
) -> Result<(), KnowledgeGenerationErrorV2> {
    if query.seed_node_ids.len() > MAX_KNOWLEDGE_NODES_V2
        || query.relation_kinds.len() > MAX_KNOWLEDGE_EDGES_V2
    {
        return Err(KnowledgeGenerationErrorV2::InvalidQueryLimit);
    }
    Ok(())
}

#[cfg(feature = "hia-native")]
fn admit_external_query_shape(
    query: &KnowledgeRelationQueryV2,
) -> Result<(), KnowledgeGenerationErrorV2> {
    query_rules::admit_external_query_shape(query)
}

fn query_relations_impl<const MEASURE_WORK: bool>(
    generation: &KnowledgeGenerationV2,
    query: KnowledgeRelationQueryV2,
    mut budget: SupportWorkBudget,
) -> Result<(KnowledgeRelationResultV2, KnowledgeRelationQueryWorkV2), KnowledgeQueryAdmissionErrorV2>
{
    generation.validate()?;
    let mut work = KnowledgeRelationQueryWorkV2::default();
    if MEASURE_WORK {
        work.validated_nodes = saturating_u64(generation.nodes.len());
        work.validated_edges = saturating_u64(generation.edges.len());
        work.validated_supports = generation
            .nodes
            .iter()
            .map(|node| saturating_u64(node.supports.len()))
            .chain(
                generation
                    .edges
                    .iter()
                    .map(|edge| saturating_u64(edge.supports.len())),
            )
            .fold(0_u64, u64::saturating_add);
    }
    let selection = select_relation_query(generation, &query)?;
    let visible_nodes = if let Some(at) = query.valid_at_unix_seconds {
        let mut visible = BTreeSet::new();
        for node in &generation.nodes {
            if MEASURE_WORK {
                work.visibility_nodes_scanned = work.visibility_nodes_scanned.saturating_add(1);
            }
            let mut node_is_visible = false;
            for support in &node.supports {
                budget.charge(/*amount*/ 1)?;
                if MEASURE_WORK {
                    work.visibility_supports_inspected =
                        work.visibility_supports_inspected.saturating_add(1);
                }
                if support.try_visible_at(at)? {
                    node_is_visible = true;
                    break;
                }
            }
            if node_is_visible {
                visible.insert(node.node_id.clone());
            }
        }
        Some(visible)
    } else {
        None
    };
    let (edges, omitted_count) = collect_relation_query_edges::<MEASURE_WORK>(
        generation.edges.iter(),
        query.valid_at_unix_seconds,
        selection.maximum_edges,
        &mut work,
        &mut budget,
        |identity, _work, _budget| {
            Ok((selection.seeds.contains(&identity.source_node_id)
                || selection.seeds.contains(&identity.target_node_id))
                && (selection.relation_kinds.is_empty()
                    || selection.relation_kinds.contains(&identity.relation))
                && visible_nodes.as_ref().is_none_or(|visible| {
                    visible.contains(&identity.source_node_id)
                        && visible.contains(&identity.target_node_id)
                }))
        },
    )?;
    if MEASURE_WORK {
        debug_assert_eq!(work.omitted_edges, saturating_u64(omitted_count));
    }
    let result = relation_query_result(query, selection.request_digest, edges, omitted_count);
    Ok((result, work))
}

struct RelationQuerySelection {
    seeds: BTreeSet<StableId>,
    relation_kinds: BTreeSet<KnowledgeRelationKindV2>,
    maximum_edges: usize,
    request_digest: Digest32,
}

fn select_relation_query(
    generation: &KnowledgeGenerationV2,
    query: &KnowledgeRelationQueryV2,
) -> Result<RelationQuerySelection, KnowledgeGenerationErrorV2> {
    if query.generation_digest != generation.generation_digest {
        return Err(KnowledgeGenerationErrorV2::DigestMismatch(
            "query_generation",
        ));
    }
    ensure_unique_ids("query_seed", &query.seed_node_ids)?;
    let seeds = query.seed_node_ids.iter().cloned().collect::<BTreeSet<_>>();
    let mut relation_kinds = BTreeSet::new();
    for kind in query.relation_kinds.iter().cloned() {
        if !relation_kinds.insert(kind) {
            return Err(KnowledgeGenerationErrorV2::DuplicateRelationKind);
        }
    }
    let maximum_edges = usize::try_from(query.maximum_edges).unwrap_or(usize::MAX);
    if maximum_edges == 0 || maximum_edges > MAX_KNOWLEDGE_EDGES_V2 {
        return Err(KnowledgeGenerationErrorV2::InvalidQueryLimit);
    }
    let request_digest = compute_query_request_digest(query, &seeds, &relation_kinds);
    Ok(RelationQuerySelection {
        seeds,
        relation_kinds,
        maximum_edges,
        request_digest,
    })
}

fn relation_query_result(
    query: KnowledgeRelationQueryV2,
    request_digest: Digest32,
    edges: Vec<KnowledgeEdgeV2>,
    omitted_count: usize,
) -> KnowledgeRelationResultV2 {
    let mut result = KnowledgeRelationResultV2 {
        query_id: query.query_id,
        generation_digest: query.generation_digest,
        valid_at_unix_seconds: query.valid_at_unix_seconds,
        request_digest,
        edges,
        omitted_count: u32::try_from(omitted_count).unwrap_or(u32::MAX),
        result_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    result.result_digest = compute_query_result_digest(&result);
    result
}

fn collect_relation_query_edges<'edge, const MEASURE_WORK: bool>(
    candidates: impl ExactSizeIterator<Item = &'edge KnowledgeEdgeV2>,
    valid_at_unix_seconds: Option<i64>,
    maximum_edges: usize,
    work: &mut KnowledgeRelationQueryWorkV2,
    budget: &mut SupportWorkBudget,
    mut eligible: impl FnMut(
        &'edge KnowledgeEdgeIdentityV2,
        &mut KnowledgeRelationQueryWorkV2,
        &mut SupportWorkBudget,
    ) -> Result<bool, KnowledgeQueryAdmissionErrorV2>,
) -> Result<(Vec<KnowledgeEdgeV2>, usize), KnowledgeQueryAdmissionErrorV2> {
    let mut selected_edges = Vec::with_capacity(maximum_edges.min(candidates.len()));
    let mut omitted_count = 0usize;
    for edge in candidates {
        if MEASURE_WORK {
            work.relation_edges_scanned = work.relation_edges_scanned.saturating_add(1);
        }
        if !eligible(&edge.identity, work, budget)? {
            continue;
        }

        if selected_edges.len() == maximum_edges {
            if let Some(at) = valid_at_unix_seconds {
                let mut visible = false;
                for support in &edge.supports {
                    budget.charge(/*amount*/ 1)?;
                    if MEASURE_WORK {
                        work.relation_supports_inspected =
                            work.relation_supports_inspected.saturating_add(1);
                    }
                    if support.try_visible_at(at)? {
                        visible = true;
                        break;
                    }
                }
                if !visible {
                    continue;
                }
            }
            if MEASURE_WORK {
                work.matching_edges = work.matching_edges.saturating_add(1);
                work.omitted_edges = work.omitted_edges.saturating_add(1);
            }
            omitted_count = omitted_count.saturating_add(1);
            continue;
        }

        let selected = if let Some(at) = valid_at_unix_seconds {
            let mut supports = Vec::new();
            for support in &edge.supports {
                budget.charge(/*amount*/ 1)?;
                if MEASURE_WORK {
                    work.relation_supports_inspected =
                        work.relation_supports_inspected.saturating_add(1);
                }
                if support.try_visible_at(at)? {
                    budget.charge(/*amount*/ 1)?;
                    supports.push(support.clone());
                }
            }
            if supports.is_empty() {
                continue;
            }
            if MEASURE_WORK {
                work.selected_supports_cloned = work
                    .selected_supports_cloned
                    .saturating_add(saturating_u64(supports.len()));
            }
            KnowledgeEdgeV2 {
                identity: edge.identity.clone(),
                confidence: edge.confidence,
                validity_digest: edge.validity_digest,
                supports,
            }
        } else {
            budget.charge(edge.supports.len())?;
            if MEASURE_WORK {
                work.selected_supports_cloned = work
                    .selected_supports_cloned
                    .saturating_add(saturating_u64(edge.supports.len()));
            }
            edge.clone()
        };
        if MEASURE_WORK {
            work.matching_edges = work.matching_edges.saturating_add(1);
            work.selected_edges_cloned = work.selected_edges_cloned.saturating_add(1);
        }
        selected_edges.push(selected);
    }
    Ok((selected_edges, omitted_count))
}

fn saturating_u64(value: usize) -> u64 {
    u64::try_from(value).unwrap_or(u64::MAX)
}

fn canonicalize_generation(
    generation: Generation,
    source_snapshot_digest: Digest32,
    generation_vector_digest: Digest32,
    graph_profile_digest: Digest32,
    nodes: Vec<KnowledgeNodeV2>,
    edges: Vec<KnowledgeEdgeV2>,
) -> Result<KnowledgeGenerationV2, KnowledgeGenerationErrorV2> {
    ensure_digest("source_snapshot", source_snapshot_digest)?;
    ensure_digest("generation_vector", generation_vector_digest)?;
    ensure_digest("graph_profile", graph_profile_digest)?;
    if nodes.len() > MAX_KNOWLEDGE_NODES_V2 {
        return Err(KnowledgeGenerationErrorV2::NodeLimitExceeded);
    }
    if edges.len() > MAX_KNOWLEDGE_EDGES_V2 {
        return Err(KnowledgeGenerationErrorV2::EdgeLimitExceeded);
    }

    let mut canonical_nodes = BTreeMap::<StableId, KnowledgeNodeV2>::new();
    for mut node in nodes {
        ensure_digest("node_payload", node.payload_digest)?;
        canonicalize_live_supports(&mut node.supports)?;
        if node.supports.is_empty() {
            continue;
        }
        let node_id = node.node_id.clone();
        if canonical_nodes.insert(node_id.clone(), node).is_some() {
            return Err(KnowledgeGenerationErrorV2::DuplicateNode(
                node_id.to_string(),
            ));
        }
    }

    let node_ids = canonical_nodes.keys().cloned().collect::<BTreeSet<_>>();
    let mut canonical_edges = BTreeMap::<KnowledgeEdgeIdentityV2, KnowledgeEdgeV2>::new();
    for mut edge in edges {
        ensure_digest("edge_validity", edge.validity_digest)?;
        canonicalize_live_supports(&mut edge.supports)?;
        if edge.supports.is_empty() {
            continue;
        }
        if !node_ids.contains(&edge.identity.source_node_id)
            || !node_ids.contains(&edge.identity.target_node_id)
        {
            return Err(KnowledgeGenerationErrorV2::UnknownEdgeNode);
        }
        let identity = edge.identity.clone();
        if canonical_edges.insert(identity.clone(), edge).is_some() {
            return Err(KnowledgeGenerationErrorV2::DuplicateEdge(identity));
        }
    }

    let mut result = KnowledgeGenerationV2 {
        generation,
        source_snapshot_digest,
        generation_vector_digest,
        graph_profile_digest,
        nodes: canonical_nodes.into_values().collect(),
        edges: canonical_edges.into_values().collect(),
        generation_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    result.generation_digest = compute_generation_digest(&result);
    // This private value has not escaped or changed since its digest was computed.
    // Retain every structural and authority check; external values still use validate().
    result.validate_fields_and_authority()?;
    Ok(result)
}

fn validate_generation_fields(
    source_snapshot_digest: Digest32,
    generation_vector_digest: Digest32,
    graph_profile_digest: Digest32,
    nodes: &[KnowledgeNodeV2],
    edges: &[KnowledgeEdgeV2],
) -> Result<(), KnowledgeGenerationErrorV2> {
    ensure_digest("source_snapshot", source_snapshot_digest)?;
    ensure_digest("generation_vector", generation_vector_digest)?;
    ensure_digest("graph_profile", graph_profile_digest)?;
    if nodes.len() > MAX_KNOWLEDGE_NODES_V2 {
        return Err(KnowledgeGenerationErrorV2::NodeLimitExceeded);
    }
    if edges.len() > MAX_KNOWLEDGE_EDGES_V2 {
        return Err(KnowledgeGenerationErrorV2::EdgeLimitExceeded);
    }
    let mut node_ids = BTreeSet::new();
    let mut previous_node = None;
    for node in nodes {
        if !node_ids.insert(&node.node_id) {
            return Err(KnowledgeGenerationErrorV2::DuplicateNode(
                node.node_id.to_string(),
            ));
        }
        if previous_node.is_some_and(|id| id > &node.node_id) {
            return Err(KnowledgeGenerationErrorV2::NonCanonicalNodeOrder);
        }
        previous_node = Some(&node.node_id);
        ensure_digest("node_payload", node.payload_digest)?;
        validate_live_supports(&node.supports)?;
    }
    let mut edge_ids = BTreeSet::new();
    let mut previous_edge = None;
    for edge in edges {
        if !node_ids.contains(&edge.identity.source_node_id)
            || !node_ids.contains(&edge.identity.target_node_id)
        {
            return Err(KnowledgeGenerationErrorV2::UnknownEdgeNode);
        }
        if !edge_ids.insert(&edge.identity) {
            return Err(KnowledgeGenerationErrorV2::DuplicateEdge(
                edge.identity.clone(),
            ));
        }
        if previous_edge.is_some_and(|identity| identity > &edge.identity) {
            return Err(KnowledgeGenerationErrorV2::NonCanonicalEdgeOrder);
        }
        previous_edge = Some(&edge.identity);
        ensure_digest("edge_validity", edge.validity_digest)?;
        validate_live_supports(&edge.supports)?;
    }
    Ok(())
}

#[cfg(not(feature = "hia-native"))]
fn canonicalize_supports(
    supports: &mut [KnowledgeSupportV2],
) -> Result<(), KnowledgeGenerationErrorV2> {
    if supports.len() > MAX_SUPPORTS_PER_RELATION_V2 {
        return Err(KnowledgeGenerationErrorV2::SupportLimitExceeded);
    }
    supports.sort();
    // Derived Ord compares source_id, then source_revision, before every
    // other support field. Equal identities therefore form one sorted run.
    // Keep each original validation before detecting that item's duplicate.
    let mut previous: Option<&KnowledgeSupportV2> = None;
    for support in supports.iter() {
        support.validate()?;
        if previous.is_some_and(|value| {
            value.source_id == support.source_id && value.source_revision == support.source_revision
        }) {
            return Err(KnowledgeGenerationErrorV2::DuplicateSupport);
        }
        previous = Some(support);
    }
    Ok(())
}

#[cfg(all(feature = "hia-native", test))]
fn canonicalize_supports(
    supports: &mut [KnowledgeSupportV2],
) -> Result<(), KnowledgeGenerationErrorV2> {
    support_normalization_native::normalize(supports, support_normalization_native::Action::KeepAll)
        .map(|_| ())
}

fn canonicalize_live_supports(
    supports: &mut Vec<KnowledgeSupportV2>,
) -> Result<(), KnowledgeGenerationErrorV2> {
    #[cfg(feature = "hia-native")]
    {
        let retained = support_normalization_native::normalize(
            supports,
            support_normalization_native::Action::RemoveTombstones,
        )?;
        supports.truncate(retained);
        Ok(())
    }
    #[cfg(not(feature = "hia-native"))]
    {
        canonicalize_supports(supports)?;
        supports.retain(|support| !support.tombstoned);
        Ok(())
    }
}

fn validate_live_supports(
    supports: &[KnowledgeSupportV2],
) -> Result<(), KnowledgeGenerationErrorV2> {
    if supports.is_empty() || supports.len() > MAX_SUPPORTS_PER_RELATION_V2 {
        return Err(KnowledgeGenerationErrorV2::InvalidSupportSet);
    }
    if supports.iter().any(|support| support.tombstoned) {
        return Err(KnowledgeGenerationErrorV2::TombstonedSupportVisible);
    }
    let mut previous: Option<&KnowledgeSupportV2> = None;
    for support in supports {
        support.validate()?;
        if let Some(value) = previous {
            if value.source_id == support.source_id
                && value.source_revision == support.source_revision
            {
                return Err(KnowledgeGenerationErrorV2::DuplicateSupport);
            }
            if value >= support {
                return Err(KnowledgeGenerationErrorV2::NonCanonicalSupportOrder);
            }
        }
        previous = Some(support);
    }
    Ok(())
}

fn compute_generation_digest(generation: &KnowledgeGenerationV2) -> Digest32 {
    generation_digest_memo::expected(generation)
}

fn calculate_generation_digest(generation: &KnowledgeGenerationV2) -> Digest32 {
    // Keep the V2 byte framing without allocating a second copy of all lineage.
    let mut digest = Digest32Builder::default();
    digest.update(GENERATION_DOMAIN);
    push_u64(&mut digest, generation.generation.get());
    push_digest(&mut digest, generation.source_snapshot_digest);
    push_digest(&mut digest, generation.generation_vector_digest);
    push_digest(&mut digest, generation.graph_profile_digest);
    push_len(&mut digest, generation.nodes.len());
    for node in &generation.nodes {
        push_id(&mut digest, &node.node_id);
        push_id(&mut digest, &node.node_kind_id);
        push_digest(&mut digest, node.payload_digest);
        push_supports(&mut digest, &node.supports);
    }
    push_len(&mut digest, generation.edges.len());
    for edge in &generation.edges {
        push_edge_identity(&mut digest, &edge.identity);
        push_u64(&mut digest, edge.confidence.raw());
        push_digest(&mut digest, edge.validity_digest);
        push_supports(&mut digest, &edge.supports);
    }
    digest.finish()
}

fn compute_publication_digest(receipt: &KnowledgePublicationReceiptV2) -> Digest32 {
    let mut digest = Digest32Builder::default();
    digest.update(PUBLICATION_DOMAIN);
    push_u64(&mut digest, receipt.generation.get());
    match (receipt.predecessor_generation, receipt.predecessor_digest) {
        (Some(generation), Some(predecessor_digest)) => {
            digest.update(&[1]);
            push_u64(&mut digest, generation.get());
            push_digest(&mut digest, predecessor_digest);
        }
        _ => digest.update(&[0]),
    }
    push_digest(&mut digest, receipt.generation_digest);
    digest.update(&[match receipt.disposition {
        KnowledgePublicationDispositionV2::Published => 0,
        KnowledgePublicationDispositionV2::Unchanged => 1,
    }]);
    digest.finish()
}

fn compute_query_request_digest(
    query: &KnowledgeRelationQueryV2,
    seeds: &BTreeSet<StableId>,
    relation_kinds: &BTreeSet<KnowledgeRelationKindV2>,
) -> Digest32 {
    let mut digest = Digest32Builder::default();
    digest.update(QUERY_REQUEST_DOMAIN);
    push_id(&mut digest, &query.query_id);
    push_digest(&mut digest, query.generation_digest);
    push_len(&mut digest, seeds.len());
    for seed in seeds {
        push_id(&mut digest, seed);
    }
    push_len(&mut digest, relation_kinds.len());
    for relation in relation_kinds {
        push_relation_kind(&mut digest, relation);
    }
    match query.valid_at_unix_seconds {
        Some(valid_at) => {
            digest.update(&[1]);
            push_i64(&mut digest, valid_at);
        }
        None => digest.update(&[0]),
    }
    push_u64(&mut digest, u64::from(query.maximum_edges));
    digest.finish()
}

fn compute_query_result_digest(result: &KnowledgeRelationResultV2) -> Digest32 {
    let mut digest = Digest32Builder::default();
    digest.update(QUERY_DOMAIN);
    push_id(&mut digest, &result.query_id);
    push_digest(&mut digest, result.generation_digest);
    push_digest(&mut digest, result.request_digest);
    match result.valid_at_unix_seconds {
        Some(valid_at) => {
            digest.update(&[1]);
            push_i64(&mut digest, valid_at);
        }
        None => digest.update(&[0]),
    }
    push_u64(&mut digest, u64::from(result.omitted_count));
    push_len(&mut digest, result.edges.len());
    for edge in &result.edges {
        push_edge_identity(&mut digest, &edge.identity);
        push_u64(&mut digest, edge.confidence.raw());
        push_digest(&mut digest, edge.validity_digest);
        push_supports(&mut digest, &edge.supports);
    }
    digest.finish()
}

fn push_edge_identity(digest: &mut Digest32Builder, identity: &KnowledgeEdgeIdentityV2) {
    push_id(digest, &identity.source_node_id);
    push_relation_kind(digest, &identity.relation);
    push_id(digest, &identity.target_node_id);
}

fn push_supports(digest: &mut Digest32Builder, supports: &[KnowledgeSupportV2]) {
    push_len(digest, supports.len());
    for support in supports {
        push_id(digest, &support.source_id);
        push_u64(digest, support.source_revision.get());
        push_digest(digest, support.source_fact_digest);
        push_digest(digest, support.validity_digest);
        match support.valid_from_unix_seconds {
            Some(valid_from) => {
                digest.update(&[1]);
                push_i64(digest, valid_from);
            }
            None => digest.update(&[0]),
        }
        match support.valid_to_unix_seconds {
            Some(valid_to) => {
                digest.update(&[1]);
                push_i64(digest, valid_to);
            }
            None => digest.update(&[0]),
        }
    }
}

fn ensure_unique_ids(
    _label: &'static str,
    values: &[StableId],
) -> Result<(), KnowledgeGenerationErrorV2> {
    let mut seen = BTreeSet::new();
    for value in values {
        if !seen.insert(value.clone()) {
            return Err(KnowledgeGenerationErrorV2::DuplicateDeltaIdentity);
        }
    }
    Ok(())
}

fn ensure_unique_edge_ids(
    _label: &'static str,
    values: &[KnowledgeEdgeIdentityV2],
) -> Result<(), KnowledgeGenerationErrorV2> {
    let mut seen = BTreeSet::new();
    for value in values {
        if !seen.insert(value.clone()) {
            return Err(KnowledgeGenerationErrorV2::DuplicateDeltaIdentity);
        }
    }
    Ok(())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum KnowledgeGenerationErrorV2 {
    EmptyDigest(&'static str),
    DigestMismatch(&'static str),
    IncompleteSourceCut,
    NodeLimitExceeded,
    EdgeLimitExceeded,
    SupportLimitExceeded,
    DuplicateNode(String),
    DuplicateEdge(KnowledgeEdgeIdentityV2),
    DuplicateSupport,
    DuplicateDeltaIdentity,
    UnknownEdgeNode,
    InvalidSupportSet,
    InvalidValidityWindow,
    TombstonedSupportVisible,
    NonCanonicalNodeOrder,
    NonCanonicalEdgeOrder,
    NonCanonicalSupportOrder,
    InvalidPredecessor,
    ProfileChangedInDelta,
    DuplicateRelationKind,
    InvalidQueryLimit,
    AuthorityGranted,
    NativeBoundary,
}

impl fmt::Display for KnowledgeGenerationErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for KnowledgeGenerationErrorV2 {}

fn ensure_digest(name: &'static str, digest: Digest32) -> Result<(), KnowledgeGenerationErrorV2> {
    if digest.is_zero() {
        return Err(KnowledgeGenerationErrorV2::EmptyDigest(name));
    }
    Ok(())
}

fn push_id(digest: &mut Digest32Builder, value: &StableId) {
    let raw = value.as_str().as_bytes();
    push_len(digest, raw.len());
    digest.update(raw);
}

fn push_digest(digest: &mut Digest32Builder, value: Digest32) {
    digest.update(value.as_array());
}

fn push_len(digest: &mut Digest32Builder, value: usize) {
    push_u64(digest, u64::try_from(value).unwrap_or(u64::MAX));
}

fn push_u64(digest: &mut Digest32Builder, value: u64) {
    digest.update(&value.to_be_bytes());
}

fn push_i64(digest: &mut Digest32Builder, value: i64) {
    digest.update(&value.to_be_bytes());
}

fn push_relation_kind(digest: &mut Digest32Builder, value: &KnowledgeRelationKindV2) {
    match value {
        KnowledgeRelationKindV2::Supports => digest.update(&[0]),
        KnowledgeRelationKindV2::Contradicts => digest.update(&[1]),
        KnowledgeRelationKindV2::TemporalBefore => digest.update(&[2]),
        KnowledgeRelationKindV2::TemporalAfter => digest.update(&[3]),
        KnowledgeRelationKindV2::Causes => digest.update(&[4]),
        KnowledgeRelationKindV2::Enables => digest.update(&[5]),
        KnowledgeRelationKindV2::ProcedureStep => digest.update(&[6]),
        KnowledgeRelationKindV2::PromptComplements => digest.update(&[7]),
        KnowledgeRelationKindV2::PromptSubstitutes => digest.update(&[8]),
        KnowledgeRelationKindV2::PromptConflicts => digest.update(&[9]),
        KnowledgeRelationKindV2::Custom(relation_id) => {
            digest.update(&[10]);
            push_id(digest, relation_id);
        }
        KnowledgeRelationKindV2::PromptRequires => digest.update(&[11]),
        KnowledgeRelationKindV2::PromptDominates => digest.update(&[12]),
        KnowledgeRelationKindV2::PromptRedundant => digest.update(&[13]),
        KnowledgeRelationKindV2::PromptSupersedes => digest.update(&[14]),
    }
}

#[cfg(test)]
#[path = "generation_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "generation_support_order_tests.rs"]
mod support_order_tests;
