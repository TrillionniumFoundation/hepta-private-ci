use super::*;

use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_intelligence::TopologyPlasticityProductErrorV1;
use codex_hepta_learning_ledger::SignedEvidenceError;

use crate::AgentdError;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdTopologyHostErrorV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::plasticity_runtime::PlasticityRuntimeCallErrorV1;
use crate::plasticity_runtime::PlasticityRuntimeHandleV1;
use crate::plasticity_runtime::PlasticityRuntimeOwnerV1;
use crate::plasticity_runtime::RuntimeExecutionLifetimeV1;
use crate::plasticity_runtime::RuntimeServiceClockV1;
use crate::plasticity_runtime::TopologyCommandV1;
use crate::plasticity_runtime::TopologyQueueCommandV1;
use crate::plasticity_runtime::deadline_instant;
use crate::plasticity_runtime::estimate_topology_request;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

struct ClockFixture {
    owner: PlasticityRuntimeOwnerV1,
    files: [File; 4],
    state: Arc<AgentdState>,
    handle: PlasticityRuntimeHandleV1,
    parameter: ParameterPlasticityProductRequestV1,
    topology: TopologyPlasticityProductRequestV1,
    clock: Box<dyn FnMut() -> Result<u64, AgentdError> + Send>,
    _runtime_root: TempDir,
    _daemon: AgentdFixture,
}

fn clock_fixture(clock: fn() -> Result<u64, AgentdError>) -> ClockFixture {
    let daemon = AgentdFixture::new();
    let runtime_root = tempfile::tempdir().expect("runtime root");
    let files = runtime_files(runtime_root.path());
    let mut ledger =
        DurableLedger::create(new_file(&files.ledger), digest("ledger:clock-binding"), 32)
            .expect("ledger create");
    ledger
        .append_qualification(
            Digest32::ZERO,
            ledger_decision(digest("plasticity-clock-objective")),
        )
        .expect("ledger append");
    let sources = build_owner_sources(
        runtime_root.path(),
        &ledger,
        digest("plasticity-clock-objective"),
        digest("plasticity-clock-selected"),
    );
    let signing = SigningFixture::new();
    let verifier = signing.verifier(sources.objective_digest);
    let parameter = signed_request(&sources, &ledger, &signing, &verifier);
    let topology = signed_topology_request(&sources, &ledger, &signing, &verifier);
    let parameter_registry_file = new_file(&files.parameter_registry);
    let parameter_anchor_file = new_file(&files.parameter_anchor);
    let topology_registry_file = new_file(&files.topology_registry);
    let topology_anchor_file = new_file(&files.topology_anchor);
    // Retain the same open-file descriptions before locking. Independent
    // pathname reads cannot inspect Windows range-locked owner files.
    let retained_files = [
        parameter_registry_file
            .try_clone()
            .expect("parameter registry reader"),
        parameter_anchor_file
            .try_clone()
            .expect("parameter anchor reader"),
        topology_registry_file
            .try_clone()
            .expect("topology registry reader"),
        topology_anchor_file
            .try_clone()
            .expect("topology anchor reader"),
    ];
    let (parameter_writer, parameter_anchor_store) = bootstrap_agentd_plasticity_writer_v1(
        parameter_registry_file,
        parameter_anchor_file,
        digest("parameter-clock-scope"),
        32,
    )
    .expect("parameter writer");
    let (topology_writer, topology_anchor_store) = bootstrap_agentd_topology_writer_v1(
        topology_registry_file,
        topology_anchor_file,
        digest("topology-clock-scope"),
        32,
    )
    .expect("topology writer");
    let bootstrap = PlasticityRuntimeBootstrapV1::new(
        8,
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
    .expect("runtime bootstrap")
    .with_runtime_limits(crate::PlasticityRuntimeLimitsV1 {
        queue_capacity_per_kind: 8,
        // The original expiry cases reach owner time 91. Give only this
        // qualification fixture an explicit later logical queue deadline;
        // the actual test watchdog and all original signed windows are unchanged.
        default_queue_deadline_seconds: 120,
        ..crate::PlasticityRuntimeLimitsV1::default()
    })
    .expect("explicit original expiry qualification limits");
    let state = daemon.unattached_state();
    let (handle, owner) = bootstrap.into_channel().expect("compose owner");
    state
        .attach_plasticity_runtime(handle.clone())
        .expect("attach owner");
    ClockFixture {
        _daemon: daemon,
        _runtime_root: runtime_root,
        state,
        handle,
        owner,
        files: retained_files,
        parameter,
        topology,
        clock: Box::new(clock),
    }
}

fn persistent_bytes(files: &[File; 4]) -> Vec<Vec<u8>> {
    files
        .iter()
        .map(|file| {
            let mut reader = file.try_clone().expect("retained owner reader");
            let position = reader.stream_position().expect("owner cursor");
            reader.seek(SeekFrom::Start(0)).expect("rewind owner");
            let mut bytes = Vec::new();
            reader.read_to_end(&mut bytes).expect("read durable state");
            reader
                .seek(SeekFrom::Start(position))
                .expect("restore owner cursor");
            bytes
        })
        .collect()
}

fn spawn_clock_owner(
    state: Arc<AgentdState>,
    mut owner: PlasticityRuntimeOwnerV1,
    cancellation: CancellationToken,
    clock: Box<dyn FnMut() -> Result<u64, AgentdError> + Send>,
) -> tokio::task::JoinHandle<Result<(), AgentdError>> {
    let clock = Mutex::new(clock);
    let service_clock = RuntimeServiceClockV1::Fixture(Arc::new(move || {
        let mut clock = clock
            .lock()
            .map_err(|_| AgentdError::Protocol("fixture host clock mutex poisoned".to_string()))?;
        clock()
    }));
    tokio::spawn(async move {
        owner
            .run_commands(
                state,
                RuntimeExecutionLifetimeV1 {
                    cancellation,
                    service_clock,
                    _process_writer_lock: None,
                },
            )
            .await
    })
}

fn advancing_clock(
    initial: u64,
    final_now: u64,
) -> Box<dyn FnMut() -> Result<u64, AgentdError> + Send> {
    let mut first = Some(initial);
    Box::new(move || Ok(first.take().unwrap_or(final_now)))
}

#[tokio::test]
async fn parameter_owner_receipt_that_expires_during_preparation_cannot_be_appended() {
    let mut fixture = clock_fixture(|| Ok(50));
    fixture.clock = advancing_clock(/*initial*/ 50, /*final_now*/ 61);
    let before = persistent_bytes(&fixture.files);
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    assert!(matches!(
        fixture
            .state
            .submit_parameter_plasticity_v1(fixture.parameter, 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Parameter(
            AgentdPlasticityHostErrorV1::Product(ParameterPlasticityProductErrorV1::Binding(
                "owner evidence expired before append"
            ))
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[tokio::test]
async fn parameter_signature_that_expires_during_preparation_cannot_be_appended() {
    let mut fixture = clock_fixture(|| Ok(50));
    fixture.clock = advancing_clock(/*initial*/ 50, /*final_now*/ 51);
    fixture.parameter.generator_attestation.expires_at = 50;
    fixture.parameter.generator_attestation.signature = SigningFixture::new().keys[0]
        .sign(&fixture.parameter.generator_attestation.signing_bytes())
        .to_bytes();
    let before = persistent_bytes(&fixture.files);
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    assert!(matches!(
        fixture
            .state
            .submit_parameter_plasticity_v1(fixture.parameter, 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Parameter(
            AgentdPlasticityHostErrorV1::Product(ParameterPlasticityProductErrorV1::Evaluation(
                codex_hepta_intelligence_eval::SignedEvaluationError::Evidence(
                    SignedEvidenceError::ValidityWindow
                )
            ))
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[tokio::test]
async fn topology_signature_that_expires_during_preparation_cannot_be_appended() {
    let mut fixture = clock_fixture(|| Ok(50));
    fixture.clock = advancing_clock(/*initial*/ 50, /*final_now*/ 91);
    let before = persistent_bytes(&fixture.files);
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    assert!(matches!(
        fixture
            .state
            .submit_topology_plasticity_v1(fixture.topology, 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Topology(
            AgentdTopologyHostErrorV1::Product(
                TopologyPlasticityProductErrorV1::EvaluatorEvidence(
                    SignedEvidenceError::ValidityWindow
                )
            )
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[tokio::test]
async fn final_clock_failure_or_regression_rejects_without_durable_effects() {
    for final_now in [Some(49), None] {
        let mut fixture = clock_fixture(|| Ok(50));
        let mut initial = Some(50);
        fixture.clock = Box::new(move || {
            initial
                .take()
                .or(final_now)
                .ok_or_else(|| AgentdError::Protocol("clock unavailable".to_string()))
        });
        let before = persistent_bytes(&fixture.files);
        let cancellation = CancellationToken::new();
        let owner_task = spawn_clock_owner(
            Arc::clone(&fixture.state),
            fixture.owner,
            cancellation.clone(),
            fixture.clock,
        );
        assert!(matches!(
            fixture
                .state
                .submit_parameter_plasticity_v1(fixture.parameter, 50)
                .await,
            Err(PlasticityRuntimeCallErrorV1::Parameter(
                AgentdPlasticityHostErrorV1::Product(ParameterPlasticityProductErrorV1::Binding(
                    "final verification clock regressed" | "host clock unavailable"
                ))
            ))
        ));
        cancellation.cancel();
        owner_task
            .await
            .expect("owner join")
            .expect("owner shutdown");
        assert_eq!(persistent_bytes(&fixture.files), before);
    }
}

#[tokio::test]
async fn queued_parameter_uses_processing_time_for_owner_receipt_expiry() {
    let fixture = clock_fixture(|| Ok(61));
    let before = persistent_bytes(&fixture.files);
    // The caller supplies a formerly valid time. The owner's later time must
    // reject owner receipts whose validity ended at 60.
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    let result = fixture
        .state
        .submit_parameter_plasticity_v1(fixture.parameter, 50)
        .await;
    assert!(matches!(
        result,
        Err(PlasticityRuntimeCallErrorV1::Parameter(
            AgentdPlasticityHostErrorV1::OwnerEvidence(PlasticityOwnerEvidenceErrorV1::Stale)
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[tokio::test]
async fn caller_time_cannot_revalidate_expired_parameter_signature() {
    let mut fixture = clock_fixture(|| Ok(50));
    // Owner receipts remain valid until 60. Shorten and re-sign just the
    // Generator attestation, so rejection must come from signature validity.
    fixture.parameter.generator_attestation.expires_at = 49;
    fixture.parameter.generator_attestation.signature = SigningFixture::new().keys[0]
        .sign(&fixture.parameter.generator_attestation.signing_bytes())
        .to_bytes();
    let before = persistent_bytes(&fixture.files);
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    assert!(matches!(
        fixture
            .state
            .submit_parameter_plasticity_v1(fixture.parameter, 45)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Parameter(
            AgentdPlasticityHostErrorV1::Product(
                ParameterPlasticityProductErrorV1::GeneratorEvidence(
                    SignedEvidenceError::ValidityWindow
                )
            )
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[tokio::test]
async fn topology_evidence_that_expires_in_queue_cannot_be_appended() {
    let fixture = clock_fixture(|| Ok(91));
    let before = persistent_bytes(&fixture.files);
    let (response, receive) = tokio::sync::oneshot::channel();
    // Put the signed request into the queue before starting the owner. The
    // final host time is beyond the signed evidence expiry at 90.
    let deadline = deadline_instant(/*now*/ 50, /*deadline_unix_seconds*/ 120)
        .expect("original expiry queue deadline");
    let (bytes, work) =
        estimate_topology_request(&fixture.topology).expect("actual request charges");
    let permits = fixture
        .handle
        .acquire_budgets(bytes, work, deadline)
        .await
        .expect("actual owner reservation");
    fixture
        .handle
        .topology_sender
        .send(TopologyQueueCommandV1::Product(TopologyCommandV1 {
            request: Box::new(fixture.topology),
            now: 50,
            deadline_unix_seconds: 120,
            deadline,
            enqueued_at: tokio::time::Instant::now(),
            _permits: permits,
            response,
        }))
        .await
        .expect("queue topology");
    assert_eq!(fixture.owner.topology_receiver.len(), 1);
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    assert!(matches!(
        receive.await.expect("topology response"),
        Err(PlasticityRuntimeCallErrorV1::Topology(
            AgentdTopologyHostErrorV1::Product(
                TopologyPlasticityProductErrorV1::GeneratorEvidence(
                    SignedEvidenceError::ValidityWindow
                )
            )
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[tokio::test]
async fn unavailable_host_clock_rejects_both_proposal_kinds_without_durable_effects() {
    let fixture = clock_fixture(|| Err(AgentdError::Protocol("clock unavailable".to_string())));
    let before = persistent_bytes(&fixture.files);
    let cancellation = CancellationToken::new();
    let owner_task = spawn_clock_owner(
        Arc::clone(&fixture.state),
        fixture.owner,
        cancellation.clone(),
        fixture.clock,
    );
    assert!(matches!(
        fixture
            .state
            .submit_parameter_plasticity_v1(fixture.parameter, 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Lifecycle(
            AgentdError::Protocol(_)
        ))
    ));
    assert!(matches!(
        fixture
            .state
            .submit_topology_plasticity_v1(fixture.topology, 50)
            .await,
        Err(PlasticityRuntimeCallErrorV1::Lifecycle(
            AgentdError::Protocol(_)
        ))
    ));
    cancellation.cancel();
    owner_task
        .await
        .expect("owner join")
        .expect("owner shutdown");
    assert_eq!(persistent_bytes(&fixture.files), before);
}

#[path = "plasticity_runtime_admission_tests.rs"]
mod admission_tests;
