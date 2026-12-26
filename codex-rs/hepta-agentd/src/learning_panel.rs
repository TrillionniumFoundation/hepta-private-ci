//! A single, frozen evaluation window for two pinned terminal heads.
//! The host assigns each task to both runs. Distinct task identifiers alone
//! do not establish independent labels or a common task implementation.
use std::collections::BTreeSet;

use super::AgentdTerminalPairV1;
use super::AgentdTerminalProbeV1;
use super::AuthenticatedOutcomeRecordV2;
use super::Capture;
use super::Digest32;
use super::Disposition;
use super::Error;
use super::FixedQ32;
use super::INVALID;
use super::LedgerEvent;
use super::LedgerRecord;
use super::Reply;
use super::Request;
use super::SharedTerminalRuntimeHandleV1;
use super::Snapshot;
use super::StableId;
use crate::AgentdTerminalHeadV1;
use crate::AgentdTerminalParentV1;

#[path = "learning_panel_use.rs"]
mod use_check;
pub use use_check::AgentdTerminalUseV1;

/// The independent assignment owner supplies the task commitment and both
/// unique run IDs before the evaluation profile is frozen.
#[derive(Clone)]
pub struct AgentdTerminalComparisonV1 {
    pub task_digest: Digest32,
    pub candidate_run: StableId,
    pub parent_run: StableId,
}

/// An ordered, dedicated ledger suffix. An incomplete suffix cannot decide.
/// Qualification requires a strict win even if any one task label changes.
pub struct AgentdTerminalPanelV1 {
    window: AgentdTerminalPairV1,
    evaluation_head: Digest32,
    plan: Vec<AgentdTerminalComparisonV1>,
}

impl AgentdTerminalPanelV1 {
    /// Commit the exact-match rule, size and ordered assignment to the request.
    pub fn evaluation_profile(plan: &[AgentdTerminalComparisonV1]) -> Result<Digest32, Error> {
        if !(3..=16).contains(&plan.len()) {
            return Err(INVALID);
        }
        let mut tasks = BTreeSet::new();
        let mut runs = BTreeSet::new();
        let mut bound = Digest32::of_parts(&[
            b"hepta.terminal.pinned-exact-one-label-panel.v1",
            &(plan.len() as u64).to_be_bytes(),
        ]);
        for item in plan {
            if item.task_digest.is_zero()
                || !tasks.insert(item.task_digest.as_array())
                || !runs.insert(&item.candidate_run)
                || !runs.insert(&item.parent_run)
            {
                return Err(INVALID);
            }
            let candidate = Digest32::of_bytes(item.candidate_run.as_str().as_bytes());
            let parent = Digest32::of_bytes(item.parent_run.as_str().as_bytes());
            bound = Digest32::of_parts(&[
                bound.as_array(),
                item.task_digest.as_array(),
                candidate.as_array(),
                parent.as_array(),
            ]);
        }
        Ok(bound)
    }

    /// Check original fit and parent bytes before obtaining a ledger cursor.
    /// Both heads must use the same stationary sensor throughout the panel.
    pub async fn open_models(
        terminal: &SharedTerminalRuntimeHandleV1,
        frozen: &Snapshot,
        proposal: AgentdTerminalHeadV1<'_>,
        incumbent: AgentdTerminalParentV1<'_>,
        plan: Vec<AgentdTerminalComparisonV1>,
    ) -> Result<Self, Error> {
        let expected = Self::evaluation_profile(&plan)?;
        let source = &frozen.request.source_run_id;
        if frozen.request.evaluation_profile != expected
            || plan
                .iter()
                .any(|p| p.candidate_run == *source || p.parent_run == *source)
        {
            return Err(INVALID);
        }
        let first = plan.first().ok_or(INVALID)?;
        let (action, baseline) =
            AgentdTerminalPairV1::pinned_actions(frozen, &proposal, incumbent)?;
        let window = AgentdTerminalPairV1::bind(
            terminal,
            frozen,
            proposal.profile,
            AgentdTerminalProbeV1 {
                run: first.candidate_run.clone(),
                action,
            },
            AgentdTerminalProbeV1 {
                run: first.parent_run.clone(),
                action: baseline,
            },
            expected,
        )
        .await?;
        Ok(Self {
            window,
            plan,
            evaluation_head: frozen.head_digest,
        })
    }

    #[must_use]
    pub fn actions(&self) -> (&StableId, &StableId) {
        self.window.actions()
    }

    /// Consume only historical acknowledgements. The ledger must end at the
    /// last predeclared pair, with no unrelated events inside the window.
    pub async fn read_back(
        &self,
        captures: &[[Capture; 2]],
    ) -> Result<(Disposition, Digest32), Error> {
        let window = &self.window;
        if captures.len() != self.plan.len()
            || crate::learning_runtime::now_seconds().map_err(|_| INVALID)? >= window.expiry
        {
            return Err(INVALID);
        }
        for capture in captures.iter().flatten() {
            crate::learning_runtime::confirm_terminal_history(&window.terminal, capture)
                .await
                .map_err(|_| INVALID)?;
        }
        let Reply::Snapshot(ledger) = window.terminal.call(Request::Snapshot).await? else {
            return Err(INVALID);
        };
        let (past, records) = ledger
            .records()
            .split_at_checked(window.offset)
            .ok_or(INVALID)?;
        let planned: BTreeSet<_> = self
            .plan
            .iter()
            .flat_map(|item| [&item.candidate_run, &item.parent_run])
            .collect();
        if records.len() != captures.len() * 4
            || past.iter().any(|record| {
                matches!(&record.event, LedgerEvent::AuthenticatedDecisionV2(d) if planned.contains(&d.episode_id))
                    || matches!(&record.event, LedgerEvent::AuthenticatedOutcomeV2(o) if planned.contains(&o.episode_id))
            })
        {
            return Err(INVALID);
        }
        let mut predecessor = window.predecessor;
        let mut observer = None;
        let mut margin = 0_i32;
        for ((part, spec), pair) in records.chunks_exact(4).zip(&self.plan).zip(captures) {
            for row in part {
                if row.predecessor_chain_digest != predecessor {
                    return Err(INVALID);
                }
                predecessor = row.chain_digest;
            }
            margin += self.compare(part, spec, pair, &mut observer)?;
        }
        if predecessor != ledger.head_digest
            || crate::learning_runtime::now_seconds().map_err(|_| INVALID)? >= window.expiry
        {
            return Err(INVALID);
        }
        // Replacing one correct label can cost the candidate at most two wins.
        let disposition = if margin > 2 {
            Disposition::Qualified
        } else {
            Disposition::NoUpdate
        };
        let evidence = Digest32::of_parts(&[
            b"hepta.terminal.complete-panel.v1",
            window.context.as_array(),
            ledger.head_digest.as_array(),
            &margin.to_be_bytes(),
        ]);
        Ok((disposition, evidence))
    }

    fn compare<'a>(
        &self,
        rows: &'a [LedgerRecord],
        task: &AgentdTerminalComparisonV1,
        captures: &[Capture; 2],
        observer: &mut Option<&'a AuthenticatedOutcomeRecordV2>,
    ) -> Result<i32, Error> {
        let [d1, o1, d2, o2] = rows else {
            return Err(INVALID);
        };
        let (candidate, parent) = self.actions();
        let left = AgentdTerminalProbeV1 {
            run: task.candidate_run.clone(),
            action: candidate.clone(),
        };
        let right = AgentdTerminalProbeV1 {
            run: task.parent_run.clone(),
            action: parent.clone(),
        };
        let (a, x) = self.window.score(d1, o1, &captures[0], &left)?;
        let (b, y) = self.window.score(d2, o2, &captures[1], &right)?;
        AgentdTerminalPairV1::check_scores(self.window.unit, (candidate, x), (parent, y))?;
        if (candidate == parent && x != y)
            || (candidate != parent && x == FixedQ32::ONE && y == FixedQ32::ONE)
        {
            return Err(INVALID);
        }
        let initial = *observer.get_or_insert(a);
        for (record, decision) in [(a, d1), (b, d2)] {
            let LedgerEvent::AuthenticatedDecisionV2(generated) = &decision.event else {
                return Err(INVALID);
            };
            if record.observer_id != initial.observer_id
                || record.observer_controller_id != initial.observer_controller_id
                || record.observer_signing_key_digest != initial.observer_signing_key_digest
                || record.observer_credential_chain_digest
                    != initial.observer_credential_chain_digest
                || record.observer_scope_digest != initial.observer_scope_digest
                || record.observer_authority_epoch != initial.observer_authority_epoch
                || record.observer_controller_id == generated.generator_controller_id
                || record.observer_id == generated.generator_id
                || record.observer_signing_key_digest == generated.generator_signing_key_digest
            {
                return Err(INVALID);
            }
        }
        Ok(i32::from(x == FixedQ32::ONE) - i32::from(y == FixedQ32::ONE))
    }
}
