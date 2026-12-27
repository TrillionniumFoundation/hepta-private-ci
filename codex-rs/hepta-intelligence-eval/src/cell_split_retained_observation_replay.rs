use super::*;

pub(super) type RecoveredObservationV1<T> =
    Result<T, (CellSplitEffectRequestV1, CellSplitObservationStateV1)>;

pub(super) fn recover_evaluation<E: CellSplitAutomationExecutorV1>(
    observation_owner_id: &StableId,
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    journal: &CellSplitLifecycleJournalV1,
    executor: &mut E,
) -> Result<
    RecoveredObservationV1<CellSplitLongHorizonEvaluationReceiptV1>,
    CellSplitAutomationErrorV1,
> {
    let mut prefix =
        lifecycle_prefix_before(journal, CellSplitLifecycleStateV1::EvaluationAccepted)?;
    let index = prefix.events.len();
    let request = phase_request(
        observation_owner_id,
        split,
        proposal,
        &prefix,
        CellSplitEffectPhaseV1::Evaluation,
    )?;
    validate_observation_owner(executor, observation_owner_id)?;
    let observed = executor
        .observe_evaluation(&request, split)
        .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
    let completion = match observation_result(observed, &request)? {
        Ok(value) => value,
        Err(state) => return Ok(Err((request, state))),
    };
    prefix.apply_evaluation(split, &completion.value)?;
    if prefix.current_state != CellSplitLifecycleStateV1::EvaluationAccepted
        || prefix.events.last() != journal.events.get(index)
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "recorded evaluation completion differs",
        ));
    }
    Ok(Ok(completion.value))
}

pub(super) fn validate_canary_structure(
    receipt: &CellSplitCanaryReceiptV1,
    split: &CellSplitV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    receipt.verify_digest()?;
    if receipt.split_id != split.split_id
        || receipt.candidate_generation != split.successor_generation
        || receipt.dispatch_receipt_digest.is_zero()
        || receipt.old_route_fence_digest.is_zero()
        || receipt.child_route_digest.is_zero()
        || receipt.failed_requests > receipt.observed_requests
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "canary structure and generation",
        ));
    }
    Ok(())
}

pub(super) fn validate_canary_intent(
    journal: &CellSplitLifecycleJournalV1,
    split: &CellSplitV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    let event = journal
        .events
        .last()
        .ok_or(CellSplitAutomationErrorV1::Binding("canary intent event"))?;
    if event.from != CellSplitLifecycleStateV1::EvaluationAccepted
        || event.to != CellSplitLifecycleStateV1::CanaryRunning
        || event.evidence_digest != split.evaluation.evaluation_receipt_digest
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "canary evaluated predecessor",
        ));
    }
    Ok(())
}

pub(super) fn recover_canary<E: CellSplitAutomationExecutorV1>(
    observation_owner_id: &StableId,
    split: &CellSplitV1,
    proposal: &CellSplitProposalReceiptV1,
    journal: &CellSplitLifecycleJournalV1,
    executor: &mut E,
) -> Result<RecoveredObservationV1<()>, CellSplitAutomationErrorV1> {
    let mut prefix = lifecycle_prefix_before(journal, CellSplitLifecycleStateV1::Retained)?;
    validate_canary_intent(&prefix, split)?;
    let index = prefix.events.len();
    let request = phase_request(
        observation_owner_id,
        split,
        proposal,
        &prefix,
        CellSplitEffectPhaseV1::Canary,
    )?;
    validate_observation_owner(executor, observation_owner_id)?;
    let observed = executor
        .observe_canary(&request, split)
        .map_err(|error| CellSplitAutomationErrorV1::Executor(error.to_string()))?;
    let completion = match observation_result(observed, &request)? {
        Ok(value) => value,
        Err(state) => return Ok(Err((request, state))),
    };
    validate_canary_structure(&completion.value, split)?;
    prefix.finish_canary(&completion.value)?;
    if prefix.current_state != CellSplitLifecycleStateV1::Retained
        || prefix.events.last() != journal.events.get(index)
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "recorded canary completion differs",
        ));
    }
    Ok(Ok(()))
}

pub(super) fn outcome(
    journal: &CellSplitLifecycleJournalV1,
    proposal: &CellSplitProposalReceiptV1,
) -> CellSplitAutomationOutcomeV1 {
    CellSplitAutomationOutcomeV1 {
        state: journal.current_state,
        journal_head_digest: journal.head_digest,
        proposal_digest: proposal.proposal_digest,
        awaiting_owner: None,
        retirement_completion_digest: None,
    }
}

pub(super) fn awaiting_outcome(
    journal: &CellSplitLifecycleJournalV1,
    proposal: &CellSplitProposalReceiptV1,
    request: CellSplitEffectRequestV1,
    state: CellSplitObservationStateV1,
) -> CellSplitAutomationOutcomeV1 {
    let mut result = outcome(journal, proposal);
    result.awaiting_owner = Some((request, state));
    result
}
