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
pub struct CellSplitTaskFlowJournalOwnerV1 {
    pub(super) store: AutomationStore,
    pub(super) fence: TaskFlowFence,
    pub(super) lease_duration_ms: u64,
}

// Consumer bounds leave TaskFlow's MAX_ID_BYTES and complete verifier unchanged.
pub(super) const CELL_SPLIT_TASKFLOW_TOKEN_BYTES: usize = 256;
pub(super) const CELL_SPLIT_MAX_LIFECYCLE_EVENTS: usize = 256;
pub(super) const CELL_SPLIT_MAX_TASKFLOW_EVENTS: usize = 4_096;
pub(super) const CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES: usize = 4 * 1024 * 1024;

pub(super) struct CellSplitTaskFlowSnapshotV1 {
    pub(super) run: TaskFlowRun,
    pub(super) journal: CellSplitLifecycleJournalV1,
    pub(super) role_payloads: Vec<Vec<u8>>,
    pub(super) pending_wait: Option<String>,
    pub(super) last_wait_token: Option<String>,
    pub(super) last_role_payload: Vec<u8>,
    pub(super) event_count: usize,
    pub(super) payload_bytes: usize,
}

pub(super) struct CellSplitTaskFlowCommitPlanV1 {
    pub(super) definition: TaskFlowDefinition,
    pub(super) tokens: Vec<String>,
    pub(super) before: Option<CellSplitTaskFlowSnapshotV1>,
}

impl CellSplitTaskFlowJournalOwnerV1 {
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
}
