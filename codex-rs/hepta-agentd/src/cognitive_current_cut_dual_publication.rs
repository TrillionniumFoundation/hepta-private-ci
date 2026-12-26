//! A distinct original-registry publication purpose inside real Current/Replay.
use super::*;
use crate::CellHeadDualCurrentReplayOutcomeV1;
use crate::CellHeadDualCurrentReplayRequestV1;
use crate::CellHeadDualModelUpdateLeaseV1;
use crate::CellHeadDualPublicationErrorV1 as PError;
use crate::CompletedCellHeadDualPublicationV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHeadDualTrainingJournalV1;
use std::time::Duration;
use std::time::Instant;
type PResult<T> = std::result::Result<T, PError>;

#[path = "cognitive_current_cut_dual_publication_types.rs"]
mod types;
pub use types::CellHeadDualPublicationEntryV1;
pub use types::CellHeadDualPublicationLeaseV1;
pub use types::CellHeadDualPublicationPreviewV1;
pub use types::CellHeadDualPublicationScopeOutcomeV1;
use types::DualPublicationOwnerIdentity;
pub(crate) use types::DualPublicationSourceIdentity;
pub use types::cell_head_dual_publication_binding_v1;
use types::publication_operation_digest;
#[path = "cognitive_current_cut_dual_next_use.rs"]
mod next_use;
pub use next_use::CellHeadDualNextUseLeaseV1;
pub use next_use::CellHeadDualNextUseMaterialV1;
pub use next_use::CellHeadDualNextUseOutcomeV1;
pub use next_use::cell_head_dual_next_use_binding_v1;

impl HostCurrentCutMemoryV1 {
    fn dual_publication_owner(&self) -> Result<DualPublicationOwnerIdentity> {
        let scope = self.authority.scope();
        Ok(DualPublicationOwnerIdentity {
            registry_owner: scope.registry_owner_id.clone(),
            owner_agent: self.owner_agent_id().clone(),
            current_cut_owner: scope.cut_owner_id.clone(),
            recovery_binding: self.authority.binding_digest()?,
            principal: scope.principal_id.clone(),
            consumer_workspace: scope.consumer_workspace_sha256.clone(),
        })
    }

    /// Read-only preview: original full rows/journal and original ModelUpdate
    /// are reentered. No preview escapes a failed final Memory/Current check.
    pub async fn preview_dual_publication<W: AnchorWitnessStore>(
        &self,
        replay: CellHeadDualCurrentReplayRequestV1<'_>,
        mut candidate: CompletedCellHeadDualPublicationV1,
        journal: &mut CellHeadDualTrainingJournalV1<W>,
        model: &CellHeadDualModelUpdateLeaseV1,
    ) -> PResult<CellHeadDualPublicationPreviewV1> {
        let started = Instant::now();
        if !(1..=30_000_000).contains(&replay.budget.maximum_elapsed_micros) {
            return Err(PError::Binding("dual publication preview deadline"));
        }
        let deadline = started + Duration::from_micros(replay.budget.maximum_elapsed_micros);
        let owner = self.dual_publication_owner()?;
        let consumer = replay.consumer.clone();
        let result = self
            .with_dual_replay_until(replay, deadline, |source| {
                journal.with_recorded_completion(
                    candidate.training_request(),
                    &mut source.authorization(model),
                    |completed| {
                        candidate.require_completed(&completed)?;
                        source.require_training_use(completed.usage())?;
                        Ok::<_, PError>(source.publication_origin()?)
                    },
                )
            })
            .await?;
        result.memory_postcheck.map_err(E::Memory)?;
        result
            .current_postcheck
            .ok_or(PError::Binding("preview Current postcheck missing"))??;
        let read = result.outcome?;
        read.qualification?;
        read.model_scope_exit?;
        let sources = read
            .consumer
            .ok_or(PError::Binding("original completion not entered"))??;
        sources
            .require_owner_consumer(&owner.owner_agent, &consumer)
            .map_err(E::Memory)?;
        if Instant::now() >= deadline {
            return Err(PError::Binding("preview final deadline"));
        }
        let source = DualPublicationSourceIdentity {
            owner,
            sources,
            completion_identity: candidate.completion_identity()?.into_array(),
        };
        candidate.source_root = source.digest()?;
        Ok(CellHeadDualPublicationPreviewV1 { source, candidate })
    }

    /// One absolute deadline starts here and is passed through Current lock,
    /// Memory acquisition and the entire publication scope. The original
    /// registry supplies the only verifier; callers cannot substitute an issuer.
    pub async fn with_dual_publication<T>(
        &self,
        replay: CellHeadDualCurrentReplayRequestV1<'_>,
        preview: &CellHeadDualPublicationPreviewV1,
        lease: &CellHeadDualPublicationLeaseV1,
        operation: &LearningArtifactPublishRequestV1,
        consume: impl FnOnce(&CellHeadDualPublicationEntryV1<'_, '_>) -> T,
    ) -> Result<CellHeadDualCurrentReplayOutcomeV1<PResult<CellHeadDualPublicationScopeOutcomeV1<T>>>>
    {
        let started = Instant::now();
        if !(1..=30_000_000).contains(&replay.budget.maximum_elapsed_micros) {
            return Err(E::Invalid("dual publication scope deadline"));
        }
        let deadline = started + Duration::from_micros(replay.budget.maximum_elapsed_micros);
        if preview.source.owner != self.dual_publication_owner()? {
            return Err(E::Invalid("dual publication original owner/root/custody"));
        }
        let binding = cell_head_dual_publication_binding_v1(preview, operation)
            .map_err(|e| E::Authority(e.to_string()))?;
        let operation =
            publication_operation_digest(operation).map_err(|e| E::Authority(e.to_string()))?;
        let verifier = self.authority.original_registry_verifier();
        self.with_dual_replay_until(replay, deadline, |source| {
            let enter = || -> PResult<_> {
                if source.publication_origin()? != preview.source.sources {
                    return Err(PError::Binding("different actual original policies"));
                }
                let token = lease.token(&verifier, preview, &binding)?;
                let entry = CellHeadDualPublicationEntryV1 {
                    preview,
                    replay: source,
                    verifier: &verifier,
                    lease,
                    binding: &binding,
                    operation,
                };
                entry.check_current()?;
                let mut consumer = None;
                let scope_exit = verifier
                    .with_verified_use(token, &binding, || {
                        consumer = Some(consume(&entry));
                    })
                    .map_err(|e| PError::Authority(e.to_string()));
                let publication_postcheck = entry.check_current();
                Ok(CellHeadDualPublicationScopeOutcomeV1 {
                    consumer,
                    scope_exit,
                    publication_postcheck,
                })
            };
            Ok(enter())
        })
        .await
    }
}
