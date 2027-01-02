use super::*;
use crate::AgentdError;
use crate::PlasticityRuntimeCallErrorV1;
use crate::plasticity_runtime::compose_plasticity_runtime_v1;
use crate::plasticity_runtime::spawn_plasticity_runtime_v1;

struct SubmissionFixture {
    bootstrap: PlasticityRuntimeBootstrapV1,
    parameter: ParameterPlasticityProductRequestV1,
    topology: TopologyPlasticityProductRequestV1,
    _root: TempDir,
}

impl SubmissionFixture {
    fn new() -> Self {
        let root = tempfile::tempdir().expect("runtime root");
        let files = runtime_files(root.path());
        let mut ledger = DurableLedger::create(
            new_file(&files.ledger),
            digest("ledger:binding"),
            /*max_records*/ 32,
        )
        .expect("ledger create");
        ledger
            .append_qualification(
                Digest32::ZERO,
                ledger_decision(digest("plasticity-objective")),
            )
            .expect("ledger append");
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
        )
        .expect("parameter writer");
        let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
            new_file(&files.topology_registry),
            new_file(&files.topology_anchor),
            digest("topology-registry:scope"),
            /*maximum_records*/ 32,
        )
        .expect("topology writer");
        let bootstrap = PlasticityRuntimeBootstrapV1::new(
            /*capacity*/ 8,
            sources.artifacts.clone(),
            ledger,
            Box::new(resolver(&sources)),
            sources.owner_policy.clone(),
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        )
        .expect("bootstrap");
        Self {
            bootstrap,
            parameter,
            topology,
            _root: root,
        }
    }
}

#[tokio::test]
async fn public_submission_client_is_closed_before_binding_and_after_bootstrap_drop() {
    let fixture = SubmissionFixture::new();
    let (bootstrap, client) = fixture
        .bootstrap
        .with_submission_client()
        .expect("submission capability");
    let cloned = client.clone();
    assert!(matches!(
        client
            .submit_parameter(fixture.parameter.clone(), /*now*/ 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        cloned
            .submit_topology(fixture.topology.clone(), /*now*/ 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        bootstrap.with_submission_client(),
        Err(AgentdError::Invalid(_))
    ));
    assert!(matches!(
        client.submit_parameter(fixture.parameter, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        cloned.submit_topology(fixture.topology, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
}

#[tokio::test]
async fn public_submission_client_uses_both_owner_channels_and_rejects_rebinding() {
    let daemon = AgentdFixture::new();
    let other_daemon = AgentdFixture::new();
    let fixture = SubmissionFixture::new();
    let (bootstrap, client) = fixture
        .bootstrap
        .with_submission_client()
        .expect("submission capability");
    let state = daemon.state().await;
    let owner = compose_plasticity_runtime_v1(&state, Some(bootstrap))
        .expect("composition")
        .expect("owner");
    let binding = owner.submission.as_ref().expect("submission binding");
    assert!(binding.bind(&state).is_err());
    let other_state = other_daemon.state().await;
    assert!(binding.bind(&other_state).is_err());
    let cancellation = CancellationToken::new();
    let task = spawn_plasticity_runtime_v1(Arc::clone(&state), Some(owner), cancellation.clone());
    let parameter = client
        .submit_parameter(fixture.parameter, /*now*/ 50)
        .await
        .expect("parameter proposal through public client");
    assert_eq!(
        parameter.disposition,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate
    );
    assert_eq!(parameter.registry.sequence, 1);
    assert_eq!(parameter.registry.disposition, AppendDisposition::Inserted);
    let topology = client
        .clone()
        .submit_topology(fixture.topology, /*now*/ 50)
        .await
        .expect("topology proposal through public client");
    assert_eq!(topology.durable.sequence, 1);
    assert_eq!(topology.durable.disposition, AppendDisposition::Inserted);
    cancellation.cancel();
    task.await.expect("join").expect("owner shutdown");
}

#[tokio::test]
async fn public_submission_client_closes_when_unstarted_owner_is_dropped() {
    let daemon = AgentdFixture::new();
    let fixture = SubmissionFixture::new();
    let (bootstrap, client) = fixture
        .bootstrap
        .with_submission_client()
        .expect("submission capability");
    let state = daemon.state().await;
    let weak_state = Arc::downgrade(&state);
    let owner = compose_plasticity_runtime_v1(&state, Some(bootstrap)).expect("composition");
    drop(owner);
    assert!(matches!(
        client.submit_parameter(fixture.parameter, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        client.submit_topology(fixture.topology, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    drop(state);
    assert!(weak_state.upgrade().is_none());
}

#[tokio::test]
async fn public_submission_client_closes_after_owner_shutdown_with_state_still_live() {
    let daemon = AgentdFixture::new();
    let fixture = SubmissionFixture::new();
    let (bootstrap, client) = fixture
        .bootstrap
        .with_submission_client()
        .expect("submission capability");
    let state = daemon.state().await;
    let owner = compose_plasticity_runtime_v1(&state, Some(bootstrap)).expect("composition");
    let cancellation = CancellationToken::new();
    let task = spawn_plasticity_runtime_v1(Arc::clone(&state), owner, cancellation.clone());
    cancellation.cancel();
    task.await.expect("join").expect("owner shutdown");
    assert!(matches!(
        client.submit_parameter(fixture.parameter, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        client.submit_topology(fixture.topology, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(
        state
            .plasticity_admission_ready()
            .expect("State remains live")
    );
}

#[tokio::test]
async fn public_submission_client_is_closed_when_state_expires_before_owner_drop() {
    let daemon = AgentdFixture::new();
    let fixture = SubmissionFixture::new();
    let (bootstrap, client) = fixture
        .bootstrap
        .with_submission_client()
        .expect("submission capability");
    let state = daemon.state().await;
    let weak_state = Arc::downgrade(&state);
    let owner = compose_plasticity_runtime_v1(&state, Some(bootstrap))
        .expect("composition")
        .expect("owner");
    drop(state);
    assert!(weak_state.upgrade().is_none());
    assert!(matches!(
        client.submit_parameter(fixture.parameter, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        client.submit_topology(fixture.topology, /*now*/ 50).await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    drop(owner);
}

#[tokio::test]
async fn public_submission_client_closes_queued_and_backpressured_calls_on_owner_drop() {
    let daemon = AgentdFixture::new();
    let mut fixture = SubmissionFixture::new();
    fixture.bootstrap.limits.queue_capacity_per_kind = 1;
    let (bootstrap, client) = fixture
        .bootstrap
        .with_submission_client()
        .expect("submission capability");
    let state = daemon.state().await;
    let owner = compose_plasticity_runtime_v1(&state, Some(bootstrap))
        .expect("composition")
        .expect("owner");
    let other_client = client.clone();
    let waiting_parameter = fixture.parameter.clone();
    let waiting_topology = fixture.topology.clone();
    let mut parameter = std::pin::pin!(client.submit_parameter(fixture.parameter, /*now*/ 50));
    let mut topology = std::pin::pin!(other_client.submit_topology(fixture.topology, /*now*/ 50));
    let mut backpressured_parameter =
        std::pin::pin!(client.submit_parameter(waiting_parameter, /*now*/ 50));
    let mut backpressured_topology =
        std::pin::pin!(other_client.submit_topology(waiting_topology, /*now*/ 50));
    std::future::poll_fn(|context| {
        assert!(std::future::Future::poll(parameter.as_mut(), context).is_pending());
        assert!(std::future::Future::poll(topology.as_mut(), context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
    assert_eq!(owner.parameter_receiver.len(), 1);
    assert_eq!(owner.topology_receiver.len(), 1);
    // Each kind has its own bounded queue. Keep one request queued in each
    // channel, then exercise a second pending submission on both channels.
    std::future::poll_fn(|context| {
        assert!(std::future::Future::poll(backpressured_parameter.as_mut(), context).is_pending());
        assert!(std::future::Future::poll(backpressured_topology.as_mut(), context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
    assert_eq!(owner.parameter_receiver.len(), 1);
    assert_eq!(owner.topology_receiver.len(), 1);
    drop(owner);
    assert!(matches!(
        parameter.await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        topology.await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        backpressured_parameter.await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
    assert!(matches!(
        backpressured_topology.await,
        Err(PlasticityRuntimeCallErrorV1::Closed)
    ));
}
