//! Actual bounded Q24 computation through the durable legacy owner, followed by
//! Cell recovery. Fixture projectors/heads are not pretrained encoders or grants.

use std::fs::OpenOptions;
use std::path::Path;
use std::str::FromStr;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::durable_control::TerminalObservation;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use tempfile::TempDir;

use super::super::gated_cpu::GatedHeadCandidateV2;
use super::super::gated_cpu::GatedHeadCpuDriverV2;
use super::super::DriverModelHandle;
use super::super::DriverNeuronFeatureObservation;
use super::super::DriverRunObservation;
use super::super::ModelDriver;
use super::super::ModelManifest;
use super::super::ResourceGrant;
use super::*;

const Q: i64 = 1 << 24;

fn id(value: &str) -> StableId { StableId::new(value).expect("fixture ID") }
fn d(value: &str) -> Digest32 { Digest32::of_bytes(value.as_bytes()) }
fn generation() -> Generation { Generation::new(1).expect("generation") }
fn time(monotonic_micros: u64) -> NeuronFeatureControlTimeV1 {
    NeuronFeatureControlTimeV1 { unix_ms: 100, monotonic_micros }
}

#[derive(Clone, Copy)]
enum Reply { Observed, Lost, Failed }

struct CountedCpu {
    cpu: GatedHeadCpuDriverV2,
    calls: Arc<AtomicUsize>,
    reply: Reply,
}

impl ModelDriver for CountedCpu {
    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, WorkerError> {
        self.cpu.load(manifest)
    }
    fn load_with_budget(&mut self, manifest: &ModelManifest, bytes: u64) -> Result<DriverModelHandle, WorkerError> {
        self.cpu.load_with_budget(manifest, bytes)
    }
    fn run(&mut self, handle: &DriverModelHandle, request: &WorkerRequest) -> Result<DriverRunObservation, WorkerError> {
        self.cpu.run(handle, request)
    }
    fn unload(&mut self, handle: DriverModelHandle) -> Result<(), WorkerError> { self.cpu.unload(handle) }
}

impl NeuronFeatureDriver for CountedCpu {
    fn run_neuron_features(&mut self, handle: &DriverModelHandle, request: &NeuronFeatureRequest)
        -> Result<DriverNeuronFeatureObservation, WorkerError>
    {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let mut observed = self.cpu.run_neuron_features(handle, request)?;
        match self.reply {
            Reply::Observed => Ok(observed),
            Reply::Lost => Err(WorkerError::DriverFailure("reply lost after real CPU work".into())),
            Reply::Failed => {
                observed.succeeded = false;
                observed.drive_q24.clear();
                observed.prediction_q24.clear();
                Ok(observed)
            }
        }
    }
}

fn worker(candidate: GatedHeadCandidateV2, reply: Reply) -> (InferenceWorker<CountedCpu>, ModelManifest, String, Arc<AtomicUsize>) {
    let manifest = ModelManifest {
        model_id: "model.fixture".into(), model_digest: d("manifest").to_string(),
        weights_digest: GatedHeadCpuDriverV2::catalog_digest_for(std::slice::from_ref(&candidate)).expect("catalog"),
        tokenizer_digest: d("tokenizer").to_string(), preprocessor_digest: d("preprocessor").to_string(),
        quantization_digest: d("quantization").to_string(), runtime_digest: d("runtime").to_string(),
        device_digest: d("device").to_string(), maximum_tokens: 1,
    };
    let mut cpu = GatedHeadCpuDriverV2::new(manifest.clone()).expect("CPU driver");
    let head = cpu.register_head(candidate).expect("immutable head");
    let calls = Arc::new(AtomicUsize::new(0));
    let driver = CountedCpu { cpu, calls: Arc::clone(&calls), reply };
    let grant = ResourceGrant {
        grant_id: "grant.fixture".into(), authority_epoch: 1, generation: 1, expires_at_ms: 1000,
        revoked: false, maximum_models: 1, maximum_active_requests: 1, maximum_memory_bytes: 65536,
        semantic_digest: d("admitted grant fixture").to_string(),
    };
    let mut worker = InferenceWorker::new(/*now_ms*/ 1, "worker.fixture".into(), /*generation*/ 1, grant, driver)
        .expect("worker");
    worker.load_model(/*now_ms*/ 1, manifest.clone()).expect("actual tensor load");
    (worker, manifest, head, calls)
}

fn feature_request(model: &NeuronModelRequestV1) -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: model.request_id.clone(), generation: model.generation, model_id: model.model_id.clone(),
        encoder_digest: model.encoder_digest, head_digest: model.head_digest, weights_digest: model.weights_digest,
        input_digest: model.input_digest, feature_vector_q24: model.feature_vector_q24.clone(),
        expected_output_width: model.expected_output_width,
    }
}

fn admitted_control(path: &Path, request: &NeuronFeatureRequestV1, manifest: &ModelManifest)
    -> (DurableInferenceControl, NeuronFeatureControlContextV1)
{
    let mut control = DurableInferenceControl::open(path, /*capacity*/ 8).expect("control journal");
    // Admission and lease are supplied by the fixture host, not minted by the adapter.
    let worker_request = NeuronFeatureRequest {
        authorization: WorkerRequest {
            request_id: request.request_id.to_string(), reservation_id: "reservation.fixture".into(),
            model_digest: manifest.model_digest.clone(), payload_digest: String::new(), maximum_tokens: 1,
            deadline_ms: 900, lease_payload_digest: String::new(), reservation_model_digest: manifest.model_digest.clone(),
            reservation_maximum_tokens: 1, cancelled: false,
        },
        encoder_digest: request.encoder_digest.to_string(), head_digest: request.head_digest.to_string(),
        weights_digest: request.weights_digest.to_string(), input_digest: request.input_digest.to_string(),
        feature_vector_q24: request.feature_vector_q24.clone(), expected_output_width: request.expected_output_width,
    };
    let payload = canonical_neuron_feature_payload_digest(&worker_request);
    let submitted = control.submit(/*now_ms*/ 1, InferenceRequest {
        request_id: request.request_id.to_string(), principal_id: "principal.fixture".into(),
        model_digest: manifest.model_digest.clone(), payload_digest: payload.clone(), maximum_tokens: 1,
        deadline_ms: 900, semantic_digest: neuron_feature_request_digest_v1(request).expect("typed digest").to_string(),
    }).expect("submit existing request");
    let reserved = control.reserve(/*now_ms*/ 1, request.request_id.as_str(), submitted.revision, Reservation {
        reservation_id: "reservation.fixture".into(), quota_units: 10, maximum_tokens: 1,
        authority_epoch: 1, valid_until_ms: 900,
    }).expect("reserve");
    control.assign(request.request_id.as_str(), reserved.revision, Assignment {
        worker_id: "worker.fixture".into(), worker_generation: 1, assignment_digest: d("assignment").to_string(),
    }).expect("assign");
    let context = NeuronFeatureControlContextV1 {
        principal_id: id("principal.fixture"), cell_deadline_micros: 100,
        runtime_tuple: NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(), model_manifest_digest: manifest.model_digest.parse().expect("manifest"),
            weights_digest: manifest.weights_digest.parse().expect("weights"), tokenizer_digest: manifest.tokenizer_digest.parse().expect("tokenizer"),
            preprocessor_digest: manifest.preprocessor_digest.parse().expect("preprocessor"), quantization_digest: manifest.quantization_digest.parse().expect("quantization"),
            runtime_digest: manifest.runtime_digest.parse().expect("runtime"), device_digest: manifest.device_digest.parse().expect("device"),
        },
        lease: AuthorityLease {
            lease_id: id("lease.fixture"), request_id: request.request_id.clone(),
            model_digest: Digest32::from_str(&manifest.model_digest).expect("manifest digest"),
            payload_digest: Digest32::from_str(&payload).expect("payload digest"), expires_at_ms: 900, revoked: false,
        },
    };
    (control, context)
}

struct CellFixture {
    dir: TempDir,
    definition: CellDefinitionV1,
    bound: F32WordCellInputV1,
    worker: InferenceWorker<CountedCpu>,
    manifest: ModelManifest,
    calls: Arc<AtomicUsize>,
}

impl CellFixture {
    fn new(reply: Reply) -> Self {
        let projectors = ["text", "image", "audio", "video"].into_iter().map(|name| {
            let modality = id(name);
            let mut weights = vec![0; 4 * 768]; weights[0] = Q;
            let bias = vec![0; 4];
            let digest = canonical_modality_projector_digest_v1(&modality, generation(), 768, 4, &weights, &bias);
            ModalityProjectorV1::new(modality, generation(), digest, 768, 4, weights, bias).expect("projector")
        }).collect();
        let stem = F32WordStemProfileV1::new(MultimodalStemProjectionV1::new(generation(), projectors).expect("stem"))
            .expect("word stem");
        let profile = F32WordCellProfileV1::new(stem.clone(), [3, 0, 0], vec![id("action"), id("abstain")])
            .expect("explicit Cell state layout");
        let width = profile.feature_width();
        let mut drive = vec![0; 5 * width]; drive[0] = Q;
        let (worker, manifest, head, calls) = worker(GatedHeadCandidateV2 {
            cell_identity: "cell.fixture".into(), encoder_digest: profile.encoder_digest().to_string(),
            input_width: width, output_width: 5, gate_q24: vec![Q; width], drive_weights_q24: drive,
            prediction_weights_q24: vec![0; 5 * width], drive_bias_q24: vec![0; 5], prediction_bias_q24: vec![0; 5],
        }, reply);
        let native = SparseConfig {
            model_digest: Digest32::from_str(&head).expect("head"), normalization_digest: d("normalizer"),
            generation: generation(), width: 5, top_k: 1, temporal_decay_q24: Q / 2, inhibition_gain_q24: Q,
            inhibition: vec![], activity_decay_q24: 0, target_activity_q24: Q / 8, threshold_rate_q24: Q / 8,
            threshold_min_q24: -Q, threshold_max_q24: Q, eligibility_decay_q24: Q / 2,
        };
        let definition = CellDefinitionV1 {
            cell_id: id("cell.fixture"), bundle_digest: d("fixture bundle"), state_schema_digest: profile.state_schema_digest(),
            runtime: NeuronRuntimeConfigV1 {
                config_id: id("config.fixture"), generation: generation(), model_id: id(&manifest.model_id),
                model_manifest_digest: d("manifest"), encoder_digest: profile.encoder_digest(), head_digest: native.model_digest,
                weights_digest: Digest32::from_str(&manifest.weights_digest).expect("weights"),
                tokenizer_digest: d("tokenizer"), preprocessor_digest: d("preprocessor"), quantization_digest: d("quantization"),
                runtime_digest: d("runtime"), device_digest: d("device"), normalization_digest: native.normalization_digest,
                native_config_digest: native.digest().expect("native digest"), input_feature_dimension: width,
                state_width: 5, modulator_dimension: 1,
                calibration: NeuronCalibrationProfileV1 {
                    calibration_artifact_digest: d("calibration"), ood_artifact_digest: d("ood"), generation: generation(),
                    valid_from_sequence: 1, expires_after_sequence: 32, zero_confidence_error_q24: 16 * Q,
                    maximum_in_domain_error_q24: 8 * Q, minimum_confidence_ppm: 500_000, maximum_ood_ppm: 500_000,
                    minimum_active_ppm: 100_000, maximum_active_ppm: 300_000, maximum_projection_count: 8,
                    measured_ece_ppm: 1000, maximum_ece_ppm: 50_000, measured_false_acceptance_ppm: 1000,
                    maximum_false_acceptance_ppm: 20_000,
                },
                resource_envelope: NeuronResourceEnvelopeV1 { p95_latency_micros: 1_000_000, p99_latency_micros: 2_000_000,
                    transient_allocation_bytes: 16384, checkpoint_bytes: 8192, write_amplification_ppm: 4_000_000 },
            },
            native,
            candidates: vec![
                CellCandidateV1 { candidate_id: id("action"), activation_index: 0, kind: CellCandidateKindV1::Action },
                CellCandidateV1 { candidate_id: id("abstain"), activation_index: 4, kind: CellCandidateKindV1::Abstain },
            ], max_input_bytes: 4096, max_queue_age_micros: 1000, max_resident_bytes: 16384,
        };
        let input = CellStepInputV1 {
            operation_id: id("operation.fixture"), scope: CellScopeV1 { agent_id: id("agent.fixture"),
                cell_id: definition.cell_id.clone(), run_id: id("run.fixture"), principal_digest: d("principal.fixture") },
            source_frontier: d("frontier"), objective_digest: d("objective"), ndu_snapshot_digest: d("ndu"),
            monotonic_micros: 10, deadline_micros: 100, observation: vec![],
            candidates: definition.candidates.iter().map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(), allowed: true,
            }).collect(),
        };
        let mut words = [0; 768]; words[0] = 1.0_f32.to_bits();
        let projected = stem.project(&[F32WordSlotV1::Present {
            modality_id: id("text"), kind: F32WordKindV1::Raw, source_digest: d("raw input"),
            producer_digest: d("declared fixture producer"), words: Arc::new(words),
        }, F32WordSlotV1::Missing, F32WordSlotV1::Missing, F32WordSlotV1::Missing]).expect("actual numeric stem");
        let bound = profile.bind(&projected, &input, &F32WordCellStateV1 {
            remaining_micros: 90, decoder: Some(vec![1, 2, 3]), context: None, generated_prefix: Some(vec![]),
        }).expect("retained input");
        Self { dir: tempfile::tempdir().expect("temporary journals"), definition, bound, worker, manifest, calls }
    }

    fn owner(&self) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
        let file = |name: &str| OpenOptions::new().read(true).write(true).create(true).truncate(false)
            .open(self.dir.path().join(name)).expect("journal file");
        let witness = FileAnchorWitnessStore::open(file("witness"), JournalScope {
            scope_digest: d("journal scope"), objective_digest: d("journal objective"),
        }, generation(), /*max_records*/ 64).expect("witness");
        CellOwnerJournalV1::open(file("cell"), witness, vec![CellJournalPartitionV1 {
            scope: self.bound.step_input().scope.clone(), definition: self.definition.clone(),
            source_frontier: self.bound.step_input().source_frontier, writer_epoch: 1,
        }], /*max_records*/ 64).expect("Cell owner")
    }

    fn prepared(&self, owner: &impl CellStateOwnerV1) -> PreparedCellStepV1 {
        match self.bound.enter(&self.definition, owner, /*now_micros*/ 10).expect("prepare") {
            CellStepEntryV1::Ready(prepared) => *prepared,
            CellStepEntryV1::Replayed(_) => panic!("unexpected replay"),
        }
    }
}

#[test]
fn real_f32_cell_receipt_survives_both_owners_reopen_without_worker_or_rebilling() {
    let mut fixture = CellFixture::new(Reply::Observed);
    let mut cell = fixture.owner();
    let prepared = fixture.prepared(&cell);
    let request = feature_request(prepared.model_request());
    let path = fixture.dir.path().join("control");
    let (mut control, context) = admitted_control(&path, &request, &fixture.manifest);
    let principal = context.principal_id.clone();
    let mut times = [time(12), time(17)].into_iter();
    let mut host_times = [10, 12].into_iter();
    let inferred = {
        let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut fixture.worker, context,
            || times.next().expect("two live control clock samples"));
        infer_cell_with_clock(prepared, &mut cell, &mut port,
            || host_times.next().expect("two Cell clock samples")).expect("physical inference")
    };
    let proposal = decide_cell(inferred, /*now_micros*/ 20).expect("ordinary decision");
    assert_eq!(proposal.receipt().representation.drive_q24, vec![Q, 0, 0, 0, 0]);
    assert_eq!(proposal.receipt().selected_candidate, id("action"));
    let cost = proposal.receipt().cost.clone();
    assert_eq!(cost.queue_age_micros, 7); // two disjoint, original admission waits
    assert!(cost.resident_bytes > 0);
    let physical = control.neuron_feature_record(request.request_id.as_str()).expect("record")
        .expect("present").receipt.clone().expect("durable result");
    assert_eq!(cost.model_latency_micros, physical.latency_micros);
    assert_eq!(cost.transient_allocation_bytes, physical.transient_allocation_bytes);
    // Simulate loss after control persistence but before Cell commit.
    drop(proposal); drop(cell); drop(control);
    let mut cell = fixture.owner();
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("cold control");
    let before = std::fs::read(&path).expect("original bytes");
    let mut readback = NeuronFeatureControlReadbackV1::new(&control, &principal);
    let mut changed = request.clone();
    changed.feature_vector_q24[0] += 1;
    assert_eq!(readback.read_feature(&changed), Err(NeuronModelError::Rejected));
    assert_eq!(readback.read_feature(&request).expect("exact readback"), Some(physical));
    let inferred = fixture.bound.recover(&fixture.definition, &cell, &mut readback, /*now_micros*/ 101)
        .expect("read-only recovery");
    let late = decide_cell(inferred, /*now_micros*/ 102).expect("late decision");
    let receipt = commit_cell_step(&mut cell, late, /*now_micros*/ 103).expect("costed abstention");
    assert_eq!(receipt.cost, cost);
    assert_eq!(receipt.selected_candidate, id("abstain"));
    assert!(receipt.deadline_exceeded);
    assert_eq!(fixture.calls.load(Ordering::SeqCst), 1);
    assert_eq!(std::fs::read(&path).expect("readback bytes"), before);
    assert!(cell.pending_inference(&fixture.bound.step_input().scope).expect("pending").is_none());
    assert_eq!(control.get(request.request_id.as_str()).expect("base").state, RequestState::Assigned);
}

#[test]
fn post_persistence_deadline_refusal_stays_pending_across_reopen_and_never_dispatches() {
    for dispatch_time in [time(100), NeuronFeatureControlTimeV1 { unix_ms: 900, monotonic_micros: 17 }] {
    let mut fixture = CellFixture::new(Reply::Observed);
    let mut cell = fixture.owner();
    let prepared = fixture.prepared(&cell);
    let request = feature_request(prepared.model_request());
    let path = fixture.dir.path().join("control");
    let (mut control, context) = admitted_control(&path, &request, &fixture.manifest);
    let mut times = [time(12), dispatch_time].into_iter();
    {
        let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut fixture.worker, context.clone(),
            || times.next().expect("post-fsync deadline"));
        assert!(matches!(infer_cell_with_clock(prepared, &mut cell, &mut port, || 12),
            Err(CellExecutionError::Backend(NeuronModelError::Rejected))));
    }
    drop(control); drop(cell);
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("cold control");
    let cell = fixture.owner();
    let pending = cell.pending_inference(&fixture.bound.step_input().scope).expect("pending").expect("retained");
    assert_eq!(pending.host_queue_age_micros, Some(0));
    let before = std::fs::read(&path).expect("bytes");
    let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut fixture.worker, context,
        || -> NeuronFeatureControlTimeV1 { panic!("pending must not seek another dispatch") });
    assert_eq!(port.execute_feature(&request), Err(NeuronModelError::Indeterminate));
    assert_eq!(fixture.calls.load(Ordering::SeqCst), 0);
    assert_eq!(std::fs::read(&path).expect("unchanged"), before);
    }
}

#[test]
fn binding_or_revocation_rejection_happens_before_durable_feature_admission() {
    let mut fixture = CellFixture::new(Reply::Observed);
    let cell = fixture.owner();
    let request = feature_request(fixture.prepared(&cell).model_request());
    let path = fixture.dir.path().join("control");
    let (mut control, context) = admitted_control(&path, &request, &fixture.manifest);
    let before = std::fs::read(&path).expect("assigned bytes");
    for variant in 0..6 {
        let mut context = context.clone();
        let mut request = request.clone();
        match variant {
            0 => context.principal_id = id("other.principal"),
            1 => context.lease.payload_digest = neuron_feature_request_digest_v1(&request).expect("wrong digest domain"),
            2 => context.lease.revoked = true,
            3 => request.generation = Generation::new(2).expect("wrong generation"),
            4 => request.feature_vector_q24[0] += 1,
            5 => context.runtime_tuple.runtime_digest = d("different admitted runtime"),
            _ => unreachable!(),
        }
        let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut fixture.worker, context, || time(12));
        assert_eq!(port.execute_feature(&request), Err(NeuronModelError::Rejected));
    }
    assert_eq!(fixture.calls.load(Ordering::SeqCst), 0);
    assert_eq!(std::fs::read(&path).expect("no admission"), before);
}

#[test]
fn lost_and_failed_physical_outcomes_preserve_pending_and_are_not_zero_cost_successes() {
    for reply in [Reply::Lost, Reply::Failed] {
        let mut fixture = CellFixture::new(reply);
        let mut cell = fixture.owner();
        let prepared = fixture.prepared(&cell);
        let request = feature_request(prepared.model_request());
        let (mut control, context) = admitted_control(&fixture.dir.path().join("control"), &request, &fixture.manifest);
        let principal = context.principal_id.clone();
        let mut times = [time(12), time(17)].into_iter();
        {
            let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut fixture.worker, context,
                || times.next().expect("one attempt"));
            assert!(matches!(infer_cell_with_clock(prepared, &mut cell, &mut port, || 12), Err(CellExecutionError::Backend(_))));
        }
        let pending = cell.pending_inference(&fixture.bound.step_input().scope).expect("pending").expect("retained");
        assert_eq!(pending.host_queue_age_micros, Some(0));
        let record = control.neuron_feature_record(request.request_id.as_str()).expect("record").expect("admitted");
        match reply {
            Reply::Lost => assert!(record.receipt.is_none()),
            Reply::Failed => {
                let physical = record.receipt.as_ref().expect("observed failure");
                assert_eq!(physical.status, NeuronFeatureTerminalStatusV1::Failed);
                assert!(physical.observed_memory_bytes > 0);
                assert!(physical.transient_allocation_bytes > 0);
                assert_eq!(physical.queue_age_micros, 5);
            }
            Reply::Observed => unreachable!(),
        }
        let mut readback = NeuronFeatureControlReadbackV1::new(&control, &principal);
        assert!(fixture.bound.recover(&fixture.definition, &cell, &mut readback, /*now_micros*/ 20).is_err());
        assert_eq!(fixture.calls.load(Ordering::SeqCst), 1);
        assert!(cell.pending_inference(&fixture.bound.step_input().scope).expect("still pending").is_some());
    }
}

#[test]
fn cancellation_after_physical_receipt_is_preserved_and_never_returned_as_success() {
    let mut fixture = CellFixture::new(Reply::Observed);
    let cell = fixture.owner();
    let request = feature_request(fixture.prepared(&cell).model_request());
    let path = fixture.dir.path().join("control");
    let (mut control, context) = admitted_control(&path, &request, &fixture.manifest);
    let principal = context.principal_id.clone();
    let physical = {
        let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut fixture.worker, context, || time(12));
        port.execute_feature(&request).expect("observed output")
    };
    let revision = control.get(request.request_id.as_str()).expect("base").revision;
    control.cancel(request.request_id.as_str(), revision).expect("cancel intent");
    let base = control.get(request.request_id.as_str()).expect("cancelled base").clone();
    // Separate legacy usage-owner fixture; the feature bridge never creates it.
    control.settle(request.request_id.as_str(), base.revision, d("independent usage observation").to_string(),
        TerminalObservation {
            request_id: request.request_id.to_string(), reservation_id: base.reservation.expect("reservation").reservation_id,
            worker_id: "worker.fixture".into(), worker_generation: 1, model_digest: base.request.model_digest,
            payload_digest: base.request.payload_digest, terminal_observed: true, terminal_status: Some(RequestState::Completed),
            output_digest: Some(physical.output_digest.to_string()), consumed_tokens: 1, usage_units: 7,
        }).expect("physical completion does not remove cancellation");
    drop(control);
    let control = DurableInferenceControl::open(&path, /*capacity*/ 8).expect("cold owner");
    let record = control.neuron_feature_record(request.request_id.as_str()).expect("record").expect("original");
    assert!(record.cancelled);
    assert_eq!(record.receipt, Some(physical));
    let mut readback = NeuronFeatureControlReadbackV1::new(&control, &principal);
    assert_eq!(readback.read_feature(&request), Err(NeuronModelError::Rejected));
    assert_eq!(fixture.calls.load(Ordering::SeqCst), 1);
}

#[test]
fn archived_modernbert_feature_reaches_control_receipt_with_independent_integer_golden() {
    // Same pinned 32-value public feature as model_worker_public_q24_tests.rs;
    // source Actions 38902031341/artifact 12068510329. Head is a numeric fixture.
    let features = vec![-16501532, -6373458, 16309110, -4703798, 1276234, 6019820, -11537169, 3783772,
        -1943562, 40578788, 4675449, -25092980, 20439360, -14262581, 41451036, -12258270,
        -9908741, -11855340, -35283540, 10655086, -4886386, -35993984, 24983592, -17560524,
        7399320, -1415938, -528902, -8278336, -20101038, -16129745, -11021302, -20885794];
    let (mut worker, manifest, head, calls) = worker(GatedHeadCandidateV2 {
        cell_identity: "cell.fixture".into(), encoder_digest: d("archived feature encoder").to_string(),
        input_width: 32, output_width: 1, gate_q24: vec![Q; 32], drive_weights_q24: vec![1 << 18; 32],
        prediction_weights_q24: vec![0; 32], drive_bias_q24: vec![0], prediction_bias_q24: vec![0],
    }, Reply::Observed);
    let request = NeuronFeatureRequestV1 {
        request_id: id("public.feature"), generation: generation(), model_id: id(&manifest.model_id),
        encoder_digest: d("archived feature encoder"), head_digest: Digest32::from_str(&head).expect("head"),
        weights_digest: Digest32::from_str(&manifest.weights_digest).expect("weights"), input_digest: d("pinned input"),
        feature_vector_q24: features, expected_output_width: 1,
    };
    let dir = tempfile::tempdir().expect("journal");
    let (mut control, context) = admitted_control(&dir.path().join("control"), &request, &manifest);
    let mut port = NeuronFeatureControlPortV1::new(&mut control, &mut worker, context, || time(12));
    let receipt = port.execute_feature(&request).expect("real numeric output");
    assert_eq!(receipt.drive_q24, vec![-1_702_365]);
    assert_eq!(receipt.prediction_q24, vec![0]);
    assert!(!receipt.authority.grants_any());
    assert_eq!(port.execute_feature(&request).expect("same receipt"), receipt);
    assert_eq!(calls.load(Ordering::SeqCst), 1);
}
