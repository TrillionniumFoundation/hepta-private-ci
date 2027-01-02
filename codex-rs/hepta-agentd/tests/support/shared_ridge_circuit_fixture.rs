//! Source rows, native fitting, signed artifact publication, and actual stores.

use super::*;
use codex_hepta_agentd::PreparedSharedRidgeInputV1;
use codex_hepta_agentd::SharedRidgeCandidateV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_paths::HeptaAgentLayout;
use std::sync::Arc;

#[allow(
    dead_code,
    reason = "reuse the original numerical and actual owner fixtures"
)]
#[path = "shared_ridge_fixture.rs"]
mod fit;
#[allow(
    dead_code,
    reason = "reuse actual signed artifact owner, not its tabular path"
)]
#[path = "terminal_publication_owner.rs"]
mod publication;

pub(super) const Q: i64 = 1 << 24;

pub(super) struct Head {
    root: tempfile::TempDir,
    pub(super) memory: Arc<CognitiveStore>,
    pub(super) memory_owner: CognitiveAccess,
    pub(super) current: SharedExperienceUseV1,
    experiment: Experiment,
    pub(super) profile: NumericObservationRidgeProfileV1,
    publication: publication::PublicationFixture,
    pub(super) artifacts: LearningArtifactOwnerService,
    pin: codex_hepta_agentd::SharedRidgeRestorePinV1,
    request: LearningArtifactPublishRequestV1,
}

impl Head {
    pub(super) async fn fit<const N: usize>(
        cell: &str,
        features: [&str; 3],
        actions: [&str; N],
        scale: i64,
        regularization: u64,
    ) -> Self {
        assert!(
            (2..=3).contains(&N),
            "two child labels or three router labels"
        );
        let profile = NumericObservationRidgeProfileV1::new(
            id(cell),
            features.into_iter().map(id).collect(),
            actions.into_iter().map(id).collect(),
            regularization,
        )
        .unwrap();
        let mut observations = vec![
            serde_json::json!({"decision_record_id": "second.decision", "features_q24": [scale, 0, 0]}),
            serde_json::json!({"decision_record_id": "first.decision", "features_q24": [-scale, 0, 0]}),
        ];
        if N == 3 {
            observations.push(serde_json::json!({
                "decision_record_id": "third.decision", "features_q24": [0, scale, 0]
            }));
        }
        let body = serde_json::json!({
            "schema": codex_hepta_agentd::SHARED_RIDGE_OBSERVATION_SCHEMA_V1,
            "feature_ids": features,
            "action_ids": actions.to_vec(),
            "observations": observations,
        });
        let Source {
            _root: root,
            store,
            owner: memory_owner,
            current,
            ..
        } = source_with_scope(
            "00000000-0000-4000-8000-000000000021",
            &body.to_string(),
            &profile.parameter_scope().unwrap(),
        )
        .await;
        let experiment = Experiment::new_with_candidates(&current, actions, profile.action_ids());
        let memory = Arc::new(store);
        let replay = replay(memory.clone(), &current);
        let prepared: PreparedSharedRidgeInputV1 = replay
            .prepare_ridge(
                current.policy_id(),
                &experiment.owner,
                &experiment.dataset,
                profile.clone(),
                experiment.signed.clone(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        let (state, plan) = fit::plan(&prepared, &profile, &current);
        let candidate: SharedRidgeCandidateV1 = replay
            .fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
            .await
            .unwrap();
        let publication = publication::PublicationFixture::new(id("ridge-trainer"));
        let mut artifacts = LearningArtifactOwnerService::open(publication.config.clone()).unwrap();
        let parent = publication.parameter_request(
            &artifacts,
            candidate.pin().numerical.parent_manifest.manifest.clone(),
            encode_cell_head_payload_v1(&profile.prior_head().unwrap()),
            /*sequence*/ 1,
        );
        artifacts.publish(parent).unwrap();
        let request = publication.parameter_request(
            &artifacts,
            fit::child_manifest(&candidate),
            candidate.payload().to_vec(),
            /*sequence*/ 2,
        );
        replay
            .publish_ridge(
                &candidate,
                &experiment.owner,
                &mut artifacts,
                request.clone(),
            )
            .await
            .unwrap();
        Self {
            root,
            memory,
            memory_owner,
            current,
            experiment,
            profile,
            publication,
            artifacts,
            pin: candidate.restore_pin(),
            request,
        }
    }

    pub(super) fn replay(&self) -> AgentdSharedReplayHostV1 {
        replay(self.memory.clone(), &self.current)
    }

    pub(super) fn owners(&self) -> SharedRidgeCircuitOwnersV1<'_> {
        SharedRidgeCircuitOwnersV1 {
            cell_id: self.profile.cell_id().clone(),
            ledger: &self.experiment.owner,
            artifacts: &self.artifacts,
        }
    }

    pub(super) async fn member(&self) -> SharedRidgeCircuitMemberV1 {
        let replay = self.replay();
        let (snapshot, payload) = self
            .publication
            .parameter_files(&self.artifacts, &self.request);
        let model = replay
            .load_ridge(
                &self.pin,
                &self.experiment.owner,
                &self.artifacts,
                &self.request,
                snapshot,
                payload,
                /*now*/ 50,
            )
            .await
            .unwrap();
        SharedRidgeCircuitMemberV1 { replay, model }
    }

    /// Close the actual Memory, Ledger and artifact owners, retaining expected
    /// metadata only. This is owner reopening, not a new-process restore codec.
    pub(super) async fn cold_reopen(self) -> Self {
        let Self {
            root,
            memory,
            memory_owner,
            current,
            experiment,
            profile,
            publication,
            artifacts,
            pin,
            request,
        } = self;
        assert_eq!(
            Arc::strong_count(&memory),
            1,
            "all previous Replay hosts were dropped"
        );
        drop(memory);
        let Experiment {
            _files,
            owner,
            dataset,
            records,
            signed,
        } = experiment;
        let frontier = owner.witness_frontier().unwrap();
        drop(owner);
        let owner = _files.recover_writer(/*limit*/ 64, frontier);
        let experiment = Experiment {
            _files,
            owner,
            dataset,
            records,
            signed,
        };
        drop(artifacts);
        let fleet = HeptaFleetRoot::parse(root.path().join("fleet").canonicalize().unwrap())
            .unwrap()
            .layout();
        let memory = Arc::new(
            CognitiveStore::open(&fleet.agent(current.owner_id()))
                .await
                .unwrap(),
        );
        let mut config = publication.config.clone();
        config.required_current_head = Some(request.signed_current_head.clone());
        let artifacts = LearningArtifactOwnerService::open(config).unwrap();
        Self {
            root,
            memory,
            memory_owner,
            current,
            experiment,
            profile,
            publication,
            artifacts,
            pin,
            request,
        }
    }
}

fn replay(
    memory: Arc<CognitiveStore>,
    current: &SharedExperienceUseV1,
) -> AgentdSharedReplayHostV1 {
    let SharedExperiencePurposeV1::Replay {
        parameter_scope, ..
    } = current.purpose()
    else {
        panic!("fixture requires Replay")
    };
    AgentdSharedReplayHostV1::new(
        memory,
        current.consumer().clone(),
        parameter_scope.clone(),
        current.consumer().agent_id().clone(),
    )
    .unwrap()
}

pub(super) async fn heads() -> Vec<Head> {
    vec![
        Head::fit(
            "router",
            ["x", "y", "z"],
            ["route-a", "route-b", "abstain"],
            Q,
            Q as u64,
        )
        .await,
        Head::fit("child-a", ["x", "y", "z"], ["read", "abstain"], Q, Q as u64).await,
        // This genuine fitted head is valid but overflows on |x| = 8. An
        // unselected eager child evaluation would therefore fail the good path.
        Head::fit(
            "child-b",
            ["x", "y", "z"],
            ["read", "abstain"],
            Q / 8,
            (Q / 4096) as u64,
        )
        .await,
    ]
}

pub(super) fn config() -> SharedRidgeCircuitConfigV1 {
    SharedRidgeCircuitConfigV1 {
        circuit_id: "source-aware-ridge-circuit".into(),
        version: 1,
        abstain_edge: id("route-abstain"),
        abstain_node: id("exit-abstain"),
        resource_profile_digest: Sha256Digest::for_bytes(b"test-read-only-resource"),
        minimum_margin_q24: Q / 4,
    }
}

pub(super) fn owners(heads: &[Head]) -> Vec<SharedRidgeCircuitOwnersV1<'_>> {
    heads.iter().map(Head::owners).collect()
}

pub(super) async fn bind(heads: &[Head]) -> LoadedSharedRidgeCircuitV1 {
    LoadedSharedRidgeCircuitV1::bind(
        config(),
        heads[0].member().await,
        vec![
            SharedRidgeCircuitBranchV1 {
                edge_id: id("route-a"),
                member: heads[1].member().await,
            },
            SharedRidgeCircuitBranchV1 {
                edge_id: id("route-b"),
                member: heads[2].member().await,
            },
        ],
        &owners(heads),
        /*now*/ 50,
    )
    .await
    .unwrap()
}

pub(super) const TIME: SharedRidgeCircuitTimeV1 = SharedRidgeCircuitTimeV1 {
    model_now: 50,
    automation_now_ms: 20,
};

pub(super) struct Automation {
    _root: tempfile::TempDir,
    pub(super) layout: HeptaAgentLayout,
    pub(super) store: AutomationStore,
    pub(super) fence: TaskFlowFence,
}

impl Automation {
    pub(super) async fn new(heads: &[Head]) -> Self {
        let root = tempfile::tempdir().unwrap();
        let agent = heads[0].current.consumer().agent_id().clone();
        let layout = HeptaFleetRoot::parse(root.path().to_path_buf())
            .unwrap()
            .layout()
            .agent(&agent);
        let store = AutomationStore::open(&layout).await.unwrap();
        let fence = TaskFlowFence::new(agent, "ridge-circuit-host", 1, 1, "ridge-fence").unwrap();
        Self {
            _root: root,
            layout,
            store,
            fence,
        }
    }

    pub(super) async fn start(
        &self,
        run: &str,
        circuit: &LoadedSharedRidgeCircuitV1,
        input: &codex_hepta_agentd::SharedRidgeCircuitInputV1,
    ) -> CircuitActivationV2 {
        let definition = circuit.definition();
        self.store
            .register_circuit_definition_v2(definition, /*registered_at_ms*/ 10)
            .await
            .unwrap();
        let digest = Sha256Digest::for_bytes(b"qualified-fleet-lease");
        let lease = CircuitFleetLeaseRefV1 {
            allocation_id: "test-allocation".into(),
            host_id: "test-host".into(),
            host_generation: 1,
            authority_epoch: 1,
            lease_generation: 1,
            expires_at_ms: 10_000,
            semantic_digest: digest.clone(),
            verified_use_witness_digest: digest.clone(),
            resource_profile_digest: definition.resource_profile_digest.clone(),
            remaining_projection_digest: digest,
        };
        self.store
            .start_circuit_run_v2(
                run,
                definition,
                input.input_digest(),
                &lease,
                /*now_ms*/ 10,
            )
            .await
            .unwrap();
        self.store
            .claim_next_circuit_activation_v2(
                run,
                &self.fence,
                /*now_ms*/ 10,
                /*lease_duration_ms*/ 100,
            )
            .await
            .unwrap()
            .unwrap()
    }

    pub(super) async fn reopen(&mut self) {
        self.store.close().await;
        self.store = AutomationStore::open(&self.layout).await.unwrap();
    }
}

pub(super) async fn fault(
    store: &AutomationStore,
    run: &str,
    activation_id: u32,
) -> sqlx::SqliteConnection {
    use sqlx::Connection;
    let mut connection = sqlx::SqliteConnection::connect_with(
        &sqlx::sqlite::SqliteConnectOptions::new()
            .filename(store.path())
            .foreign_keys(true),
    )
    .await
    .unwrap();
    sqlx::raw_sql(
        "CREATE TABLE test_fault_target(owner_agent_id TEXT, run_id TEXT, activation_id INTEGER);
         CREATE TABLE test_fault_parent(id INTEGER PRIMARY KEY);
         CREATE TABLE test_fault_rows(parent_id INTEGER NOT NULL,
           FOREIGN KEY(parent_id) REFERENCES test_fault_parent(id) DEFERRABLE INITIALLY DEFERRED);
         CREATE TRIGGER test_deferred_commit_failure AFTER UPDATE OF state ON circuit_v2_activations
         WHEN OLD.state = 'claimed' AND NEW.state = 'completed' AND EXISTS (
           SELECT 1 FROM test_fault_target t WHERE t.owner_agent_id = NEW.owner_agent_id
             AND t.run_id = NEW.run_id AND t.activation_id = NEW.activation_id)
         BEGIN INSERT INTO test_fault_rows(parent_id) VALUES(1); END;",
    )
    .execute(&mut connection)
    .await
    .unwrap();
    sqlx::query("INSERT INTO test_fault_target VALUES (?, ?, ?)")
        .bind(store.owner_agent_id().as_str())
        .bind(run)
        .bind(i64::from(activation_id))
        .execute(&mut connection)
        .await
        .unwrap();
    connection
}

pub(super) async fn clear_fault(connection: &mut sqlx::SqliteConnection) {
    sqlx::query("DELETE FROM test_fault_target")
        .execute(connection)
        .await
        .unwrap();
}

#[path = "shared_ridge_restore_circuit.rs"]
mod restore_circuit;
