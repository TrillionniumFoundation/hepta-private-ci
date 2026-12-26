//! Finite signed matrix fixture over the original durable owners.
//! Credentials and weights are test inputs, not deployed models or authority.
//! App Server readiness is advanced through its existing state hook; these are
//! owner-task behavior tests, not a daemon/CLI/encoder end-to-end claim.
use std::collections::BTreeSet;
use std::fs::{self, File, OpenOptions};
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::{
    AgentId, FinalUseAuthority, FinalUseGrant, FinalUseRevocations, SignedFinalUseGrant,
};
use codex_hepta_fleet::{AgentLifecycle, AgentManifest, FleetRegistry, ResourceBudget, WorkspaceBinding};
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, neuron_feature_request_digest_v1,
};
use codex_hepta_infer_core::durable_control::{
    Assignment, DurableInferenceControl, InferenceRequest, Reservation,
};
use codex_hepta_infer_worker_host::neuron_microbatch::{
    NeuronFeatureBackendV2, NeuronFeatureDispatchV2, NeuronFeatureObservedV2,
    NeuronFeaturePlanV2, NeuronFrozenFeatureV1, NeuronHostResourceSampleV1,
    NeuronMicrobatchErrorV1, NeuronMicrobatchWorkerV1, NeuronSnapshotIdentityV1,
    recover_neuron_feature_v2,
};
use codex_hepta_neuron::{
    AnchorWitnessStore, FileAnchorWitnessStore, JournalAnchor, JournalScope,
    NeuronCalibrationProfileV1, NeuronInferenceControlPort, NeuronMetricsGroupCommitWriterV1,
    NeuronModelError, NeuronResourceEnvelopeV1, NeuronRuntime, NeuronRuntimeConfigV1,
    NeuronRuntimeOutputV1, NeuronTickInputV1, SparseConfig, WitnessStoreError,
    canonical_feature_vector_digest_v1,
};
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::{Digest32, Generation, StableId};
use ed25519_dalek::{Signer, SigningKey};
use tokio_util::sync::CancellationToken;

use crate::{
    AgentdConfig, AgentdIdentity, AgentdNeuronOwner, AgentdNeuronRuntimeBootstrapV1,
    AgentdNeuronRuntimeHandleV1, AgentdState, RuntimeTasks,
};

pub(super) const Q: i64 = 1 << 24;
// Five actual output rows satisfy the original sparse runtime's width>=5.
const WEIGHTS: [i64; 10] = [Q, Q / 2, -Q / 4, Q, 0, 0, 0, 0, 0, 0];
pub(super) fn d(value: &str) -> Digest32 { Digest32::of_bytes(value.as_bytes()) }
fn id(value: &str) -> StableId { StableId::new(value).expect("fixture ID") }
fn generation() -> Generation { Generation::new(1).expect("fixture generation") }
fn file(path: &Path) -> File {
    use std::os::unix::fs::OpenOptionsExt;
    OpenOptions::new().read(true).write(true).create(true).truncate(false)
        .mode(0o600).open(path).expect("private fixture file")
}

pub(super) struct Host {
    pub root: tempfile::TempDir,
    pub config: Option<AgentdConfig>,
    pub identity: AgentdIdentity,
    pub registry: FleetRegistry,
    pub state: Arc<AgentdState>,
    pub cancellation: CancellationToken,
    pub tasks: RuntimeTasks,
}
impl Host {
    pub async fn new() -> Self {
        let root = tempfile::tempdir().expect("host root");
        let base = root.path().canonicalize().expect("canonical host root");
        let fleet_path = base.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet path");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("actual fleet");
        let workspace = base.join("workspace");
        fs::create_dir(&workspace).expect("workspace");
        let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000063").expect("agent");
        let record = registry.register(AgentManifest::new(
            agent_id.clone(), WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
            ResourceBudget::local_default(),
        ).expect("manifest")).expect("register");
        registry.compare_and_transition(&agent_id, 0, AgentLifecycle::Starting).expect("starting");
        let config = AgentdConfig::load(
            fleet_path, agent_id, 1, record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(), record.layout.home_root().to_path_buf(), workspace,
        ).expect("actual config/writer lock");
        let identity = config.identity().clone();
        let state = Arc::new(AgentdState::new(identity.clone(), registry.clone(), 16).expect("state"));
        state.attach_cognitive_store(Arc::new(
            DurableCognitiveStore::open(&identity.layout).await.expect("actual cognitive store"),
        )).expect("attach store");
        state.mark_runtime_prerequisites_ready().expect("critical stores");
        let cancellation = CancellationToken::new();
        let tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_secs(2)).expect("tasks");
        Self { root, config: Some(config), identity, registry, state, cancellation, tasks }
    }
    pub fn ready(&self) {
        self.registry.compare_and_transition(
            &self.identity.agent_id, 1, AgentLifecycle::Running,
        ).expect("running");
        self.state.refresh_generation().expect("current generation");
        self.state.mark_app_server_ready().expect("existing readiness hook");
    }
    pub fn install(&mut self, model: &mut Model) -> AgentdNeuronRuntimeHandleV1 {
        let (bootstrap, handle) = AgentdNeuronRuntimeBootstrapV1::new(
            self.identity.clone(), model.owner.take().expect("one owner"), 1,
        ).expect("bootstrap");
        let mut config = self.config.take().expect("config")
            .with_neuron_runtime_bootstrap(bootstrap).expect("explicit config installation");
        let bootstrap = config.take_neuron_runtime_bootstrap().expect("one transfer");
        assert!(config.take_neuron_runtime_bootstrap().is_none());
        self.config = Some(config); // Keep the actual Agentd writer lock alive.
        crate::runtime::spawn_neuron_runtime(
            &mut self.tasks, Some(bootstrap), Arc::clone(&self.state), self.cancellation.clone(),
        ).expect("same helper called by run");
        handle
    }
    pub async fn stop(&mut self) {
        self.tasks.shutdown().await;
        assert_eq!(self.tasks.active_count(), 0);
        assert!(self.tasks.failures().is_empty());
    }
}

#[derive(Clone, Copy)]
pub(super) enum Fault { None, BadGrant, DrainDuringModel, WitnessOnce }

pub(super) struct TestWitness {
    inner: FileAnchorWitnessStore,
    fail_once: bool,
}
impl AnchorWitnessStore for TestWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> { self.inner.current() }
    fn compare_and_swap(&mut self, before: Option<JournalAnchor>, after: JournalAnchor)
        -> Result<(), WitnessStoreError>
    {
        if std::mem::take(&mut self.fail_once) { return Err(WitnessStoreError::Unavailable); }
        self.inner.compare_and_swap(before, after)
    }
}

struct Matrix {
    runtime: NeuronModelRuntimeTupleV1,
    calls: Arc<AtomicU64>,
    drain: Option<Arc<AgentdState>>,
}
impl NeuronFeatureBackendV2 for Matrix {
    fn execute_feature(&mut self, request: &NeuronFeatureRequestV1,
        selected: &NeuronModelRuntimeTupleV1) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1>
    {
        if selected != &self.runtime || request.feature_vector_q24.len() != 2
            || request.expected_output_width != 5 {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        self.calls.fetch_add(1, Ordering::SeqCst);
        let began = std::time::Instant::now();
        let drive = WEIGHTS.chunks_exact(2).map(|row| {
            let value = row.iter().zip(&request.feature_vector_q24)
                .map(|(w, x)| i128::from(*w) * i128::from(*x)).sum::<i128>() / i128::from(Q);
            i64::try_from(value).expect("finite fixture matrix")
        }).collect();
        if let Some(state) = &self.drain {
            state.mark_draining().map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        }
        Ok(NeuronFeatureObservedV2 {
            runtime: self.runtime.clone(),
            observation: NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest, head_digest: request.head_digest,
                drive_q24: drive, prediction_q24: vec![0; 5],
                // Known fixture input/weight payload, not a process or model RSS claim.
                observed_memory_bytes: (WEIGHTS.len() * 8 + 2 * 8) as u64,
                transient_allocation_bytes: (2 * 5 * 8) as u64, queue_age_micros: 0,
                latency_micros: u64::try_from(began.elapsed().as_micros()).expect("elapsed"),
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        })
    }
}
pub(super) struct Port {
    control: DurableInferenceControl,
    worker: NeuronMicrobatchWorkerV1,
    plan: NeuronFeaturePlanV2,
    signed: SignedFinalUseGrant,
    backend: Matrix,
    pub calls: Arc<AtomicU64>,
}
impl NeuronInferenceControlPort for Port {
    fn execute_feature(&mut self, request: &NeuronFeatureRequestV1)
        -> Result<NeuronFeatureReceiptV1, NeuronModelError>
    {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if request != self.plan.request() { return Err(NeuronModelError::Rejected); }
        let before = self.backend.calls.load(Ordering::SeqCst);
        self.worker.run_authorized_feature_v2(
            NeuronFeatureDispatchV2 { control: &mut self.control, plan: &self.plan, signed: &self.signed },
            &mut self.backend,
            // Missing enclosing OS observations remain None, never fabricated zero.
            NeuronHostResourceSampleV1::default(),
        ).map_err(|_| {
            if self.backend.calls.load(Ordering::SeqCst) == before {
                NeuronModelError::Rejected
            } else { NeuronModelError::Indeterminate }
        })
    }
}

pub(super) struct Model {
    pub root: tempfile::TempDir,
    pub input: NeuronTickInputV1,
    pub owner: Option<AgentdNeuronOwner<TestWitness, Port>>,
    pub model_calls: Arc<AtomicU64>,
    pub port_calls: Arc<AtomicU64>,
    scope: JournalScope,
    native: SparseConfig,
    config: NeuronRuntimeConfigV1,
    authority: FinalUseAuthority,
    plan: NeuronFeaturePlanV2,
    control_before: Vec<u8>,
}
impl Model {
    pub fn new(host: &Host, fault: Fault) -> Self {
        let root = tempfile::tempdir().expect("model fixture root");
        let weights_digest = Digest32::of_bytes(
            &WEIGHTS.iter().flat_map(|v| v.to_be_bytes()).collect::<Vec<_>>());
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: id("finite.matrix"), model_manifest_digest: d("fixture-matrix-manifest"),
            weights_digest, tokenizer_digest: d("tokenizer"), preprocessor_digest: d("preprocessor"),
            quantization_digest: d("q24"), runtime_digest: d("fixture-matrix-q24"), device_digest: d("cpu"),
        };
        let native = SparseConfig {
            model_digest: weights_digest, normalization_digest: d("normalization"),
            generation: generation(), width: 5, top_k: 1, temporal_decay_q24: Q / 2,
            inhibition_gain_q24: Q, inhibition: vec![], activity_decay_q24: 0,
            target_activity_q24: Q / 8, threshold_rate_q24: Q / 8,
            threshold_min_q24: -Q, threshold_max_q24: Q, eligibility_decay_q24: Q / 2,
        };
        let config = NeuronRuntimeConfigV1 {
            config_id: id("fixture.runtime"), generation: generation(), model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest, encoder_digest: d("encoder"),
            head_digest: native.model_digest, weights_digest,
            tokenizer_digest: runtime.tokenizer_digest, preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest, runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_digest, normalization_digest: native.normalization_digest,
            native_config_digest: native.digest().expect("original native config"), input_feature_dimension: 2,
            state_width: 5, modulator_dimension: 4,
            calibration: NeuronCalibrationProfileV1 {
                calibration_artifact_digest: d("fixture-calibration"), ood_artifact_digest: d("fixture-ood"),
                generation: generation(), valid_from_sequence: 1, expires_after_sequence: 4,
                zero_confidence_error_q24: 16 * Q, maximum_in_domain_error_q24: 8 * Q,
                minimum_confidence_ppm: 500_000, maximum_ood_ppm: 500_000,
                minimum_active_ppm: 100_000, maximum_active_ppm: 300_000, maximum_projection_count: 8,
                measured_ece_ppm: 10_000, maximum_ece_ppm: 50_000,
                measured_false_acceptance_ppm: 5_000, maximum_false_acceptance_ppm: 20_000,
            },
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: 1_000_000, p99_latency_micros: 10_000_000,
                transient_allocation_bytes: 1 << 20, checkpoint_bytes: 1 << 20,
                write_amplification_ppm: 4_000_000,
            },
        };
        let subject = id(&host.identity.agent_id.to_string());
        // Exact existing subject-scope wire domain; no new production helper.
        let mut scope_bytes = b"hepta.neuron.subject-scope.v1".to_vec();
        scope_bytes.extend_from_slice(&(subject.as_str().len() as u32).to_be_bytes());
        scope_bytes.extend_from_slice(subject.as_str().as_bytes());
        let scope = JournalScope { scope_digest: Digest32::of_bytes(&scope_bytes), objective_digest: d("objective") };
        let features = vec![Q, -Q / 2];
        let input = NeuronTickInputV1 {
            tick_id: id("tick.1"), subject_id: subject.clone(), logical_sequence: 1,
            monotonic_time_micros: 1_000, checkpoint_digest: Digest32::ZERO,
            input_feature_digest: canonical_feature_vector_digest_v1(&features), feature_vector_q24: features,
            objective_digest: scope.objective_digest, ndu_snapshot_digest: d("ndu"),
            // Body generation is not the Agentd spawn generation.
            body_generation: Some(7), modulator_digest: None,
        };
        let witness = TestWitness {
            inner: FileAnchorWitnessStore::open(file(&root.path().join("witness")), scope, generation(), 4)
                .expect("actual file witness"),
            fail_once: matches!(fault, Fault::WitnessOnce),
        };
        let neuron = NeuronRuntime::bootstrap(
            file(&root.path().join("journal")), native.clone(), scope, 4, config.clone(), witness,
        ).expect("original runtime");
        let request = neuron.model_request(&input).expect("original request");
        let request = NeuronFeatureRequestV1 {
            request_id: request.request_id, generation: request.generation, model_id: request.model_id,
            encoder_digest: request.encoder_digest, head_digest: request.head_digest,
            weights_digest: request.weights_digest, input_digest: request.input_digest,
            feature_vector_q24: request.feature_vector_q24, expected_output_width: request.expected_output_width,
        };
        let now = crate::authbus_ingress::now_ms().expect("host clock");
        let snapshot = Arc::new(NeuronFrozenFeatureV1::freeze(NeuronSnapshotIdentityV1 {
            subject_id: subject, scope_digest: scope.scope_digest, ndu_snapshot_digest: input.ndu_snapshot_digest,
            generation: generation(), authority_epoch: 1, encoder_digest: config.encoder_digest,
            tokenizer_digest: config.tokenizer_digest, normalizer_digest: config.normalization_digest,
            source_digest: input.semantic_digest().expect("complete input identity"),
        }, request.feature_vector_q24.clone()).expect("frozen actual input"));
        let plan = NeuronFeaturePlanV2::freeze(
            id("worker"), snapshot, now + 60_000, id("reservation"), request, runtime.clone(),
        ).expect("complete feature plan");
        let mut control = DurableInferenceControl::open(root.path().join("control"), 8).expect("control");
        let submitted = control.submit(now, InferenceRequest {
            request_id: input.tick_id.to_string(), principal_id: input.subject_id.to_string(),
            model_digest: runtime.model_manifest_digest.to_string(),
            payload_digest: neuron_feature_request_digest_v1(plan.request()).expect("payload").to_string(),
            maximum_tokens: 1, deadline_ms: now + 60_000, semantic_digest: plan.digest().to_string(),
        }).expect("submit");
        let reserved = control.reserve(now, input.tick_id.as_str(), submitted.revision, Reservation {
            reservation_id: "reservation".into(), quota_units: 1, maximum_tokens: 1,
            authority_epoch: 1, valid_until_ms: now + 60_000,
        }).expect("reserve");
        control.assign(input.tick_id.as_str(), reserved.revision, Assignment {
            worker_id: "worker".into(), worker_generation: 1, assignment_digest: d("assignment").to_string(),
        }).expect("assign");
        let control_before = fs::read(root.path().join("control")).expect("control before");
        let key = SigningKey::from_bytes(&[23; 32]);
        let authority = FinalUseAuthority::open_state_dir(
            &root.path().join("authority"), "test.issuer".into(), key.verifying_key().to_bytes(),
            FinalUseRevocations { authority_epoch: 1, revision: 1, revoked_grant_ids: BTreeSet::new() },
        ).expect("actual FinalUse owner");
        let worker = NeuronMicrobatchWorkerV1::new_authorized(id("worker"), generation(), scope.scope_digest,
            NeuronMetricsGroupCommitWriterV1::open(file(&root.path().join("metrics")), scope.scope_digest, generation())
                .expect("actual metrics journal"),
            authority.clone(),
        ).expect("original worker");
        let grant = FinalUseGrant {
            schema_version: 1, signer_id: "test.issuer".into(), authority_epoch: 1,
            grant_id: "test.grant".into(), nonce: [29; 32], binding: plan.final_use_binding(),
            not_before_unix_ms: now.saturating_sub(1000), expires_at_unix_ms: now + 30_000,
        };
        let mut signed = SignedFinalUseGrant {
            signature: key.sign(&grant.signing_bytes().expect("grant bytes")).to_bytes().to_vec(), grant,
        };
        if matches!(fault, Fault::BadGrant) { signed.signature[0] ^= 1; }
        let model_calls = Arc::new(AtomicU64::new(0));
        let port_calls = Arc::new(AtomicU64::new(0));
        let port = Port { control, worker, plan: plan.clone(), signed,
            backend: Matrix { runtime, calls: Arc::clone(&model_calls),
                drain: matches!(fault, Fault::DrainDuringModel).then(|| Arc::clone(&host.state)) },
            calls: Arc::clone(&port_calls),
        };
        Self { root, input, owner: Some(AgentdNeuronOwner::new(neuron, port)), model_calls, port_calls,
            scope, native, config, authority, plan, control_before }
    }
    pub fn count(&self) -> (u64, u64) {
        (self.port_calls.load(Ordering::SeqCst), self.model_calls.load(Ordering::SeqCst))
    }
    pub fn journal_bytes(&self) -> Vec<u8> { fs::read(self.root.path().join("journal")).expect("journal bytes") }
    pub fn assert_no_commit(&self) {
        let control = DurableInferenceControl::open(self.root.path().join("control"), 8).expect("control");
        assert!(control.neuron_feature_record(self.plan.request()).expect("record").is_none());
        let metrics = NeuronMetricsGroupCommitWriterV1::open(
            file(&self.root.path().join("metrics")), self.scope.scope_digest, generation(),
        ).expect("metrics");
        assert_eq!(metrics.recorded_sequence(), 0);
        let witness = FileAnchorWitnessStore::open(
            file(&self.root.path().join("witness")), self.scope, generation(), 4,
        ).expect("witness");
        assert!(witness.current().expect("current").is_none());
        assert_eq!(fs::read(self.root.path().join("control")).expect("control bytes"), self.control_before);
    }
    pub fn assert_recovered(&self, output: &NeuronRuntimeOutputV1) {
        let control = DurableInferenceControl::open(self.root.path().join("control"), 8).expect("reopen control");
        assert_eq!(fs::read(self.root.path().join("control")).expect("control"), self.control_before);
        let metrics = NeuronMetricsGroupCommitWriterV1::open(
            file(&self.root.path().join("metrics")), self.scope.scope_digest, generation(),
        ).expect("reopen metrics");
        assert_eq!(metrics.recorded_sequence(), 2);
        let worker = NeuronMicrobatchWorkerV1::new_authorized(
            id("worker"), generation(), self.scope.scope_digest, metrics, self.authority.clone(),
        ).expect("reopen worker");
        let receipt = recover_neuron_feature_v2(&control, &worker, &self.plan).expect("two journals")
            .expect("durable feature receipt");
        assert_eq!(receipt.drive_q24, vec![3 * Q / 4, -3 * Q / 4, 0, 0, 0]);
        assert_eq!(&receipt.runtime_tuple, self.plan.runtime());
        assert!(!receipt.authority.grants_any());
        assert_eq!(output.model_runtime.weights_digest, receipt.runtime_tuple.weights_digest);
        let anchor = JournalAnchor { sequence: 1, checkpoint_digest: output.tick.checkpoint_after };
        let witness = FileAnchorWitnessStore::open(
            file(&self.root.path().join("witness")), self.scope, generation(), 4,
        ).expect("reopen witness");
        assert_eq!(witness.current().expect("witness current"), Some(anchor));
        let runtime = NeuronRuntime::recover(
            file(&self.root.path().join("journal")), self.native.clone(), self.scope, 4,
            self.config.clone(), anchor, witness,
        ).expect("original anchored recovery");
        assert_eq!(runtime.current_anchor().expect("runtime anchor"), Some(anchor));
        assert!(!output.signal.authority.grants_any());
    }
}
