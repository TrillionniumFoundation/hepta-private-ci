use super::*;

/// Production composition boundary for the cell-split lifecycle journal.
///
/// The synchronous in-memory owner above is intentionally retained for pure
/// source qualification.  This owner is the async adapter used by an actual
/// Agent-local TaskFlow store: every lifecycle append becomes a fenced,
/// append-only TaskFlow event, and reopen reconstructs the exact
/// `CellSplitLifecycleJournalV1` from that verified event chain.  The adapter
/// does not execute a provider effect; it only persists and replays owner
/// state.  A deployment must supply a fresh, strictly higher generation when
/// taking over an expired lease after restart.
pub struct CellSplitTaskFlowEvidenceJournalOwnerV1 {
    store: AutomationStore,
    fence: TaskFlowFence,
    lease_duration_ms: u64,
}

impl CellSplitTaskFlowEvidenceJournalOwnerV1 {
    pub const DEFAULT_LEASE_DURATION_MS: u64 = 300_000;

    pub fn new(
        store: AutomationStore,
        fence: TaskFlowFence,
        lease_duration_ms: u64,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        if lease_duration_ms == 0 {
            return Err(CellSplitAutomationErrorV1::TaskFlow(
                "TaskFlow lease duration must be non-zero".to_string(),
            ));
        }
        Ok(Self {
            store,
            fence,
            lease_duration_ms,
        })
    }

    #[must_use]
    pub fn store(&self) -> &AutomationStore {
        &self.store
    }

    #[must_use]
    pub fn fence(&self) -> &TaskFlowFence {
        &self.fence
    }

    /// Append a journal at an explicit host timestamp.  The timestamp is part
    /// of the TaskFlow run/event evidence and should come from the host's
    /// monotonic durable clock rather than a model-produced value.
    pub async fn commit_async(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        self.commit_async_with_role_qualification_payload(journal, &[], now_ms)
            .await
    }

    /// Commit a lifecycle journal while carrying the complete typed role
    /// qualification/evaluator receipt in the same durable TaskFlow event as
    /// the final newly appended transition.  TaskFlow persists the canonical
    /// payload; it is not reduced to the lifecycle evidence digest.  This
    /// method does not grant target-host admission or execute any effect.
    pub async fn commit_async_with_role_qualification(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        evidence: &CellRoleQualificationReplayV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let payload = evidence
            .encode_bounded()
            .map_err(|message| CellSplitAutomationErrorV1::Binding(message))?;
        self.commit_async_with_role_qualification_payload(journal, &payload, now_ms)
            .await
    }

    pub(super) async fn commit_async_with_role_qualification_payload(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        if role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES {
            return Err(CellSplitAutomationErrorV1::Store(
                "role qualification payload exceeds bounded TaskFlow capacity".to_string(),
            ));
        }
        if now_ms == 0 {
            return Err(CellSplitAutomationErrorV1::TaskFlow(
                "TaskFlow timestamp must be non-zero".to_string(),
            ));
        }
        let replayed =
            CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), journal.events.clone())
                .map_err(CellSplitAutomationErrorV1::Lifecycle)?;
        if replayed != *journal {
            return Err(CellSplitAutomationErrorV1::Store(
                "journal replay does not match TaskFlow commit".to_string(),
            ));
        }
        let definition = cell_split_taskflow_definition().map_err(taskflow_error)?;
        let run_id = cell_split_run_id(&journal.split_id);
        let existing_run = self
            .store
            .taskflow_run(&run_id)
            .await
            .map_err(taskflow_error)?;
        let snapshot = match &existing_run {
            Some(run) => {
                self.read_lifecycle_snapshot(&journal.split_id, run, /*retain_payloads*/ false)
                    .await?
            }
            None => TaskFlowLifecycleSnapshot::default(),
        };
        let current = snapshot.journal.clone().unwrap_or(
            CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), Vec::new())
                .map_err(CellSplitAutomationErrorV1::Lifecycle)?,
        );
        if current.split_id != journal.split_id {
            return Err(CellSplitAutomationErrorV1::Binding("journal"));
        }
        if current.events.len() > journal.events.len()
            || current.events != journal.events[..current.events.len()]
        {
            return Err(CellSplitAutomationErrorV1::Store(
                "TaskFlow journal append regressed or rewrote history".to_string(),
            ));
        }
        let exact_retry = current.events.len() == journal.events.len();
        if exact_retry && snapshot.last_payload != role_qualification_payload {
            return Err(CellSplitAutomationErrorV1::Store(
                "role qualification payload differs on idempotent TaskFlow retry".to_string(),
            ));
        }

        // Validate both the candidate and the exact persisted frontier before
        // any definition, lease or lifecycle mutation.
        self.store
            .register_taskflow_definition(&definition, &self.fence, now_ms)
            .await
            .map_err(taskflow_error)?;
        let run = match existing_run {
            Some(run) => run,
            None => self
                .store
                .create_taskflow_run(
                    run_id,
                    CELL_SPLIT_TASKFLOW_ID_V1,
                    CELL_SPLIT_TASKFLOW_VERSION_V1,
                    definition.definition_digest(),
                    format!("cell-split:thread:{}", journal.split_id.as_str()),
                    now_ms,
                )
                .await
                .map_err(taskflow_error)?,
        };
        let mut run = self
            .ensure_run_ready(run, now_ms, &journal.split_id, &snapshot)
            .await?;
        if exact_retry {
            // Complete an interrupted Wait/Resume/terminal suffix without
            // executing a provider or adding another lifecycle fact.
            if let Some(event) = current.events.last() {
                run = self.finish_terminal_run(run, event, now_ms).await?;
            }
            validate_taskflow_state_for_journal(&run, &current)?;
            return Ok(());
        }

        let current_len = current.events.len();
        let mut predecessor_state = current.current_state;
        for (offset, event) in journal.events[current_len..].iter().enumerate() {
            let expected_sequence = u64::try_from(current_len + offset).map_err(|_| {
                CellSplitAutomationErrorV1::Store(
                    "TaskFlow journal sequence exceeds addressable range".to_string(),
                )
            })?;
            if event.sequence != expected_sequence {
                return Err(CellSplitAutomationErrorV1::Store(
                    "TaskFlow journal sequence is not append-only".to_string(),
                ));
            }
            if event.from != predecessor_state {
                return Err(CellSplitAutomationErrorV1::Binding("journal predecessor"));
            }
            let payload = (offset + 1 == journal.events.len() - current_len)
                .then_some(role_qualification_payload)
                .filter(|payload| !payload.is_empty());
            run = self
                .apply_lifecycle_event(run, event, now_ms, payload)
                .await?;
            predecessor_state = event.to;
        }
        let persisted = self
            .read_lifecycle_snapshot(&journal.split_id, &run, /*retain_payloads*/ false)
            .await?;
        if persisted.journal.as_ref() != Some(journal)
            || persisted.last_payload != role_qualification_payload
        {
            return Err(CellSplitAutomationErrorV1::Store(
                "TaskFlow replay does not match committed lifecycle journal and payload"
                    .to_string(),
            ));
        }
        validate_taskflow_state_for_journal(&run, journal)?;
        Ok(())
    }

    async fn ensure_run_ready(
        &self,
        mut run: TaskFlowRun,
        now_ms: u64,
        split_id: &StableId,
        expected: &TaskFlowLifecycleSnapshot,
    ) -> Result<TaskFlowRun, CellSplitAutomationErrorV1> {
        if matches!(
            run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed | TaskFlowRunState::Cancelled
        ) {
            return Ok(run);
        }
        run = self
            .store
            .claim_taskflow_run(&run.run_id, &self.fence, now_ms, self.lease_duration_ms)
            .await
            .map_err(taskflow_error)?;
        self.require_same_frontier(split_id, &run, expected).await?;
        if run.state == TaskFlowRunState::Queued {
            let command = TaskFlowCommand::new(
                run.run_id.clone(),
                format!("{}:start", run.run_id),
                self.fence.clone(),
                run.revision,
                TaskFlowTransition::Start,
                now_ms,
            )
            .map_err(taskflow_error)?;
            self.store
                .apply_taskflow_command(&command)
                .await
                .map_err(taskflow_error)?;
            run = self
                .store
                .taskflow_run(&run.run_id)
                .await
                .map_err(taskflow_error)?
                .ok_or_else(|| {
                    CellSplitAutomationErrorV1::TaskFlow("TaskFlow run disappeared".to_string())
                })?;
        }
        if run.state == TaskFlowRunState::Waiting {
            let token = run.wait_token.clone().ok_or_else(|| {
                CellSplitAutomationErrorV1::TaskFlow("waiting run has no token".to_string())
            })?;
            let command = TaskFlowCommand::new(
                run.run_id.clone(),
                format!("{}:resume:{}", run.run_id, run.revision),
                self.fence.clone(),
                run.revision,
                TaskFlowTransition::Resume { token },
                now_ms,
            )
            .map_err(taskflow_error)?;
            self.store
                .apply_taskflow_command(&command)
                .await
                .map_err(taskflow_error)?;
            run = self
                .store
                .taskflow_run(&run.run_id)
                .await
                .map_err(taskflow_error)?
                .ok_or_else(|| {
                    CellSplitAutomationErrorV1::TaskFlow("TaskFlow run disappeared".to_string())
                })?;
        }
        if run.state != TaskFlowRunState::Running {
            return Err(CellSplitAutomationErrorV1::TaskFlow(format!(
                "TaskFlow run is not writable: {:?}",
                run.state
            )));
        }
        self.require_same_frontier(split_id, &run, expected).await?;
        Ok(run)
    }

    async fn apply_lifecycle_event(
        &self,
        mut run: TaskFlowRun,
        event: &CellSplitLifecycleEventV1,
        now_ms: u64,
        role_qualification_payload: Option<&[u8]>,
    ) -> Result<TaskFlowRun, CellSplitAutomationErrorV1> {
        if run.current_node != lifecycle_node(event.from) {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow lifecycle predecessor",
            ));
        }
        let token = encode_lifecycle_event(event, /*payload*/ None);
        let resume_node = (event.from != event.to).then(|| lifecycle_node(event.to).to_string());
        let wait = TaskFlowCommand::new(
            run.run_id.clone(),
            format!("{}:event:{}:wait", run.run_id, event.sequence),
            self.fence.clone(),
            run.revision,
            match role_qualification_payload {
                Some(evidence) => TaskFlowTransition::WaitWithEvidence {
                    token: token.clone(),
                    resume_node,
                    evidence: evidence.to_vec(),
                },
                None => TaskFlowTransition::Wait {
                    token: token.clone(),
                    resume_node,
                },
            },
            now_ms,
        )
        .map_err(taskflow_error)?;
        self.store
            .apply_taskflow_command(&wait)
            .await
            .map_err(taskflow_error)?;
        run = self
            .store
            .taskflow_run(&run.run_id)
            .await
            .map_err(taskflow_error)?
            .ok_or_else(|| {
                CellSplitAutomationErrorV1::TaskFlow("TaskFlow run disappeared".to_string())
            })?;

        let resume = TaskFlowCommand::new(
            run.run_id.clone(),
            format!("{}:event:{}:resume", run.run_id, event.sequence),
            self.fence.clone(),
            run.revision,
            TaskFlowTransition::Resume {
                token: token.clone(),
            },
            now_ms,
        )
        .map_err(taskflow_error)?;
        self.store
            .apply_taskflow_command(&resume)
            .await
            .map_err(taskflow_error)?;
        run = self
            .store
            .taskflow_run(&run.run_id)
            .await
            .map_err(taskflow_error)?
            .ok_or_else(|| {
                CellSplitAutomationErrorV1::TaskFlow("TaskFlow run disappeared".to_string())
            })?;

        self.finish_terminal_run(run, event, now_ms).await
    }

    async fn finish_terminal_run(
        &self,
        mut run: TaskFlowRun,
        event: &CellSplitLifecycleEventV1,
        now_ms: u64,
    ) -> Result<TaskFlowRun, CellSplitAutomationErrorV1> {
        if !matches!(
            event.to,
            CellSplitLifecycleStateV1::Retired
                | CellSplitLifecycleStateV1::Quarantined
                | CellSplitLifecycleStateV1::RolledBack
        ) || matches!(
            run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        ) {
            return Ok(run);
        }
        if run.state != TaskFlowRunState::Running || run.current_node != lifecycle_node(event.to) {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal predecessor",
            ));
        }
        let token = encode_lifecycle_event(event, /*payload*/ None);
        let transition = if event.to == CellSplitLifecycleStateV1::Retired {
            TaskFlowTransition::Succeed {
                output_digest: digest_to_sha(event.state_digest)?,
            }
        } else {
            TaskFlowTransition::Fail {
                reason: format!("cell-split-terminal:{token}"),
            }
        };
        let command = TaskFlowCommand::new(
            run.run_id.clone(),
            format!("{}:event:{}:terminal", run.run_id, event.sequence),
            self.fence.clone(),
            run.revision,
            transition,
            now_ms,
        )
        .map_err(taskflow_error)?;
        self.store
            .apply_taskflow_command(&command)
            .await
            .map_err(taskflow_error)?;
        run = self
            .store
            .taskflow_run(&run.run_id)
            .await
            .map_err(taskflow_error)?
            .ok_or_else(|| {
                CellSplitAutomationErrorV1::TaskFlow("TaskFlow run disappeared".to_string())
            })?;
        Ok(run)
    }
}
