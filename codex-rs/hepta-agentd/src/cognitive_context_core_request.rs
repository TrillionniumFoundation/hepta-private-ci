use std::sync::Arc;

use codex_hepta_contracts::AgentId;

use crate::CognitiveContextItem;
use crate::CognitiveContextPlan;
use crate::CognitiveRetrievalLearningSink;
use crate::CurrentMemoryRetrievalContext;
use crate::PinnedCognitiveRanker;

/// Immutable owner, query and optional retrieval bindings for one context read.
pub(crate) struct ReadRequest<'a> {
    pub owner: &'a AgentId,
    pub body_generation: u64,
    pub query: &'a str,
    pub limit: u16,
    pub ranker: Option<&'a Arc<PinnedCognitiveRanker>>,
    pub current_retrieval: Option<&'a Arc<dyn CurrentMemoryRetrievalContext>>,
    pub learning_sink: Option<&'a Arc<CognitiveRetrievalLearningSink>>,
    pub request_id: Option<u64>,
}

/// Exact published context and current owner bindings checked before final use.
pub(crate) struct RevalidationRequest<'a> {
    pub owner: &'a AgentId,
    pub snapshot_digest: &'a str,
    pub read_digest: &'a str,
    pub omitted_records: u64,
    pub items: &'a [CognitiveContextItem],
    pub plan: Option<&'a CognitiveContextPlan>,
    pub ranker: Option<&'a Arc<PinnedCognitiveRanker>>,
    pub body_generation: u64,
    pub current_retrieval: Option<&'a Arc<dyn CurrentMemoryRetrievalContext>>,
}
