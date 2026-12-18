//! Retrieval dataset and candidate calls using the configured original owners.
//! Lock order is retrieval then learning; no synchronous guard crosses an await.

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LedgerWriter;
use tokio_util::sync::CancellationToken;

use super::SharedTerminalRuntimeOwnerV1;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::SharedRetrievalDatasetEvidenceV1;
use crate::SharedRetrievalDatasetHistoryV1;
use crate::SharedRetrievalDatasetV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_terminal_clock::SharedTerminalClockV1;

impl SharedTerminalRuntimeOwnerV1 {
    fn with_retrieval_owners<T>(
        learning: &IntuitionPolicyLearningSink,
        state: &AgentdState,
        cancellation: &CancellationToken,
        clock: SharedTerminalClockV1,
        operation: impl FnOnce(&LedgerWriter, &LedgerWriter, u64) -> Result<T, SharedTerminalCellError>,
    ) -> Result<T, SharedTerminalCellError> {
        let retrieval =
            state
                .cognitive_retrieval_learning
                .get()
                .ok_or(SharedTerminalCellError::Binding(
                    "retrieval dataset owner not configured",
                ))?;
        retrieval
            .with_readonly_writer(|retrieval_writer| {
                learning
                    .with_writer(|learning_writer| {
                        Self::require_admission(state, cancellation).map_err(|_| {
                            SharedTerminalCellError::Binding("native owner admission")
                        })?;
                        operation(learning_writer, retrieval_writer, clock.now()?)
                    })
                    .map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
            })
            .map_err(|_| SharedTerminalCellError::Binding("retrieval owner unavailable"))?
    }

    pub(super) fn revalidate_candidate_from_owners(
        learning: &IntuitionPolicyLearningSink,
        state: &AgentdState,
        cancellation: &CancellationToken,
        candidate: &SharedTerminalCandidateV1,
        clock: SharedTerminalClockV1,
    ) -> Result<(), SharedTerminalCellError> {
        if candidate.requires_retrieval_owner() {
            Self::with_retrieval_owners(
                learning,
                state,
                cancellation,
                clock,
                |learning, retrieval, now| {
                    candidate.revalidate_retrieval_owners(learning, retrieval, now)
                },
            )
        } else {
            learning
                .with_writer(|writer| {
                    Self::require_admission(state, cancellation)
                        .map_err(|_| SharedTerminalCellError::Binding("native owner admission"))?;
                    candidate.revalidate_ledger(writer, clock.now()?)
                })
                .map_err(|_| SharedTerminalCellError::Binding("learning owner unavailable"))?
        }
    }

    pub(super) fn freeze_retrieval_dataset(
        &self,
        plan: DatasetFreezePlanV2,
        evidence: SharedRetrievalDatasetEvidenceV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<SharedRetrievalDatasetV1, SharedTerminalRuntimeErrorV1> {
        evidence.require_owner(&self.agent_id)?;
        Ok(Self::with_retrieval_owners(
            &self.learning,
            state,
            cancellation,
            SharedTerminalClockV1::NativeMilliseconds,
            |learning, retrieval, now| {
                SharedRetrievalDatasetV1::freeze(learning, retrieval, plan, evidence, now)
            },
        )?)
    }

    pub(super) async fn restore_retrieval_dataset(
        &self,
        policy_id: Sha256Digest,
        history: SharedRetrievalDatasetHistoryV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<SharedRetrievalDatasetV1, SharedTerminalRuntimeErrorV1> {
        history.validate_bounds()?;
        // The Memory await holds neither Ledger mutex. Sample time only inside
        // the original retrieval -> learning owner pair after that await.
        let source = self.replay.read_source(&policy_id).await?;
        Ok(Self::with_retrieval_owners(
            &self.learning,
            state,
            cancellation,
            SharedTerminalClockV1::NativeMilliseconds,
            |learning, retrieval, now| {
                let dataset =
                    SharedRetrievalDatasetV1::restore(learning, retrieval, history, &source, now)?;
                dataset.require_owner(&self.agent_id)?;
                Ok(dataset)
            },
        )?)
    }

    pub(super) async fn train_retrieval_bound(
        &self,
        policy_id: Sha256Digest,
        dataset: SharedRetrievalDatasetV1,
        profile: TerminalCellProfileV1,
        source_bindings: Vec<SignedDecisionReplayBindingV1>,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalRuntimeErrorV1> {
        dataset.require_owner(&self.agent_id)?;
        let source = self.replay.read_source(&policy_id).await?;
        let clock = SharedTerminalClockV1::NativeMilliseconds;
        let candidate = Self::with_retrieval_owners(
            &self.learning,
            state,
            cancellation,
            clock,
            |learning, retrieval, now| {
                AgentdSharedReplayHostV1::fit_retrieval_bound_from_source(
                    source,
                    learning,
                    retrieval,
                    dataset,
                    profile,
                    source_bindings,
                    now,
                )
            },
        )?;
        let mut check = |candidate: &SharedTerminalCandidateV1, _| {
            Self::revalidate_candidate_from_owners(
                &self.learning,
                state,
                cancellation,
                candidate,
                clock,
            )
        };
        self.replay
            .revalidate_with_ledger_check(&candidate, clock, &mut check)
            .await?;
        Ok(candidate)
    }
}
