//! One original Current owner, complete dual rows and every original policy.
use super::*;
use crate::CellHeadDualMemoryReplayEntryV1;
use crate::CellHeadDualMemoryReplayTargetV1;
use crate::cell_head_dual_memory_source::with_cell_head_dual_memory_replay_v1;
use codex_hepta_neuron::CellHeadDualSourceRowsViewV1;
use std::cell::RefCell;
use std::time::Duration;
use std::time::Instant;

/// Descriptive selection of one existing host Current owner and its grants.
/// Each payload group belongs to this same owner; groups are not distinct users.
pub struct CellHeadDualCurrentReplayRequestV1<'a> {
    pub consumer: &'a FederationConsumerAccess,
    pub target: &'a CellHeadDualMemoryReplayTargetV1,
    pub rows: &'a CellHeadDualSourceRowsViewV1,
    pub expected: &'a [SharedExperienceUseV1],
    pub groups: &'a [CellHeadMemoryPayloadGroupV1],
    pub budget: SharedReplayConsumerBudgetV1,
}
/// The entered result survives original Memory or Current postcheck refusal.
/// All three results must be inspected; no output is later use authority.
pub struct CellHeadDualCurrentReplayOutcomeV1<T> {
    pub outcome: std::result::Result<T, CellHeadTrainingErrorV1>,
    pub memory_postcheck: std::result::Result<(), CognitiveStoreError>,
    pub current_postcheck: Option<std::result::Result<(), CellHeadTrainingErrorV1>>,
}
impl HostCurrentCutMemoryV1 {
    /// One elapsed deadline starts at this public entry and covers validation,
    /// Current acquisition, actual SQLite preparation and the entire callback.
    /// Native Memory retains its original budget/window checks as well. This is
    /// cooperative; it does not interrupt a running synchronous numerical call.
    pub async fn with_dual_replay<T>(
        &self,
        request: CellHeadDualCurrentReplayRequestV1<'_>,
        consume: impl FnOnce(
            &CellHeadDualMemoryReplayEntryV1<'_>,
        ) -> std::result::Result<T, CellHeadTrainingErrorV1>,
    ) -> Result<CellHeadDualCurrentReplayOutcomeV1<T>> {
        let started = Instant::now();
        if !(1..=30_000_000).contains(&request.budget.maximum_elapsed_micros) {
            return Err(E::Invalid("dual Current Replay deadline"));
        }
        let deadline = started + Duration::from_micros(request.budget.maximum_elapsed_micros);
        self.with_dual_replay_until(request, deadline, consume)
            .await
    }

    /// Same absolute public-entry deadline; internal wrappers cannot reset it.
    pub(super) async fn with_dual_replay_until<T>(
        &self,
        request: CellHeadDualCurrentReplayRequestV1<'_>,
        deadline: Instant,
        consume: impl FnOnce(
            &CellHeadDualMemoryReplayEntryV1<'_>,
        ) -> std::result::Result<T, CellHeadTrainingErrorV1>,
    ) -> Result<CellHeadDualCurrentReplayOutcomeV1<T>> {
        let budget = request.budget;
        if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
            || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
            || !(1..=16).contains(&request.groups.len())
            || request.groups.iter().any(|g| {
                g.owner_id != *self.owner_agent_id() || !(1..=16).contains(&g.policy_ids.len())
            })
        {
            return Err(E::Invalid("dual Current Replay bounds/owner groups"));
        }
        self.check_purpose(request.consumer, &request.target.purpose(request.consumer)?)?;
        let mut guard = tokio::time::timeout_at(deadline.into(), self.current.lock())
            .await
            .map_err(|_| E::Fenced("dual Current acquisition deadline"))?;
        self.require_current(&mut guard)?;
        if Instant::now() >= deadline {
            return Err(E::Fenced("dual Current preparation deadline"));
        }
        let owners = [SharedReplayOwnerV1 {
            store: &self.store,
            expected: request.expected,
        }];
        let mut current_postcheck = None;
        let result = with_cell_head_dual_memory_replay_v1(
            request.consumer,
            request.target,
            request.rows,
            request.groups,
            &owners,
            budget,
            |entry| {
                let current = RefCell::new(&mut *guard);
                let check = || {
                    if Instant::now() >= deadline {
                        return Err(CellHeadTrainingErrorV1::SourceUseDenied);
                    }
                    self.require_current(&mut current.borrow_mut())
                        .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                    if Instant::now() >= deadline {
                        return Err(CellHeadTrainingErrorV1::SourceUseDenied);
                    }
                    Ok(())
                };
                entry.with_additional_current(&check, |entry| {
                    let outcome = consume(entry);
                    current_postcheck = Some(entry.check_current());
                    outcome
                })
            },
        )
        .await;
        drop(guard);
        let result = result?;
        Ok(CellHeadDualCurrentReplayOutcomeV1 {
            outcome: result.outcome,
            memory_postcheck: result.source_postcheck,
            current_postcheck,
        })
    }
}
