use super::*;
use pretty_assertions::assert_eq;

fn health(lifecycle: AgentLifecycle) -> HealthSnapshot {
    HealthSnapshot {
        promotion_ready: true,
        ready: lifecycle == AgentLifecycle::Running,
        fenced: false,
        lifecycle,
        process_id: std::process::id(),
        workspace: "/fixture/workspace".into(),
        home_root: "/fixture/home".into(),
        run_root: "/fixture/run".into(),
    }
}

#[test]
fn exact_request_selects_health_or_zero_work_drain() {
    let request = AgentdRequest::health(/*request_id*/ 17, /*spawn_generation*/ 7);
    assert!(matches!(
        payload(
            &request,
            /*spawn_generation*/ 7,
            /*current_generation*/ 8,
            health(AgentLifecycle::Running),
        ),
        AgentdPayload::Health(_)
    ));
    let request = AgentdRequest::drain(/*request_id*/ 18, /*spawn_generation*/ 7);
    assert_eq!(
        payload(
            &request,
            /*spawn_generation*/ 7,
            /*current_generation*/ 9,
            health(AgentLifecycle::Draining),
        ),
        AgentdPayload::Drain(DrainSnapshot {
            admission_closed: true,
            running_turns: 0,
            drained: true,
            lifecycle: AgentLifecycle::Draining,
            fenced: false,
        })
    );
}

#[test]
fn stale_unsupported_or_non_draining_requests_never_acknowledge() {
    let request = AgentdRequest::drain(/*request_id*/ 17, /*spawn_generation*/ 7);
    let mut bad_schema = request.clone();
    bad_schema.schema_version = AGENTD_CONTROL_SCHEMA_VERSION + 1;
    let mut ingress = request.clone();
    ingress.method = AgentdMethod::SessionIngress;
    for invalid in [
        bad_schema,
        ingress,
        AgentdRequest::drain(/*request_id*/ 0, /*spawn_generation*/ 7),
        AgentdRequest::drain(/*request_id*/ 17, /*spawn_generation*/ 6),
        AgentdRequest::drain(/*request_id*/ 17, /*spawn_generation*/ 8),
        AgentdRequest::capabilities(/*request_id*/ 17, /*spawn_generation*/ 7),
    ] {
        assert!(matches!(
            payload(
                &invalid,
                /*spawn_generation*/ 7,
                /*current_generation*/ 9,
                health(AgentLifecycle::Draining),
            ),
            AgentdPayload::Error { .. }
        ));
    }
    for (generation, lifecycle) in [
        (8, AgentLifecycle::Running),
        (9, AgentLifecycle::Running),
        (8, AgentLifecycle::Draining),
        (10, AgentLifecycle::Stopped),
    ] {
        assert!(matches!(
            payload(
                &request,
                /*spawn_generation*/ 7,
                generation,
                health(lifecycle)
            ),
            AgentdPayload::Error { .. }
        ));
    }
    let mut fenced = health(AgentLifecycle::Draining);
    fenced.fenced = true;
    assert!(matches!(
        payload(
            &request, /*spawn_generation*/ 7, /*current_generation*/ 9, fenced
        ),
        AgentdPayload::Error { .. }
    ));
    let overflow = AgentdRequest::drain(/*request_id*/ 17, u64::MAX);
    assert!(matches!(
        payload(
            &overflow,
            u64::MAX,
            /*current_generation*/ 1,
            health(AgentLifecycle::Draining),
        ),
        AgentdPayload::Error { .. }
    ));
}
