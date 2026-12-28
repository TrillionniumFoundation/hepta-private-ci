use super::*;

/// Advances durable orchestration using already observed owner records.
/// No callback here executes an effect. Missing/ambiguous observations are
/// returned explicitly, and the same predecessor yields the same request.
pub fn run_cell_split_automation_v1<Owner, Executor>(
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    owner: &mut Owner,
    executor: &mut Executor,
) -> Result<CellSplitAutomationOutcomeV1, CellSplitAutomationErrorV1>
where
    Owner: CellSplitAutomationJournalOwnerV1,
    Executor: CellSplitAutomationExecutorV1,
{
    let observation_owner_id = executor.observation_owner_id().clone();
    if observation_owner_id.as_str().is_empty() {
        return Err(CellSplitAutomationErrorV1::Binding(
            "observation owner identity",
        ));
    }
    proposal.verify_digest()?;
    split
        .validate_plan()
        .map_err(|_| CellSplitAutomationErrorV1::Binding("split plan"))?;
    if proposal.split_id != split.split_id
        || proposal.proposer_id != split.proposer_id
        || proposal.subject_digest
            != split
                .evaluation_subject_digest()
                .map_err(|_| CellSplitAutomationErrorV1::Binding("split subject"))?
    {
        return Err(CellSplitAutomationErrorV1::Binding("proposal"));
    }
    let mut journal = owner
        .load(&split.split_id)?
        .unwrap_or(CellSplitLifecycleJournalV1::proposed(split)?);
    validate_complete_cell_split_journal(&journal)?;
    if journal.split_id != split.split_id {
        return Err(CellSplitAutomationErrorV1::Binding("journal split"));
    }
    if journal.current_state == CellSplitLifecycleStateV1::Proposed {
        journal.record_proposal(proposal.proposal_digest)?;
        commit_validated_lifecycle(owner, &journal)?;
    }
    let first = journal
        .events
        .first()
        .ok_or(CellSplitAutomationErrorV1::Binding("proposal event"))?;
    if first.from != CellSplitLifecycleStateV1::Proposed
        || first.to != CellSplitLifecycleStateV1::EvaluationPending
        || first.evidence_digest != proposal.proposal_digest
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "durable proposal binding",
        ));
    }
    if matches!(
        journal.current_state,
        CellSplitLifecycleStateV1::Quarantined | CellSplitLifecycleStateV1::RolledBack
    ) {
        return Ok(outcome(&journal, proposal));
    }

    let mut evaluation = None;
    if journal.current_state == CellSplitLifecycleStateV1::EvaluationPending {
        let request = phase_request(
            &observation_owner_id,
            split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Evaluation,
        )?;
        validate_observation_owner(executor, &observation_owner_id)?;
        let observed = executor
            .observe_evaluation(&request, split)
            .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
        let completion = match observation_result(observed, &request)? {
            Ok(value) => value,
            Err(state) => return Ok(awaiting_outcome(&journal, proposal, request, state)),
        };
        journal.apply_evaluation(split, &completion.value)?;
        commit_validated_lifecycle(owner, &journal)?;
        if journal.current_state != CellSplitLifecycleStateV1::EvaluationAccepted {
            return Ok(outcome(&journal, proposal));
        }
        evaluation = Some(completion.value);
    }
    let evaluation = match evaluation {
        Some(value) => value,
        None => {
            match recover_evaluation(&observation_owner_id, split, proposal, &journal, executor)? {
                Ok(value) => value,
                Err((request, state)) => {
                    return Ok(awaiting_outcome(&journal, proposal, request, state));
                }
            }
        }
    };
    let mut evaluated_split = split.clone();
    evaluation
        .bind_contract(&mut evaluated_split)
        .map_err(|_| CellSplitAutomationErrorV1::Binding("evaluated contract structure"))?;
    evaluation
        .verify_contract(&evaluated_split)
        .map_err(|_| CellSplitAutomationErrorV1::Binding("evaluated contract receipt"))?;

    if journal.current_state == CellSplitLifecycleStateV1::EvaluationAccepted {
        journal.begin_canary(evaluation.binding().evaluation_receipt_digest)?;
        commit_validated_lifecycle(owner, &journal)?;
    }
    let mut observed_canary = None;
    if journal.current_state == CellSplitLifecycleStateV1::CanaryRunning {
        validate_canary_intent(&journal, &evaluated_split)?;
        let request = phase_request(
            &observation_owner_id,
            &evaluated_split,
            proposal,
            &journal,
            CellSplitEffectPhaseV1::Canary,
        )?;
        validate_observation_owner(executor, &observation_owner_id)?;
        let observed = executor
            .observe_canary(&request, &evaluated_split)
            .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
        let completion = match observation_result(observed, &request)? {
            Ok(value) => value,
            Err(state) => return Ok(awaiting_outcome(&journal, proposal, request, state)),
        };
        validate_canary_structure(&completion.value, &evaluated_split)?;
        journal.finish_canary(&completion.value)?;
        commit_validated_lifecycle(owner, &journal)?;
        if journal.current_state != CellSplitLifecycleStateV1::Retained {
            return Ok(outcome(&journal, proposal));
        }
        observed_canary = Some(completion.value);
    }
    if !matches!(
        journal.current_state,
        CellSplitLifecycleStateV1::Retained | CellSplitLifecycleStateV1::Retired
    ) {
        return Err(CellSplitAutomationErrorV1::Binding(
            "coordinator lifecycle state",
        ));
    }
    if observed_canary.is_none()
        && let Err((request, state)) = recover_canary(
            &observation_owner_id,
            &evaluated_split,
            proposal,
            &journal,
            executor,
        )?
    {
        return Ok(awaiting_outcome(&journal, proposal, request, state));
    }
    if evaluated_split.retirement.disposition != codex_hepta_types::CellParentDispositionV1::Retire
    {
        if journal.current_state == CellSplitLifecycleStateV1::Retired {
            return Err(CellSplitAutomationErrorV1::Binding(
                "unexpected parent retirement",
            ));
        }
        return Ok(outcome(&journal, proposal));
    }

    // Retained is a durable retirement predecessor, not an unconditional return.
    // A recorded Retired state still needs its separate typed owner completion.
    let retirement_predecessor = if journal.current_state == CellSplitLifecycleStateV1::Retired {
        lifecycle_prefix_before(&journal, CellSplitLifecycleStateV1::Retired)?
    } else {
        journal.clone()
    };
    let request = phase_request(
        &observation_owner_id,
        &evaluated_split,
        proposal,
        &retirement_predecessor,
        CellSplitEffectPhaseV1::Retirement,
    )?;
    validate_observation_owner(executor, &observation_owner_id)?;
    let observed = executor
        .observe_retirement(&request, &evaluated_split)
        .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
    let completion = match observation_result(observed, &request)? {
        Ok(value) => value,
        Err(state) => {
            return Ok(awaiting_outcome(&journal, proposal, request, state));
        }
    };
    completion.value.validate_for(&evaluated_split)?;
    let completion_digest = completion.reference_digest();
    if journal.current_state == CellSplitLifecycleStateV1::Retained {
        journal.retire_with_completion_receipt(&evaluated_split, completion_digest)?;
        commit_validated_lifecycle(owner, &journal)?;
    } else {
        let recorded = journal
            .events
            .last()
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "retired lifecycle event",
            ))?;
        let mut expected = retirement_predecessor;
        expected.retire_with_completion_receipt(&evaluated_split, completion_digest)?;
        let expected_evidence = expected
            .events
            .last()
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "retirement completion evidence",
            ))?
            .evidence_digest;
        // Legacy tombstone-only entries are readable only alongside the
        // independently recovered typed completion; the hash alone is never enough.
        if recorded.evidence_digest != expected_evidence
            && recorded.evidence_digest != evaluated_split.retirement.tombstone_digest
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "retirement completion differs",
            ));
        }
    }
    let mut result = outcome(&journal, proposal);
    result.retirement_completion_digest = Some(completion_digest);
    Ok(result)
}

pub(super) fn commit_validated_lifecycle<O: CellSplitAutomationJournalOwnerV1>(
    owner: &mut O,
    journal: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    validate_complete_cell_split_journal(journal)?;
    owner.commit(journal)
}

pub(super) fn lifecycle_prefix_before(
    journal: &CellSplitLifecycleJournalV1,
    target: CellSplitLifecycleStateV1,
) -> Result<CellSplitLifecycleJournalV1, CellSplitAutomationErrorV1> {
    let index = journal
        .events
        .iter()
        .rposition(|event| event.to == target)
        .ok_or(CellSplitAutomationErrorV1::Binding(
            "recorded lifecycle predecessor",
        ))?;
    Ok(CellSplitLifecycleJournalV1::replay(
        journal.split_id.clone(),
        journal.events[..index].to_vec(),
    )?)
}
