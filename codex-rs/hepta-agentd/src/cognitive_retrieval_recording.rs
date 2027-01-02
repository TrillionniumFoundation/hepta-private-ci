//! Typed submission facts and read-only recovery through the original writer.
//! These values do not authorize context use, another append, or witness repair.
use std::sync::Arc;

use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::HistoricalRetrievalAssignmentV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::RetrievalAssignmentBridgeError;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_learning_ledger::retrieval_assignment_event_with_delivery_policy;
use codex_hepta_memory_retrieval::RetrievalAssignmentObservationV1;
use codex_hepta_memory_retrieval::RetrievalCandidateIdentityV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;

use super::CognitiveRetrievalLearningSink;
use super::RetrievalCommitQueryV2;

/// Complete bounded bridge output, retained before the blocking append is spawned.
/// Clone is for read-only reconciliation; this type has no submit method.
#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RetrievalAppendIntentV2 {
    query: RetrievalCommitQueryV2,
    assignment: RetrievalAssignmentFact,
    original_rpc_request_id: u64,
}

impl RetrievalAppendIntentV2 {
    pub(crate) fn query(&self) -> &RetrievalCommitQueryV2 {
        &self.query
    }
    pub(crate) fn assignment(&self) -> &RetrievalAssignmentFact {
        &self.assignment
    }
    pub(crate) fn original_rpc_request_id(&self) -> u64 {
        self.original_rpc_request_id
    }
}

/// A consumed initial submission, deliberately not Clone.
struct PreparedRetrievalAppendV2(RetrievalAppendIntentV2);

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum RetrievalCommitStateV2 {
    NotSubmitted,
    /// The original worker can still finish. This is not an absent-record claim.
    Unresolved,
    /// The append returned a receipt. False means ACK unconfirmed, not disproved.
    LedgerCommitted {
        append: AppendReceipt,
        witness_acknowledged: bool,
    },
    Historical {
        original: HistoricalRetrievalAssignmentV1,
        prepared_assignment_matched: bool,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RetrievalCommitProgressV2 {
    query: RetrievalCommitQueryV2,
    rpc_request_id: u64,
    intent: Option<RetrievalAppendIntentV2>,
    state: RetrievalCommitStateV2,
}

impl RetrievalCommitProgressV2 {
    pub(crate) fn new(query: RetrievalCommitQueryV2, rpc_request_id: u64) -> Self {
        Self {
            query,
            rpc_request_id,
            intent: None,
            state: RetrievalCommitStateV2::NotSubmitted,
        }
    }
    pub(crate) fn query(&self) -> &RetrievalCommitQueryV2 {
        &self.query
    }
    pub(crate) fn rpc_request_id(&self) -> u64 {
        self.rpc_request_id
    }
    pub(crate) fn intent(&self) -> Option<&RetrievalAppendIntentV2> {
        self.intent.as_ref()
    }
    pub(crate) fn state(&self) -> &RetrievalCommitStateV2 {
        &self.state
    }
    pub(crate) fn acknowledged(&self) -> bool {
        matches!(
            &self.state,
            RetrievalCommitStateV2::LedgerCommitted {
                witness_acknowledged: true,
                ..
            } | RetrievalCommitStateV2::Historical {
                original: HistoricalRetrievalAssignmentV1 {
                    receipt: codex_hepta_learning_ledger::HistoricalAppendReceiptV1 {
                        state: HistoricalAppendStateV1::WitnessAcknowledged,
                        ..
                    },
                    ..
                },
                ..
            }
        )
    }
}

#[derive(Debug)]
pub(crate) enum RetrievalRecordingErrorV2 {
    InvalidIdentity,
    IdentityConflict,
    InvalidBridge(RetrievalAssignmentBridgeError),
    WriterLock,
    Owner(ProductionLedgerError),
    WorkerUnresolved,
    WitnessUnacknowledged,
    OriginalCommitObserved,
}

impl CognitiveRetrievalLearningSink {
    /// Only observes this already-open owner. None is not permission to dispatch.
    pub(crate) fn recover_retrieval_commit(
        &self,
        query: &RetrievalCommitQueryV2,
    ) -> Result<Option<HistoricalRetrievalAssignmentV1>, RetrievalRecordingErrorV2> {
        self.learning
            .with_writer(|writer| {
                writer.historical_retrieval_assignment(
                    query.ledger_binding(),
                    query.record_id(),
                    query.episode_id(),
                )
            })
            .map_err(|_| RetrievalRecordingErrorV2::WriterLock)?
            .map_err(RetrievalRecordingErrorV2::Owner)
    }

    /// Key lookup alone cannot prove an external request. This additionally
    /// compares every original canonical assignment field retained before submit.
    pub(crate) fn recover_exact_retrieval_commit(
        &self,
        intent: &RetrievalAppendIntentV2,
    ) -> Result<Option<HistoricalRetrievalAssignmentV1>, RetrievalRecordingErrorV2> {
        let observed = self.recover_retrieval_commit(&intent.query)?;
        if observed
            .as_ref()
            .is_some_and(|row| row.assignment != intent.assignment)
        {
            return Err(RetrievalRecordingErrorV2::IdentityConflict);
        }
        Ok(observed)
    }

    /// The existing caller budget owns the history worker and its original
    /// Ledger/learning permits until that worker actually exits.
    pub(crate) async fn recover_retrieval_commit_with_work(
        self: &Arc<Self>,
        context_plans: &crate::cognitive_context::ContextPlanningHostV1,
        request: &crate::retrieval_executor::RetrievalRequestWork,
        execution: &crate::NeuralCognitiveExecutionV1,
        query: &RetrievalCommitQueryV2,
    ) -> Result<Option<HistoricalRetrievalAssignmentV1>, RetrievalRecordingErrorV2> {
        let sink = Arc::clone(self);
        let query = query.clone();
        context_plans
            .run_learning(request, execution, move || {
                Ok(sink.recover_retrieval_commit(&query))
            })
            .await
            .map_err(|_| RetrievalRecordingErrorV2::WorkerUnresolved)?
    }

    /// Best-effort initial history check, not a durable single-flight gate.
    /// Concurrent initial calls can both observe absence and read Memory;
    /// the original writer still serializes exact assignment identity at append.
    pub(crate) async fn observe_existing_commit(
        self: &Arc<Self>,
        context_plans: &crate::cognitive_context::ContextPlanningHostV1,
        request: &crate::retrieval_executor::RetrievalRequestWork,
        execution: &crate::NeuralCognitiveExecutionV1,
        progress: &mut RetrievalCommitProgressV2,
    ) -> Result<bool, RetrievalRecordingErrorV2> {
        if !matches!(progress.state, RetrievalCommitStateV2::NotSubmitted) {
            return Err(RetrievalRecordingErrorV2::IdentityConflict);
        }
        let row = self
            .recover_retrieval_commit_with_work(context_plans, request, execution, &progress.query)
            .await?;
        match row {
            None => Ok(false),
            Some(row) => {
                let acknowledged =
                    row.receipt.state == HistoricalAppendStateV1::WitnessAcknowledged;
                progress.state = RetrievalCommitStateV2::Historical {
                    original: row,
                    prepared_assignment_matched: false,
                };
                if acknowledged {
                    Ok(true)
                } else {
                    Err(RetrievalRecordingErrorV2::WitnessUnacknowledged)
                }
            }
        }
    }

    // Historical sink-only tests retain their original raw worker interface.
    // Production routes use the caller-owned budget below.
    #[cfg(test)]
    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn record_retrieval_once(
        self: &Arc<Self>,
        progress: &mut RetrievalCommitProgressV2,
        observation: &RetrievalAssignmentObservationV1,
        delivered: &[RetrievalCandidateIdentityV1],
        context_exposed: bool,
        published_context_digest: Option<Digest32>,
        downstream_policy_digest: Option<Digest32>,
        delivery_propensity: ProbabilityQ32,
    ) -> Result<(), RetrievalRecordingErrorV2> {
        let prepared = Self::prepare_retrieval_append(
            progress,
            observation,
            delivered,
            context_exposed,
            published_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        )?;
        let sink = Arc::clone(self);
        let (state, result) = tokio::task::spawn_blocking(move || sink.submit_initial(prepared))
            .await
            .map_err(|_| RetrievalRecordingErrorV2::WorkerUnresolved)?;
        progress.state = state;
        result
    }

    #[allow(clippy::too_many_arguments)]
    fn prepare_retrieval_append(
        progress: &mut RetrievalCommitProgressV2,
        observation: &RetrievalAssignmentObservationV1,
        delivered: &[RetrievalCandidateIdentityV1],
        context_exposed: bool,
        published_context_digest: Option<Digest32>,
        downstream_policy_digest: Option<Digest32>,
        delivery_propensity: ProbabilityQ32,
    ) -> Result<PreparedRetrievalAppendV2, RetrievalRecordingErrorV2> {
        if !matches!(progress.state, RetrievalCommitStateV2::NotSubmitted) {
            return Err(RetrievalRecordingErrorV2::IdentityConflict);
        }
        let query = progress.query.clone();
        let event = retrieval_assignment_event_with_delivery_policy(
            query.record_id().clone(),
            query.episode_id().clone(),
            observation,
            delivered,
            context_exposed,
            published_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        )
        .map_err(RetrievalRecordingErrorV2::InvalidBridge)?;
        let LedgerEvent::RetrievalAssignment(assignment) = event else {
            return Err(RetrievalRecordingErrorV2::InvalidIdentity);
        };
        let intent = RetrievalAppendIntentV2 {
            query,
            assignment,
            original_rpc_request_id: progress.rpc_request_id,
        };
        let prepared = PreparedRetrievalAppendV2(intent.clone());
        // A cancelled receiver must not reset this to NotSubmitted.
        progress.intent = Some(intent);
        progress.state = RetrievalCommitStateV2::Unresolved;
        Ok(prepared)
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn record_retrieval_once_with_work(
        self: &Arc<Self>,
        context_plans: &crate::cognitive_context::ContextPlanningHostV1,
        request: &crate::retrieval_executor::RetrievalRequestWork,
        execution: &crate::NeuralCognitiveExecutionV1,
        progress: &mut RetrievalCommitProgressV2,
        observation: &RetrievalAssignmentObservationV1,
        delivered: &[RetrievalCandidateIdentityV1],
        context_exposed: bool,
        published_context_digest: Option<Digest32>,
        downstream_policy_digest: Option<Digest32>,
        delivery_propensity: ProbabilityQ32,
    ) -> Result<(), RetrievalRecordingErrorV2> {
        execution
            .check()
            .and_then(|()| request.checkpoint())
            .map_err(|_| RetrievalRecordingErrorV2::WorkerUnresolved)?;
        let prepared = Self::prepare_retrieval_append(
            progress,
            observation,
            delivered,
            context_exposed,
            published_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        )?;
        let sink = Arc::clone(self);
        let (completed, mut observed) = tokio::sync::oneshot::channel();
        let budget = context_plans
            .run_learning(request, execution, move || {
                let result = sink.submit_initial(prepared);
                // Retain a returned original receipt even if the executor's
                // final checkpoint rejects this caller's late result. A lost
                // receiver still leaves the durable owner available to readback.
                let _ = completed.send(result);
                Ok(())
            })
            .await;
        let (state, result) = observed
            .try_recv()
            .map_err(|_| RetrievalRecordingErrorV2::WorkerUnresolved)?;
        progress.state = state;
        result?;
        budget.map_err(|_| RetrievalRecordingErrorV2::WorkerUnresolved)
    }

    fn submit_initial(
        &self,
        prepared: PreparedRetrievalAppendV2,
    ) -> (
        RetrievalCommitStateV2,
        Result<(), RetrievalRecordingErrorV2>,
    ) {
        let intent = prepared.0;
        self.learning
            .with_writer(|writer| {
                // Part of the initial submit, under the same original guard.
                // Read-only recovery never enters this branch or advances a witness.
                match writer.historical_retrieval_assignment(
                    intent.query.ledger_binding(),
                    intent.query.record_id(),
                    intent.query.episode_id(),
                ) {
                    Ok(Some(original)) => {
                        if original.assignment != intent.assignment {
                            // A concurrent real read can produce a different plan
                            // clock/digest. Keep the already-observed original ACK;
                            // do not mislabel it as this newly prepared assignment.
                            return (
                                RetrievalCommitStateV2::Historical {
                                    original,
                                    prepared_assignment_matched: false,
                                },
                                Err(RetrievalRecordingErrorV2::IdentityConflict),
                            );
                        }
                        let acknowledged =
                            original.receipt.state == HistoricalAppendStateV1::WitnessAcknowledged;
                        return (
                            RetrievalCommitStateV2::Historical {
                                original,
                                prepared_assignment_matched: true,
                            },
                            if acknowledged {
                                Ok(())
                            } else {
                                Err(RetrievalRecordingErrorV2::WitnessUnacknowledged)
                            },
                        );
                    }
                    Err(error) => {
                        return (
                            RetrievalCommitStateV2::Unresolved,
                            Err(RetrievalRecordingErrorV2::Owner(error)),
                        );
                    }
                    Ok(None) => {}
                }
                match writer.append_retrieval_assignment_current(intent.assignment) {
                    Ok(append) => (
                        RetrievalCommitStateV2::LedgerCommitted {
                            append,
                            witness_acknowledged: true,
                        },
                        Ok(()),
                    ),
                    Err(ProductionLedgerError::IndeterminateAfterLedgerCommit {
                        receipt,
                        witness_error,
                    }) => (
                        RetrievalCommitStateV2::LedgerCommitted {
                            append: receipt.clone(),
                            witness_acknowledged: false,
                        },
                        Err(RetrievalRecordingErrorV2::Owner(
                            ProductionLedgerError::IndeterminateAfterLedgerCommit {
                                receipt,
                                witness_error,
                            },
                        )),
                    ),
                    // Other errors are not proof that backend.append was absent.
                    Err(error) => (
                        RetrievalCommitStateV2::Unresolved,
                        Err(RetrievalRecordingErrorV2::Owner(error)),
                    ),
                }
            })
            .unwrap_or({
                (
                    RetrievalCommitStateV2::Unresolved,
                    Err(RetrievalRecordingErrorV2::WriterLock),
                )
            })
    }
}
