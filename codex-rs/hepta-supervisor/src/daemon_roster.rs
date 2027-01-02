//! Read-only roster pages retain one exact, freshly validated result identity.

use super::DaemonState;
use super::ProcessDriver;
use super::SupervisorEpoch;
use super::SupervisorError;
use super::SupervisordAgentStatus;
use super::SupervisordPayload;
use super::SupervisordResponse;
use super::error_payload;
use super::error_response;
use super::safe_rejection;
use super::status_from;
use crate::daemon_protocol::MAX_SUPERVISORD_CONTROL_FRAME_BYTES;
use crate::daemon_protocol::MAX_SUPERVISORD_ROSTER;
use crate::daemon_protocol::SupervisordRosterCursor;
use crate::daemon_protocol::SupervisordRosterSnapshot;
use crate::daemon_roster_codec::bounded_json;
use crate::lock_metrics::SupervisorLockClass;
use serde::Serialize;

pub(super) async fn legacy<D: ProcessDriver>(
    state: &DaemonState<D>,
    limit: u16,
) -> SupervisordPayload {
    if !(1..=MAX_SUPERVISORD_ROSTER).contains(&limit) {
        return error_payload(
            "invalid_frame",
            "request is not valid supervisord control JSON",
            /*actual*/ None,
        );
    }
    match read_statuses(state, limit).await {
        Ok(agents) => SupervisordPayload::Roster { agents },
        Err(error) => safe_rejection(error, /*actual*/ None, /*mutation_started*/ false),
    }
}

pub(super) async fn page<D: ProcessDriver>(
    state: &DaemonState<D>,
    limit: u16,
    cursor: Option<SupervisordRosterCursor>,
) -> SupervisordPayload {
    let result = match read_statuses(state, limit).await {
        Ok(agents) => page_from_statuses(&state.supervisor_epoch, limit, cursor.as_ref(), agents),
        Err(error) => Err(error),
    };
    match result {
        Ok(payload) => payload,
        Err(error) => safe_rejection(error, /*actual*/ None, /*mutation_started*/ false),
    }
}

async fn read_statuses<D: ProcessDriver>(
    state: &DaemonState<D>,
    limit: u16,
) -> Result<Vec<SupervisordAgentStatus>, SupervisorError> {
    if !(1..=MAX_SUPERVISORD_ROSTER).contains(&limit) {
        return Err(SupervisorError::Invalid("invalid roster limit".to_string()));
    }
    let supervisor = state.supervisor.lock(SupervisorLockClass::Read).await;
    let records = state.registry.load()?.agents;
    records
        .into_iter()
        .take(usize::from(limit))
        .map(|(agent_id, record)| {
            status_from(
                &state.supervisor_epoch,
                &record,
                supervisor.snapshot(&agent_id),
            )
        })
        .collect()
}

fn page_from_statuses(
    epoch: &SupervisorEpoch,
    limit: u16,
    cursor: Option<&SupervisordRosterCursor>,
    agents: Vec<SupervisordAgentStatus>,
) -> Result<SupervisordPayload, SupervisorError> {
    let Some(snapshot) = crate::daemon_roster_codec::snapshot(epoch, limit, &agents)? else {
        return Ok(error_payload(
            "roster_snapshot_too_large",
            "roster exceeds the bounded aggregate representation",
            /*actual*/ None,
        ));
    };
    let start = if let Some(cursor) = cursor {
        if cursor.snapshot != snapshot {
            return Ok(error_payload(
                "roster_changed",
                "roster changed during the bounded read",
                /*actual*/ None,
            ));
        }
        let Some(position) = agents
            .iter()
            .position(|status| status.agent_id == cursor.after_agent_id)
        else {
            return Ok(error_payload(
                "invalid_roster_cursor",
                "roster cursor is not part of this snapshot",
                /*actual*/ None,
            ));
        };
        if position + 1 >= agents.len() {
            return Ok(error_payload(
                "invalid_roster_cursor",
                "roster cursor already exhausted the snapshot",
                /*actual*/ None,
            ));
        }
        position + 1
    } else {
        0
    };
    Ok(SupervisordPayload::RosterPage {
        snapshot,
        agents: agents.into_iter().skip(start).collect(),
        next_cursor: None,
    })
}

fn frame(value: &impl Serialize, frame_limit: usize) -> Result<Option<Vec<u8>>, SupervisorError> {
    let Some(mut encoded) = bounded_json(value, frame_limit.saturating_sub(1))? else {
        return Ok(None);
    };
    encoded.push(b'\n');
    Ok(Some(encoded))
}

pub(super) fn encode_response(response: &SupervisordResponse) -> Result<Vec<u8>, SupervisorError> {
    encode_with_limit(response, MAX_SUPERVISORD_CONTROL_FRAME_BYTES as usize)
}

fn encode_with_limit(
    response: &SupervisordResponse,
    frame_limit: usize,
) -> Result<Vec<u8>, SupervisorError> {
    if let Some(encoded) = frame(response, frame_limit)? {
        return Ok(encoded);
    }
    match &response.payload {
        SupervisordPayload::Roster { .. } => bounded_error(
            response.request_id,
            "roster_requires_pagination",
            "roster requires bounded snapshot pages",
            frame_limit,
        ),
        SupervisordPayload::RosterPage {
            snapshot,
            agents,
            next_cursor: None,
        } => encode_page_prefix(response, snapshot, agents, frame_limit),
        _ => Err(SupervisorError::Invalid(format!(
            "supervisord response exceeded frame bound: max_bytes={frame_limit}"
        ))),
    }
}

#[derive(Serialize)]
struct PageEnvelope<'a> {
    schema_version: u32,
    request_id: u64,
    payload: PagePayload<'a>,
}

#[derive(Serialize)]
struct PagePayload<'a> {
    #[serde(rename = "type")]
    kind: &'static str,
    snapshot: &'a SupervisordRosterSnapshot,
    agents: &'a [SupervisordAgentStatus],
    next_cursor: SupervisordRosterCursor,
}

fn encode_page_prefix(
    response: &SupervisordResponse,
    snapshot: &SupervisordRosterSnapshot,
    agents: &[SupervisordAgentStatus],
    frame_limit: usize,
) -> Result<Vec<u8>, SupervisorError> {
    let mut accepted = None;
    // The complete terminal frame was already checked. Each candidate contains
    // a continuation cursor and an exact prefix of the same result. Canonical
    // agent UUIDs have the same encoded length, so prefix frame size is monotone.
    let mut lower = 1;
    let mut upper = agents.len().saturating_sub(1);
    while lower <= upper {
        let end = lower + (upper - lower) / 2;
        let cursor = SupervisordRosterCursor {
            snapshot: snapshot.clone(),
            after_agent_id: agents[end - 1].agent_id.clone(),
        };
        let candidate = PageEnvelope {
            schema_version: response.schema_version,
            request_id: response.request_id,
            payload: PagePayload {
                kind: "roster_page",
                snapshot,
                agents: &agents[..end],
                next_cursor: cursor,
            },
        };
        match frame(&candidate, frame_limit)? {
            Some(encoded) => {
                accepted = Some(encoded);
                lower = end + 1;
            }
            None => upper = end - 1,
        }
    }
    match accepted {
        Some(encoded) => Ok(encoded),
        None => bounded_error(
            response.request_id,
            "roster_item_too_large",
            "one complete roster item cannot fit a bounded page",
            frame_limit,
        ),
    }
}

fn bounded_error(
    request_id: u64,
    code: &str,
    message: &str,
    frame_limit: usize,
) -> Result<Vec<u8>, SupervisorError> {
    frame(
        &error_response(request_id, code, message, /*actual*/ None),
        frame_limit,
    )?
    .ok_or_else(|| SupervisorError::Invalid("bounded roster error does not fit".to_string()))
}

#[cfg(test)]
#[path = "daemon_roster_tests.rs"]
mod tests;
