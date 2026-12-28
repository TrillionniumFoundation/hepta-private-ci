//! One logical roster read uses one deadline and discards incomplete snapshots.

use tokio::time::Instant;

use super::SupervisordClient;
use super::payload_or_error;
use crate::SupervisorError;
use crate::daemon_protocol::MAX_SUPERVISORD_ROSTER;
use crate::daemon_protocol::MAX_SUPERVISORD_ROSTER_BYTES;
use crate::daemon_protocol::MAX_SUPERVISORD_ROSTER_PAGE_REQUESTS;
use crate::daemon_protocol::SupervisordAgentStatus;
use crate::daemon_protocol::SupervisordMethod;
use crate::daemon_protocol::SupervisordPayload;
use crate::daemon_protocol::SupervisordRosterCursor;
use crate::daemon_protocol::SupervisordRosterSnapshot;

pub(super) async fn collect(
    client: &SupervisordClient,
    limit: u16,
) -> Result<Vec<SupervisordAgentStatus>, SupervisorError> {
    let deadline = Instant::now() + client.timeout;
    if !(1..=MAX_SUPERVISORD_ROSTER).contains(&limit) {
        return Err(invalid("invalid roster limit"));
    }
    let first = client
        .send_response(
            SupervisordMethod::Roster { limit },
            Some(deadline),
            Some(MAX_SUPERVISORD_ROSTER_BYTES),
        )
        .await?;
    let mut received = checked_total(/*prior*/ 0, first.frame_bytes)?;
    check_deadline(deadline)?;
    match first.payload {
        SupervisordPayload::Roster { agents } => {
            if agents.len() > usize::from(limit) {
                return Err(invalid("roster exceeded requested item count"));
            }
            return Ok(agents);
        }
        SupervisordPayload::Error { code, .. } if code == "roster_requires_pagination" => {}
        payload => {
            payload_or_error(payload)?;
            return Err(invalid("unexpected roster payload"));
        }
    }
    let mut assembly = Assembly::new(limit);
    let mut cursor = None;
    // The first legacy request plus these sixteen requests is a hard total of seventeen.
    for _ in 0..MAX_SUPERVISORD_ROSTER_PAGE_REQUESTS {
        check_deadline(deadline)?;
        let response = client
            .send_response(
                SupervisordMethod::RosterPage { limit, cursor },
                Some(deadline),
                Some(MAX_SUPERVISORD_ROSTER_BYTES - received),
            )
            .await?;
        received = checked_total(received, response.frame_bytes)?;
        check_deadline(deadline)?;
        let SupervisordPayload::RosterPage {
            snapshot,
            agents,
            next_cursor,
        } = payload_or_error(response.payload)?
        else {
            return Err(invalid("unexpected roster page payload"));
        };
        cursor = assembly.append(snapshot, agents, next_cursor)?;
        if cursor.is_none() {
            let agents = assembly.finish()?;
            check_deadline(deadline)?;
            return Ok(agents);
        }
    }
    Err(invalid("roster exceeded bounded page request count"))
}

fn check_deadline(deadline: Instant) -> Result<(), SupervisorError> {
    if Instant::now() >= deadline {
        Err(invalid("supervisord logical roster read timed out"))
    } else {
        Ok(())
    }
}

fn checked_total(prior: usize, frame: usize) -> Result<usize, SupervisorError> {
    prior
        .checked_add(frame)
        .filter(|total| *total <= MAX_SUPERVISORD_ROSTER_BYTES)
        .ok_or_else(|| invalid("roster exceeded aggregate response byte bound"))
}

struct Assembly {
    limit: u16,
    snapshot: Option<SupervisordRosterSnapshot>,
    agents: Vec<SupervisordAgentStatus>,
}

impl Assembly {
    fn new(limit: u16) -> Self {
        Self {
            limit,
            snapshot: None,
            agents: Vec::new(),
        }
    }

    fn append(
        &mut self,
        snapshot: SupervisordRosterSnapshot,
        agents: Vec<SupervisordAgentStatus>,
        next_cursor: Option<SupervisordRosterCursor>,
    ) -> Result<Option<SupervisordRosterCursor>, SupervisorError> {
        if snapshot.limit != self.limit
            || snapshot.total_agents > self.limit
            || self
                .snapshot
                .as_ref()
                .is_some_and(|prior| prior != &snapshot)
        {
            return Err(invalid("roster page identity changed"));
        }
        let total = self
            .agents
            .len()
            .checked_add(agents.len())
            .filter(|count| *count <= usize::from(snapshot.total_agents))
            .ok_or_else(|| invalid("roster page exceeded snapshot item count"))?;
        let mut previous = self.agents.last().map(|status| &status.agent_id);
        for status in &agents {
            if previous.is_some_and(|agent_id| agent_id >= &status.agent_id)
                || status.control_fence.agent_id != status.agent_id
                || status.control_fence.supervisor_epoch != snapshot.supervisor_epoch
                || status.control_fence.validate().is_err()
            {
                return Err(invalid(
                    "roster page did not preserve ordered agent identity",
                ));
            }
            previous = Some(&status.agent_id);
        }
        match &next_cursor {
            Some(cursor) => {
                if agents.is_empty()
                    || total >= usize::from(snapshot.total_agents)
                    || cursor.snapshot != snapshot
                    || agents
                        .last()
                        .is_none_or(|last| cursor.after_agent_id != last.agent_id)
                {
                    return Err(invalid("roster continuation did not advance"));
                }
            }
            None if total != usize::from(snapshot.total_agents) => {
                return Err(invalid("roster ended before the complete snapshot"));
            }
            None => {}
        }
        self.snapshot = Some(snapshot);
        self.agents.extend(agents);
        Ok(next_cursor)
    }

    fn finish(self) -> Result<Vec<SupervisordAgentStatus>, SupervisorError> {
        let identity = self
            .snapshot
            .ok_or_else(|| invalid("roster snapshot missing"))?;
        let actual = crate::daemon_roster_codec::snapshot(
            &identity.supervisor_epoch,
            self.limit,
            &self.agents,
        )?
        .ok_or_else(|| invalid("roster exceeded bounded snapshot representation"))?;
        if actual != identity {
            return Err(invalid("roster content digest does not match snapshot"));
        }
        Ok(self.agents)
    }
}

fn invalid(message: &str) -> SupervisorError {
    SupervisorError::Invalid(message.to_string())
}

#[cfg(test)]
#[path = "daemon_client_roster_tests.rs"]
mod tests;
