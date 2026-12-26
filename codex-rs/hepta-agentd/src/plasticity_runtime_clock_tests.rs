use super::*;

use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_intelligence::TopologyPlasticityProductErrorV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_plasticity::DurableRegistryAnchorV1;
use codex_hepta_plasticity::DurableTopologyRegistryAnchorV1;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum Kind {
    Parameter,
    Topology,
}

#[derive(Clone, Copy)]
struct Times {
    admitted_at: u64,
    deadline_unix_seconds: u64,
    deadline: Instant,
}

impl Times {
    fn current() -> Self {
        Self {
            admitted_at: 50,
            deadline_unix_seconds: 80,
            deadline: Instant::now() + Duration::from_secs(5),
        }
    }
}

#[derive(Debug, PartialEq)]
struct DurableSnapshot {
    lengths: [u64; 4],
    parameter: Option<DurableRegistryAnchorV1>,
    topology: Option<DurableTopologyRegistryAnchorV1>,
}

fn snapshot(fixture: &SchedulerFixture) -> TestResult<DurableSnapshot> {
    let files = runtime_files(fixture.root.path());
    let lengths = [
        fs::metadata(files.parameter_registry)?.len(),
        fs::metadata(files.parameter_anchor)?.len(),
        fs::metadata(files.topology_registry)?.len(),
        fs::metadata(files.topology_anchor)?.len(),
    ];
    let stores = fixture
        .owner
        .stores
        .lock()
        .map_err(|_| std::io::Error::other("fixture stores poisoned"))?;
    Ok(DurableSnapshot {
        lengths,
        parameter: stores.parameter_anchor_store.anchor(),
        topology: stores.topology_anchor_store.anchor(),
    })
}

fn clock_under_stores_lock(
    fixture: &SchedulerFixture,
    read: impl Fn() -> Result<u64, AgentdError> + Send + Sync + 'static,
) -> (RuntimeServiceClockV1, Arc<AtomicU64>) {
    let stores = Arc::clone(&fixture.owner.stores);
    let calls = Arc::new(AtomicU64::new(0));
    let observed = Arc::clone(&calls);
    (
        RuntimeServiceClockV1::Fixture(Arc::new(move || {
            assert!(matches!(
                stores.try_lock(),
                Err(std::sync::TryLockError::WouldBlock)
            ));
            observed.fetch_add(1, Ordering::SeqCst);
            read()
        })),
        calls,
    )
}

async fn execute(
    fixture: &SchedulerFixture,
    kind: Kind,
    times: Times,
    lifetime: RuntimeExecutionLifetimeV1,
) -> TestResult<Result<(), PlasticityRuntimeCallErrorV1>> {
    let permits = fixture
        .handle
        .acquire_budgets(/*bytes*/ 1, /*work*/ 1, times.deadline)
        .await?;
    let result = match kind {
        Kind::Parameter => {
            let (response, receive) = oneshot::channel();
            fixture
                .owner
                .execute_parameter(
                    ParameterCommandV1 {
                        request: Box::new(fixture.parameter.clone()),
                        now: times.admitted_at,
                        deadline_unix_seconds: times.deadline_unix_seconds,
                        deadline: times.deadline,
                        enqueued_at: Instant::now(),
                        _permits: permits,
                        response,
                    },
                    /*ready*/ true,
                    Arc::clone(&fixture.state),
                    lifetime,
                )
                .await;
            receive.await?.map(|_| ())
        }
        Kind::Topology => {
            let (response, receive) = oneshot::channel();
            fixture
                .owner
                .execute_topology(
                    TopologyCommandV1 {
                        request: Box::new(fixture.topology.clone()),
                        now: times.admitted_at,
                        deadline_unix_seconds: times.deadline_unix_seconds,
                        deadline: times.deadline,
                        enqueued_at: Instant::now(),
                        _permits: permits,
                        response,
                    },
                    /*ready*/ true,
                    Arc::clone(&fixture.state),
                    lifetime,
                )
                .await;
            receive.await?.map(|_| ())
        }
    };
    assert_eq!(
        fixture.handle.byte_budget.available_permits(),
        DEFAULT_INFLIGHT_BYTES
    );
    assert_eq!(
        fixture.handle.work_budget.available_permits(),
        DEFAULT_INFLIGHT_WORK_UNITS
    );
    Ok(result)
}

fn lifetime(service_clock: RuntimeServiceClockV1) -> RuntimeExecutionLifetimeV1 {
    RuntimeExecutionLifetimeV1 {
        cancellation: CancellationToken::new(),
        service_clock,
        _process_writer_lock: None,
    }
}

#[tokio::test]
async fn parameter_signature_window_uses_service_time_under_stores_lock() -> TestResult {
    for service_time in [50, 51] {
        let mut fixture = SchedulerFixture::new()?;
        let evidence = &mut fixture.parameter.generator_attestation;
        evidence.expires_at = 50;
        evidence.signature = SigningFixture::new().keys[0]
            .sign(&evidence.signing_bytes())
            .to_bytes();
        let before = snapshot(&fixture)?;
        let (clock, calls) = clock_under_stores_lock(&fixture, move || Ok(service_time));
        let result = execute(&fixture, Kind::Parameter, Times::current(), lifetime(clock)).await?;
        // Success samples admission and final admission; initial expiry stops
        // before the final callback and therefore still samples only once.
        let expected_calls = if service_time == 50 { 2 } else { 1 };
        assert_eq!(calls.load(Ordering::SeqCst), expected_calls);
        if service_time == 50 {
            result?;
            assert_ne!(snapshot(&fixture)?, before);
        } else {
            assert!(matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::Parameter(
                    AgentdPlasticityHostErrorV1::Product(
                        ParameterPlasticityProductErrorV1::GeneratorEvidence(
                            SignedEvidenceError::ValidityWindow
                        )
                    )
                ))
            ));
            assert_eq!(snapshot(&fixture)?, before);
        }
    }
    Ok(())
}

#[tokio::test]
async fn topology_signature_window_uses_service_time_under_stores_lock() -> TestResult {
    for service_time in [50, 51] {
        let mut fixture = SchedulerFixture::new()?;
        let evidence = &mut fixture.topology.generator_attestation;
        evidence.expires_at = 50;
        evidence.signature = SigningFixture::new().keys[0]
            .sign(&evidence.signing_bytes())
            .to_bytes();
        let before = snapshot(&fixture)?;
        let (clock, calls) = clock_under_stores_lock(&fixture, move || Ok(service_time));
        let result = execute(&fixture, Kind::Topology, Times::current(), lifetime(clock)).await?;
        // Success samples admission and final admission; initial expiry stops
        // before the final callback and therefore still samples only once.
        let expected_calls = if service_time == 50 { 2 } else { 1 };
        assert_eq!(calls.load(Ordering::SeqCst), expected_calls);
        if service_time == 50 {
            result?;
            assert_ne!(snapshot(&fixture)?, before);
        } else {
            assert!(matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::Topology(
                    AgentdTopologyHostErrorV1::Product(
                        TopologyPlasticityProductErrorV1::GeneratorEvidence(
                            SignedEvidenceError::ValidityWindow
                        )
                    )
                ))
            ));
            assert_eq!(snapshot(&fixture)?, before);
        }
    }
    Ok(())
}

#[tokio::test]
async fn current_owner_evidence_expiry_is_not_frozen_at_enqueue() -> TestResult {
    let fixture = SchedulerFixture::new()?;
    let before = snapshot(&fixture)?;
    let (clock, calls) = clock_under_stores_lock(&fixture, || Ok(61));
    let result = execute(&fixture, Kind::Parameter, Times::current(), lifetime(clock)).await?;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::Parameter(
            AgentdPlasticityHostErrorV1::OwnerEvidence(
                crate::PlasticityOwnerEvidenceErrorV1::Stale
            )
        ))
    ));
    assert_eq!(calls.load(Ordering::SeqCst), 1);
    assert_eq!(snapshot(&fixture)?, before);
    Ok(())
}

#[tokio::test]
async fn absolute_deadline_is_retained_when_monotonic_deadline_is_later() -> TestResult {
    for kind in [Kind::Parameter, Kind::Topology] {
        let fixture = SchedulerFixture::new()?;
        let before = snapshot(&fixture)?;
        let times = Times {
            admitted_at: 49,
            deadline_unix_seconds: 50,
            deadline: deadline_instant(/*now*/ 49, /*deadline_unix_seconds*/ 50)?,
        };
        let (clock, calls) = clock_under_stores_lock(&fixture, || Ok(50));
        let result = execute(&fixture, kind, times, lifetime(clock)).await?;
        assert!(matches!(
            result,
            Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
        ));
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.handle.metrics().deadline_rejected, 1);
        assert_eq!(snapshot(&fixture)?, before);
    }
    Ok(())
}

#[tokio::test]
async fn monotonic_deadline_is_rechecked_after_service_clock_read() -> TestResult {
    for kind in [Kind::Parameter, Kind::Topology] {
        let fixture = SchedulerFixture::new()?;
        let before = snapshot(&fixture)?;
        let times = Times {
            deadline: Instant::now() + Duration::from_secs(2),
            ..Times::current()
        };
        let (clock, calls) = clock_under_stores_lock(&fixture, move || {
            std::thread::sleep(times.deadline.saturating_duration_since(Instant::now()));
            Ok(50)
        });
        let result = execute(&fixture, kind, times, lifetime(clock)).await?;
        assert!(matches!(
            result,
            Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
        ));
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.handle.metrics().deadline_rejected, 1);
        assert_eq!(snapshot(&fixture)?, before);
    }
    Ok(())
}

#[tokio::test]
async fn clock_rollback_or_unavailability_preserves_both_durable_owners() -> TestResult {
    for kind in [Kind::Parameter, Kind::Topology] {
        for unavailable in [false, true] {
            let fixture = SchedulerFixture::new()?;
            let before = snapshot(&fixture)?;
            let (clock, calls) = clock_under_stores_lock(&fixture, move || {
                if unavailable {
                    Err(AgentdError::Invalid(
                        "fixture host clock unavailable".into(),
                    ))
                } else {
                    Ok(49)
                }
            });
            let result = execute(&fixture, kind, Times::current(), lifetime(clock)).await?;
            assert!(matches!(
                result,
                Err(PlasticityRuntimeCallErrorV1::Lifecycle(
                    AgentdError::Invalid(_)
                ))
            ));
            assert_eq!(calls.load(Ordering::SeqCst), 1);
            assert_eq!(snapshot(&fixture)?, before);
        }
    }
    Ok(())
}

#[tokio::test]
async fn cancellation_during_service_validation_prevents_both_appends() -> TestResult {
    for kind in [Kind::Parameter, Kind::Topology] {
        let fixture = SchedulerFixture::new()?;
        let before = snapshot(&fixture)?;
        let cancellation = CancellationToken::new();
        let cancel = cancellation.clone();
        let (clock, calls) = clock_under_stores_lock(&fixture, move || {
            cancel.cancel();
            Ok(50)
        });
        let result = execute(
            &fixture,
            kind,
            Times::current(),
            RuntimeExecutionLifetimeV1 {
                cancellation,
                service_clock: clock,
                _process_writer_lock: None,
            },
        )
        .await?;
        assert!(matches!(result, Err(PlasticityRuntimeCallErrorV1::Closed)));
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.handle.metrics().cancelled_before_start, 1);
        assert_eq!(snapshot(&fixture)?, before);
    }
    Ok(())
}
