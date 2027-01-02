//! Explicit stable-operation read with retained original append facts.
//! Publication-selector V1 and this typed operation V2 remain distinct domains.
use std::sync::Arc;

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;

use crate::CognitiveRetrievalLearningSink;
use crate::CurrentMemoryRetrievalContext;
use crate::PinnedCognitiveRanker;
use crate::cognitive_retrieval_learning::RetrievalCommitProgressV2;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;

use super::CognitiveContextError;
use super::ContextPlanningHostV1;
use super::recording::CognitiveContextLearningCompletionV2;
use super::recording::ContextLearningRecordV1;

/// Explicit typed path. The original intent is retained before the blocking
/// append and remains available if any later plan/currentness/lease step fails.
#[allow(clippy::too_many_arguments)]
pub(crate) async fn read_with_learning_receipt(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    commit_query: RetrievalCommitQueryV2,
    rpc_request_id: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: &Arc<dyn CurrentMemoryRetrievalContext>,
    learning_sink: &Arc<CognitiveRetrievalLearningSink>,
) -> CognitiveContextLearningCompletionV2 {
    let mut progress = RetrievalCommitProgressV2::new(commit_query.clone(), rpc_request_id);
    let early = if !commit_query.matches_request(query, limit) {
        Err(crate::cognitive_retrieval_learning::RetrievalRecordingErrorV2::InvalidIdentity)
    } else {
        learning_sink.observe_existing_commit(&mut progress).await
    };
    if !matches!(early, Ok(false)) {
        let failure = early.err().unwrap_or(
            crate::cognitive_retrieval_learning::RetrievalRecordingErrorV2::OriginalCommitObserved,
        );
        return CognitiveContextLearningCompletionV2::new(
            Err(CognitiveContextError::RetrievalLearningUnavailable),
            progress,
            Some(failure),
        );
    }
    let mut failure = None;
    let context = super::prepare_with_recording(
        context_plans,
        store,
        commit_query.owner(),
        commit_query.body_generation(),
        query,
        limit,
        ranker,
        Some(current_retrieval),
        Some(learning_sink),
        Some(rpc_request_id),
        &mut ContextLearningRecordV1::Tracked {
            progress: &mut progress,
            failure: &mut failure,
        },
    )
    .await
    .map(super::PreparedCognitiveContextPublication::publish);
    CognitiveContextLearningCompletionV2::new(context, progress, failure)
}
