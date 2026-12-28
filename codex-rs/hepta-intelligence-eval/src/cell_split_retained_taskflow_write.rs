use super::*;

impl CellSplitTaskFlowJournalOwnerV1 {
    pub async fn commit_async(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        self.commit_async_with_role_qualification_payload(journal, &[], now_ms)
            .await
    }

    /// Oversize complete role evidence fails before any write. The global
    /// TaskFlow token bound stays 256; learning-ledger storage is separate.
    pub async fn commit_async_with_role_qualification(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        evidence: &CellRoleQualificationReplayV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let payload = evidence
            .encode_bounded()
            .map_err(CellSplitAutomationErrorV1::Binding)?;
        self.commit_async_with_role_qualification_payload(journal, &payload, now_ms)
            .await
    }

    pub(super) async fn commit_async_with_role_qualification_payload(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        validate_complete_cell_split_journal(journal)?;
        if role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow role payload capacity",
            ));
        }
        let mut tokens = Vec::with_capacity(journal.events.len());
        for (index, event) in journal.events.iter().enumerate() {
            let payload = (index + 1 == journal.events.len()
                && !role_qualification_payload.is_empty())
            .then_some(role_qualification_payload);
            tokens.push(encode_lifecycle_event(event, payload)?);
        }
        let plan = self
            .preflight_taskflow_commit(
                journal,
                role_qualification_payload,
                now_ms,
                tokens,
                /* role_ledger */ None,
            )
            .await?;
        self.publish_taskflow_commit(
            journal,
            role_qualification_payload,
            now_ms,
            plan,
            /* role_ledger */ None,
        )
        .await
    }

    /// No writes: validate the whole requested append and observe the exact
    /// TaskFlow prefix before a separate ledger may persist any full payload.
    pub(super) async fn preflight_taskflow_commit(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
        tokens: Vec<String>,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowCommitPlanV1, CellSplitAutomationErrorV1> {
        validate_complete_cell_split_journal(journal)?;
        validate_cell_split_taskflow_ids(&journal.split_id)?;
        let expires = now_ms.checked_add(self.lease_duration_ms).ok_or(
            CellSplitAutomationErrorV1::Binding("TaskFlow timestamp range"),
        )?;
        if now_ms == 0
            || expires > i64::MAX as u64
            || role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
            || (!role_qualification_payload.is_empty() && journal.events.is_empty())
            || tokens.len() != journal.events.len()
        {
            return Err(CellSplitAutomationErrorV1::Binding("TaskFlow commit input"));
        }
        for (event, token) in journal.events.iter().zip(&tokens) {
            if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "TaskFlow token capacity",
                ));
            }
            let _ = terminal_transition(event, token)?;
        }
        let definition = cell_split_taskflow_definition().map_err(taskflow_error)?;
        let _ = TaskFlowCommand::new(
            cell_split_run_id(&journal.split_id),
            "cell-split:input-validation",
            self.fence.clone(),
            /*expected_revision*/ 1,
            TaskFlowTransition::Start,
            now_ms,
        )
        .map_err(taskflow_error)?;
        let before = self
            .snapshot_with_role_ledger(&journal.split_id, role_ledger)
            .await?;
        validate_taskflow_append_budget(before.as_ref(), journal)?;
        if let Some(current) = &before {
            validate_cell_split_append(&current.journal, journal)?;
            validate_exact_retry_payload(current, journal, role_qualification_payload)?;
        }
        Ok(CellSplitTaskFlowCommitPlanV1 {
            definition,
            tokens,
            before,
        })
    }

    /// A prepared ledger is not an atomic TaskFlow commit. Re-read the exact
    /// TaskFlow state, retain its original full verifier/CAS and expose failure.
    pub(super) async fn publish_taskflow_commit(
        &self,
        journal: &CellSplitLifecycleJournalV1,
        role_qualification_payload: &[u8],
        now_ms: u64,
        plan: CellSplitTaskFlowCommitPlanV1,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let CellSplitTaskFlowCommitPlanV1 {
            definition,
            tokens,
            before,
        } = plan;
        let mut snapshot = self
            .snapshot_with_role_ledger(&journal.split_id, role_ledger)
            .await?;
        if !same_taskflow_snapshot(before.as_ref(), snapshot.as_ref()) {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed after preflight",
            ));
        }
        if snapshot.is_none() {
            self.store
                .register_taskflow_definition(&definition, &self.fence, now_ms)
                .await
                .map_err(taskflow_error)?;
            self.store
                .create_taskflow_run(
                    cell_split_run_id(&journal.split_id),
                    CELL_SPLIT_TASKFLOW_ID_V1,
                    CELL_SPLIT_TASKFLOW_VERSION_V1,
                    definition.definition_digest(),
                    cell_split_thread_id(&journal.split_id),
                    now_ms,
                )
                .await
                .map_err(taskflow_error)?;
            snapshot = self
                .snapshot_with_role_ledger(&journal.split_id, role_ledger)
                .await?;
        }
        let current =
            snapshot.ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow run missing"))?;
        validate_cell_split_append(&current.journal, journal)?;
        validate_exact_retry_payload(&current, journal, role_qualification_payload)?;
        validate_taskflow_append_budget(Some(&current), journal)?;
        let mut current = self.ensure_run_ready(current, now_ms, role_ledger).await?;
        validate_cell_split_append(&current.journal, journal)?;
        current = self
            .finish_pending_terminal(current, now_ms, role_ledger)
            .await?;
        if current.journal.events.len() == journal.events.len() {
            validate_taskflow_state_for_journal(&current.run, journal)?;
            return Ok(());
        }
        let first_new = current.journal.events.len();
        for (index, event) in journal.events.iter().enumerate().skip(first_new) {
            if current.run.state != TaskFlowRunState::Running
                || current.journal.current_state != event.from
            {
                return Err(CellSplitAutomationErrorV1::Binding("TaskFlow append state"));
            }
            let transition = TaskFlowTransition::Wait {
                token: tokens[index].clone(),
                resume_node: (event.from != event.to).then(|| lifecycle_node(event.to).to_string()),
            };
            let command_id = format!("{}:event:{}:wait", current.run.run_id, event.sequence);
            current = self
                .apply_bound_command(current, command_id, transition, now_ms, role_ledger)
                .await?;
            validate_cell_split_append(&current.journal, journal)?;
            current = self.ensure_run_ready(current, now_ms, role_ledger).await?;
            current = self
                .finish_pending_terminal(current, now_ms, role_ledger)
                .await?;
        }
        if &current.journal != journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow committed journal",
            ));
        }
        validate_taskflow_state_for_journal(&current.run, journal)
    }

    pub(super) async fn apply_bound_command(
        &self,
        expected: CellSplitTaskFlowSnapshotV1,
        command_id: String,
        transition: TaskFlowTransition,
        now_ms: u64,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowSnapshotV1, CellSplitAutomationErrorV1> {
        let current = self
            .snapshot_with_role_ledger(&expected.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding("TaskFlow run missing"))?;
        if current.run != expected.run || current.journal != expected.journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed before mutation",
            ));
        }
        let command = TaskFlowCommand::new(
            current.run.run_id,
            command_id,
            self.fence.clone(),
            current.run.revision,
            transition,
            now_ms,
        )
        .map_err(taskflow_error)?;
        self.store
            .apply_taskflow_command(&command)
            .await
            .map_err(taskflow_error)?;
        self.snapshot_with_role_ledger(&current.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow run missing after mutation",
            ))
    }

    pub(super) async fn ensure_run_ready(
        &self,
        expected: CellSplitTaskFlowSnapshotV1,
        now_ms: u64,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowSnapshotV1, CellSplitAutomationErrorV1> {
        if matches!(
            expected.run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        ) {
            validate_taskflow_state_for_journal(&expected.run, &expected.journal)?;
            return Ok(expected);
        }
        let before = self
            .snapshot_with_role_ledger(&expected.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow claim run missing",
            ))?;
        if before.run != expected.run || before.journal != expected.journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed before claim",
            ));
        }
        let claimed = self
            .store
            .claim_taskflow_run(
                &before.run.run_id,
                &self.fence,
                now_ms,
                self.lease_duration_ms,
            )
            .await
            .map_err(taskflow_error)?;
        let mut current = self
            .snapshot_with_role_ledger(&before.journal.split_id, role_ledger)
            .await?
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "TaskFlow claim run missing",
            ))?;
        if current.run != claimed || current.journal != before.journal {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow changed during claim",
            ));
        }
        if current.run.state == TaskFlowRunState::Queued {
            let command_id = format!("{}:start", current.run.run_id);
            current = self
                .apply_bound_command(
                    current,
                    command_id,
                    TaskFlowTransition::Start,
                    now_ms,
                    role_ledger,
                )
                .await?;
        }
        if current.run.state == TaskFlowRunState::Waiting {
            let token = current
                .pending_wait
                .clone()
                .ok_or(CellSplitAutomationErrorV1::Binding(
                    "TaskFlow pending lifecycle token",
                ))?;
            let command_id = format!("{}:resume:{}", current.run.run_id, current.run.revision);
            current = self
                .apply_bound_command(
                    current,
                    command_id,
                    TaskFlowTransition::Resume { token },
                    now_ms,
                    role_ledger,
                )
                .await?;
        }
        if current.run.state != TaskFlowRunState::Running {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow writable state",
            ));
        }
        Ok(current)
    }

    /// Finish only the recorded lifecycle terminal intent under the current
    /// fence. This never invokes or infers completion of an external effect.
    pub(super) async fn finish_pending_terminal(
        &self,
        current: CellSplitTaskFlowSnapshotV1,
        now_ms: u64,
        role_ledger: Option<&CellSplitLearningLedgerJournalOwnerV1>,
    ) -> Result<CellSplitTaskFlowSnapshotV1, CellSplitAutomationErrorV1> {
        let Some(event) = current.journal.events.last() else {
            return Ok(current);
        };
        let Some(token) = current.last_wait_token.as_deref() else {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal token",
            ));
        };
        let Some(transition) = terminal_transition(event, token)? else {
            return Ok(current);
        };
        if matches!(
            current.run.state,
            TaskFlowRunState::Succeeded | TaskFlowRunState::Failed
        ) {
            validate_taskflow_state_for_journal(&current.run, &current.journal)?;
            return Ok(current);
        }
        if current.run.state != TaskFlowRunState::Running || current.pending_wait.is_some() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow terminal recovery state",
            ));
        }
        let command_id = format!("{}:event:{}:terminal", current.run.run_id, event.sequence);
        self.apply_bound_command(current, command_id, transition, now_ms, role_ledger)
            .await
    }
}
