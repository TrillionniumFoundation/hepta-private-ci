use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agent_protocol::AgentdMethod;
use codex_hepta_agent_protocol::AgentdPayload;
use codex_hepta_agent_protocol::AgentdRequest;
use codex_hepta_agent_protocol::DrainSnapshot;
use codex_hepta_agent_protocol::HealthSnapshot;
use codex_hepta_fleet::AgentLifecycle;

pub(super) fn payload(
    request: &AgentdRequest,
    spawn_generation: u64,
    current_generation: u64,
    health: HealthSnapshot,
) -> AgentdPayload {
    if request.schema_version != AGENTD_CONTROL_SCHEMA_VERSION
        || request.request_id == 0
        || request.spawn_generation != spawn_generation
    {
        return rejected();
    }
    match &request.method {
        AgentdMethod::Health => AgentdPayload::Health(health),
        AgentdMethod::Drain
            if health.lifecycle == AgentLifecycle::Draining
                && spawn_generation.checked_add(2) == Some(current_generation)
                && !health.fenced =>
        {
            // This process fixture never admits App Server turns. A zero-work
            // drain is valid only after its persisted lifecycle enters the
            // exact draining generation; a health reply is never a drain ACK.
            AgentdPayload::Drain(DrainSnapshot {
                admission_closed: true,
                running_turns: 0,
                drained: true,
                lifecycle: health.lifecycle,
                fenced: false,
            })
        }
        _ => rejected(),
    }
}

fn rejected() -> AgentdPayload {
    AgentdPayload::Error {
        code: "fixture_control_rejected".to_string(),
        message: "request does not match this fixture's control state".to_string(),
    }
}

#[cfg(test)]
#[path = "agent_fixture_tests.rs"]
mod tests;
