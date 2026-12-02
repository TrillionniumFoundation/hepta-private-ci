//! Synthetic numerical driver with real Cell, Fleet, SQLite and Agentd owners.

#[path = "cell_circuit_shared_runtime_tests.rs"]
mod shared_tests;

use super::*;
use pretty_assertions::assert_eq;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

pub(super) const Q: i64 = 1 << 24;
pub(super) fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis()
        .try_into()
        .unwrap()
}
fn sha(label: &str) -> Sha256Digest {
    Sha256Digest::for_bytes(label.as_bytes())
}

pub(super) enum EncoderMode {
    Ready,
    IndeterminateOnce,
}

struct Encoder {
    calls: Arc<AtomicUsize>,
    mode: EncoderMode,
}
impl SharedEncoderDriver for Encoder {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if matches!(
            std::mem::replace(&mut self.mode, EncoderMode::Ready),
            EncoderMode::IndeterminateOnce
        ) {
            return Err(SharedEncoderDriverError::Indeterminate);
        }
        let feature_vector_q24 = vec![r.input_features_q24[0]];
        Ok(SharedEncoderOutputV1 {
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&feature_vector_q24),
            feature_vector_q24,
        })
    }
}

struct CountedWitness {
    file: FileAnchorWitnessStore,
    fault: Arc<AtomicBool>,
    reads: Arc<AtomicUsize>,
}
impl AnchorWitnessStore for CountedWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.reads.fetch_add(1, Ordering::SeqCst);
        if self.fault.load(Ordering::SeqCst) {
            Err(WitnessStoreError::Conflict)
        } else {
            self.file.current()
        }
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.file.compare_and_swap(expected, next)
    }
}

fn reopen_counted(
    root: &Path,
    fault: Arc<AtomicBool>,
    reads: Arc<AtomicUsize>,
) -> CellOwnerJournalV1<CountedWitness> {
    let file = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(root.join(name))
            .unwrap()
    };
    let witness = FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("shared journal"),
            objective_digest: d("objective"),
        },
        Generation::new(1).unwrap(),
        64,
    )
    .unwrap();
    CellOwnerJournalV1::open(
        file("journal"),
        CountedWitness {
            file: witness,
            fault,
            reads,
        },
        vec![CellJournalPartitionV1 {
            scope: scope(),
            definition: definition(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        64,
    )
    .unwrap()
}

fn cold_head(calls: Arc<AtomicUsize>, mode: EncoderMode) -> FrozenCellActionHeadV1<Encoder> {
    let generation = Generation::new(1).unwrap();
    let encoder = d("fixture-cell-circuit-encoder");
    let weights = vec![Q, 0, 0];
    let bias = vec![Q, Q / 2, 0];
    let digest = canonical_cell_head_digest_v1(
        &id("decide-head"),
        generation,
        encoder,
        1,
        1,
        &weights,
        &bias,
        Q,
    );
    let head = CellHeadV1::new(
        id("decide-head"),
        generation,
        encoder,
        digest,
        1,
        1,
        weights,
        bias,
        Q,
    )
    .unwrap();
    let bytes = CellHeadArtifactV1::from_head(head).to_bytes().unwrap();
    FrozenCellActionHeadV1::from_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: definition().semantic_digest().unwrap(),
            source_input_width: 5,
            candidate_ids: vec![id("action-success")],
        },
        SharedEncoderOwnerV1::new(encoder, generation, Encoder { calls, mode }).unwrap(),
    )
    .unwrap()
}

fn plan() -> crate::CellCircuitRoutePlanV1 {
    crate::CellCircuitRoutePlanV1 {
        source_scope: scope(),
        observe_node_id: "observe".into(),
        decide_node_id: "decide".into(),
        observe_edge_id: "observe-decide".into(),
        action_edge_ids: vec!["action-success".into()],
        abstain_edge_id: "action-abstain".into(),
    }
}

fn circuit_definition(
    binding: &CellActionHeadBindingV1,
    plan: &crate::CellCircuitRoutePlanV1,
) -> CircuitDefinitionV2 {
    let schema = sha("fixture-circuit-evidence");
    let port = |name| CircuitPortV2::new(name, schema.clone()).unwrap();
    CircuitDefinitionV2::new(
        "fixture-cell-action",
        1,
        None,
        None,
        "observe",
        vec![
            CircuitNodeV2::new("observe", CircuitNodeRoleV2::Observe)
                .with_ports(vec![], vec![port("out")]),
            CircuitNodeV2::new("decide", CircuitNodeRoleV2::Decide)
                .with_ports(vec![port("in")], vec![port("out")]),
            CircuitNodeV2::new("success", CircuitNodeRoleV2::ExitSuccess)
                .with_ports(vec![port("in")], vec![]),
            CircuitNodeV2::new("abstain", CircuitNodeRoleV2::ExitAbstain)
                .with_ports(vec![port("in")], vec![]),
        ],
        vec![
            CircuitEdgeV2::new("observe-decide", "observe", "out", "decide", "in"),
            CircuitEdgeV2::new("action-success", "decide", "out", "success", "in"),
            CircuitEdgeV2::new("action-abstain", "decide", "out", "abstain", "in"),
        ],
        vec![],
        plan.policy_digest(binding).unwrap(),
        Sha256Digest::parse(binding.spec.artifact_digest.to_string()).unwrap(),
        sha("fixture-bounded-resources"),
        1,
        8,
    )
    .unwrap()
}

pub(super) struct Running {
    _temp: tempfile::TempDir,
    _server: wiremock::MockServer,
    pub(super) identity: AgentdIdentity,
    registry: FleetRegistry,
    task: Option<tokio::task::JoinHandle<Result<(), crate::AgentdError>>>,
    draining: bool,
    pub(super) store: AutomationStore,
    pub(super) handle: crate::AgentdCellCircuitHandleV1,
    pub(super) fault: Arc<AtomicBool>,
    pub(super) witness_reads: Arc<AtomicUsize>,
    pub(super) forwards: Arc<AtomicUsize>,
    pub(super) expected: CellWitnessedCheckpointV1,
    pub(super) lookup: crate::CellCircuitObserveRequestV1,
    pub(super) binding: CellActionHeadBindingV1,
    pub(super) circuit: CircuitDefinitionV2,
    pub(super) fence: TaskFlowFence,
}

impl Running {
    pub(super) async fn start() -> Self {
        Self::start_with_encoder(EncoderMode::Ready).await
    }

    pub(super) async fn start_with_encoder(mode: EncoderMode) -> Self {
        let RuntimeFixture {
            _temp,
            state,
            registry,
            identity,
        } = runtime_fixture();
        drop(state);
        let fault = Arc::new(AtomicBool::new(false));
        let mut original = journal(_temp.path(), Arc::clone(&fault));
        let expected = seed(&mut original);
        drop(original);
        let witness_reads = Arc::new(AtomicUsize::new(0));
        let (evidence, source) = Bootstrap::new(
            &identity,
            scope(),
            reopen_counted(_temp.path(), Arc::clone(&fault), Arc::clone(&witness_reads)),
            4,
        )
        .unwrap();
        let forwards = Arc::new(AtomicUsize::new(0));
        let head = cold_head(Arc::clone(&forwards), mode);
        let binding = head.binding().clone();
        let plan = plan();
        let circuit = circuit_definition(&binding, &plan);
        let (bootstrap, handle) =
            crate::AgentdCellCircuitBootstrapV1::new(&identity, source.clone(), head, plan, 4)
                .unwrap();
        let config = crate::AgentdConfig::load(
            identity.fleet_root.clone(),
            identity.agent_id.clone(),
            identity.spawn_generation,
            identity.home_root.clone(),
            identity.run_root.clone(),
            identity.home_root.clone(),
            identity.workspace.clone(),
        )
        .unwrap()
        .with_cell_evidence_runtime(evidence)
        .unwrap()
        .with_cell_circuit_runtime(bootstrap)
        .unwrap();
        codex_utils_home_dir::set_process_codex_home_override(
            codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(&identity.home_root)
                .unwrap(),
        )
        .unwrap();
        let server = wiremock::MockServer::start().await;
        std::fs::write(identity.home_root.join("config.toml"), format!(
            "model='fixture'\nmodel_provider='fixture'\n[model_providers.fixture]\nname='local fixture'\nbase_url='{}'\nwire_api='responses'\nrequest_max_retries=0\n", server.uri())).unwrap();
        let mut task = tokio::spawn(crate::run(
            config,
            codex_arg0::Arg0DispatchPaths {
                codex_self_exe: Some(
                    codex_utils_cargo_bin::cargo_bin("codex").expect("actual Codex binary"),
                ),
                ..Default::default()
            },
        ));
        let operation = expected.receipt.operation_id.clone();
        let digest = expected.receipt.semantic_request_digest;
        timeout(Duration::from_secs(10), async {
            loop {
                match source.query(operation.clone(), digest).await {
                    Err(Error::Busy) => tokio::task::yield_now().await,
                    Err(Error::NotReady) => break,
                    Err(Error::Closed) => {
                        panic!("Cell Circuit startup closed: {:?}", (&mut task).await)
                    }
                    value => panic!("Starting generation returned {value:?}"),
                }
            }
        })
        .await
        .expect("real owners start");
        registry
            .compare_and_transition(&identity.agent_id, 1, AgentLifecycle::Running)
            .unwrap();
        timeout(Duration::from_secs(20), async {
            loop {
                match source.query(operation.clone(), digest).await {
                    Err(Error::NotReady) => tokio::time::sleep(Duration::from_millis(20)).await,
                    value => {
                        assert_eq!(value.expect("actual source owner"), expected);
                        break;
                    }
                }
            }
        })
        .await
        .expect("actual App Server readiness");
        let store = AutomationStore::open(&identity.layout).await.unwrap();
        store
            .register_circuit_definition_v2(&circuit, now())
            .await
            .unwrap();
        let fence = TaskFlowFence::new(
            identity.agent_id.clone(),
            "cell-circuit-fixture-owner",
            1,
            1,
            "cell-circuit-fixture-fence",
        )
        .unwrap();
        let lookup = crate::CellCircuitObserveRequestV1 {
            operation_id: operation.to_string(),
            semantic_request_digest: digest.into_array(),
            checkpoint_digest: expected.receipt.checkpoint_after.into_array(),
        };
        Self {
            _temp,
            _server: server,
            identity,
            registry,
            task: Some(task),
            draining: false,
            store,
            handle,
            fault,
            witness_reads,
            forwards,
            expected,
            lookup,
            binding,
            circuit,
            fence,
        }
    }

    pub(super) async fn new_run(&self, run_id: &str) -> crate::CellCircuitAdvanceRequestV1 {
        let at = now();
        let lease = CircuitFleetLeaseRefV1 {
            allocation_id: "fixture-allocation".into(),
            host_id: "fixture-host".into(),
            host_generation: 1,
            authority_epoch: 1,
            lease_generation: 1,
            expires_at_ms: at + 300_000,
            semantic_digest: sha("fixture-fleet-semantic"),
            verified_use_witness_digest: sha("fixture-fleet-witness"),
            resource_profile_digest: self.circuit.resource_profile_digest.clone(),
            remaining_projection_digest: sha("fixture-remaining"),
        };
        self.store
            .start_circuit_run_v2(
                run_id,
                &self.circuit,
                &self.lookup.input_digest().unwrap(),
                &lease,
                at,
            )
            .await
            .unwrap();
        self.claim(run_id).await
    }

    pub(super) async fn claim(&self, run_id: &str) -> crate::CellCircuitAdvanceRequestV1 {
        let activation = self
            .store
            .claim_next_circuit_activation_v2(run_id, &self.fence, now(), 120_000)
            .await
            .unwrap()
            .unwrap();
        crate::CellCircuitAdvanceRequestV1 {
            run_id: run_id.into(),
            activation_id: activation.activation_id,
            fence: self.fence.clone(),
            observation: (activation.node_id == "observe").then(|| self.lookup.clone()),
        }
    }

    pub(super) fn drain(&mut self) {
        if !self.draining {
            self.registry
                .compare_and_transition(&self.identity.agent_id, 2, AgentLifecycle::Draining)
                .unwrap();
            self.draining = true;
        }
    }
    pub(super) async fn stop(&mut self) {
        self.drain();
        self.registry
            .compare_and_transition(&self.identity.agent_id, 3, AgentLifecycle::Stopped)
            .unwrap();
        assert!(
            timeout(Duration::from_secs(10), self.task.take().unwrap())
                .await
                .unwrap()
                .unwrap()
                .is_err()
        );
    }
}
