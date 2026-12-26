//! Memory-first composition with the configured policy host's original writer.

use super::*;
use crate::AgentdIntuitionPolicyError;
use crate::AgentdIntuitionPolicyHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SignedReservedDecisionReplayBindingV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::ReservedDatasetSnapshotReceiptV1;
use std::error::Error;
use std::fmt;
use std::sync::Arc;

/// Descriptive inputs for the one configured Ledger owner. A caller cannot
/// substitute a second writer, a snapshot or a claimed current-authority view.
pub struct CellHeadReservedMemoryOwnerGroupV1<'a> {
    pub payload: CellHeadMemoryPayloadGroupV1,
    pub dataset: &'a ReservedDatasetSnapshotReceiptV1,
    pub relations: &'a [SignedReservedDecisionReplayBindingV1],
}

/// The host supplies its actual generation, authenticated consumer and clock.
/// This library composition does not replace daemon lifecycle admission.
pub struct CellHeadReservedMemoryOwnerRequestV1<'a> {
    pub spawn_generation: u64,
    pub consumer: &'a FederationConsumerAccess,
    pub target: &'a CellHeadMemoryReplayTargetV1,
    pub actual_rows: &'a CellHeadSourceRowsViewV1,
    pub groups: &'a [CellHeadReservedMemoryOwnerGroupV1<'a>],
    pub owners: &'a [SharedReplayOwnerV1<'a>],
    pub budget: SharedReplayConsumerBudgetV1,
    pub clock: &'a dyn AuthorityClock,
}

#[derive(Debug)]
pub enum CellHeadReservedMemoryOwnerErrorV1 {
    LearningOwner(AgentdIntuitionPolicyError),
    Memory(CognitiveStoreError),
    Training(E),
}

impl fmt::Display for CellHeadReservedMemoryOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::LearningOwner(error) => write!(formatter, "reserved learning owner: {error}"),
            Self::Memory(error) => write!(formatter, "reserved Memory owner: {error}"),
            Self::Training(error) => write!(formatter, "reserved training: {error}"),
        }
    }
}

impl Error for CellHeadReservedMemoryOwnerErrorV1 {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::LearningOwner(error) => Some(error),
            Self::Memory(error) => Some(error),
            Self::Training(error) => Some(error),
        }
    }
}

/// Acquire original Memory owners, then try the exact configured Ledger writer.
///
/// Sink identity is Arc identity against the actual product host, not equality
/// of owner names or trust digests. No Ledger guard exists during Memory awaits;
/// a busy or poisoned writer refuses before the caller's callback. All groups
/// use that one scoped writer and the original current-owner relation checker.
///
/// The callback is synchronous and cannot return a borrowed live entry. It must
/// not block_on/await an issuer, spawn borrowed work or reenter these owners.
/// First construct the original journal preview here, return and release both
/// owners, obtain the exact external ModelUpdate grant, then reenter and invoke
/// that same journal's admit(...).run() wholly inside the second callback.
///
/// Cancellation before callback entry does no training. Once synchronous entry
/// begins it is not preemptible by dropping a caller future. Cancellation during
/// Memory's later rollback await can lose delivery of a durable completion;
/// recovery must read the original witnessed journal, never allocate a new one
/// or infer no work from timeout/postcheck failure. The original outcome and
/// source_postcheck remain separate. R4/R5 issuers and daemon routing are not
/// provided by this single-Ledger-owner composition.
pub async fn with_policy_owned_cell_head_reserved_memory_replay_v1<T>(
    host: &AgentdIntuitionPolicyHostV1,
    learning: &Arc<IntuitionPolicyLearningSink>,
    request: CellHeadReservedMemoryOwnerRequestV1<'_>,
    consume: impl FnOnce(&CellHeadMemoryReplayEntryV1<'_>) -> Result<T, E>,
) -> Result<
    SharedReplayConsumerOutcomeV1<Result<T, CellHeadReservedMemoryOwnerErrorV1>>,
    CellHeadReservedMemoryOwnerErrorV1,
> {
    use CellHeadReservedMemoryOwnerErrorV1 as OwnerError;
    host.require_identity(request.consumer.agent_id(), request.spawn_generation)
        .map_err(OwnerError::LearningOwner)?;
    host.require_learning_sink(learning)
        .map_err(OwnerError::LearningOwner)?;
    reserved::validate_group_sizes(
        request
            .groups
            .iter()
            .map(|group| (group.payload.policy_ids.len(), group.relations.len())),
    )
    .map_err(OwnerError::Memory)?;
    let purpose = request
        .target
        .purpose(request.consumer)
        .map_err(OwnerError::Training)?;
    with_shared_replay_sources_v1(
        request.consumer,
        &purpose,
        request.owners,
        request.budget,
        |memory| {
            learning
                .try_with_writer(|writer| {
                    let ledger = &*writer;
                    let groups = request
                        .groups
                        .iter()
                        .map(|group| CellHeadReservedMemoryGroupV1 {
                            payload: group.payload.clone(),
                            ledger,
                            dataset: group.dataset,
                            relations: group.relations,
                        })
                        .collect::<Vec<_>>();
                    let borrowed = CellHeadReservedMemoryRequestV1 {
                        consumer: request.consumer,
                        target: request.target,
                        actual_rows: request.actual_rows,
                        groups: &groups,
                        owners: request.owners,
                        budget: request.budget,
                        clock: request.clock,
                    };
                    reserved::consume_reserved_entry(&borrowed, memory, consume)
                        .map_err(OwnerError::Training)
                })
                .map_err(OwnerError::LearningOwner)?
        },
    )
    .await
    .map_err(OwnerError::Memory)
}

#[cfg(test)]
#[path = "cell_head_reserved_memory_owner_tests.rs"]
mod tests;
