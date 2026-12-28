use super::*;

pub(super) fn validate_taskflow_append_budget(
    current: Option<&CellSplitTaskFlowSnapshotV1>,
    target: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    let old_lifecycle = current.map_or(0, |value| value.journal.events.len());
    let appended = target.events.len().checked_sub(old_lifecycle).ok_or(
        CellSplitAutomationErrorV1::Binding("TaskFlow append regression"),
    )?;
    let already_terminal = current.is_some_and(|value| {
        matches!(
            value.run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        )
    });
    // Wait/Resume/terminal per event, plus creation, claim and recovery.
    // Conservative admission reserves the complete append before any write.
    let extra_events = appended
        .checked_mul(3)
        .and_then(|count| count.checked_add(if already_terminal { 0 } else { 5 }))
        .ok_or(CellSplitAutomationErrorV1::Binding(
            "TaskFlow append event budget",
        ))?;
    let extra_bytes = extra_events
        .checked_mul(CELL_SPLIT_TASKFLOW_TOKEN_BYTES + 256)
        .ok_or(CellSplitAutomationErrorV1::Binding(
            "TaskFlow append byte budget",
        ))?;
    if current
        .map_or(0, |value| value.event_count)
        .checked_add(extra_events)
        .is_none_or(|count| count > CELL_SPLIT_MAX_TASKFLOW_EVENTS)
        || current
            .map_or(0, |value| value.payload_bytes)
            .checked_add(extra_bytes)
            .is_none_or(|count| count > CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES)
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow complete append capacity",
        ));
    }
    Ok(())
}

pub(super) fn validate_complete_cell_split_journal(
    journal: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    if journal.events.len() > CELL_SPLIT_MAX_LIFECYCLE_EVENTS {
        return Err(CellSplitAutomationErrorV1::Binding(
            "lifecycle journal capacity",
        ));
    }
    let replayed =
        CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), journal.events.clone())?;
    if &replayed != journal {
        return Err(CellSplitAutomationErrorV1::Binding(
            "complete lifecycle journal",
        ));
    }
    Ok(())
}

pub(super) fn validate_cell_split_append(
    current: &CellSplitLifecycleJournalV1,
    proposed: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    if current.split_id != proposed.split_id
        || current.events.len() > proposed.events.len()
        || current.events != proposed.events[..current.events.len()]
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "append-only lifecycle journal",
        ));
    }
    Ok(())
}

pub(super) fn validate_exact_retry_payload(
    current: &CellSplitTaskFlowSnapshotV1,
    proposed: &CellSplitLifecycleJournalV1,
    payload: &[u8],
) -> Result<(), CellSplitAutomationErrorV1> {
    if current.journal.events.len() == proposed.events.len() && !payload.is_empty() {
        if current.last_wait_token.is_none() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role payload without lifecycle event",
            ));
        }
        if current.last_role_payload.as_slice() != payload {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role payload differs on retry",
            ));
        }
    }
    Ok(())
}

pub(super) fn cell_split_thread_id(split_id: &StableId) -> String {
    format!("cell-split:thread:{}", split_id.as_str())
}

pub(super) fn validate_cell_split_taskflow_ids(
    split_id: &StableId,
) -> Result<(), CellSplitAutomationErrorV1> {
    for value in [
        cell_split_run_id(split_id),
        cell_split_thread_id(split_id),
        format!(
            "{}:event:{}:terminal",
            cell_split_run_id(split_id),
            u64::MAX
        ),
        format!("{}:resume:{}", cell_split_run_id(split_id), u64::MAX),
    ] {
        if value.is_empty()
            || value.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES
            || value.bytes().any(|byte| byte < 0x20)
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow identifier capacity",
            ));
        }
    }
    Ok(())
}

pub(super) fn validate_cell_split_taskflow_binding(
    run: &TaskFlowRun,
    split_id: &StableId,
    definition: &TaskFlowDefinition,
    fence: &TaskFlowFence,
) -> Result<(), CellSplitAutomationErrorV1> {
    if run.owner_agent_id != fence.owner_agent_id
        || run.run_id != cell_split_run_id(split_id)
        || run.thread_id != cell_split_thread_id(split_id)
        || run.workflow_id != CELL_SPLIT_TASKFLOW_ID_V1
        || run.workflow_version != CELL_SPLIT_TASKFLOW_VERSION_V1
        || run.definition_digest != *definition.definition_digest()
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow immutable workflow/run identity",
        ));
    }
    Ok(())
}

pub(super) fn terminal_transition(
    event: &CellSplitLifecycleEventV1,
    token: &str,
) -> Result<Option<TaskFlowTransition>, CellSplitAutomationErrorV1> {
    if event.to == CellSplitLifecycleStateV1::Retired {
        return Ok(Some(TaskFlowTransition::Succeed {
            output_digest: digest_to_sha(event.state_digest)?,
        }));
    }
    if matches!(
        event.to,
        CellSplitLifecycleStateV1::Quarantined | CellSplitLifecycleStateV1::RolledBack
    ) {
        let reason = format!("cell-split-terminal:{token}");
        if reason.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal reason capacity",
            ));
        }
        return Ok(Some(TaskFlowTransition::Fail { reason }));
    }
    Ok(None)
}
