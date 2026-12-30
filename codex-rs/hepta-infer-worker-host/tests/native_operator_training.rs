#![cfg(unix)]
//! Real native capture and original owner consumers, with an authored synthetic
//! provider. This does not qualify production FinalUse, Memory cold recovery,
//! real-user utility, adoption or Proof of Useful Work.

use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnItemsView;
use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_agentd::HostCurrentCutMemoryV1;
use codex_hepta_agentd::HostMemoryRecoveryScopeV1;
use codex_hepta_agentd::MemoryCurrentCutFrontierV1;
use codex_hepta_agentd::RegistryMemoryAuthorityV1;
use codex_hepta_agentd::host_memory_recovery_binding_v1;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_infer_worker_host::production_metrics::open_metrics_bound_native_control_v1;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingBudgetV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingColdRouteV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingStatusV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

#[path = "support/operator_training_fixture.rs"]
mod fixture;
#[path = "../src/operator_action_sample.rs"]
mod operator_action_sample;
#[path = "../src/operator_memory_training.rs"]
mod operator_memory_training;
#[path = "support/operator_training_owners.rs"]
mod training_owners;

use fixture::digest;
use fixture::id;
use operator_action_sample as score_semantics;
use operator_action_sample::NativeActionMemoryIngressV1;
use operator_action_sample::NativeCalibratedDatasetV1;
use operator_action_sample::OperatorResult;
use operator_action_sample::OperatorSampleUseV1;
use operator_action_sample::PreparedCalibratedTaskInputV1;
use operator_action_sample::PreparedCalibratedTaskV1;
use operator_memory_training::OperatorLearningTargetV1;
use operator_memory_training::OperatorTrainingAttemptV1;
use operator_memory_training::SingleUserLearningOwnersV1;
use operator_memory_training::train_native_action_dataset_v1;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_operator_private_pairs_enter_real_memory_and_model_consumers_then_cold_readback()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_TEST_ARTIFACT_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        temporary.path().canonicalize()?
    };
    let runtime_root = temporary.path().canonicalize()?;
    let utilities = [-7, -3, 3, 7, -5, 5];
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_sequence(
        &provider,
        utilities
            .iter()
            .enumerate()
            .map(|(index, value)| {
                fixture::response(
                    index,
                    if *value < 0 {
                        "{\"action_id\":\"route:b\"}"
                    } else {
                        "{\"action_id\":\"route:a\"}"
                    },
                )
            })
            .collect(),
    )
    .await;
    let result: OperatorResult<()> = async {
        let codex = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
            PathBuf::from(path)
        } else if codex_utils_cargo_bin::runfiles_available() {
            codex_utils_cargo_bin::resolve_bazel_runfile(Some("codex-rs/cli"), Path::new("codex"))?
        } else {
            codex_utils_cargo_bin::cargo_bin("codex")?
        };
        let host = CognitiveTestHost::start(
            runtime_root.join("h"),
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
            fixture::MODEL,
            &format!("{}/v1", provider.uri()),
            &codex,
        )
        .await?;
        let config = NativeWorkerConfig {
            agentd_socket: host.control_socket().into(),
            agent_id: host.agent_id().clone(),
            generation: 1,
            model: fixture::MODEL.into(),
            timeout: Duration::from_secs(20),
        };
        let (authorizer, issuer) =
            training_owners::fixture_authorizer(&runtime_root, utilities.len())?;
        let owner = Arc::new(
            NativeTurnObservationOwnerV1::new(
                host.agent_id().clone(),
                /*generation*/ 1,
                fixture::MODEL.into(),
                NativeTurnCaptureCapacityV1 {
                    maximum_records: 6,
                    maximum_payload_bytes: 2 * 1024 * 1024,
                },
            )?
            .with_final_answer_capture(),
        );
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: config.agentd_socket.clone(),
            agent_id: config.agent_id.clone(),
            generation: config.generation,
            model: config.model.clone(),
            timeout: config.timeout,
        })?
        .with_turn_start_authorizer(authorizer)
        .with_observation_owner(owner.clone())?;
        let mut control = open_metrics_bound_native_control_v1(
            &root.join("inference.journal"),
            /*capacity*/ 16_384,
        )?;
        let (parent, binding, plan) = training_owners::parent()?;
        let make_task = |index, utility, usage| {
            PreparedCalibratedTaskV1::new(PreparedCalibratedTaskInputV1 {
                config: &config,
                request: &fixture::request(index, utility)?,
                profile_spec: fixture::profile_spec()?,
                ordered_candidates: fixture::options()?,
                instruction: fixture::INSTRUCTION.into(),
                score_semantics: fixture::SCORE_SEMANTICS,
                usage,
                operator_context: "",
            })
        };
        let training = make_task(
            /*index*/ 0,
            /*utility*/ -7,
            OperatorSampleUseV1::Training,
        )?;
        let retention = make_task(
            /*index*/ 0,
            /*utility*/ -7,
            OperatorSampleUseV1::Retention,
        )?;
        assert_eq!(
            training.prompt(),
            retention.prompt(),
            "split must not reach the teacher"
        );
        assert_ne!(
            training.prepared_record_bytes(),
            retention.prepared_record_bytes()
        );
        assert_eq!(
            training.input_digest(),
            retention.input_digest(),
            "the training split must not change the original input identity"
        );
        let mut tasks = Vec::new();
        for (index, utility) in utilities.into_iter().enumerate() {
            let usage = if index < 4 {
                OperatorSampleUseV1::Training
            } else {
                OperatorSampleUseV1::Retention
            };
            let task = make_task(index, utility, usage)?;
            fixture::persist(
                &root.join(format!("prepared-{index}.json")),
                task.prepared_record_bytes(),
            )?;
            tasks.push(task);
        }
        assert!(
            calls.requests().is_empty(),
            "freeze all original assignments before calling the provider"
        );
        let cancel = CancellationToken::new();
        let mut samples = Vec::new();
        for (index, task) in tasks.into_iter().enumerate() {
            let request_id = task.request_id().to_string();
            let result = driver
                .run(
                    &mut control,
                    NativeAdmission {
                        request_id: request_id.clone(),
                        maximum_in_flight: 1,
                    },
                    task.prompt().into(),
                    /*context_query*/ None,
                    &cancel,
                )
                .await?;
            if !control.flush_production_metrics() {
                return Err("production metrics did not commit; reconcile without replay".into());
            }
            assert!(result.succeeded());
            let capture = owner
                .get(&request_id)?
                .ok_or("missing private native capture")?;
            let terminal: TurnCompletedNotification =
                serde_json::from_slice(capture.terminal_payload())?;
            assert_eq!(terminal.turn.items_view, TurnItemsView::Summary);
            let final_answer = capture.final_answer()?;
            // Save the original observed bytes before any pairing/dataset refusal.
            fixture::persist(
                &root.join(format!("captured-{index}.json")),
                &serde_json::to_vec(&(
                    "synthetic-native-operator-capture-v1",
                    std::str::from_utf8(capture.request_payload())?,
                    std::str::from_utf8(capture.terminal_payload())?,
                    std::str::from_utf8(capture.output_payload())?,
                    std::str::from_utf8(final_answer.item_completed_payload())?,
                    final_answer.digest().into_array(),
                ))?,
            )?;
            let sample = task.observe(&capture)?;
            fixture::persist(
                &root.join(format!("paired-{index}.json")),
                sample.evidence_bytes(),
            )?;
            samples.push(sample);
        }
        assert_eq!(calls.requests().len(), 6);
        assert_eq!(owner.final_answer_refusals()?, 0);
        timeout(Duration::from_secs(5), issuer).await???;
        let scope = CellScopeV1 {
            agent_id: id(host.agent_id().as_str())?,
            cell_id: parent.head().cell_id().clone(),
            run_id: id("single-operator-fixture-run")?,
            principal_digest: digest("explicit-single-operator-fixture"),
        };
        // This stage now uses the formal current-cut owner. The older stage's
        // published fresh-store result is not relabeled as recovery coverage.
        let memory_root = root.join("memory");
        fixture::private_directory(&memory_root)?;
        fixture::private_directory(&memory_root.join("agents"))?;
        let memory_layout = HeptaFleetRoot::parse(memory_root)?
            .layout()
            .agent(host.agent_id());
        fixture::private_directory(memory_layout.agent_root())?;
        let access = CognitiveAccess::agent_private(host.agent_id().clone());
        let consumer = FederationConsumerAccess::new(
            host.agent_id().clone(),
            Sha256Digest::for_bytes(b"fixture-workspace"),
        );
        let floor = Arc::new(FileAuthorityFrontierStoreV1::create(
            fixture::private_directory(&root.join("clock-custody"))?,
            "operator-clock".into(),
            /*initial*/ 0_u64,
        )?);
        let clock: Arc<dyn AuthorityClock> = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            "operator-clock".into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(60),
                maximum_wall_clock_skew: Duration::from_secs(2),
            },
            floor,
        )?);
        let model_frontier = Arc::new(FileAuthorityFrontierStoreV1::create(
            fixture::private_directory(&root.join("model-custody"))?,
            "operator-model".into(),
            AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
        )?);
        fixture::private_directory(&root.join("model-state"))?;
        let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &root.join("model-state"),
            "operator-model".into(),
            clock.clone(),
            model_frontier,
        )?;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = CellHeadMemoryReplayTargetV1::new(&parent, &binding, &scope)?.purpose(&consumer)?
        else {
            return Err("fixture target must be Replay".into());
        };
        let recovery = HostMemoryRecoveryScopeV1 {
            principal_id: "explicit-single-operator-fixture".into(),
            registry_owner_id: registry.owner_id().into(),
            owner_epoch: 1,
            cut_owner_id: "operator-memory-cut".into(),
            independent_custody_digest: Sha256Digest::for_bytes(b"retained-memory-custody"),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: parameter_scope,
        };
        let issued_at = clock.now_unix_ms()?;
        registry.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: "formal-fixture-memory-owner".into(),
                authority_epoch: 1,
                revision: 1,
                binding: host_memory_recovery_binding_v1(&memory_layout, &recovery)?,
                issued_at_unix_ms: issued_at,
                expires_at_unix_ms: issued_at + 120_000,
            },
            /*expected_revision*/ 0,
        )?;
        let memory_authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &memory_layout,
            recovery.clone(),
            registry.verifier(),
            clock.clone(),
            "formal-fixture-memory-owner",
            /*revision*/ 1,
        )?);
        let memory_cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            fixture::private_directory(&root.join("memory-cut-custody"))?,
            recovery.cut_owner_id.clone(),
            MemoryCurrentCutFrontierV1::uninitialized(&memory_layout, &recovery)?,
        )?);
        let memory =
            HostCurrentCutMemoryV1::initialize_absent(&memory_layout, memory_authority, memory_cut)
                .await?;
        let mut ingress = NativeActionMemoryIngressV1::new(id("original-operator-fit")?);
        let mut expected_memory_receipts = Vec::with_capacity(samples.len());
        for sample in &samples {
            let first = ingress
                .receive(sample, &memory, &access, clock.as_ref())
                .await?;
            let cut = memory.current_anchor().await?;
            assert_eq!(
                ingress
                    .receive(sample, &memory, &access, clock.as_ref())
                    .await?,
                first
            );
            assert_eq!(
                memory.current_anchor().await?,
                cut,
                "receipt reentry must not write again"
            );
            expected_memory_receipts.push(serde_json::from_slice::<serde_json::Value>(&first)?);
        }
        let cut_before_readback = memory.current_anchor().await?;
        let readback = ingress.readback(&memory, &access).await?;
        assert_eq!(
            readback["samples"],
            serde_json::Value::Array(expected_memory_receipts)
        );
        assert_eq!(
            memory.current_anchor().await?,
            cut_before_readback,
            "descriptive receipt readback must not advance the Memory cut"
        );
        let dataset = NativeCalibratedDatasetV1::new(&parent, &binding, scope, samples)?;
        assert_eq!(
            (
                dataset.data().training.len(),
                dataset.data().retention.len()
            ),
            (4, 2)
        );
        let witness_scope = JournalScope {
            scope_digest: digest("original-operator-fixture-attempt"),
            objective_digest: digest("authored-route-choice"),
        };
        let witness = FileAnchorWitnessStore::open(
            fixture::private_file(&root.join("training.witness"))?,
            witness_scope,
            Generation::new(/*value*/ 1)?,
            /*max_records*/ 2,
        )?;
        let learner = dataset.learner(&parent, &binding, &plan)?;
        let fit_budget = CellUpdateBudgetV1 {
            maximum_dataset_bytes: learner.dataset_bytes(),
            maximum_steps: learner.steps_bound(),
            maximum_elapsed_micros: 5_000_000,
            maximum_working_bytes: learner.working_bytes_bound(),
        };
        drop(learner);
        let mut executed = train_native_action_dataset_v1(
            &dataset,
            &ingress,
            OperatorLearningTargetV1 {
                parent: &parent,
                binding: &binding,
                plan: &plan,
            },
            SingleUserLearningOwnersV1 {
                memory: &memory,
                access: &access,
                consumer: &consumer,
                model_admin: &registry,
                clock: clock.as_ref(),
            },
            OperatorTrainingAttemptV1 {
                proposal_id: id("original-operator-fit")?,
                training_owner_id: id("operator-trainer")?,
                model_lease_id: id("original-model-use")?,
                fit_budget,
                journal_budget: CellHeadSourceSetTrainingBudgetV1 {
                    maximum_material_bytes: 1_048_576,
                    maximum_frame_payload_bytes: 4 * 1_048_576,
                },
                replay_budget: SharedReplayConsumerBudgetV1 {
                    maximum_content_bytes: 4 * 1_048_576,
                    maximum_elapsed_micros: 10_000_000,
                },
                lease_lifetime_ms: 30_000,
                journal_file: fixture::private_file(&root.join("training.journal"))?,
                witness,
            },
            |preview| {
                assert!(
                    registry.read_lease("original-model-use")?.is_none(),
                    "persist original route before issuing the actual lease"
                );
                fixture::persist(
                    &root.join("original-route.json"),
                    &CellHeadSourceSetTrainingColdRouteV1::from_preview(preview).to_bytes()?,
                )
            },
        )
        .await?;
        // Preserve and inspect both outcomes; a completed callback alone is not a
        // successful source release or current/adopted model.
        fixture::persist(
            &root.join("result-boundaries.json"),
            &serde_json::to_vec(&(
                executed.result.outcome.is_ok(),
                executed.result.source_postcheck.is_ok(),
                executed.memory_uses.len(),
            ))?,
        )?;
        assert!(executed.result.source_postcheck.is_ok());
        let completion = executed
            .result
            .outcome
            .as_ref()
            .map_err(|error| format!("training consumer: {error:?}"))?;
        let CellUpdateOutcomeV1::Candidate(candidate) = completion
            .attempt
            .result
            .as_ref()
            .map_err(|error| format!("fit: {error:?}"))?
        else {
            return Err("fixed authored fixture did not produce a retained candidate".into());
        };
        assert!(completion.attempt.fit_attempted);
        assert_eq!(
            (
                completion.attempt.parent_retention_evaluations_attempted,
                completion.attempt.candidate_retention_evaluations_attempted
            ),
            (2, 2)
        );
        assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
        let artifact = completion
            .artifact
            .as_ref()
            .ok_or("missing fitted artifact")?;
        assert_eq!(
            &artifact.head().weights_q24()[28..],
            &parent.head().weights_q24()[28..]
        );
        assert_eq!(
            &artifact.head().bias_q24()[2..],
            &parent.head().bias_q24()[2..]
        );
        fixture::persist(&root.join("candidate.json"), &artifact.to_bytes()?)?;
        let expected = executed.journal.readback(&executed.request)?;
        assert!(matches!(
            expected,
            CellHeadSourceSetTrainingStatusV1::Completed { .. }
        ));
        let model_frontier_before_readback = registry.frontier()?;
        drop(executed);
        // Recover only the retained data route and original journal/witness. No
        // private capture, learner, Memory grant, ModelUpdate permit or new fit.
        let route_bytes = std::fs::read(root.join("original-route.json"))?;
        let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(&route_bytes)?;
        assert_eq!(route.to_bytes()?, route_bytes);
        let open = |name: &str| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(root.join(name))
        };
        let witness = FileAnchorWitnessStore::open(
            open("training.witness")?,
            witness_scope,
            Generation::new(/*value*/ 1)?,
            /*max_records*/ 2,
        )?;
        let mut cold = CellHeadSourceSetTrainingJournalV1::open(
            open("training.journal")?,
            witness,
            route.owners,
        )?;
        assert_eq!(cold.readback(&route.request)?, expected);
        let mut changed = route.request;
        changed.dataset_digest = digest("conflicting-cold-request");
        assert!(cold.readback(&changed).is_err());
        assert_eq!(registry.frontier()?, model_frontier_before_readback);
        assert_eq!(calls.requests().len(), 6);
        File::open(&root)?.sync_all()?;
        memory.close().await;
        host.shutdown().await;
        Ok(())
    }
    .await;
    if let Err(error) = &result {
        eprintln!("operator fixture failed before mock verification: {error}");
    }
    result
}
