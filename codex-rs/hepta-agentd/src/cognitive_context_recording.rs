//! Preserve the original append facts across later plan/currentness failures.
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory_retrieval::RetrievalAssignmentObservationV1;
use codex_hepta_memory_retrieval::RetrievalCandidateIdentityV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;

use crate::CognitiveContextSnapshot;
use crate::CognitiveRetrievalLearningSink;
use crate::cognitive_retrieval_learning::RetrievalCommitProgressV2;
use crate::cognitive_retrieval_learning::RetrievalRecordingErrorV2;

use super::CognitiveContextError;

pub(super) enum ContextLearningRecordV1<'a> {
    Legacy,
    Tracked {
        progress: &'a mut RetrievalCommitProgressV2,
        failure: &'a mut Option<RetrievalRecordingErrorV2>,
    },
}

impl ContextLearningRecordV1<'_> {
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn append(
        &mut self,
        context_plans: &super::ContextPlanningHostV1,
        request: &crate::retrieval_executor::RetrievalRequestWork,
        execution: &crate::NeuralCognitiveExecutionV1,
        sink: &Arc<CognitiveRetrievalLearningSink>,
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        assignment: RetrievalAssignmentObservationV1,
        delivered: Vec<RetrievalCandidateIdentityV1>,
        context_exposed: bool,
        published_context_digest: Option<Digest32>,
        downstream_policy_digest: Option<Digest32>,
        delivery_propensity: ProbabilityQ32,
    ) -> Result<(), CognitiveContextError> {
        match self {
            // The publication-selector route records only on its original
            // consumer ACK and must never call this typed append adapter.
            Self::Legacy => Err(CognitiveContextError::RetrievalLearningUnavailable),
            Self::Tracked { progress, failure } => {
                let key = progress.query();
                let result = if key.owner() != owner
                    || key.body_generation() != body_generation
                    || progress.rpc_request_id() != request_id
                {
                    Err(RetrievalRecordingErrorV2::InvalidIdentity)
                } else {
                    sink.record_retrieval_once_with_work(
                        context_plans,
                        request,
                        execution,
                        progress,
                        &assignment,
                        &delivered,
                        context_exposed,
                        published_context_digest,
                        downstream_policy_digest,
                        delivery_propensity,
                    )
                    .await
                };
                let result = result.and_then(|()| {
                    if matches!(progress.state(),
                        crate::cognitive_retrieval_learning::RetrievalCommitStateV2::Historical { .. })
                    {
                        // A racing duplicate may have read Memory, but must not
                        // register a second publication lease for the old commit.
                        Err(RetrievalRecordingErrorV2::OriginalCommitObserved)
                    } else { Ok(()) }
                });
                if let Err(error) = result {
                    **failure = Some(error);
                    return Err(CognitiveContextError::RetrievalLearningUnavailable);
                }
                Ok(())
            }
        }
    }
}

/// Private fields prevent caller-supplied snapshots from becoming commit facts.
/// A successful assignment is not evidence that the socket/model received context.
pub(crate) struct CognitiveContextLearningCompletionV2 {
    context: Result<CognitiveContextSnapshot, CognitiveContextError>,
    progress: RetrievalCommitProgressV2,
    failure: Option<RetrievalRecordingErrorV2>,
}

impl CognitiveContextLearningCompletionV2 {
    pub(super) fn new(
        context: Result<CognitiveContextSnapshot, CognitiveContextError>,
        progress: RetrievalCommitProgressV2,
        failure: Option<RetrievalRecordingErrorV2>,
    ) -> Self {
        Self {
            context,
            progress,
            failure,
        }
    }

    pub(crate) fn into_parts(
        self,
    ) -> (
        Result<CognitiveContextSnapshot, CognitiveContextError>,
        RetrievalCommitProgressV2,
        Option<RetrievalRecordingErrorV2>,
    ) {
        (self.context, self.progress, self.failure)
    }
}
