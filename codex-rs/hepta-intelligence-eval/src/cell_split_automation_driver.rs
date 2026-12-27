use super::*;

/// Execute one deterministic proposal run.  Every state transition is
/// committed before the next owner callback is entered, so a restart resumes
/// from the last durable state and never re-enters a retired/rolled-back run.
pub fn run_cell_split_dispatch_automation_v1<Owner, Executor>(
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    owner: &mut Owner,
    executor: &mut Executor,
) -> Result<CellSplitDispatchAutomationOutcomeV1, CellSplitAutomationErrorV1>
where
    Owner: CellSplitAutomationJournalOwnerV1,
    Executor: CellSplitDispatchAutomationExecutorV1,
{
    proposal.verify_digest()?;
    if proposal.split_id != split.split_id
        || proposal.proposer_id != split.proposer_id
        || proposal.subject_digest
            != split
                .evaluation_subject_digest()
                .map_err(|_| CellSplitAutomationErrorV1::Binding("split subject"))?
    {
        return Err(CellSplitAutomationErrorV1::Binding("proposal"));
    }
    split
        .validate_plan()
        .map_err(|_| CellSplitAutomationErrorV1::Binding("split plan"))?;
    let mut journal = owner
        .load(&split.split_id)?
        .unwrap_or(CellSplitLifecycleJournalV1::proposed(split)?);
    if journal.split_id != split.split_id {
        return Err(CellSplitAutomationErrorV1::Binding("journal"));
    }
    // A restart must use the *same* frozen proposal/baseline/subject, not
    // replay a prior lifecycle under a new caller-supplied proposal digest.
    if journal.current_state != CellSplitLifecycleStateV1::Proposed
        && journal.events.first().map(|event| event.evidence_digest)
            != Some(proposal.proposal_digest)
    {
        return Err(CellSplitAutomationErrorV1::Binding("frozen proposal"));
    }
    if journal.current_state == CellSplitLifecycleStateV1::Proposed {
        journal.record_proposal(proposal.proposal_digest)?;
        owner.commit(&journal)?;
    }
    if journal.current_state == CellSplitLifecycleStateV1::Retained {
        // Reopened after the canary and possibly after a physical retirement.
        // The one-shot retire effect is NEVER repeated: only the real owner
        // can re-observe its committed tombstone and finish the ledger.
        if split.retirement.disposition == codex_hepta_types::CellParentDispositionV1::Retire {
            let observed = executor
                .observe_retirement(split)
                .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
            if let Some(tombstone) = observed {
                if tombstone != split.retirement.tombstone_digest {
                    return Err(CellSplitAutomationErrorV1::Binding(
                        "reopened retirement tombstone receipt",
                    ));
                }
                journal.retire(split)?;
                owner.commit(&journal)?;
            }
        }
        return Ok(outcome(&journal, proposal));
    }
    if matches!(
        journal.current_state,
        CellSplitLifecycleStateV1::Quarantined
            | CellSplitLifecycleStateV1::Retired
            | CellSplitLifecycleStateV1::RolledBack
    ) {
        return Ok(outcome(&journal, proposal));
    }

    // EvaluationPending can be retried because evaluation is an immutable,
    // independently authenticated observation. EvaluationAccepted is already
    // durable: replay must not re-evaluate or rewrite its signed decision.
    let accepted_receipt_digest =
        if journal.current_state == CellSplitLifecycleStateV1::EvaluationAccepted {
            journal
                .events
                .last()
                .map(|event| event.evidence_digest)
                .ok_or(CellSplitAutomationErrorV1::Binding("accepted evaluation"))?
        } else if journal.current_state == CellSplitLifecycleStateV1::CanaryRunning {
            // A prepared canary may already have changed CNS routing. Reconcile
            // by read-only query to the original real owner; never rerun canary.
            let evaluation_receipt_digest = journal
                .events
                .last()
                .map(|event| event.evidence_digest)
                .ok_or(CellSplitAutomationErrorV1::Binding("pending canary"))?;
            let observed = executor
                .observe_canary(split, evaluation_receipt_digest)
                .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?
                .ok_or(CellSplitAutomationErrorV1::Binding(
                    "pending canary requires owner reconciliation",
                ))?;
            if observed.candidate_generation != split.successor_generation {
                return Err(CellSplitAutomationErrorV1::Binding("canary generation"));
            }
            journal.finish_canary(&observed)?;
            owner.commit(&journal)?;
            if journal.current_state != CellSplitLifecycleStateV1::Retained {
                return Ok(outcome(&journal, proposal));
            }
            return finish_retirement(split, proposal, owner, executor, &mut journal);
        } else {
            let evaluation = match executor.evaluate(split) {
                Ok(receipt) => receipt,
                Err(error) => {
                    journal.quarantine(error_digest("evaluation", &error))?;
                    owner.commit(&journal)?;
                    return Ok(outcome(&journal, proposal));
                }
            };
            journal.apply_evaluation(split, &evaluation)?;
            owner.commit(&journal)?;
            if !crate::cell_split_evaluation::disposition_allows_canary(&evaluation) {
                return Ok(outcome(&journal, proposal));
            }
            evaluation.binding().evaluation_receipt_digest
        };

    journal.begin_canary(accepted_receipt_digest)?;
    owner.commit(&journal)?;
    // Error/timeout may mean that a real owner committed but its ACK was lost.
    // Persisted CanaryRunning is the only safe frontier until observe_canary
    // verifies the original outcome. Do not claim automatic quarantine.
    let canary = executor.canary(split).map_err(|error| {
        CellSplitAutomationErrorV1::Executor(format!(
            "canary outcome requires reconciliation: {error}"
        ))
    })?;
    if canary.candidate_generation != split.successor_generation {
        return Err(CellSplitAutomationErrorV1::Binding("canary generation"));
    }
    journal.finish_canary(&canary)?;
    owner.commit(&journal)?;
    if journal.current_state != CellSplitLifecycleStateV1::Retained {
        return Ok(outcome(&journal, proposal));
    }
    finish_retirement(split, proposal, owner, executor, &mut journal)
}

/// Retirement is an independent external effect after committed canary
/// retention. An ambiguous result leaves Retained for read-only recovery.
fn finish_retirement<Owner, Executor>(
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    owner: &mut Owner,
    executor: &mut Executor,
    journal: &mut CellSplitLifecycleJournalV1,
) -> Result<CellSplitDispatchAutomationOutcomeV1, CellSplitAutomationErrorV1>
where
    Owner: CellSplitAutomationJournalOwnerV1,
    Executor: CellSplitDispatchAutomationExecutorV1,
{
    if split.retirement.disposition == codex_hepta_types::CellParentDispositionV1::Retire {
        match executor.retire(split) {
            Ok(retirement_digest) if retirement_digest == split.retirement.tombstone_digest => {
                journal.retire(split)?;
                owner.commit(journal)?;
            }
            Ok(_) => {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "retirement tombstone receipt",
                ));
            }
            Err(error) => {
                return Err(CellSplitAutomationErrorV1::Executor(format!(
                    "retirement outcome requires reconciliation: {error}"
                )));
            }
        }
    }
    Ok(outcome(journal, proposal))
}

fn outcome(
    journal: &CellSplitLifecycleJournalV1,
    proposal: &CellSplitProposalReceiptV1,
) -> CellSplitDispatchAutomationOutcomeV1 {
    CellSplitDispatchAutomationOutcomeV1 {
        state: journal.current_state,
        journal_head_digest: journal.head_digest,
        proposal_digest: proposal.proposal_digest,
    }
}

fn error_digest<E: fmt::Display>(stage: &str, error: &E) -> Digest32 {
    Digest32::of_bytes(format!("hepta.cell-split.{stage}.error.v1:{error}").as_bytes())
}
