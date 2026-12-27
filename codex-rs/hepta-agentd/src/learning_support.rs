//! An impossibility check for the strict, homogeneous terminal table.
//! At a given head, each usable sample must come from a distinct original
//! Decision with the same profile and the selected action. Counting even
//! expired, censored or withdrawn Decisions gives an upper bound only.
//! No dispatch, Dataset approval, selection or permanent NoUpdate is inferred.
use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_bellman_operator::TerminalCellProfileV1 as Profile;
use codex_hepta_learning_artifacts::FrozenLearningScopeV2;
use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningUpdateScopeV2;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdLearningHandleV1;
use super::Capture;
use super::Command;
use super::Error;
use super::Outcome;
use super::Owner;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::terminal_fit_rule_v1;

const INVALID: Error = Error::Rejected(LearningIterationError::ContextMismatch);

#[derive(Debug, Clone, Eq, PartialEq)]
pub struct AgentdTerminalShortfallV1 {
    pub action_id: StableId,
    pub at_most: usize,
    pub required: usize,
}

/// A successful bind is still subject to the existing live stage checks.
pub enum AgentdTerminalBindV1 {
    Bound,
    /// The unreserved owner is returned unchanged. A later prefix, another
    /// authorized intervention or a different, separately frozen task may
    /// have different coverage. The reported head is not a freeze receipt.
    Deferred {
        owner: Box<Owner>,
        ledger_head: Digest32,
        shortfalls: Vec<AgentdTerminalShortfallV1>,
    },
}

impl AgentdLearningHandleV1 {
    /// Optional first bind for a fresh Cell operation. Recovery, continuation
    /// and other update rules keep their existing paths. An uncertain reply
    /// still calls for reconciliation; a lost message is not a deferral.
    pub async fn try_bind_terminal_v1(
        &mut self,
        owner: Owner,
        capture: Capture,
        profile: Profile,
    ) -> Result<AgentdTerminalBindV1, Error> {
        if !(1..=128).contains(&profile.action_ids.len())
            || !(1..=4096).contains(&profile.minimum_samples_per_action)
        {
            return Err(INVALID);
        }
        let command = Command::Bind(Box::new(owner), Box::new(capture), Some(Box::new(profile)));
        match self.submit(command).await? {
            Outcome::Terminal(status) => Ok(status),
            _ => Err(Error::InvalidJournal),
        }
    }
}

pub(super) async fn ledger(
    handle: &SharedTerminalRuntimeHandleV1,
) -> Result<Box<LedgerSnapshot>, Error> {
    match handle.call(Request::Snapshot).await {
        Ok(Reply::Snapshot(data)) => Ok(data),
        _ => Err(Error::Unavailable),
    }
}

pub(super) fn assess(
    owner: &Owner,
    capture: &Capture,
    profile: &Profile,
    ledger: &LedgerSnapshot,
) -> Result<Vec<AgentdTerminalShortfallV1>, Error> {
    let state = owner.snapshot()?;
    let request = &state.request;
    let rule = terminal_fit_rule_v1(profile).map_err(|_| INVALID)?;
    let expected =
        FrozenLearningScopeV2::freeze(request, &state.owners, LearningUpdateScopeV2::Cell, rule)?;
    if owner.scope_binding() != expected.binding() {
        return Err(LearningIterationError::UpdateScopeMismatch.into());
    }
    if !owner.needs_first_dispatch()? || !state.receipts.is_empty() {
        return Err(LearningIterationError::WrongStage.into());
    }
    if request.envelope.expiry_unix_seconds <= super::now_seconds()? {
        return Err(LearningIterationError::DeadlineExceeded.into());
    }
    let parent = &request.selected_bundle;
    if profile.generation != parent.generation.next().map_err(|_| INVALID)?
        || profile.artifact_id == parent.artifact_id
        || profile.producer_id != state.owners.trainer
        || profile.objective_digest != request.envelope.objective_digest
        || profile.run_snapshot_digest != capture.binding.decision_snapshot_digest
        || profile.unit_profile_digest != capture.intent.outcome.unit_profile_digest
    {
        return Err(INVALID);
    }
    let minimum = profile.minimum_samples_per_action;
    let actions = profile.action_ids.iter().collect::<BTreeSet<_>>();
    if actions.len() != profile.action_ids.len() || actions.is_empty() || minimum == 0 {
        return Err(INVALID);
    }
    // The owner needs one distinct Decision and one Outcome for every sample.
    let rows = minimum
        .checked_mul(actions.len())
        .and_then(|n| n.checked_mul(2));
    if rows.is_none_or(|n| n > 4096 || n > request.budget.maximum_dataset_rows as usize) {
        return Err(LearningIterationError::InvalidBudget.into());
    }

    let mut count = BTreeMap::new();
    let mut original = false;
    let mut terminal = false;
    for record in ledger.records() {
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(d) => {
                if d.objective_digest != profile.objective_digest
                    || d.run_snapshot_digest != profile.run_snapshot_digest
                    || d.candidate_ids.len() != actions.len()
                    || d.candidate_ids.iter().collect::<BTreeSet<_>>() != actions
                {
                    continue;
                }
                if record.event_digest == capture.binding.decision_event_digest
                    && d.episode_id == request.source_run_id
                    && d.record_id == capture.binding.decision_record_id
                    && d.support_digest == capture.binding.decision_support_digest
                {
                    original = true;
                }
                *count.entry(&d.selected_candidate_id).or_insert(0usize) += 1;
            }
            LedgerEvent::AuthenticatedOutcomeV2(o)
                if record.event_digest == capture.append.event_digest
                    && o.episode_id == request.source_run_id
                    && o.record_id == capture.intent.outcome.record_id =>
            {
                terminal = true;
            }
            _ => {}
        }
    }
    if !original || !terminal {
        return Err(INVALID);
    }
    Ok(actions
        .into_iter()
        .filter_map(|id| {
            let at_most = count.get(id).copied().unwrap_or(0);
            (at_most < minimum).then(|| AgentdTerminalShortfallV1 {
                action_id: id.clone(),
                at_most,
                required: minimum,
            })
        })
        .collect())
}
