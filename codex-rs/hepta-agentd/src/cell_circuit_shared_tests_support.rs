//! Shared owner fixture: synthetic numerical driver, real host/Cell/Fleet/SQLite.

use super::*;
use pretty_assertions::assert_eq;

pub(super) fn cold_shared(
    calls: Arc<AtomicUsize>,
    mode: EncoderMode,
) -> FrozenCellActionHeadBatchV1<Encoder> {
    let generation = Generation::new(1).unwrap();
    let encoder = d("fixture-cell-circuit-encoder");
    let artifacts = (0..2)
        .map(|index| {
            let cell = id(&format!("shared-head-{index}"));
            let weights = vec![Q, 0, 0];
            let bias = vec![(index + 1) * Q, Q / 2, 0];
            let digest =
                canonical_cell_head_digest_v1(&cell, generation, encoder, 1, 1, &weights, &bias, Q);
            CellHeadArtifactV1::from_head(
                CellHeadV1::new(cell, generation, encoder, digest, 1, 1, weights, bias, Q).unwrap(),
            )
            .to_bytes()
            .unwrap()
        })
        .collect::<Vec<_>>();
    let specs = artifacts
        .iter()
        .map(|bytes| CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(bytes),
            source_profile_digest: definition().semantic_digest().unwrap(),
            source_input_width: 5,
            candidate_ids: vec![id("action-success")],
        })
        .collect::<Vec<_>>();
    let entries = artifacts
        .iter()
        .zip(&specs)
        .map(|(bytes, spec)| CellActionHeadBatchEntryV1 {
            artifact_bytes: bytes,
            spec,
        })
        .collect::<Vec<_>>();
    FrozenCellActionHeadBatchV1::from_bytes(
        &entries,
        CellActionHeadBatchSourceV1 {
            scope: scope(),
            source_frontier: d("frontier"),
            projection_recipe_digest: Digest32::of_bytes(
                CELL_ACTION_HEAD_INPUT_RECIPE_V1.as_bytes(),
            ),
        },
        CellActionHeadBatchBudgetV1 {
            max_head_products: 6,
        },
        SharedEncoderOwnerV1::new(encoder, generation, Encoder { calls, mode }).unwrap(),
    )
    .unwrap()
}

pub(super) struct SharedRunning {
    _temp: tempfile::TempDir,
    _server: wiremock::MockServer,
    pub(super) identity: AgentdIdentity,
    registry: FleetRegistry,
    task: Option<tokio::task::JoinHandle<Result<(), crate::AgentdError>>>,
    draining: bool,
    pub(super) store: AutomationStore,
    pub(super) handle: crate::AgentdSharedCellCircuitHandleV1,
    pub(super) fault: Arc<AtomicBool>,
    pub(super) witness_reads: Arc<AtomicUsize>,
    pub(super) forwards: Arc<AtomicUsize>,
    pub(super) expected: CellWitnessedCheckpointV1,
    pub(super) lookup: crate::CellCircuitObserveRequestV1,
    pub(super) binding: CellActionHeadBatchBindingV1,
    pub(super) circuits: Vec<CircuitDefinitionV2>,
    pub(super) fence: TaskFlowFence,
}

impl SharedRunning {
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
        let head = cold_shared(Arc::clone(&forwards), mode);
        let binding = head.binding().clone();
        let plans = vec![plan(), plan()];
        let circuits = binding
            .heads
            .iter()
            .zip(&plans)
            .enumerate()
            .map(|(index, (binding, plan))| {
                let old = circuit_definition(binding, plan);
                CircuitDefinitionV2::new(
                    format!("shared-fixture-{index}"),
                    old.version,
                    old.predecessor_digest,
                    old.compatibility_source_digest,
                    old.entry_node,
                    old.nodes,
                    old.edges,
                    old.capability_set,
                    old.route_policy_digest,
                    old.parameter_bundle_digest,
                    old.resource_profile_digest,
                    old.max_rounds,
                    old.max_activations,
                )
                .unwrap()
            })
            .collect::<Vec<_>>();
        let (bootstrap, handle) = crate::AgentdSharedCellCircuitBootstrapV1::new(
            &identity,
            source.clone(),
            head,
            plans,
            4,
        )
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
        .with_shared_cell_circuit_runtime(bootstrap)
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
        for circuit in &circuits {
            store
                .register_circuit_definition_v2(circuit, now())
                .await
                .unwrap();
        }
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
            circuits,
            fence,
        }
    }

    pub(super) async fn new_run(
        &self,
        member: usize,
        run_id: &str,
    ) -> crate::CellCircuitAdvanceRequestV1 {
        self.new_run_with_lookup(member, run_id, &self.lookup).await
    }

    pub(super) async fn new_run_with_lookup(
        &self,
        member: usize,
        run_id: &str,
        lookup: &crate::CellCircuitObserveRequestV1,
    ) -> crate::CellCircuitAdvanceRequestV1 {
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
            resource_profile_digest: self.circuits[member].resource_profile_digest.clone(),
            remaining_projection_digest: sha("fixture-remaining"),
        };
        self.store
            .start_circuit_run_v2(
                run_id,
                &self.circuits[member],
                &lookup.input_digest().unwrap(),
                &lease,
                at,
            )
            .await
            .unwrap();
        let mut request = self.claim(run_id).await;
        request.observation = Some(lookup.clone());
        request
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
