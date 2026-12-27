use super::*;

#[derive(Default)]
pub(super) struct TaskFlowLifecycleSnapshot {
    pub(super) journal: Option<CellSplitLifecycleJournalV1>,
    pub(super) last_payload: Vec<u8>,
    pub(super) payloads: Vec<Vec<u8>>,
}

impl CellSplitTaskFlowEvidenceJournalOwnerV1 {
    /// Reopen the lifecycle journal through bounded verified history pages.
    pub async fn load_async(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        let run_id = cell_split_run_id(split_id);
        let Some(run) = self
            .store()
            .taskflow_run(&run_id)
            .await
            .map_err(taskflow_error)?
        else {
            return Ok(None);
        };
        Ok(self
            .read_lifecycle_snapshot(split_id, &run, /*retain_payloads*/ false)
            .await?
            .journal)
    }

    /// Return complete role records from the same verified owner and run.
    /// Evidence remains opaque here; this read grants no effect authority.
    pub async fn role_qualification_payloads_async(
        &self,
        split_id: &StableId,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        let run_id = cell_split_run_id(split_id);
        let Some(run) = self
            .store()
            .taskflow_run(&run_id)
            .await
            .map_err(taskflow_error)?
        else {
            return Ok(Vec::new());
        };
        Ok(self
            .read_lifecycle_snapshot(split_id, &run, /*retain_payloads*/ true)
            .await?
            .payloads)
    }

    pub(super) async fn require_same_frontier(
        &self,
        split_id: &StableId,
        run: &TaskFlowRun,
        expected: &TaskFlowLifecycleSnapshot,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let observed = self
            .read_lifecycle_snapshot(split_id, run, /*retain_payloads*/ false)
            .await?;
        if observed.journal != expected.journal || observed.last_payload != expected.last_payload {
            return Err(CellSplitAutomationErrorV1::Store(
                "TaskFlow lifecycle changed while acquiring its writer fence".to_string(),
            ));
        }
        Ok(())
    }

    pub(super) async fn read_lifecycle_snapshot(
        &self,
        split_id: &StableId,
        expected: &TaskFlowRun,
        retain_payloads: bool,
    ) -> Result<TaskFlowLifecycleSnapshot, CellSplitAutomationErrorV1> {
        let run_id = cell_split_run_id(split_id);
        let definition = cell_split_taskflow_definition().map_err(taskflow_error)?;
        if expected.owner_agent_id != self.fence().owner_agent_id
            || expected.run_id != run_id
            || expected.workflow_id != CELL_SPLIT_TASKFLOW_ID_V1
            || expected.workflow_version != CELL_SPLIT_TASKFLOW_VERSION_V1
            || &expected.definition_digest != definition.definition_digest()
            || expected.thread_id != format!("cell-split:thread:{}", split_id.as_str())
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow owner/run identity",
            ));
        }
        let mut cursor = None;
        let mut events = Vec::new();
        let mut snapshot = TaskFlowLifecycleSnapshot::default();
        let mut last_wait_token = None;
        loop {
            let page = self
                .store()
                .taskflow_event_page(&run_id, cursor.as_ref())
                .await
                .map_err(taskflow_error)?;
            if !page.run.matches_verified_snapshot(expected) {
                return Err(CellSplitAutomationErrorV1::Store(
                    "TaskFlow run changed during lifecycle replay".to_string(),
                ));
            }
            for record in page.events {
                if let Some((event, payload, token)) = decode_taskflow_lifecycle_event(&record)? {
                    events.push(event);
                    if retain_payloads && !payload.is_empty() {
                        snapshot.payloads.push(payload.clone());
                    }
                    snapshot.last_payload = payload;
                    last_wait_token = Some(token);
                }
            }
            cursor = page.next_cursor;
            if cursor.is_none() {
                let replayed_wait = if expected.state == TaskFlowRunState::Waiting {
                    last_wait_token.as_deref()
                } else {
                    None
                };
                if !page.run.matches_wait_token(replayed_wait) {
                    return Err(CellSplitAutomationErrorV1::Binding(
                        "TaskFlow wait identity",
                    ));
                }
                break;
            }
        }
        snapshot.journal = replay_taskflow_journal(split_id, &events)?;
        let state = snapshot
            .journal
            .as_ref()
            .map_or(CellSplitLifecycleStateV1::Proposed, |journal| {
                journal.current_state
            });
        if expected.current_node != lifecycle_node(state) {
            return Err(CellSplitAutomationErrorV1::Binding(
                "TaskFlow lifecycle projection",
            ));
        }
        Ok(snapshot)
    }
}
