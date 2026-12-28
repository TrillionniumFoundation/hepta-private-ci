//! Synthetic model fixture; real Cell files, Fleet, SQLite and runtime::run.
use super::*;
use crate as recovery_api;
use crate::AgentdCellEvidenceBootstrapV1 as Bootstrap;
use crate::AgentdCellEvidenceErrorV1 as Error;

#[path = "../tests/support/recovery.rs"]
mod recovery;
use codex_hepta_infer_core::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::path::Path;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}
fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn scope() -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id(AGENT_ID),
        cell_id: id("cell"),
        run_id: id("run"),
        principal_digest: d("test principal"),
    }
}

fn definition() -> CellDefinitionV1 {
    let q = 1 << 24;
    let native = SparseConfig {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        width: 5,
        top_k: 1,
        temporal_decay_q24: q / 2,
        inhibition_gain_q24: q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: q / 8,
        threshold_rate_q24: q / 8,
        threshold_min_q24: -q,
        threshold_max_q24: q,
        eligibility_decay_q24: q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("model"),
        model_manifest_digest: d("manifest"),
        encoder_digest: d("encoder"),
        head_digest: native.model_digest,
        weights_digest: d("weights"),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().expect("native config"),
        input_feature_dimension: 1,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * q,
            maximum_in_domain_error_q24: 8 * q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16_384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: d("bundle"),
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: vec![CellCandidateV1 {
            candidate_id: id("abstain"),
            activation_index: 4,
            kind: CellCandidateKindV1::Abstain,
        }],
        max_input_bytes: 64,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16_384,
    }
}

struct Port;
impl CellInputEncoderV1 for Port {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![0],
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}
impl NeuronInferenceControlPort for Port {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: vec![0; 5],
                prediction_q24: vec![0; 5],
                queue_age_micros: 1,
                latency_micros: 1,
                observed_memory_bytes: 1024,
                transient_allocation_bytes: 128,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}
struct Witness(FileAnchorWitnessStore, Arc<AtomicBool>);
impl AnchorWitnessStore for Witness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        if self.1.load(Ordering::SeqCst) {
            Err(WitnessStoreError::Conflict)
        } else {
            self.0.current()
        }
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.0.compare_and_swap(expected, next)
    }
}
fn journal(root: &Path, fault: Arc<AtomicBool>) -> CellOwnerJournalV1<Witness> {
    let file = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(root.join(name))
            .expect("file")
    };
    let witness = FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("shared journal"),
            objective_digest: d("objective"),
        },
        Generation::new(/*value*/ 1).expect("generation"),
        /*max_records*/ 64,
    )
    .expect("witness");
    CellOwnerJournalV1::open(
        file("journal"),
        Witness(witness, fault),
        vec![CellJournalPartitionV1 {
            scope: scope(),
            definition: definition(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )
    .expect("Cell journal")
}
fn seed(owner: &mut CellOwnerJournalV1<Witness>) -> CellWitnessedCheckpointV1 {
    let input = CellStepInputV1 {
        operation_id: id("operation"),
        scope: scope(),
        source_frontier: d("frontier"),
        objective_digest: d("objective"),
        ndu_snapshot_digest: d("ndu"),
        monotonic_micros: 10,
        deadline_micros: 100,
        observation: vec![1],
        candidates: vec![CellCandidateMaskV1 {
            candidate_id: id("abstain"),
            allowed: true,
        }],
    };
    let prepared =
        prepare_cell_step(&definition(), owner, &Port, input, /*now_micros*/ 10).expect("prepare");
    let inferred =
        infer_cell(prepared, owner, &mut Port, /*now_micros*/ 11).expect("fixture inference");
    let proposal = decide_cell(inferred, /*now_micros*/ 12).expect("decide");
    let receipt = commit_cell_step(owner, proposal, /*now_micros*/ 13).expect("durable commit");
    owner
        .witnessed_checkpoint(
            &scope(),
            &receipt.operation_id,
            receipt.semantic_request_digest,
        )
        .expect("current evidence")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn real_run_owns_cell_queries_from_startup_through_generation_fence_and_exit() {
    use std::future::Future;
    use std::task::Context;
    use std::task::Waker;
    let mut recovery = None;
    let fixture = runtime_fixture_with_setup(|_, record, root| {
        recovery = Some(
            recovery::stage_initial_with_owner(
                root.to_owned(),
                root.join("fleet"),
                record.manifest.agent_id.clone(),
                record.lifecycle.generation,
            )
            .expect("actual stopped image preparation and external fixture authority"),
        );
    });
    let (frontier, trust) = recovery.expect("prepared initial recovery files");
    // The real run must acquire the fixture's durable prompt owners.
    drop(fixture.state);
    let identity = &fixture.identity;
    let root = fixture._temp.path();
    let fault = Arc::new(AtomicBool::new(/*v*/ false));
    let mut owner = journal(root, Arc::clone(&fault));
    let expected = seed(&mut owner);
    drop(owner);
    let original =
        ["journal", "witness"].map(|name| std::fs::read(root.join(name)).expect("original bytes"));
    let mut wrong_scope = scope();
    wrong_scope.principal_digest = d("other principal");
    assert!(
        Bootstrap::new(
            identity,
            wrong_scope,
            journal(root, Arc::clone(&fault)),
            /*capacity*/ 1
        )
        .is_err()
    );
    let (bootstrap, handle) = Bootstrap::new(
        identity,
        scope(),
        journal(root, Arc::clone(&fault)),
        /*capacity*/ 1,
    )
    .expect("transfer actual owner");
    let mut wrong_identity = identity.clone();
    wrong_identity.spawn_generation += 1;
    assert!(bootstrap.require_identity(&wrong_identity).is_err());
    let operation = expected.receipt.operation_id.clone();
    let digest = expected.receipt.semantic_request_digest;
    let mut queued = Box::pin(handle.query(operation.clone(), digest));
    assert!(
        queued
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    assert!(matches!(
        handle.query(operation.clone(), digest).await,
        Err(Error::Busy)
    ));
    drop(queued);
    let config = crate::AgentdConfig::load(
        identity.fleet_root.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
        identity.home_root.clone(),
        identity.run_root.clone(),
        identity.home_root.clone(),
        identity.workspace.clone(),
    )
    .expect("real config")
    .with_evidence_recovery_frontier_files(frontier, trust)
    .with_cell_evidence_runtime(bootstrap)
    .expect("configured owner");
    codex_utils_home_dir::set_process_codex_home_override(
        codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(&identity.home_root)
            .expect("home"),
    )
    .expect("main-equivalent home");
    let server = wiremock::MockServer::start().await;
    std::fs::write(identity.home_root.join("config.toml"), format!(
        "model='fixture'\nmodel_provider='fixture'\n[model_providers.fixture]\nname='local fixture'\nbase_url='{}'\nwire_api='responses'\nrequest_max_retries=0\n", server.uri()
    )).expect("local test provider config");
    let mut task = tokio::spawn(crate::run(
        config,
        codex_arg0::Arg0DispatchPaths {
            codex_self_exe: Some(
                codex_utils_cargo_bin::cargo_bin("codex").expect("actual Codex binary"),
            ),
            ..Default::default()
        },
    ));
    timeout(Duration::from_secs(/*secs*/ 10), async {
        loop {
            match handle.query(operation.clone(), digest).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Err(Error::NotReady) => break,
                Err(Error::Closed) => {
                    let outcome = (&mut task).await;
                    panic!("Starting generation owner closed; real run returned {outcome:?}");
                }
                result => panic!("Starting generation returned {result:?}"),
            }
        }
    })
    .await
    .expect("real run starts the owner");
    fixture
        .registry
        .compare_and_transition(
            &identity.agent_id,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )
        .expect("running");
    let observed = timeout(Duration::from_secs(/*secs*/ 20), async {
        loop {
            match handle.query(operation.clone(), digest).await {
                Err(Error::NotReady) => {
                    tokio::time::sleep(Duration::from_millis(/*millis*/ 20)).await
                }
                Err(Error::Closed) => {
                    let outcome = (&mut task).await;
                    panic!("Running generation owner closed; real run returned {outcome:?}");
                }
                result => break result.expect("real host export"),
            }
        }
    })
    .await
    .expect("actual App Server readiness");
    assert_eq!(observed, expected);
    assert_ne!(
        observed.shared_frame_anchor.checkpoint_digest,
        observed.receipt.checkpoint_after
    );
    assert!(matches!(
        handle
            .query(operation.clone(), d("wrong operation bytes"))
            .await,
        Err(Error::Owner(CellExecutionError::OperationConflict))
    ));
    fault.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        handle.query(operation.clone(), digest).await,
        Err(Error::Owner(CellExecutionError::OwnerUnavailable))
    ));
    fault.store(/*val*/ false, Ordering::SeqCst);
    assert_eq!(
        handle
            .query(operation.clone(), digest)
            .await
            .expect("fresh witness read"),
        expected
    );
    fixture
        .registry
        .compare_and_transition(
            &identity.agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .expect("draining");
    assert!(matches!(
        handle.query(operation.clone(), digest).await,
        Err(Error::NotReady)
    ));
    fixture
        .registry
        .compare_and_transition(
            &identity.agent_id,
            /*expected_generation*/ 3,
            AgentLifecycle::Stopped,
        )
        .expect("fence generation");
    assert!(
        timeout(Duration::from_secs(/*secs*/ 10), task)
            .await
            .expect("RuntimeTasks closes host")
            .expect("host join")
            .is_err()
    );
    assert!(matches!(
        handle.query(operation.clone(), digest).await,
        Err(Error::Closed)
    ));
    assert_eq!(
        ["journal", "witness"]
            .map(|name| std::fs::read(root.join(name)).expect("closed owner bytes")),
        original
    );
    let recovered = journal(root, fault);
    assert_eq!(
        recovered
            .witnessed_checkpoint(&scope(), &operation, digest)
            .expect("cold owner export"),
        expected
    );
}
