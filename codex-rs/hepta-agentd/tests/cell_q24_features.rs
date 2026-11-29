//! Real factor files, real numerical worker, one real Cell journal/witness and
//! original inference-control files. Authorship/calibration are test fixtures;
//! these controls establish wiring and recovery, never trained-model quality.

#![cfg(target_os = "linux")]

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::thread;
use std::time::Duration;

use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[path = "support/cell_q24_feature_data.rs"]
mod data;
use codex_hepta_agentd::CellQ24FeatureWorkerV1;
use data::Q;

type Owner = SharedCellStateOwnerV1<CellOwnerJournalV1<FileAnchorWitnessStore>>;
type Port = ControlledCellFeaturePortV1<CellOwnerJournalV1<FileAnchorWitnessStore>>;

struct WireEncoder;
impl CellInputEncoderV1 for WireEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if request.observation.len() != 16 {
            return Err(CellExecutionError::InvalidInput);
        }
        let features = request
            .observation
            .chunks_exact(8)
            .map(|bytes| {
                Ok(i64::from_le_bytes(
                    bytes
                        .try_into()
                        .map_err(|_| CellExecutionError::InvalidInput)?,
                ))
            })
            .collect::<Result<Vec<_>, CellExecutionError>>()?;
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: features,
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

struct Counted {
    real: CellQ24FeatureWorkerV1,
    calls: AtomicUsize,
    hold: AtomicBool,
    lose_result: AtomicBool,
}
impl CellGenerationWorkerV2 for Counted {
    fn execute(
        &self,
        manifest: &CellBackendManifestV2,
        request: &CellGenerationRequestV2,
        cancellation: &AtomicBool,
    ) -> Result<CellGenerationProposalV2, CellGenerationErrorV2> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        while self.hold.load(Ordering::Acquire) && !cancellation.load(Ordering::Acquire) {
            thread::sleep(Duration::from_millis(/*millis*/ 1));
        }
        let result = self.real.execute(manifest, request, cancellation)?;
        if self.lose_result.load(Ordering::Acquire) {
            return Err(CellGenerationErrorV2::Unavailable);
        }
        Ok(result)
    }
}

struct Fixture {
    directory: tempfile::TempDir,
    specs: Vec<CellJournalPartitionV1>,
    manifest: CellBackendManifestV2,
    worker: Arc<Counted>,
    clock: Arc<AtomicU64>,
    bundle: CellCompatibilityBundleV1,
    base_manifest: CellBackendManifestV2,
    worker_clock_fault: Arc<AtomicUsize>,
}

impl Fixture {
    fn new(factor: i64) -> anyhow::Result<Self> {
        let directory = tempfile::tempdir()?;
        let model = data::load(directory.path(), factor)?;
        let bundle = data::bundle(&model)?;
        let base_manifest = data::manifest(&model, &bundle)?;
        let clock = Arc::new(AtomicU64::new(/*v*/ 12));
        let worker_clock_fault = Arc::new(AtomicUsize::new(/*v*/ 0));
        let real = model.into_feature_worker(
            &bundle,
            base_manifest.clone(),
            worker_clock(&clock, &worker_clock_fault),
        )?;
        let manifest = real.manifest().clone();
        let mut definition = data::definition()?;
        definition.native.model_digest = bundle.components.heads;
        definition.native.normalization_digest = bundle.components.normalizer;
        definition
            .candidates
            .retain(|candidate| candidate.kind != CellCandidateKindV1::SlowPath);
        definition.bundle_digest = bundle.digest()?;
        definition.max_resident_bytes = 4 * 1024 * 1024 * 1024;
        definition.max_queue_age_micros = 1_000_000;
        let runtime = &mut definition.runtime;
        runtime.model_id = bundle.artifact_id.clone();
        runtime.model_manifest_digest = Digest32::from_array(manifest.digest()?);
        runtime.encoder_digest = bundle.components.encoder;
        runtime.head_digest = bundle.components.heads;
        runtime.weights_digest = match manifest.learning {
            CellLearningBindingV2::Frozen { weights } => Digest32::from_array(weights),
            CellLearningBindingV2::Resumable { .. } => anyhow::bail!("unexpected mutable fixture"),
        };
        runtime.tokenizer_digest = bundle.components.tokenizer;
        runtime.preprocessor_digest = bundle.components.normalizer;
        runtime.quantization_digest = bundle.components.numeric_profile;
        runtime.runtime_digest = Digest32::from_array(manifest.runtime_digest);
        runtime.device_digest = Digest32::from_array(manifest.device_digest);
        runtime.normalization_digest = definition.native.normalization_digest;
        runtime.native_config_digest = definition.native.digest()?;
        runtime.resource_envelope.p95_latency_micros = 1_000_000;
        runtime.resource_envelope.p99_latency_micros = 2_000_000;
        let specs = ["first", "second"]
            .into_iter()
            .map(|run| {
                Ok(CellJournalPartitionV1 {
                    scope: data::scope(run)?,
                    definition: definition.clone(),
                    source_frontier: Digest32::of_bytes(b"frontier"),
                    writer_epoch: 1,
                })
            })
            .collect::<anyhow::Result<Vec<_>>>()?;
        Ok(Self {
            directory,
            specs,
            manifest,
            clock,
            bundle,
            worker_clock_fault,
            base_manifest,
            worker: Arc::new(Counted {
                real,
                calls: AtomicUsize::new(/*v*/ 0),
                hold: AtomicBool::new(/*v*/ false),
                lose_result: AtomicBool::new(/*v*/ false),
            }),
        })
    }

    fn file(&self, name: &str) -> anyhow::Result<File> {
        file(&self.directory.path().join(name))
    }

    fn reload_model(&mut self) -> anyhow::Result<()> {
        let read = |name| File::open(self.directory.path().join(name));
        let model = codex_hepta_agentd::LoadedCellQ24ModelV1::open_files(
            codex_hepta_agentd::CellQ24ModelFilesV1 {
                base: read("base")?,
                organ_adapter: Some(read("organ")?),
                cell_adapter: Some(read("cell")?),
                encoder: read("encoder")?,
                heads: read("heads")?,
            },
        )?;
        let real = model.into_feature_worker(
            &self.bundle,
            self.base_manifest.clone(),
            worker_clock(&self.clock, &self.worker_clock_fault),
        )?;
        assert_eq!(real.manifest(), &self.manifest);
        self.worker = Arc::new(Counted {
            real,
            calls: AtomicUsize::new(/*v*/ 0),
            hold: AtomicBool::new(/*v*/ false),
            lose_result: AtomicBool::new(/*v*/ false),
        });
        Ok(())
    }

    fn open(&self) -> anyhow::Result<(Owner, Port)> {
        let witness = FileAnchorWitnessStore::open(
            self.file("witness")?,
            JournalScope {
                scope_digest: Digest32::of_bytes(b"feature-cell-journal"),
                objective_digest: Digest32::of_bytes(b"feature-owner"),
            },
            Generation::new(/*value*/ 1)?,
            /*max_records*/ 128,
        )?;
        let owner = CellOwnerJournalV1::open(
            self.file("cells")?,
            witness,
            self.specs.clone(),
            /*max_records*/ 128,
        )?;
        let mut backends = Vec::new();
        for (index, partition) in self.specs.iter().enumerate() {
            let clock = Arc::clone(&self.clock);
            backends.push(CellFeatureBackendV1 {
                partition: partition.clone(),
                manifest: self.manifest.clone(),
                worker: self.worker.clone(),
                control: DurableInferenceControl::open(
                    self.directory.path().join(format!("control-{index}")),
                    /*capacity*/ 32,
                )?,
                clock: Arc::new(move || clock.load(Ordering::Acquire)),
            });
        }
        Ok(shared_cell_feature_owner_v1(owner, backends)?)
    }

    fn input(
        &self,
        partition: usize,
        operation: &str,
        value: i64,
    ) -> anyhow::Result<CellStepInputV1> {
        let spec = &self.specs[partition];
        Ok(CellStepInputV1 {
            operation_id: StableId::new(operation)?,
            scope: spec.scope.clone(),
            source_frontier: spec.source_frontier,
            objective_digest: Digest32::of_bytes(b"objective"),
            ndu_snapshot_digest: Digest32::of_bytes(b"ndu"),
            monotonic_micros: 10,
            deadline_micros: 1_000_000,
            observation: [value.to_le_bytes(), value.to_le_bytes()].concat(),
            candidates: spec
                .definition
                .candidates
                .iter()
                .map(|candidate| CellCandidateMaskV1 {
                    candidate_id: candidate.candidate_id.clone(),
                    allowed: true,
                })
                .collect(),
        })
    }

    fn start(
        &self,
        owner: &mut Owner,
        port: &mut Port,
        partition: usize,
        input: &CellStepInputV1,
    ) -> anyhow::Result<NeuronFeatureRequestV1> {
        let prepared = prepare_cell_step(
            &self.specs[partition].definition,
            owner,
            &WireEncoder,
            input.clone(),
            input.monotonic_micros + 1,
        )?;
        let result = infer_cell_with_clock(prepared, owner, port, || input.monotonic_micros + 1);
        assert!(matches!(
            result,
            Err(CellExecutionError::Backend(
                NeuronModelError::Indeterminate | NeuronModelError::Rejected
            ))
        ));
        let admission = owner
            .pending_inference(&input.scope)?
            .ok_or_else(|| anyhow::anyhow!("missing durable Cell admission"))?;
        assert_eq!(admission.host_queue_age_micros, Some(0));
        Ok(feature_request(&admission.model_request))
    }

    fn commit(
        &self,
        owner: &mut Owner,
        port: &mut Port,
        partition: usize,
        input: &CellStepInputV1,
    ) -> anyhow::Result<CellDecisionReceiptV1> {
        let inferred = recover_cell_inference(
            &self.specs[partition].definition,
            owner,
            &WireEncoder,
            input.clone(),
            port,
            input.monotonic_micros + 3,
        )?;
        let proposal = decide_cell(inferred, input.monotonic_micros + 4)?;
        Ok(commit_cell_step(
            owner,
            proposal,
            input.monotonic_micros + 5,
        )?)
    }
}

fn file(path: &Path) -> anyhow::Result<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(path)?)
}

fn worker_clock(
    clock: &Arc<AtomicU64>,
    fault: &Arc<AtomicUsize>,
) -> Arc<dyn Fn() -> u64 + Send + Sync> {
    let clock = Arc::clone(clock);
    let fault = Arc::clone(fault);
    let samples = AtomicUsize::new(/*v*/ 0);
    Arc::new(move || {
        if samples.fetch_add(/*val*/ 1, Ordering::SeqCst) % 2 == 1 {
            match fault.load(Ordering::Acquire) {
                1 => return 1_000_000,
                2 => return 1,
                _ => {}
            }
        }
        clock.load(Ordering::Acquire)
    })
}

fn feature_request(request: &NeuronModelRequestV1) -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: request.request_id.clone(),
        generation: request.generation,
        model_id: request.model_id.clone(),
        encoder_digest: request.encoder_digest,
        head_digest: request.head_digest,
        weights_digest: request.weights_digest,
        input_digest: request.input_digest,
        feature_vector_q24: request.feature_vector_q24.clone(),
        expected_output_width: request.expected_output_width,
    }
}

fn terminal(
    port: &mut Port,
    request: &NeuronFeatureRequestV1,
) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
    for _ in 0..1000 {
        match port.read_feature(request) {
            Ok(Some(receipt)) => return Ok(receipt),
            Ok(None) => thread::sleep(Duration::from_millis(/*millis*/ 1)),
            Err(error) => return Err(error),
        }
    }
    Err(NeuronModelError::Indeterminate)
}

#[test]
fn real_weights_inputs_and_two_partitions_drive_native_features() -> anyhow::Result<()> {
    for factor in [1, 2] {
        let mut fixture = Fixture::new(factor)?;
        for spec in &mut fixture.specs {
            spec.definition
                .runtime
                .resource_envelope
                .transient_allocation_bytes = 370;
        }
        let (mut owner, mut port) = fixture.open()?;
        for (partition, value) in [(0, Q / 2), (1, Q / 4)] {
            let input = fixture.input(partition, "first-step", value)?;
            let request = fixture.start(&mut owner, &mut port, partition, &input)?;
            let receipt = terminal(&mut port, &request)?;
            assert_eq!(
                (&receipt.drive_q24, &receipt.prediction_q24),
                (
                    &vec![2 * value, (2 + factor) * value, 0, 0, 0],
                    &vec![-2 * value, -(2 + factor) * value, 0, 0, 0]
                )
            );
            assert_eq!(receipt.transient_allocation_bytes, 370);
            assert!(receipt.observed_memory_bytes > 4096);
            assert!(!receipt.authority.grants_any());
            let decision = fixture.commit(&mut owner, &mut port, partition, &input)?;
            assert_eq!(
                (
                    &decision.representation.drive_q24,
                    &decision.representation.prediction_q24
                ),
                (&receipt.drive_q24, &receipt.prediction_q24)
            );
        }
        let mut input = fixture.input(/*partition*/ 0, "next-step", Q / 8)?;
        input.monotonic_micros = 20;
        fixture.clock.store(/*val*/ 22, Ordering::Release);
        let request = fixture.start(&mut owner, &mut port, /*partition*/ 0, &input)?;
        assert_eq!(
            terminal(&mut port, &request)?.drive_q24,
            vec![Q / 4, (2 + factor) * Q / 8, 0, 0, 0]
        );
        fixture.commit(&mut owner, &mut port, /*partition*/ 0, &input)?;
        assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 3);
        port.shutdown()?;
    }
    Ok(())
}

#[test]
fn lost_delivery_and_commit_ack_recover_from_original_files_without_redispatch()
-> anyhow::Result<()> {
    let mut fixture = Fixture::new(/*factor*/ 1)?;
    let input = fixture.input(/*partition*/ 0, "lost-response", Q / 2)?;
    let (mut owner, mut port) = fixture.open()?;
    let request = fixture.start(&mut owner, &mut port, /*partition*/ 0, &input)?;
    let receipt = terminal(&mut port, &request)?;
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 1);
    port.shutdown()?;
    drop((owner, port));
    fixture.reload_model()?;
    let (mut owner, mut port) = fixture.open()?;
    assert_eq!(port.read_feature(&request)?, Some(receipt.clone()));
    assert_eq!(port.execute_feature(&request)?, receipt);
    let decision = fixture.commit(&mut owner, &mut port, /*partition*/ 0, &input)?;
    port.shutdown()?;
    drop((owner, port));
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 0);
    fixture.reload_model()?;
    let (owner, mut port) = fixture.open()?;
    let semantic = canonical_cell_step_request_digest_v1(&fixture.specs[0].definition, &input)?;
    assert_eq!(
        owner.lookup(&input.scope, &input.operation_id, semantic)?,
        Some(decision.clone())
    );
    assert_eq!(
        owner.reconcile(&input.scope, &input.operation_id, decision.operation_digest)?,
        Some(decision)
    );
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 0);
    assert!(owner.pending_inference(&input.scope)?.is_none());
    port.shutdown()?;
    Ok(())
}

#[test]
fn unknown_after_real_compute_remains_unknown_after_cold_reopen() -> anyhow::Result<()> {
    let mut fixture = Fixture::new(/*factor*/ 1)?;
    fixture
        .worker
        .lose_result
        .store(/*val*/ true, Ordering::Release);
    let input = fixture.input(/*partition*/ 0, "unknown", Q / 2)?;
    let (mut owner, mut port) = fixture.open()?;
    let request = fixture.start(&mut owner, &mut port, /*partition*/ 0, &input)?;
    assert_eq!(
        terminal(&mut port, &request),
        Err(NeuronModelError::Indeterminate)
    );
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 1);
    port.shutdown()?;
    drop((owner, port));
    fixture.reload_model()?;
    let (mut owner, mut port) = fixture.open()?;
    assert_eq!(port.read_feature(&request)?, None);
    assert_eq!(
        port.execute_feature(&request),
        Err(NeuronModelError::Indeterminate)
    );
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 0);
    assert!(owner.pending_inference(&input.scope)?.is_some());
    let other = fixture.input(/*partition*/ 1, "independent", Q / 4)?;
    let other_request = fixture.start(&mut owner, &mut port, /*partition*/ 1, &other)?;
    assert_eq!(
        terminal(&mut port, &other_request)?.drive_q24,
        vec![Q / 2, 3 * Q / 4, 0, 0, 0]
    );
    fixture.commit(&mut owner, &mut port, /*partition*/ 1, &other)?;
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 1);
    assert_eq!(port.read_feature(&request)?, None);
    port.shutdown()?;
    Ok(())
}

#[test]
fn cancellation_live_deadline_and_real_resource_limits_withhold_readouts() -> anyhow::Result<()> {
    for mode in 0..7 {
        let mut fixture = Fixture::new(/*factor*/ 1)?;
        if mode == 0 {
            fixture.worker.hold.store(/*val*/ true, Ordering::Release);
        }
        if mode == 1 {
            fixture.clock.store(/*val*/ 1_000_000, Ordering::Release);
        }
        if mode == 2 {
            fixture.specs[0].definition.max_resident_bytes = 1;
        }
        if mode == 3 {
            fixture.specs[0]
                .definition
                .runtime
                .resource_envelope
                .transient_allocation_bytes = 369;
        }
        if mode == 4 {
            fixture
                .worker_clock_fault
                .store(/*val*/ 1, Ordering::Release);
        }
        if mode == 5 {
            fixture
                .worker_clock_fault
                .store(/*val*/ 2, Ordering::Release);
        }
        if mode == 6 {
            fixture.specs[0]
                .definition
                .runtime
                .resource_envelope
                .transient_allocation_bytes = 1;
        }
        let input = fixture.input(/*partition*/ 0, "bounded", Q / 2)?;
        let (mut owner, mut port) = fixture.open()?;
        let request = fixture.start(&mut owner, &mut port, /*partition*/ 0, &input)?;
        if mode == 0 {
            for _ in 0..1000 {
                if fixture.worker.calls.load(Ordering::SeqCst) != 0 {
                    break;
                }
                thread::sleep(Duration::from_millis(/*millis*/ 1));
            }
            assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 1);
            port.cancel(&request)?;
        }
        assert_eq!(
            terminal(&mut port, &request),
            Err(if mode == 5 {
                NeuronModelError::Indeterminate
            } else {
                NeuronModelError::Rejected
            })
        );
        assert!(owner.pending_inference(&input.scope)?.is_some());
        assert_eq!(owner.snapshot(&input.scope)?.revision, 0);
        if mode == 6 {
            assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 0);
        }
        port.shutdown()?;
    }
    Ok(())
}

#[test]
fn caller_cannot_rebind_real_admission_or_registry_and_unknown_profiles_are_rejected()
-> anyhow::Result<()> {
    let fixture = Fixture::new(/*factor*/ 1)?;
    let input = fixture.input(/*partition*/ 0, "bound", Q / 2)?;
    let (mut owner, mut port) = fixture.open()?;
    assert!(
        fixture.open().is_err(),
        "a second journal writer must not open"
    );
    let request = fixture.start(&mut owner, &mut port, /*partition*/ 0, &input)?;
    terminal(&mut port, &request)?;
    for mutate in [
        (|r: &mut NeuronFeatureRequestV1| {
            r.request_id = StableId::new("unadmitted")?;
            Ok(())
        }) as fn(&mut NeuronFeatureRequestV1) -> anyhow::Result<()>,
        |r| {
            r.generation = Generation::new(/*value*/ 2)?;
            Ok(())
        },
        |r| {
            r.weights_digest = Digest32::of_bytes(b"other weights");
            Ok(())
        },
        |r| {
            r.input_digest = Digest32::of_bytes(b"other input");
            Ok(())
        },
        |r| {
            r.feature_vector_q24[0] += 1;
            Ok(())
        },
        |r| {
            r.expected_output_width = 1;
            Ok(())
        },
    ] {
        let mut changed = request.clone();
        mutate(&mut changed)?;
        assert_eq!(
            port.execute_feature(&changed),
            Err(NeuronModelError::Rejected)
        );
        assert_eq!(port.read_feature(&changed), Err(NeuronModelError::Rejected));
    }
    assert_eq!(fixture.worker.calls.load(Ordering::SeqCst), 1);
    port.shutdown()?;
    drop((owner, port));
    let mut changed = fixture;
    changed.manifest.profile = "unknown-feature-profile".into();
    assert!(changed.open().is_err());
    Ok(())
}
