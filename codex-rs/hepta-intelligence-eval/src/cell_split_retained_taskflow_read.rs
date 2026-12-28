use super::*;

impl CellSplitTaskFlowJournalOwnerV1 {
    pub(super) async fn snapshot(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitTaskFlowSnapshotV1>, CellSplitAutomationErrorV1> {
        self.snapshot_with_role_ledger(split_id, /* role_ledger */ None)
            .await
    }

    /// Uses page.run and opaque continuations after the complete verifier.
    /// csl2 is resolved only from this actual witnessed owner, never from a
    /// caller-supplied digest map. The legacy entry supplies no resolver.
    pub(super) async fn snapshot_with_role_ledger(
        &self,
        split_id: &StableId,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<Option<CellSplitTaskFlowSnapshotV1>, CellSplitAutomationErrorV1> {
        validate_cell_split_taskflow_ids(split_id)?;
        let role_view = role_ledger
            .map(|owner| CellSplitRoleLedgerViewV1::read(owner, split_id))
            .transpose()?;
        let run_id = cell_split_run_id(split_id);
        // Keep the full owner projection private and bind every verified page
        // to it, including lease, fence, and wait state. A concurrent change
        // between this lookup and the first page is rejected conservatively.
        let Some(observed_run) = self
            .store
            .taskflow_run(&run_id)
            .await
            .map_err(taskflow_error)?
        else {
            return Ok(None);
        };
        let definition = cell_split_taskflow_definition().map_err(taskflow_error)?;
        let registered = self
            .store
            .taskflow_definition(CELL_SPLIT_TASKFLOW_ID_V1, CELL_SPLIT_TASKFLOW_VERSION_V1)
            .await
            .map_err(taskflow_error)?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow definition missing",
            ))?;
        if registered != definition {
            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow definition"));
        }
        let mut cursor = None;
        let mut pinned_run: Option<TaskFlowRun> = None;
        let mut lifecycle_events = Vec::new();
        let mut role_payloads = Vec::new();
        let mut pending_wait: Option<String> = None;
        let mut last_wait_token: Option<String> = None;
        let mut last_role_payload = Vec::new();
        let mut total_events = 0_usize;
        let mut total_payload_bytes = 0_usize;
        let mut terminal = None;
        loop {
            let page = self
                .store
                .taskflow_event_page(&run_id, cursor.as_ref())
                .await
                .map_err(taskflow_error)?;
            if !page.run.matches_verified_snapshot(&observed_run) {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "TaskFlow pagination changed",
                ));
            }
            validate_cell_split_taskflow_binding(
                &observed_run,
                split_id,
                &definition,
                &self.fence,
            )?;
            if let Some(pinned) = &pinned_run {
                if !page.run.matches_verified_snapshot(pinned) {
                    return Err(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow pagination changed",
                    ));
                }
            } else {
                pinned_run = Some(observed_run.clone());
            }
            if page.events.is_empty() {
                return Err(CellSplitAutomationErrorV1::Binding("empty TaskFlow page"));
            }
            for event in &page.events {
                total_events = total_events
                    .checked_add(1)
                    .ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow event count"))?;
                total_payload_bytes = total_payload_bytes
                    .checked_add(event.payload_json.len())
                    .ok_or(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow payload count",
                    ))?;
                if total_events > CELL_SPLIT_MAX_TASKFLOW_EVENTS
                    || total_payload_bytes > CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES
                    || event.event_seq != total_events as u64
                    || event.owner_agent_id != self.fence.owner_agent_id
                    || event.run_id != run_id
                    || terminal.is_some()
                {
                    return Err(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow history bound",
                    ));
                }
                match event.transition.as_str() {
                    "run_created" | "lease_claimed" => {
                        if event.payload_json != "{}" {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow metadata"));
                        }
                    }
                    "started" => {
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow start")
                        })?;
                        if !matches!(value, TaskFlowTransition::Start)
                            || !lifecycle_events.is_empty()
                            || pending_wait.is_some()
                        {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow start"));
                        }
                    }
                    "waiting" => {
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow wait")
                        })?;
                        let TaskFlowTransition::Wait { token, resume_node } = value else {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow wait"));
                        };
                        let (lifecycle, payload) =
                            decode_lifecycle_event_with_role_ledger(&token, role_view.as_ref())?;
                        let expected_resume = (lifecycle.from != lifecycle.to)
                            .then(|| lifecycle_node(lifecycle.to).to_string());
                        if pending_wait.is_some()
                            || resume_node != expected_resume
                            || lifecycle_events.len() >= CELL_SPLIT_MAX_LIFECYCLE_EVENTS
                        {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "TaskFlow lifecycle wait",
                            ));
                        }
                        lifecycle_events.push(lifecycle);
                        last_role_payload = payload.clone();
                        if !payload.is_empty() {
                            role_payloads.push(payload);
                        }
                        pending_wait = Some(token.clone());
                        last_wait_token = Some(token);
                    }
                    "resumed" => {
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow resume")
                        })?;
                        let TaskFlowTransition::Resume { token } = value else {
                            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow resume"));
                        };
                        if pending_wait.as_deref() != Some(token.as_str()) {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "TaskFlow resume binding",
                            ));
                        }
                        pending_wait = None;
                    }
                    "succeeded" | "failed" => {
                        if pending_wait.is_some() {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "terminal before resume",
                            ));
                        }
                        let lifecycle =
                            lifecycle_events
                                .last()
                                .ok_or(CellSplitAutomationErrorV1::Binding(
                                    "TaskFlow terminal intent",
                                ))?;
                        let token = last_wait_token.as_deref().ok_or(
                            CellSplitAutomationErrorV1::Binding("TaskFlow terminal token"),
                        )?;
                        let value: TaskFlowTransition = serde_json::from_str(&event.payload_json)
                            .map_err(|_| {
                            CellSplitAutomationErrorV1::Binding("TaskFlow terminal")
                        })?;
                        let expected = terminal_transition(lifecycle, token)?.ok_or(
                            CellSplitAutomationErrorV1::Binding("TaskFlow unexpected terminal"),
                        )?;
                        if value != expected {
                            return Err(CellSplitAutomationErrorV1::Binding(
                                "terminal intent differs",
                            ));
                        }
                        terminal = Some(if lifecycle.to == CellSplitLifecycleStateV1::Retired {
                            TaskFlowRunState::Succeeded
                        } else {
                            TaskFlowRunState::Failed
                        });
                    }
                    _ => {
                        return Err(CellSplitAutomationErrorV1::Binding(
                            "TaskFlow transition requires its separate owner",
                        ));
                    }
                }
            }
            cursor = page.next_cursor;
            if cursor.is_none() {
                break;
            }
        }
        let run = pinned_run.ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow history"))?;
        let journal = CellSplitLifecycleJournalV1::replay(split_id.clone(), lifecycle_events)?;
        if run.current_node != lifecycle_node(journal.current_state)
            || (run.state == TaskFlowRunState::Waiting) != pending_wait.is_some()
            || run.wait_token != pending_wait
            || terminal.is_some_and(|state| state != run.state)
            || (matches!(
                run.state,
                TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
            ) && terminal.is_none())
            || !matches!(
                run.state,
                TaskFlowRunState::Queued
                    | TaskFlowRunState::Running
                    | TaskFlowRunState::Waiting
                    | TaskFlowRunState::Succeeded
                    | TaskFlowRunState::Failed
            )
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow lifecycle projection",
            ));
        }
        Ok(Some(CellSplitTaskFlowSnapshotV1 {
            run,
            journal,
            role_payloads,
            pending_wait,
            last_wait_token,
            last_role_payload,
            event_count: total_events,
            payload_bytes: total_payload_bytes,
        }))
    }

    pub async fn load_async(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot(split_id)
            .await?
            .and_then(|snapshot| (!snapshot.journal.events.is_empty()).then_some(snapshot.journal)))
    }

    /// Full bytes only: a digest or truncated record never replaces evidence.
    pub async fn role_qualification_payloads_async(
        &self,
        split_id: &StableId,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot(split_id)
            .await?
            .map_or_else(Vec::new, |snapshot| snapshot.role_payloads))
    }
}

pub(super) fn same_taskflow_snapshot(
    left: Option<&CellSplitTaskFlowSnapshotV1>,
    right: Option<&CellSplitTaskFlowSnapshotV1>,
) -> bool {
    match (left, right) {
        (None, None) => true,
        (Some(left), Some(right)) => {
            left.run == right.run
                && left.journal == right.journal
                && left.role_payloads == right.role_payloads
                && left.last_role_payload == right.last_role_payload
        }
        _ => false,
    }
}
