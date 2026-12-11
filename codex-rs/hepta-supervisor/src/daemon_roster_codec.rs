//! Canonical, allocation-bounded identity shared by roster server and client.

use std::io::Write;

use codex_hepta_contracts::Sha256Digest;
use serde::Serialize;

use crate::SupervisorError;
use crate::daemon_protocol::MAX_SUPERVISORD_ROSTER;
use crate::daemon_protocol::MAX_SUPERVISORD_ROSTER_BYTES;
use crate::daemon_protocol::SupervisorEpoch;
use crate::daemon_protocol::SupervisordAgentStatus;
use crate::daemon_protocol::SupervisordRosterSnapshot;

#[derive(Serialize)]
struct SnapshotIdentity<'a> {
    domain: &'static str,
    supervisor_epoch: &'a SupervisorEpoch,
    limit: u16,
    agents: &'a [SupervisordAgentStatus],
}

pub(crate) fn snapshot(
    epoch: &SupervisorEpoch,
    limit: u16,
    agents: &[SupervisordAgentStatus],
) -> Result<Option<SupervisordRosterSnapshot>, SupervisorError> {
    if !(1..=MAX_SUPERVISORD_ROSTER).contains(&limit)
        || agents.len() > usize::from(limit)
        || agents
            .windows(2)
            .any(|pair| pair[0].agent_id >= pair[1].agent_id)
    {
        return Err(SupervisorError::Invalid(
            "invalid roster snapshot".to_string(),
        ));
    }
    let identity = SnapshotIdentity {
        domain: "hepta.supervisord.roster-page.v1",
        supervisor_epoch: epoch,
        limit,
        agents,
    };
    let Some(encoded) = bounded_json(&identity, MAX_SUPERVISORD_ROSTER_BYTES)? else {
        return Ok(None);
    };
    Ok(Some(SupervisordRosterSnapshot {
        supervisor_epoch: epoch.clone(),
        sha256: Sha256Digest::for_bytes(&encoded),
        limit,
        total_agents: u16::try_from(agents.len())
            .map_err(|_| SupervisorError::Invalid("invalid roster count".to_string()))?,
    }))
}

struct BoundedBytes {
    bytes: Vec<u8>,
    limit: usize,
    overflowed: bool,
}

impl BoundedBytes {
    fn new(limit: usize) -> Self {
        Self {
            bytes: Vec::with_capacity(limit),
            limit,
            overflowed: false,
        }
    }
}

impl Write for BoundedBytes {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if self
            .bytes
            .len()
            .checked_add(bytes.len())
            .is_none_or(|length| length > self.limit)
        {
            self.overflowed = true;
            return Err(std::io::Error::other("bounded roster encoding limit"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

pub(crate) fn bounded_json(
    value: &impl Serialize,
    limit: usize,
) -> Result<Option<Vec<u8>>, SupervisorError> {
    let mut output = BoundedBytes::new(limit);
    match serde_json::to_writer(&mut output, value) {
        Ok(()) => Ok(Some(output.bytes)),
        Err(_) if output.overflowed => Ok(None),
        Err(_) => Err(SupervisorError::Invalid(
            "encode bounded roster response".to_string(),
        )),
    }
}

#[cfg(test)]
mod tests {
    use super::BoundedBytes;
    use pretty_assertions::assert_eq;
    use std::io::Write;

    #[test]
    fn byte_admission_preserves_the_prior_buffer_on_rejection() -> std::io::Result<()> {
        let mut output = BoundedBytes::new(9);
        output.write_all(b"ordinary")?;
        assert!(output.write_all(b"xx").is_err());
        assert_eq!(output.bytes, b"ordinary");
        assert_eq!(output.bytes.capacity(), 9);
        assert!(output.overflowed);
        Ok(())
    }
}

#[cfg(test)]
pub(crate) mod test_support {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::AgentLifecycle;

    use crate::daemon_protocol::ControlStateDigest;
    use crate::daemon_protocol::SupervisorEpoch;
    use crate::daemon_protocol::SupervisordAgentStatus;
    use crate::daemon_protocol::SupervisordControlFence;
    use crate::daemon_protocol::SupervisordMatrixStatus;

    pub(crate) fn epoch() -> Result<SupervisorEpoch, std::io::Error> {
        SupervisorEpoch::parse("018f4f72-5f8f-4cc1-8f55-df9fb3aa2c12")
            .map_err(std::io::Error::other)
    }

    pub(crate) fn statuses(count: u16) -> Result<Vec<SupervisordAgentStatus>, std::io::Error> {
        let epoch = epoch()?;
        (1..=count)
            .map(|index| {
                let agent_id = AgentId::parse(format!("018f4f72-5f8f-7cc1-8f55-{index:012x}"))
                    .map_err(|error| std::io::Error::other(error.to_string()))?;
                Ok(SupervisordAgentStatus {
                    agent_id: agent_id.clone(),
                    lifecycle: AgentLifecycle::Stopped,
                    lifecycle_generation: 0,
                    active: false,
                    healthy: false,
                    process_id: None,
                    spawn_generation: None,
                    runtime_generation: None,
                    current_release: None,
                    previous_release: None,
                    release_change_pending: false,
                    control_fence: SupervisordControlFence {
                        agent_id,
                        supervisor_epoch: epoch.clone(),
                        lifecycle: AgentLifecycle::Stopped,
                        lifecycle_generation: 0,
                        spawn_generation: None,
                        runtime_generation: None,
                        current_release: None,
                        previous_release: None,
                        release_change_pending: false,
                        state_digest: ControlStateDigest::from_bytes([7; 32]),
                    },
                    matrix: SupervisordMatrixStatus {
                        configured: false,
                        active: false,
                        healthy: false,
                        degraded: false,
                        process_id: None,
                        attached_agent_generation: None,
                        binding_revision: None,
                        restart_attempt: 0,
                        last_error: None,
                    },
                })
            })
            .collect()
    }
}
