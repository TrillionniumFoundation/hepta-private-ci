//! Original strict journal -> fresh original Memory consumer on every use.
//! Cold reconstruction restores historical routing, never source permission.

use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_neuron::CellHeadSourceRowsViewV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::FileAnchorWitnessStore;

use crate::CellHeadMemoryReplayTargetV1;
use crate::CellHeadPublicationSourceV1;
use crate::HostCurrentCutMemoryErrorV1;
use crate::HostCurrentCutMemoryV1;

/// The host retains the separate training result and its outer postcheck. This
/// route records neither an independent evaluation nor an adoption decision.
pub struct CellLearningCandidateRouteV1 {
    pub(super) request: CellUpdateRequestV1,
    pub(super) journal: CellHeadSourceSetTrainingJournalV1<FileAnchorWitnessStore>,
    pub(super) memory_uses: Vec<SharedExperienceUseV1>,
    pub(super) replay_target: CellHeadMemoryReplayTargetV1,
    pub(super) rows: CellHeadSourceRowsViewV1,
}

impl CellLearningCandidateRouteV1 {
    /// The original owner/witness opens the journal before this read. Unknown or
    /// failed fits cannot be replayed as completed candidates. Supplied Memory
    /// references remain descriptive until with_source checks the real owner.
    pub fn recover_completed(
        mut journal: CellHeadSourceSetTrainingJournalV1<FileAnchorWitnessStore>,
        request: CellUpdateRequestV1,
        memory_uses: Vec<SharedExperienceUseV1>,
    ) -> Result<Self, CellHeadTrainingErrorV1> {
        let (replay_target, rows) =
            journal.with_completed_readback(&request, |usage, completion| {
                if completion.artifact.is_none() {
                    return Err(CellHeadTrainingErrorV1::InvalidInput);
                }
                let inputs = usage.inputs();
                Ok((
                    CellHeadMemoryReplayTargetV1::new(
                        &inputs.parent,
                        &inputs.binding,
                        &request.scope,
                    )?,
                    usage.source_rows_view()?,
                ))
            })??;
        Ok(Self {
            request,
            journal,
            memory_uses,
            replay_target,
            rows,
        })
    }

    pub fn request(&self) -> &CellUpdateRequestV1 {
        &self.request
    }

    pub fn memory_uses(&self) -> &[SharedExperienceUseV1] {
        &self.memory_uses
    }

    /// Re-enter real CurrentCut Memory for publication, loading or numerical use
    /// through the existing CellHead APIs. The callback and outer source check
    /// are both retained, including an acknowledged result followed by refusal.
    pub async fn with_source<T>(
        &mut self,
        memory: &HostCurrentCutMemoryV1,
        consumer: &FederationConsumerAccess,
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(&mut CellHeadPublicationSourceV1<'_, '_, FileAnchorWitnessStore>) -> T,
    ) -> Result<
        SharedReplayConsumerOutcomeV1<Result<T, CellHeadTrainingErrorV1>>,
        HostCurrentCutMemoryErrorV1,
    > {
        memory
            .with_replay(
                consumer,
                &self.replay_target,
                &self.rows,
                &self.memory_uses,
                budget,
                |entry| {
                    self.journal.with_completed_readback(
                        &self.request,
                        |usage, completion| {
                            entry.require_training_use(usage)?;
                            if completion.artifact.is_none() {
                                return Err(CellHeadTrainingErrorV1::InvalidInput);
                            }
                            Ok(())
                        },
                    )??;
                    let mut source = CellHeadPublicationSourceV1 {
                        journal: &mut self.journal,
                        request: &self.request,
                        replay: entry,
                    };
                    Ok(consume(&mut source))
                },
            )
            .await
    }
}
