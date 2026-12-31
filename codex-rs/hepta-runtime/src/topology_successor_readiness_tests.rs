use super::*;

use crate::RuntimeTopologyExecutionError;
use crate::RuntimeTopologySnapshotV1;
use crate::RuntimeTopologySuccessorV1;
use codex_hepta_control_plane::CnsHierarchyError;
use codex_hepta_control_plane::HostedOrganStateV1;
use codex_hepta_control_plane::HostedOrganStatusV1;
use codex_hepta_control_plane::OrganFaultRecordV1;
use codex_hepta_control_plane::OrganRuntimeError;

#[test]
fn topology_successor_preserves_registered_host_until_activation() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let calls = Arc::new(AtomicUsize::new(0));
    let state: Arc<dyn RuntimeStateAdapter> = Arc::new(ObservedAdapter(Arc::clone(&calls)));
    let next = build_host_generation(
        HeptaStateRoot::parse(directory.path())?,
        state,
        Generation::new(/*value*/ 2)?,
    )?;
    let expected_route = next.route.clone();
    let before = next.host.statuses();
    assert!(
        before
            .iter()
            .all(|status| status.state == HostedOrganStateV1::Registered)
    );
    let mut successor = RuntimeTopologySuccessorV1::new(next.host, next.route)?;
    assert_eq!(
        successor.snapshot(),
        RuntimeTopologySnapshotV1 {
            route: expected_route.clone(),
        }
    );
    assert_eq!(successor.host.statuses(), before);
    assert_eq!(calls.load(Ordering::SeqCst), 0);

    successor.host.start_all()?;
    let delivered = successor.host.dispatch_once(&expected_route, b"")?;
    assert_eq!(delivered.len(), 1);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    Ok(())
}

#[test]
fn topology_successor_rejects_started_stopped_and_quarantined_hosts() -> Result<()> {
    for lifecycle in [
        HostedOrganStateV1::Ready,
        HostedOrganStateV1::Stopped,
        HostedOrganStateV1::Quarantined,
    ] {
        let directory = tempfile::tempdir()?;
        let calls = Arc::new(AtomicUsize::new(0));
        let state: Arc<dyn RuntimeStateAdapter> = Arc::new(ObservedAdapter(Arc::clone(&calls)));
        let mut next = build_host_generation(
            HeptaStateRoot::parse(directory.path())?,
            state,
            Generation::new(/*value*/ 2)?,
        )?;
        next.host.start_all()?;
        let ingress = StableId::new("runtime.status.ingress")?;
        let adapter = StableId::new("runtime.status.adapter")?;
        let ingress_state = match lifecycle {
            HostedOrganStateV1::Ready => HostedOrganStateV1::Ready,
            HostedOrganStateV1::Stopped => {
                next.host.stop_all()?;
                HostedOrganStateV1::Stopped
            }
            HostedOrganStateV1::Quarantined => {
                assert_eq!(
                    next.host
                        .dispatch_once(&next.route, b"invalid-status-payload"),
                    Err(CnsHierarchyError::Runtime(
                        OrganRuntimeError::HandleFailed {
                            fault: OrganFaultRecordV1 {
                                organ: adapter.clone(),
                                code: adapter.clone(),
                            },
                            delivered: 0,
                        }
                    ))
                );
                HostedOrganStateV1::Ready
            }
            HostedOrganStateV1::Registered => unreachable!("each candidate was started"),
        };
        assert_eq!(
            next.host.statuses(),
            vec![
                HostedOrganStatusV1 {
                    id: ingress.clone(),
                    state: ingress_state,
                },
                HostedOrganStatusV1 {
                    id: adapter,
                    state: lifecycle,
                },
            ]
        );
        let error = RuntimeTopologySuccessorV1::new(next.host, next.route)
            .expect_err("a successor must not require an invalid second start");
        let RuntimeTopologyExecutionError::Runtime(CnsHierarchyError::Runtime(error)) = error
        else {
            panic!("expected the concrete lifecycle error");
        };
        assert_eq!(
            error,
            OrganRuntimeError::InvalidStartState {
                organ: ingress,
                state: ingress_state,
            }
        );
        assert_eq!(calls.load(Ordering::SeqCst), 0);
    }
    Ok(())
}
