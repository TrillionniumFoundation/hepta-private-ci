use super::*;
use crate::plasticity_runtime::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct SchedulerFixture {
    owner: PlasticityRuntimeOwnerV1,
    handle: PlasticityRuntimeHandleV1,
    state: Arc<AgentdState>,
    parameter: ParameterPlasticityProductRequestV1,
    topology: TopologyPlasticityProductRequestV1,
    _daemon: AgentdFixture,
    root: TempDir,
}

impl SchedulerFixture {
    async fn new() -> TestResult<Self> {
        Self::with_bootstrap(|bootstrap, _| Ok(bootstrap)).await
    }

    async fn with_bootstrap(
        configure: impl FnOnce(
            PlasticityRuntimeBootstrapV1,
            &Path,
        ) -> TestResult<PlasticityRuntimeBootstrapV1>,
    ) -> TestResult<Self> {
        let daemon = AgentdFixture::new();
        let root = tempfile::tempdir()?;
        let files = runtime_files(root.path());
        let mut ledger = DurableLedger::create(
            new_file(&files.ledger),
            digest("ledger:binding"),
            /*max_records*/ 32,
        )?;
        ledger.append_qualification(
            Digest32::ZERO,
            ledger_decision(digest("plasticity-objective")),
        )?;
        let sources = build_owner_sources(
            root.path(),
            &ledger,
            digest("plasticity-objective"),
            digest("selected-artifact:lifetime"),
        );
        let signing = SigningFixture::new();
        let verifier = signing.verifier(sources.objective_digest);
        let parameter = signed_request(&sources, &ledger, &signing, &verifier);
        let topology = signed_topology_request(&sources, &ledger, &signing, &verifier);
        let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
            new_file(&files.parameter_registry),
            new_file(&files.parameter_anchor),
            digest("parameter-registry:scope"),
            /*maximum_records*/ 32,
        )?;
        let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
            new_file(&files.topology_registry),
            new_file(&files.topology_anchor),
            digest("topology-registry:scope"),
            /*maximum_records*/ 32,
        )?;
        let bootstrap = PlasticityRuntimeBootstrapV1::new(
            /*capacity*/ 2,
            sources.artifacts.clone(),
            ledger,
            Box::new(resolver(&sources)),
            sources.owner_policy.clone(),
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        )?;
        let bootstrap = configure(bootstrap, root.path())?;
        let (handle, owner) = bootstrap.into_channel()?;
        let state = daemon.state().await;
        Ok(Self {
            owner,
            handle,
            state,
            parameter,
            topology,
            _daemon: daemon,
            root,
        })
    }
}

pub(super) async fn readiness_owner()
-> TestResult<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1, TempDir)> {
    let fixture = SchedulerFixture::new().await?;
    Ok((fixture.handle, fixture.owner, fixture.root))
}

#[tokio::test]
async fn both_pending_kinds_receive_alternating_dequeue_turns() -> TestResult {
    let mut fixture = SchedulerFixture::new().await?;
    let deadline = Instant::now() + Duration::from_secs(5);
    let mut parameter_receivers = Vec::new();
    let mut topology_receivers = Vec::new();
    for _ in 0..2 {
        let (response, receive) = oneshot::channel();
        parameter_receivers.push(receive);
        fixture
            .handle
            .parameter_sender
            .send(
                ParameterCommandV1 {
                    request: Box::new(fixture.parameter.clone()),
                    now: 50,
                    deadline_unix_seconds: 80,
                    deadline,
                    enqueued_at: Instant::now(),
                    _permits: fixture
                        .handle
                        .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
                        .await?,
                    response,
                }
                .into(),
            )
            .await
            .map_err(|_| std::io::Error::other("parameter queue closed"))?;
        let (response, receive) = oneshot::channel();
        topology_receivers.push(receive);
        fixture
            .handle
            .topology_sender
            .send(
                TopologyCommandV1 {
                    request: Box::new(fixture.topology.clone()),
                    now: 50,
                    deadline_unix_seconds: 80,
                    deadline,
                    enqueued_at: Instant::now(),
                    _permits: fixture
                        .handle
                        .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
                        .await?,
                    response,
                }
                .into(),
            )
            .await
            .map_err(|_| std::io::Error::other("topology queue closed"))?;
    }
    for _ in 0..2 {
        assert!(matches!(
            fixture.owner.next_command().await,
            Some(PlasticityRuntimeCommandV1::Parameter(_))
        ));
        assert!(matches!(
            fixture.owner.next_command().await,
            Some(PlasticityRuntimeCommandV1::Topology(_))
        ));
    }
    assert_eq!(
        fixture.handle.byte_budget.available_permits(),
        DEFAULT_INFLIGHT_BYTES
    );
    assert_eq!(
        fixture.handle.work_budget.available_permits(),
        DEFAULT_INFLIGHT_WORK_UNITS
    );
    Ok(())
}

#[tokio::test]
async fn deadline_and_cancellation_before_execution_do_not_append() -> TestResult {
    let fixture = SchedulerFixture::new().await?;
    let path = fixture.root.path().join("parameter-registry");
    let before = std::fs::metadata(&path)?.len();
    let deadline = Instant::now() + Duration::from_secs(5);
    let (response, receive) = oneshot::channel();
    let command = ParameterCommandV1 {
        request: Box::new(fixture.parameter.clone()),
        now: 50,
        deadline_unix_seconds: 80,
        deadline: Instant::now() - Duration::from_secs(1),
        enqueued_at: Instant::now(),
        _permits: fixture
            .handle
            .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
            .await?,
        response,
    };
    fixture
        .owner
        .execute_parameter(
            command,
            /*ready*/ true,
            Arc::clone(&fixture.state),
            RuntimeExecutionLifetimeV1 {
                cancellation: CancellationToken::new(),
                service_clock: RuntimeServiceClockV1::Fixture(Arc::new(|| Ok(50))),
                _process_writer_lock: None,
            },
        )
        .await;
    assert!(matches!(
        receive.await?,
        Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
    ));
    let (response, receive) = oneshot::channel();
    drop(receive);
    let command = ParameterCommandV1 {
        request: Box::new(fixture.parameter.clone()),
        now: 50,
        deadline_unix_seconds: 80,
        deadline,
        enqueued_at: Instant::now(),
        _permits: fixture
            .handle
            .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
            .await?,
        response,
    };
    fixture
        .owner
        .execute_parameter(
            command,
            /*ready*/ true,
            Arc::clone(&fixture.state),
            RuntimeExecutionLifetimeV1 {
                cancellation: CancellationToken::new(),
                service_clock: RuntimeServiceClockV1::Fixture(Arc::new(|| Ok(50))),
                _process_writer_lock: None,
            },
        )
        .await;
    assert_eq!(std::fs::metadata(&path)?.len(), before);
    let metrics = fixture.handle.metrics();
    assert_eq!(metrics.deadline_rejected, 1);
    assert_eq!(metrics.cancelled_before_start, 1);
    assert_eq!(metrics.completed, 0);
    assert_eq!(
        fixture.handle.byte_budget.available_permits(),
        DEFAULT_INFLIGHT_BYTES
    );
    assert_eq!(
        fixture.handle.work_budget.available_permits(),
        DEFAULT_INFLIGHT_WORK_UNITS
    );
    Ok(())
}

#[tokio::test]
async fn accounting_includes_profiles_generated_layers_and_coverage_gaps() -> TestResult {
    let fixture = SchedulerFixture::new().await?;
    let mut request = fixture.parameter;
    let (mut previous, _) = estimate_parameter_request(&request)?;
    request
        .generator_profile
        .norm_layers
        .push(request.generator_profile.norm_layers[0].clone());
    let (next, _) = estimate_parameter_request(&request)?;
    assert!(next > previous);
    previous = next;
    request
        .generated
        .norm_layers
        .push(request.generated.norm_layers[0].clone());
    let (next, _) = estimate_parameter_request(&request)?;
    assert!(next > previous);
    previous = next;
    request
        .generator_profile
        .mutation_policy
        .rules
        .push(request.generator_profile.mutation_policy.rules[0].clone());
    let (next, _) = estimate_parameter_request(&request)?;
    assert!(next > previous);
    previous = next;
    request.generator_profile.update_scales.push(FixedQ32::ONE);
    let (next, _) = estimate_parameter_request(&request)?;
    assert!(next > previous);
    previous = next;
    request
        .coverage
        .gaps
        .push(codex_hepta_plasticity::GeneratorCoverageGapV1 {
            parameter_id: id("parameter:additional"),
            reason: codex_hepta_plasticity::GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
            evidence_digest: digest("missing-owner"),
        });
    let (next, _) = estimate_parameter_request(&request)?;
    assert!(next > previous);
    Ok(())
}

#[tokio::test]
async fn owner_shutdown_before_execution_does_not_append_either_kind() -> TestResult {
    let fixture = SchedulerFixture::new().await?;
    let files = runtime_files(fixture.root.path());
    let before = [
        std::fs::metadata(&files.parameter_registry)?.len(),
        std::fs::metadata(&files.topology_registry)?.len(),
    ];
    let deadline = Instant::now() + Duration::from_secs(5);
    let lifetime = RuntimeExecutionLifetimeV1 {
        cancellation: CancellationToken::new(),
        service_clock: RuntimeServiceClockV1::Fixture(Arc::new(|| Ok(50))),
        _process_writer_lock: None,
    };
    lifetime.cancellation.cancel();
    let (response, receive) = oneshot::channel();
    fixture
        .owner
        .execute_parameter(
            ParameterCommandV1 {
                request: Box::new(fixture.parameter.clone()),
                now: 50,
                deadline_unix_seconds: 80,
                deadline,
                enqueued_at: Instant::now(),
                _permits: fixture
                    .handle
                    .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
                    .await?,
                response,
            },
            /*ready*/ true,
            Arc::clone(&fixture.state),
            lifetime.clone(),
        )
        .await;
    assert!(matches!(
        receive.await?,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    let (response, receive) = oneshot::channel();
    fixture
        .owner
        .execute_topology(
            TopologyCommandV1 {
                request: Box::new(fixture.topology.clone()),
                now: 50,
                deadline_unix_seconds: 80,
                deadline,
                enqueued_at: Instant::now(),
                _permits: fixture
                    .handle
                    .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
                    .await?,
                response,
            },
            /*ready*/ true,
            Arc::clone(&fixture.state),
            lifetime,
        )
        .await;
    assert!(matches!(
        receive.await?,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert_eq!(
        [
            std::fs::metadata(&files.parameter_registry)?.len(),
            std::fs::metadata(&files.topology_registry)?.len(),
        ],
        before
    );
    let metrics = fixture.handle.metrics();
    assert_eq!(metrics.cancelled_before_start, 2);
    assert_eq!(metrics.completed, 0);
    assert_eq!(
        fixture.handle.byte_budget.available_permits(),
        DEFAULT_INFLIGHT_BYTES
    );
    assert_eq!(
        fixture.handle.work_budget.available_permits(),
        DEFAULT_INFLIGHT_WORK_UNITS
    );
    Ok(())
}

#[tokio::test]
async fn last_reserved_sends_drain_both_closed_queues_before_termination() -> TestResult {
    let mut fixture = SchedulerFixture::new().await?;
    fixture.owner.prefer_parameter = false;
    let deadline = Instant::now() + Duration::from_secs(5);
    let parameter_permit = fixture
        .handle
        .parameter_sender
        .clone()
        .reserve_owned()
        .await?;
    let topology_permit = fixture
        .handle
        .topology_sender
        .clone()
        .reserve_owned()
        .await?;
    let (parameter_response, _parameter_receive) = oneshot::channel();
    let parameter = ParameterCommandV1 {
        request: Box::new(fixture.parameter.clone()),
        now: 50,
        deadline_unix_seconds: 80,
        deadline,
        enqueued_at: Instant::now(),
        _permits: fixture
            .handle
            .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
            .await?,
        response: parameter_response,
    };
    let (topology_response, _topology_receive) = oneshot::channel();
    let topology = TopologyCommandV1 {
        request: Box::new(fixture.topology.clone()),
        now: 50,
        deadline_unix_seconds: 80,
        deadline,
        enqueued_at: Instant::now(),
        _permits: fixture
            .handle
            .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
            .await?,
        response: topology_response,
    };
    let byte_budget = Arc::clone(&fixture.handle.byte_budget);
    let work_budget = Arc::clone(&fixture.handle.work_budget);
    drop(fixture.handle);
    fixture.owner.parameter_receiver.close();
    fixture.owner.topology_receiver.close();

    // Closing admission does not revoke already acquired send permits. Poll
    // the real consumer through Empty before the final permitted sends.
    let mut next = Box::pin(fixture.owner.next_command());
    assert!(
        std::future::poll_fn(|cx| std::task::Poll::Ready(
            std::future::Future::poll(next.as_mut(), cx).is_pending()
        ))
        .await
    );
    drop(parameter_permit.send(parameter.into()));
    drop(topology_permit.send(topology.into()));
    let first = tokio::time::timeout(Duration::from_secs(5), next)
        .await?
        .ok_or_else(|| std::io::Error::other("first final command was lost"))?;
    let second = tokio::time::timeout(Duration::from_secs(5), fixture.owner.next_command())
        .await?
        .ok_or_else(|| std::io::Error::other("second final command was lost"))?;
    let mut kinds = Vec::new();
    for command in [first, second] {
        match command {
            PlasticityRuntimeCommandV1::Parameter(command) => {
                assert_eq!(command.request.proposal_id, fixture.parameter.proposal_id);
                kinds.push("parameter");
            }
            PlasticityRuntimeCommandV1::Topology(command) => {
                assert_eq!(command.request.proposal_id, fixture.topology.proposal_id);
                kinds.push("topology");
            }
            PlasticityRuntimeCommandV1::SelfIterationParameter(_)
            | PlasticityRuntimeCommandV1::SelfIterationTopology(_) => {
                return Err(std::io::Error::other("unexpected self-iteration command").into());
            }
        }
    }
    kinds.sort_unstable();
    assert_eq!(kinds, vec!["parameter", "topology"]);
    assert!(
        tokio::time::timeout(Duration::from_secs(5), fixture.owner.next_command())
            .await?
            .is_none()
    );
    assert_eq!(byte_budget.available_permits(), DEFAULT_INFLIGHT_BYTES);
    assert_eq!(work_budget.available_permits(), DEFAULT_INFLIGHT_WORK_UNITS);
    Ok(())
}

#[tokio::test]
async fn last_reserved_parameter_send_does_not_wait_for_other_queue_to_close() -> TestResult {
    let mut fixture = SchedulerFixture::new().await?;
    let deadline = Instant::now() + Duration::from_secs(5);
    let parameter_permit = fixture
        .handle
        .parameter_sender
        .clone()
        .reserve_owned()
        .await?;
    let topology_sender = fixture.handle.topology_sender.clone();
    let (response, _receive) = oneshot::channel();
    let parameter = ParameterCommandV1 {
        request: Box::new(fixture.parameter.clone()),
        now: 50,
        deadline_unix_seconds: 80,
        deadline,
        enqueued_at: Instant::now(),
        _permits: fixture
            .handle
            .acquire_budgets(/*bytes*/ 1, /*work*/ 1, deadline)
            .await?,
        response,
    };
    drop(fixture.handle);
    fixture.owner.parameter_receiver.close();
    let mut next = Box::pin(fixture.owner.next_command());
    assert!(
        std::future::poll_fn(|cx| std::task::Poll::Ready(
            std::future::Future::poll(next.as_mut(), cx).is_pending()
        ))
        .await
    );
    drop(parameter_permit.send(parameter.into()));
    let command = tokio::time::timeout(Duration::from_secs(5), next).await?;
    let Some(PlasticityRuntimeCommandV1::Parameter(command)) = command else {
        return Err(std::io::Error::other("last parameter command was not drained").into());
    };
    assert_eq!(command.request.proposal_id, fixture.parameter.proposal_id);
    drop(command);
    drop(topology_sender);
    assert!(
        tokio::time::timeout(Duration::from_secs(5), fixture.owner.next_command())
            .await?
            .is_none()
    );
    Ok(())
}

#[path = "plasticity_runtime_clock_tests.rs"]
mod clock_tests;

#[path = "plasticity_runtime_iteration_tests.rs"]
mod iteration_tests;
