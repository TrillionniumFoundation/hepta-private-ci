//! Current admission time through the real queue, journals and anchors.
//! Independent signers/source selection remain explicit existing fixtures.

use super::*;
use crate::AgentdError;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdTopologyHostErrorV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityRuntimeCallErrorV1 as CallError;
use crate::plasticity_runtime::PlasticityRuntimeOwnerV1;
use codex_hepta_intelligence::TopologyPlasticityProductErrorV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use std::future::Future;
use std::future::poll_fn;
use std::pin::Pin;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::task::Poll;
use std::time::Duration;

const RESPONSE_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 5);
const MAX_RECORDS: usize = 32;
const QUEUE_CAPACITY: usize = 4;

struct ClockFixture {
    daemon: AgentdFixture,
    _root: TempDir,
    files: RuntimeFiles,
    state: Arc<AgentdState>,
    owner: Option<PlasticityRuntimeOwnerV1>,
    parameter: ParameterPlasticityProductRequestV1,
    topology: TopologyPlasticityProductRequestV1,
    ndu: Arc<RwLock<NduProjectionJournalV1>>,
}

impl ClockFixture {
    async fn new() -> Self {
        let daemon = AgentdFixture::new();
        let root = tempfile::tempdir().expect("clock fixture root");
        let files = runtime_files(root.path());
        let mut ledger = DurableLedger::create(
            new_file(&files.ledger),
            digest("clock-fixture:ledger"),
            MAX_RECORDS,
        )
        .expect("ledger");
        ledger
            .append_qualification(
                Digest32::ZERO,
                ledger_decision(digest("clock-fixture:objective")),
            )
            .expect("original source event");
        let sources = build_owner_sources(
            root.path(),
            &ledger,
            digest("clock-fixture:objective"),
            digest("clock-fixture:selected-artifact"),
        );
        let signing = SigningFixture::new();
        let verifier = signing.verifier(sources.objective_digest);
        let parameter = signed_request(&sources, &ledger, &signing, &verifier);
        let topology = signed_topology_request(&sources, &ledger, &signing, &verifier);
        let (parameter_writer, parameter_anchor) = bootstrap_agentd_plasticity_writer_v1(
            new_file(&files.parameter_registry),
            new_file(&files.parameter_anchor),
            digest("clock-fixture:parameter-scope"),
            MAX_RECORDS,
        )
        .expect("parameter owner");
        let (topology_writer, topology_anchor) = bootstrap_agentd_topology_writer_v1(
            new_file(&files.topology_registry),
            new_file(&files.topology_anchor),
            digest("clock-fixture:topology-scope"),
            MAX_RECORDS,
        )
        .expect("topology owner");
        let bootstrap = PlasticityRuntimeBootstrapV1::new(
            QUEUE_CAPACITY,
            sources.artifacts.clone(),
            ledger,
            Box::new(resolver(&sources)),
            sources.owner_policy.clone(),
            verifier,
            parameter_writer,
            parameter_anchor,
            topology_writer,
            topology_anchor,
        )
        .expect("bootstrap");
        let state = daemon.state().await;
        let owner =
            crate::plasticity_runtime::compose_plasticity_runtime_v1(&state, Some(bootstrap))
                .expect("compose same real owner");
        Self {
            daemon,
            _root: root,
            files,
            state,
            owner,
            parameter,
            topology,
            ndu: Arc::clone(&sources.ndu),
        }
    }

    fn bytes(&self) -> [Vec<u8>; 5] {
        [
            &self.files.ledger,
            &self.files.parameter_registry,
            &self.files.parameter_anchor,
            &self.files.topology_registry,
            &self.files.topology_anchor,
        ]
        .map(|path| fs::read(path).expect("actual owner bytes"))
    }

    fn start_with_clock(
        &mut self,
        clock: impl FnMut() -> Result<u64, AgentdError> + Send + 'static,
    ) -> RunningOwner {
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(
            self.owner
                .take()
                .expect("one original owner")
                .run_with_clock(Arc::clone(&self.state), cancellation.clone(), clock),
        );
        RunningOwner {
            cancellation,
            task: Some(task),
        }
    }

    fn start_native(&mut self) -> RunningOwner {
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(
            self.owner
                .take()
                .expect("one original owner")
                .run(Arc::clone(&self.state), cancellation.clone()),
        );
        RunningOwner {
            cancellation,
            task: Some(task),
        }
    }
}

struct RunningOwner {
    cancellation: CancellationToken,
    task: Option<tokio::task::JoinHandle<Result<(), AgentdError>>>,
}

impl RunningOwner {
    async fn stop(mut self) {
        self.cancellation.cancel();
        self.task
            .take()
            .expect("owner task")
            .await
            .expect("join owner")
            .expect("owner shutdown");
    }
}

impl Drop for RunningOwner {
    fn drop(&mut self) {
        self.cancellation.cancel();
        if let Some(task) = &self.task {
            task.abort();
        }
    }
}

async fn enqueue_before_owner_runs<F: Future>(mut future: Pin<&mut F>) {
    let polled = poll_fn(|context| Poll::Ready(future.as_mut().poll(context))).await;
    assert!(polled.is_pending(), "real queued call must await its owner");
}

fn original_attestation_digest(evidence: &SignedLearningEvidenceV1) -> Digest32 {
    let mut bytes = evidence.signing_bytes();
    bytes.extend_from_slice(&evidence.signature);
    Digest32::of_bytes(&bytes)
}

#[tokio::test]
async fn queued_plasticity_uses_fresh_time_for_each_parameter_and_topology_call() {
    let mut fixture = ClockFixture::new().await;
    let state = Arc::clone(&fixture.state);
    let mut parameter = std::pin::pin!(
        state.submit_parameter_plasticity_v1(fixture.parameter.clone(), /*now*/ 50,)
    );
    let mut topology =
        std::pin::pin!(state.submit_topology_plasticity_v1(fixture.topology.clone(), /*now*/ 50,));
    enqueue_before_owner_runs(parameter.as_mut()).await;
    enqueue_before_owner_runs(topology.as_mut()).await;
    let before = fixture.bytes();
    let samples = Arc::new(AtomicUsize::new(/*v*/ 0));
    let observed = Arc::clone(&samples);
    // Parameter owner receipts expire at 60; topology evidence at 90.
    // These are two real dequeues, not event-time edits or clock fallbacks.
    let mut times = [61, 91].into_iter();
    let owner = fixture.start_with_clock(move || {
        observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(times.next().expect("one fresh sample per dequeue"))
    });
    let parameter = tokio::time::timeout(RESPONSE_TIMEOUT, parameter)
        .await
        .expect("parameter response");
    assert!(
        matches!(
            &parameter,
            Err(CallError::Parameter(
                AgentdPlasticityHostErrorV1::OwnerEvidence(PlasticityOwnerEvidenceErrorV1::Stale)
            ))
        ),
        "unexpected result: {parameter:?}"
    );
    let topology = tokio::time::timeout(RESPONSE_TIMEOUT, topology)
        .await
        .expect("topology response");
    assert!(
        matches!(
            &topology,
            Err(CallError::Topology(AgentdTopologyHostErrorV1::Product(
                TopologyPlasticityProductErrorV1::GeneratorEvidence(
                    SignedEvidenceError::ValidityWindow
                )
            )))
        ),
        "unexpected result: {topology:?}"
    );
    assert_eq!(samples.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.bytes(), before);
    owner.stop().await;
}

#[tokio::test]
async fn plasticity_clock_failure_replies_without_changing_any_owner_file() {
    let mut fixture = ClockFixture::new().await;
    let state = Arc::clone(&fixture.state);
    let before = fixture.bytes();
    let samples = Arc::new(AtomicUsize::new(/*v*/ 0));
    let observed = Arc::clone(&samples);
    let owner = fixture.start_with_clock(move || {
        observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Err(AgentdError::Invalid("test clock unavailable".into()))
    });
    let parameter = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_parameter_plasticity_v1(fixture.parameter.clone(), /*now*/ 50),
    )
    .await
    .expect("parameter response");
    assert!(matches!(parameter, Err(CallError::Unavailable)));
    assert_eq!(fixture.bytes(), before);
    let topology = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_topology_plasticity_v1(fixture.topology.clone(), /*now*/ 50),
    )
    .await
    .expect("topology response");
    assert!(matches!(topology, Err(CallError::Unavailable)));
    assert_eq!(samples.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.bytes(), before);
    owner.stop().await;
}

#[tokio::test]
async fn current_plasticity_keeps_original_signed_times_and_ignores_legacy_now() {
    let mut fixture = ClockFixture::new().await;
    let state = Arc::clone(&fixture.state);
    let parameter_digests = [
        original_attestation_digest(&fixture.parameter.generator_attestation),
        original_attestation_digest(&fixture.parameter.admission_attestation),
        original_attestation_digest(&fixture.parameter.coverage_attestation),
    ];
    let topology_digests = [
        original_attestation_digest(&fixture.topology.generator_attestation),
        original_attestation_digest(&fixture.topology.observer_attestation),
        original_attestation_digest(&fixture.topology.evaluator_attestation),
    ];
    assert_eq!(fixture.parameter.generator_attestation.issued_at, 20);
    assert_eq!(fixture.parameter.generator_attestation.expires_at, 90);
    let original_ledger = fixture.bytes()[0].clone();
    let owner = fixture.start_with_clock(|| Ok(55));
    let parameter = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_parameter_plasticity_v1(fixture.parameter.clone(), /*now*/ 0),
    )
    .await
    .expect("parameter response")
    .expect("current parameter admission");
    assert_eq!(
        parameter.proposal.window,
        fixture.parameter.admission.window
    );
    assert_eq!(
        parameter.proposal.dataset_digest,
        fixture.parameter.admission.dataset_digest
    );
    assert_eq!(
        [
            parameter.generator_authentication_digest,
            parameter.admission_authentication_digest,
            parameter.coverage_authentication_digest,
        ],
        parameter_digests
    );
    let topology = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_topology_plasticity_v1(fixture.topology.clone(), u64::MAX),
    )
    .await
    .expect("topology response")
    .expect("current topology admission");
    assert_eq!(topology.governed.proposal.window, fixture.topology.window);
    assert_eq!(
        [
            topology.generator_authentication_digest,
            topology.observer_authentication_digest,
            topology.evaluator_authentication_digest,
        ],
        topology_digests
    );
    assert_eq!(fixture.bytes()[0], original_ledger);
    owner.stop().await;
}

#[tokio::test]
async fn native_plasticity_clock_rejects_original_expired_evidence_without_writes() {
    let mut fixture = ClockFixture::new().await;
    assert!(crate::authbus_ingress::now_ms().expect("native clock") > 100);
    let state = Arc::clone(&fixture.state);
    let before = fixture.bytes();
    let owner = fixture.start_native();
    let parameter = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_parameter_plasticity_v1(fixture.parameter.clone(), /*now*/ 50),
    )
    .await
    .expect("parameter response");
    assert!(matches!(&parameter, Err(CallError::Parameter(_))));
    let topology = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_topology_plasticity_v1(fixture.topology.clone(), /*now*/ 50),
    )
    .await
    .expect("topology response");
    assert!(matches!(
        &topology,
        Err(CallError::Topology(AgentdTopologyHostErrorV1::Product(
            TopologyPlasticityProductErrorV1::GeneratorEvidence(_)
        )))
    ));
    assert_eq!(fixture.bytes(), before);
    owner.stop().await;
}

#[tokio::test]
async fn unavailable_plasticity_replies_before_sampling_the_clock() {
    let mut fixture = ClockFixture::new().await;
    let state = Arc::clone(&fixture.state);
    let before = fixture.bytes();
    let generation = state.current_generation().expect("current generation");
    fixture
        .daemon
        .registry
        .compare_and_transition(
            &fixture.daemon.identity.agent_id,
            generation,
            AgentLifecycle::Draining,
        )
        .expect("actual generation drain");
    let owner = fixture.start_with_clock(|| panic!("closed admission must not sample time"));
    let parameter = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_parameter_plasticity_v1(fixture.parameter.clone(), /*now*/ 50),
    )
    .await
    .expect("parameter response");
    assert!(matches!(parameter, Err(CallError::Unavailable)));
    let topology = tokio::time::timeout(
        RESPONSE_TIMEOUT,
        state.submit_topology_plasticity_v1(fixture.topology.clone(), /*now*/ 50),
    )
    .await
    .expect("topology response");
    assert!(matches!(topology, Err(CallError::Unavailable)));
    assert_eq!(fixture.bytes(), before);
    owner.stop().await;
}

#[path = "plasticity_runtime_currentness_tests.rs"]
mod currentness_tests;
