//! Bounded read-only projections of the verified TaskFlow event history.
//!
//! Each page uses one SQLite snapshot and the existing complete history verifier.
//! Continuations pin the original projection and tail, and grant no mutation,
//! scheduler, provider, or effect authority.

use std::fmt;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Serialize;
use sqlx::Row;

use crate::AutomationStore;

use super::MAX_ID_BYTES;
use super::TASKFLOW_EVENT_CHAIN_QUERY;
use super::TASKFLOW_VERIFY_PAGE_ROWS;
use super::TaskFlowError;
use super::TaskFlowRun;
use super::TaskFlowRunState;
use super::ZERO_DIGEST;
use super::corrupt;
use super::load_taskflow_run_tx;
use super::parse_digest;
use super::to_i64;
use super::to_u64;
use super::validate_text;

/// One immutable event projected only after the complete run history verifies.
/// Payloads are evidence for the caller; they are never executable instructions.
#[derive(Clone, Eq, PartialEq, Serialize)]
pub struct TaskFlowEvent {
    pub owner_agent_id: AgentId,
    pub run_id: String,
    pub event_seq: u64,
    pub command_id: String,
    pub command_digest: Sha256Digest,
    pub transition: String,
    #[serde(skip_serializing)]
    pub payload_json: String,
    pub revision: u64,
    pub state_digest: Sha256Digest,
    pub previous_event_digest: Sha256Digest,
    pub event_digest: Sha256Digest,
    pub owner_id: Option<String>,
    pub owner_epoch: Option<u64>,
    pub generation: Option<u64>,
}

impl fmt::Debug for TaskFlowEvent {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("TaskFlowEvent")
            .field("run_id", &self.run_id)
            .field("event_seq", &self.event_seq)
            .field("transition", &self.transition)
            .finish_non_exhaustive()
    }
}

/// Read-only run identity and lifecycle metadata, not a lease or writer fence.
#[derive(Clone, Eq, PartialEq, Serialize)]
pub struct TaskFlowEventRun {
    pub owner_agent_id: AgentId,
    pub run_id: String,
    pub workflow_id: String,
    pub workflow_version: u32,
    pub definition_digest: Sha256Digest,
    pub thread_id: String,
    pub state: TaskFlowRunState,
    pub revision: u64,
    pub current_node: String,
    pub state_digest: Sha256Digest,
    #[serde(skip_serializing)]
    verified_run: TaskFlowRun,
}

impl TaskFlowEventRun {
    /// Compare the wait identity replayed by an owner without giving the
    /// observer a token it can pass back to an effect or writer API.
    pub fn matches_wait_token(&self, replayed: Option<&str>) -> bool {
        self.verified_run.wait_token.as_deref() == replayed
    }

    /// Match the exact run originally returned by an owner operation, without
    /// exposing its lease fields through this read-only view.
    pub fn matches_verified_snapshot(&self, expected: &TaskFlowRun) -> bool {
        &self.verified_run == expected
    }
}

impl fmt::Debug for TaskFlowEventRun {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("TaskFlowEventRun")
            .field("run_id", &self.run_id)
            .field("state", &self.state)
            .field("revision", &self.revision)
            .finish_non_exhaustive()
    }
}

impl From<&TaskFlowRun> for TaskFlowEventRun {
    fn from(run: &TaskFlowRun) -> Self {
        Self {
            owner_agent_id: run.owner_agent_id.clone(),
            run_id: run.run_id.clone(),
            workflow_id: run.workflow_id.clone(),
            workflow_version: run.workflow_version,
            definition_digest: run.definition_digest.clone(),
            thread_id: run.thread_id.clone(),
            state: run.state,
            revision: run.revision,
            current_node: run.current_node.clone(),
            state_digest: run.state_digest.clone(),
            verified_run: run.clone(),
        }
    }
}

/// An opaque continuation tied to the exact previously verified history.
/// Restart from the first page if the run or its history changes.
#[derive(Clone, Eq, PartialEq)]
pub struct TaskFlowEventCursor {
    run: TaskFlowRun,
    tail_sequence: u64,
    tail_digest: Sha256Digest,
    next_sequence: u64,
    previous_event_digest: Sha256Digest,
}

impl fmt::Debug for TaskFlowEventCursor {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("TaskFlowEventCursor")
            .field("next_sequence", &self.next_sequence)
            .finish_non_exhaustive()
    }
}

/// At most one verifier-sized page of events and its stable run view.
/// Raw historical payload is only for an explicit, authorized owner read.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct TaskFlowEventPage {
    pub run: TaskFlowEventRun,
    pub events: Vec<TaskFlowEvent>,
    #[serde(skip_serializing)]
    pub next_cursor: Option<TaskFlowEventCursor>,
}

impl AutomationStore {
    /// Read one bounded page after verifying the complete current history.
    ///
    /// A continuation requires the same run projection and final event digest.
    /// Writers may continue normally; a changed history makes continuation return
    /// a conflict so the caller can start a new read. This method performs no
    /// mutation and does not hold a transaction between calls.
    pub async fn taskflow_event_page(
        &self,
        run_id: &str,
        cursor: Option<&TaskFlowEventCursor>,
    ) -> Result<TaskFlowEventPage, TaskFlowError> {
        validate_text(run_id, "run_id", MAX_ID_BYTES)?;
        let mut transaction = self
            .taskflow_pool()
            .begin()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let run = load_taskflow_run_tx(&mut transaction, self.taskflow_owner_agent_id(), run_id)
            .await?
            .ok_or_else(|| TaskFlowError::Conflict("TaskFlow run does not exist".to_string()))?;
        let tail = sqlx::query(
            "SELECT event_seq, event_digest FROM taskflow_events
             WHERE owner_agent_id = ? AND run_id = ?
             ORDER BY event_seq DESC LIMIT 1",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .fetch_optional(&mut *transaction)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?
        .ok_or_else(|| corrupt("verified TaskFlow history has no tail"))?;
        let tail_sequence = to_u64(
            tail.try_get("event_seq")
                .map_err(|_| corrupt("TaskFlow tail sequence column"))?,
        )?;
        let tail_digest = parse_digest(
            tail.try_get("event_digest")
                .map_err(|_| corrupt("TaskFlow tail digest column"))?,
            "TaskFlow history tail",
        )?;
        if cursor.is_some_and(|cursor| {
            cursor.run != run
                || cursor.tail_sequence != tail_sequence
                || cursor.tail_digest != tail_digest
        }) {
            return Err(TaskFlowError::Conflict(
                "TaskFlow history changed during pagination".to_string(),
            ));
        }
        let first_sequence = cursor.map_or(1, |cursor| cursor.next_sequence);
        let mut previous = cursor.map_or_else(
            || parse_digest(ZERO_DIGEST.to_owned(), "TaskFlow history origin"),
            |cursor| Ok(cursor.previous_event_digest.clone()),
        )?;
        let rows = sqlx::query(TASKFLOW_EVENT_CHAIN_QUERY)
            .bind(self.taskflow_owner_agent_id().as_str())
            .bind(run_id)
            .bind(to_i64(first_sequence)?)
            .bind((TASKFLOW_VERIFY_PAGE_ROWS + 1) as i64)
            .fetch_all(&mut *transaction)
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let has_more = rows.len() > TASKFLOW_VERIFY_PAGE_ROWS;
        let events = rows
            .iter()
            .take(TASKFLOW_VERIFY_PAGE_ROWS)
            .map(|row| taskflow_event_from_row(row, self.taskflow_owner_agent_id(), run_id))
            .collect::<Result<Vec<_>, _>>()?;
        if events.is_empty() {
            return Err(corrupt("TaskFlow history page is empty"));
        }
        let mut expected_sequence = first_sequence;
        for event in &events {
            if event.event_seq != expected_sequence || event.previous_event_digest != previous {
                return Err(corrupt(
                    "TaskFlow history page does not continue its cursor",
                ));
            }
            expected_sequence = expected_sequence
                .checked_add(1)
                .ok_or_else(|| corrupt("TaskFlow history sequence overflow"))?;
            previous = event.event_digest.clone();
        }
        let next_cursor = if has_more {
            Some(TaskFlowEventCursor {
                run: run.clone(),
                tail_sequence,
                tail_digest,
                next_sequence: expected_sequence,
                previous_event_digest: previous,
            })
        } else {
            if expected_sequence - 1 != tail_sequence || previous != tail_digest {
                return Err(corrupt(
                    "TaskFlow history page does not reach its verified tail",
                ));
            }
            None
        };
        transaction
            .commit()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(TaskFlowEventPage {
            run: TaskFlowEventRun::from(&run),
            events,
            next_cursor,
        })
    }
}

fn taskflow_event_from_row(
    row: &sqlx::sqlite::SqliteRow,
    expected_owner: &AgentId,
    expected_run_id: &str,
) -> Result<TaskFlowEvent, TaskFlowError> {
    let owner = AgentId::parse(
        row.try_get::<String, _>("owner_agent_id")
            .map_err(|_| corrupt("TaskFlow event owner column"))?,
    )
    .map_err(|_| corrupt("TaskFlow event owner is not a valid AgentId"))?;
    if &owner != expected_owner {
        return Err(TaskFlowError::StaleFence);
    }
    let run_id: String = row
        .try_get("run_id")
        .map_err(|_| corrupt("TaskFlow event run id column"))?;
    if run_id != expected_run_id {
        return Err(corrupt("TaskFlow event run id mismatch"));
    }
    let digest = |column: &str| -> Result<Sha256Digest, TaskFlowError> {
        parse_digest(
            row.try_get::<String, _>(column)
                .map_err(|_| corrupt(format!("TaskFlow event {column} column")))?,
            &format!("TaskFlow event {column}"),
        )
    };
    Ok(TaskFlowEvent {
        owner_agent_id: owner,
        run_id,
        event_seq: to_u64(
            row.try_get("event_seq")
                .map_err(|_| corrupt("TaskFlow event sequence column"))?,
        )?,
        command_id: row
            .try_get("command_id")
            .map_err(|_| corrupt("TaskFlow event command id column"))?,
        command_digest: digest("command_digest")?,
        transition: row
            .try_get("transition")
            .map_err(|_| corrupt("TaskFlow event transition column"))?,
        payload_json: row
            .try_get("payload_json")
            .map_err(|_| corrupt("TaskFlow event payload column"))?,
        revision: to_u64(
            row.try_get("revision")
                .map_err(|_| corrupt("TaskFlow event revision column"))?,
        )?,
        state_digest: digest("state_digest")?,
        previous_event_digest: digest("previous_event_digest")?,
        event_digest: digest("event_digest")?,
        owner_id: row
            .try_get("owner_id")
            .map_err(|_| corrupt("TaskFlow event owner id column"))?,
        owner_epoch: row
            .try_get::<Option<i64>, _>("owner_epoch")
            .map_err(|_| corrupt("TaskFlow event owner epoch column"))?
            .map(to_u64)
            .transpose()?,
        generation: row
            .try_get::<Option<i64>, _>("generation")
            .map_err(|_| corrupt("TaskFlow event generation column"))?
            .map(to_u64)
            .transpose()?,
    })
}

#[cfg(test)]
#[path = "taskflow_history_tests.rs"]
mod tests;
