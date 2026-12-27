use super::*;

pub(super) const CELL_SPLIT_TASKFLOW_VERSION_V1: u32 = 1;

pub(super) fn taskflow_error(error: TaskFlowError) -> CellSplitAutomationErrorV1 {
    if matches!(&error, TaskFlowError::StaleFence) {
        CellSplitAutomationErrorV1::TaskFlow("stale TaskFlow fence".to_string())
    } else {
        CellSplitAutomationErrorV1::TaskFlow(error.to_string())
    }
}

pub(super) fn digest_to_sha(value: Digest32) -> Result<Sha256Digest, CellSplitAutomationErrorV1> {
    Sha256Digest::parse(value.to_string()).map_err(CellSplitAutomationErrorV1::TaskFlow)
}

pub(super) fn cell_split_run_id(split_id: &StableId) -> String {
    format!("cell-split:run:{}", split_id.as_str())
}

pub(super) fn lifecycle_node(state: CellSplitLifecycleStateV1) -> &'static str {
    match state {
        CellSplitLifecycleStateV1::Proposed => "proposed",
        CellSplitLifecycleStateV1::EvaluationPending => "evaluation_pending",
        CellSplitLifecycleStateV1::EvaluationAccepted => "evaluation_accepted",
        CellSplitLifecycleStateV1::CanaryRunning => "canary_running",
        CellSplitLifecycleStateV1::Retained => "retained",
        CellSplitLifecycleStateV1::Quarantined => "quarantined",
        CellSplitLifecycleStateV1::Retired => "retired",
        CellSplitLifecycleStateV1::RolledBack => "rolled_back",
    }
}

pub(super) fn lifecycle_state_tag(state: CellSplitLifecycleStateV1) -> u8 {
    match state {
        CellSplitLifecycleStateV1::Proposed => 0,
        CellSplitLifecycleStateV1::EvaluationPending => 1,
        CellSplitLifecycleStateV1::EvaluationAccepted => 2,
        CellSplitLifecycleStateV1::CanaryRunning => 3,
        CellSplitLifecycleStateV1::Retained => 4,
        CellSplitLifecycleStateV1::Quarantined => 5,
        CellSplitLifecycleStateV1::Retired => 6,
        CellSplitLifecycleStateV1::RolledBack => 7,
    }
}

pub(super) fn lifecycle_state_from_tag(tag: u8) -> Option<CellSplitLifecycleStateV1> {
    Some(match tag {
        0 => CellSplitLifecycleStateV1::Proposed,
        1 => CellSplitLifecycleStateV1::EvaluationPending,
        2 => CellSplitLifecycleStateV1::EvaluationAccepted,
        3 => CellSplitLifecycleStateV1::CanaryRunning,
        4 => CellSplitLifecycleStateV1::Retained,
        5 => CellSplitLifecycleStateV1::Quarantined,
        6 => CellSplitLifecycleStateV1::Retired,
        7 => CellSplitLifecycleStateV1::RolledBack,
        _ => return None,
    })
}

pub(super) fn encode_lifecycle_event(
    event: &CellSplitLifecycleEventV1,
    payload: Option<&[u8]>,
) -> Result<String, CellSplitAutomationErrorV1> {
    let mut token = format!(
        "csl1:{}:{}:{}:{}:{}",
        event.sequence,
        lifecycle_state_tag(event.from),
        lifecycle_state_tag(event.to),
        event.evidence_digest,
        event.state_digest,
    );
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow token capacity",
        ));
    }
    if let Some(payload) = payload {
        let extra = payload
            .len()
            .checked_mul(2)
            .and_then(|bytes| bytes.checked_add(1))
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow role payload capacity",
            ))?;
        if extra > CELL_SPLIT_TASKFLOW_TOKEN_BYTES - token.len() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow role payload capacity",
            ));
        }
        token.push(':');
        token.push_str(&hex_encode(payload));
    }
    Ok(token)
}

pub(super) fn decode_lifecycle_event_with_payload(
    token: &str,
) -> Result<(CellSplitLifecycleEventV1, Vec<u8>), CellSplitAutomationErrorV1> {
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow token capacity",
        ));
    }
    let mut fields = token.split(':');
    if fields.next() != Some("csl1") {
        return Err(CellSplitAutomationErrorV1::TaskFlow(
            "TaskFlow event is not a cell-split lifecycle token".to_string(),
        ));
    }
    let sequence = fields
        .next()
        .ok_or_else(|| {
            CellSplitAutomationErrorV1::TaskFlow("lifecycle token sequence".to_string())
        })?
        .parse::<u64>()
        .map_err(|_| {
            CellSplitAutomationErrorV1::TaskFlow("lifecycle token sequence".to_string())
        })?;
    let from = lifecycle_state_from_tag(
        fields
            .next()
            .ok_or_else(|| {
                CellSplitAutomationErrorV1::TaskFlow("lifecycle token from".to_string())
            })?
            .parse::<u8>()
            .map_err(|_| {
                CellSplitAutomationErrorV1::TaskFlow("lifecycle token from".to_string())
            })?,
    )
    .ok_or_else(|| CellSplitAutomationErrorV1::TaskFlow("lifecycle token from".to_string()))?;
    let to = lifecycle_state_from_tag(
        fields
            .next()
            .ok_or_else(|| CellSplitAutomationErrorV1::TaskFlow("lifecycle token to".to_string()))?
            .parse::<u8>()
            .map_err(|_| CellSplitAutomationErrorV1::TaskFlow("lifecycle token to".to_string()))?,
    )
    .ok_or_else(|| CellSplitAutomationErrorV1::TaskFlow("lifecycle token to".to_string()))?;
    let evidence_digest = Digest32::from_str(fields.next().ok_or_else(|| {
        CellSplitAutomationErrorV1::TaskFlow("lifecycle token evidence".to_string())
    })?)
    .map_err(|_| CellSplitAutomationErrorV1::TaskFlow("lifecycle token evidence".to_string()))?;
    let state_digest = Digest32::from_str(fields.next().ok_or_else(|| {
        CellSplitAutomationErrorV1::TaskFlow("lifecycle token state".to_string())
    })?)
    .map_err(|_| CellSplitAutomationErrorV1::TaskFlow("lifecycle token state".to_string()))?;
    let payload = match fields.next() {
        None => Vec::new(),
        Some(value) if fields.next().is_none() => hex_decode(value)?,
        Some(_) => {
            return Err(CellSplitAutomationErrorV1::TaskFlow(
                "lifecycle token has trailing fields".to_string(),
            ));
        }
    };
    if payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES {
        return Err(CellSplitAutomationErrorV1::TaskFlow(
            "role qualification payload exceeds TaskFlow capacity".to_string(),
        ));
    }
    Ok((
        CellSplitLifecycleEventV1 {
            sequence,
            from,
            to,
            evidence_digest,
            state_digest,
        },
        payload,
    ))
}

pub(super) fn hex_encode(bytes: &[u8]) -> String {
    let mut encoded = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        use std::fmt::Write as _;
        let _ = write!(encoded, "{byte:02x}");
    }
    encoded
}

pub(super) fn hex_decode(value: &str) -> Result<Vec<u8>, CellSplitAutomationErrorV1> {
    if value.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES || !value.len().is_multiple_of(2) {
        return Err(CellSplitAutomationErrorV1::TaskFlow(
            "role qualification payload is not even-length hex".to_string(),
        ));
    }
    let mut bytes = Vec::with_capacity(value.len() / 2);
    for pair in value.as_bytes().as_chunks::<2>().0 {
        let text = std::str::from_utf8(pair).map_err(|_| {
            CellSplitAutomationErrorV1::TaskFlow(
                "role qualification payload is not UTF-8 hex".to_string(),
            )
        })?;
        let byte = u8::from_str_radix(text, 16).map_err(|_| {
            CellSplitAutomationErrorV1::TaskFlow(
                "role qualification payload is not hex".to_string(),
            )
        })?;
        bytes.push(byte);
    }
    Ok(bytes)
}

pub(super) fn validate_taskflow_state_for_journal(
    run: &TaskFlowRun,
    journal: &CellSplitLifecycleJournalV1,
) -> Result<(), CellSplitAutomationErrorV1> {
    let expected = match journal.current_state {
        CellSplitLifecycleStateV1::Retired => TaskFlowRunState::Succeeded,
        CellSplitLifecycleStateV1::Quarantined | CellSplitLifecycleStateV1::RolledBack => {
            TaskFlowRunState::Failed
        }
        _ => TaskFlowRunState::Running,
    };
    if run.current_node != lifecycle_node(journal.current_state)
        || run.state != expected
        || run.wait_token.is_some()
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow committed lifecycle state",
        ));
    }
    Ok(())
}

pub(super) fn cell_split_taskflow_definition() -> Result<TaskFlowDefinition, TaskFlowError> {
    let mut nodes = vec![
        TaskFlowNodeSpec::new("proposed", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("evaluation_pending", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("evaluation_accepted", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("canary_running", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("retained", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("quarantined", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("retired", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("rolled_back", TaskFlowNodeKind::Activity),
        TaskFlowNodeSpec::new("task_success", TaskFlowNodeKind::TerminalSuccess),
        TaskFlowNodeSpec::new("task_failure", TaskFlowNodeKind::TerminalFailure),
    ];
    // The graph captures the lifecycle transition ABI.  Self-transitions are
    // represented by a Wait without a resume node because TaskFlow forbids
    // graph self-loops while lifecycle evaluation may remain pending.
    let mut edges = vec![
        TaskFlowEdgeSpec::new("proposed", "evaluation_pending"),
        TaskFlowEdgeSpec::new("proposed", "evaluation_accepted"),
        TaskFlowEdgeSpec::new("proposed", "quarantined"),
        TaskFlowEdgeSpec::new("evaluation_pending", "evaluation_accepted"),
        TaskFlowEdgeSpec::new("evaluation_pending", "quarantined"),
        TaskFlowEdgeSpec::new("evaluation_accepted", "canary_running"),
        TaskFlowEdgeSpec::new("canary_running", "retained"),
        TaskFlowEdgeSpec::new("canary_running", "quarantined"),
        TaskFlowEdgeSpec::new("canary_running", "rolled_back"),
        TaskFlowEdgeSpec::new("retained", "retired"),
        TaskFlowEdgeSpec::new("retained", "rolled_back"),
    ];
    for state in [
        "proposed",
        "evaluation_pending",
        "evaluation_accepted",
        "canary_running",
        "retained",
        "quarantined",
        "retired",
        "rolled_back",
    ] {
        edges.push(TaskFlowEdgeSpec::new(state, "task_success"));
        edges.push(TaskFlowEdgeSpec::new(state, "task_failure"));
    }
    let policy_digest = Sha256Digest::for_bytes(b"hepta.learning.cell-split.taskflow.policy.v1");
    TaskFlowDefinition::new(
        CELL_SPLIT_TASKFLOW_ID_V1,
        CELL_SPLIT_TASKFLOW_VERSION_V1,
        "proposed",
        std::mem::take(&mut nodes),
        edges,
        Vec::new(),
        policy_digest,
    )
}
