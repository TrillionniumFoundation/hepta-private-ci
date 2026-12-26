//! Actual SQLite/authority/fit/cold-use integration. Parent module supplies real
//! input captures and receipts from the executed local deterministic teacher.
//! This is a development realm, not a claim of independent population gain.

use super::*;
use crate::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_memory::*;
use codex_hepta_neuron::*;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::time::Duration;

type PipelineResult<T = ()> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;

#[path = "cell_learning_dev_artifacts_tests.rs"]
mod artifacts;
#[path = "cell_learning_cold_start_tests.rs"]
mod cold;
#[path = "cell_learning_dev_policy_tests.rs"]
mod policy;
#[path = "cell_learning_teacher_tests.rs"]
pub(super) mod teacher;

pub(super) struct Fresh {
    pub input: AgentdObservedInvocationInputV1,
    pub source: AgentdObservedObjectiveInputV1,
    pub run: CanonicalIntelligenceRunRequestV1,
}

fn private_dir(path: &Path) -> PipelineResult {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    Ok(())
}

pub(super) async fn exercise<F>(
    observations: Vec<AgentdCellLearningObservationV1>,
    identity: &AgentdIdentity,
    request: &CalibratedDecisionRequestV1,
    capture_next: impl Fn(u64) -> F,
) -> PipelineResult
where
    F: std::future::Future<Output = PipelineResult<Fresh>>,
{
    let pipeline_started = std::time::Instant::now();
    let spec = CalibratedCellProfileSpecV1 {
        candidate_ids: [
            request.candidates[0].candidate_id.clone(),
            request.candidates[1].candidate_id.clone(),
        ],
        action_semantics_digest: digest("explicit-dev-two-action-semantics"),
        score_semantics_digest: digest("explicit-dev-existing-policy-scores"),
        policy_digest: request.policy_digest,
        policy_generation: request.policy_generation,
        objective_class_digest: request.objective_class_digest,
        maximum_in_domain_ood_score: request.ood.maximum_in_domain_score,
        utility_lower: FixedQ32::ZERO,
        utility_upper: FixedQ32::from_raw(2_i64 << 32),
    };
    let profile = CalibratedCellActivationProfileV1::new(spec.clone())?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = profile.encoder_owner(generation)?;
    let cell = id("daemon-dev-action-cell");
    let weights = vec![0; 4 * 14];
    let bias = vec![Q / 4, 3 * Q / 4, Q / 4, Q / 2];
    let head_digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder.encoder_digest(),
        /*input_width*/ 14,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell.clone(),
        generation,
        encoder.encoder_digest(),
        head_digest,
        /*input_width*/ 14,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )?);
    let parent_bytes = parent.to_bytes()?;
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &parent_bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&parent_bytes),
            source_profile_digest: profile.source_profile_digest(),
            source_input_width: 14,
            candidate_ids: spec.candidate_ids.to_vec(),
        },
    )?
    .binding()
    .clone();
    let scope = CellScopeV1 {
        agent_id: id(identity.agent_id.as_str()),
        cell_id: cell,
        run_id: id("dev-two-captured-inputs"),
        principal_digest: digest("explicit-isolated-dev-operator"),
    };
    let dataset = AgentdCellLearningDatasetV1::from_observations(
        &parent,
        &binding,
        scope.clone(),
        spec,
        observations,
    )?;
    let plan = CellHeadUpdatePlanV1 {
        ridge: CellHeadRidgePlanV1 {
            ridge: 0.01,
            maximum_parameter_delta_q24: 8 * Q,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 1_000_000,
        },
        maximum_retention_error_increase_q48: 0,
        maximum_retention_output_delta_q24: Q as u64,
    };
    let temp = tempfile::tempdir()?;
    let root_path = temp.path().to_path_buf();
    let keep = std::env::var("HEPTA_CELL_LEARNING_KEEP_ARTIFACTS").as_deref() == Ok("1");
    let _cleanup = if keep {
        println!("retained_learning_root={}", temp.keep().display());
        None
    } else {
        Some(temp)
    };
    let root = root_path.as_path();
    private_dir(root)?;
    let fleet = root.join("data/fleet");
    private_dir(&fleet)?;
    let layout = HeptaFleetRoot::parse(fleet)?
        .layout()
        .agent(&identity.agent_id);
    private_dir(layout.agent_root())?;
    let control = root.join("retained-control");
    for name in ["clock", "registry", "cut"] {
        private_dir(&control.join(name))?;
    }
    let clock: Arc<dyn AuthorityClock> = Arc::new(HostAnchoredAuthorityClockV1::from_host(
        "dev-cell-clock".into(),
        HostAuthorityClockPolicyV1 {
            maximum_anchor_age: Duration::from_secs(600),
            maximum_wall_clock_skew: Duration::from_secs(5),
        },
        Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("clock"))?,
            "dev-cell-clock".into(),
            /*initial*/ 0_u64,
        )?),
    )?);
    let admin = AuthorityLeaseRegistry::open_state_dir_with_trust(
        &control.join("registry-state"),
        "dev-cell-admin".into(),
        clock.clone(),
        Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("registry"))?,
            "dev-cell-admin".into(),
            AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
        )?),
    )?;
    let consumer = FederationConsumerAccess::new(
        identity.agent_id.clone(),
        Sha256Digest::for_bytes(b"isolated-dev-cell-workspace"),
    );
    let target = CellHeadMemoryReplayTargetV1::new(&parent, &binding, &scope)?;
    let SharedExperiencePurposeV1::Replay {
        parameter_scope, ..
    } = target.purpose(&consumer)?
    else {
        panic!("Replay purpose");
    };
    let memory_scope = HostMemoryRecoveryScopeV1 {
        principal_id: "explicit-dev-operator".into(),
        registry_owner_id: "dev-cell-admin".into(),
        owner_epoch: 1,
        cut_owner_id: "dev-cell-cut".into(),
        independent_custody_digest: Sha256Digest::for_bytes(control.as_os_str().as_encoded_bytes()),
        consumer_workspace_sha256: consumer.workspace_sha256().clone(),
        replay_parameter_scope: parameter_scope,
    };
    let now = clock.now_unix_ms()?;
    admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "dev-original-memory".into(),
            authority_epoch: 1,
            revision: 1,
            binding: host_memory_recovery_binding_v1(&layout, &memory_scope)?,
            issued_at_unix_ms: now,
            expires_at_unix_ms: now + 600_000,
        },
        /*expected_revision*/ 0,
    )?;
    let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
        &layout,
        memory_scope.clone(),
        admin.verifier(),
        clock.clone(),
        "dev-original-memory",
        /*revision*/ 1,
    )?);
    let cut = Arc::new(FileAuthorityFrontierStoreV1::create(
        File::open(control.join("cut"))?,
        "dev-cell-cut".into(),
        MemoryCurrentCutFrontierV1::uninitialized(&layout, &memory_scope)?,
    )?);
    let memory =
        HostCurrentCutMemoryV1::initialize_absent(&layout, authority.clone(), cut.clone()).await?;
    let witness_scope = || JournalScope {
        scope_digest: digest("dev-original-fit-journal"),
        objective_digest: request.objective_class_digest,
    };
    let learner = dataset.learner(&parent, &binding, &plan)?;
    let fit_budget = CellUpdateBudgetV1 {
        maximum_dataset_bytes: learner.dataset_bytes(),
        maximum_steps: learner.steps_bound(),
        maximum_elapsed_micros: 5_000_000,
        maximum_working_bytes: learner.working_bytes_bound(),
    };
    drop(learner);
    let budget = SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1_048_576,
        maximum_elapsed_micros: 10_000_000,
    };
    let witness = FileAnchorWitnessStore::open(
        file(&control, "fit.witness"),
        witness_scope(),
        generation,
        /*max_records*/ 2,
    )?;
    let mut execution = train_agentd_cell_observations_v1(
        &dataset,
        CellLearningTargetV1 {
            parent: &parent,
            binding: &binding,
            plan: &plan,
        },
        CellLearningRuntimeOwnersV1 {
            memory: &memory,
            access: &CognitiveAccess::agent_private(identity.agent_id.clone()),
            consumer: &consumer,
            model_admin: &admin,
            clock: clock.as_ref(),
        },
        CellLearningTrainingAttemptV1 {
            proposal_id: id("dev-original-fit"),
            training_owner_id: id("dev-training-owner"),
            model_lease_id: id("dev-one-model-update"),
            fit_budget,
            journal_budget: CellHeadSourceSetTrainingBudgetV1 {
                maximum_material_bytes: 1_048_576,
                maximum_frame_payload_bytes: 4 * 1_048_576,
            },
            replay_budget: budget,
            lease_lifetime_ms: 30_000,
            journal_file: file(root, "fit.journal"),
            witness,
        },
        |preview| {
            let bytes = CellHeadSourceSetTrainingColdRouteV1::from_preview(preview).to_bytes()?;
            let mut route = file(root, "original-route.json");
            route.write_all(&bytes)?;
            route.sync_all()?;
            File::open(root)?.sync_all()?;
            Ok(())
        },
    )
    .await?;
    execution.result.source_postcheck.as_ref().unwrap();
    let completion = execution.result.outcome.as_ref().unwrap();
    let candidate = completion
        .artifact
        .as_ref()
        .ok_or("fit produced no candidate")?
        .to_bytes()?;
    let training_elapsed_nanos = execution.elapsed_nanos;
    for (name, bytes) in [
        ("actual-parent.json", &parent_bytes),
        ("actual-candidate.json", &candidate),
    ] {
        let mut artifact = file(root, name);
        artifact.write_all(bytes)?;
        artifact.sync_all()?;
    }
    assert_ne!(candidate, parent_bytes);
    assert_eq!(
        CellHeadArtifactV1::from_bytes(&candidate)?
            .head()
            .generation(),
        generation.next()?
    );
    let uses = execution.route.memory_uses().to_vec();
    let original_request = execution.route.request().clone();
    let first = execution
        .route
        .with_source(&memory, &consumer, budget, |source| {
            source
                .journal
                .with_completed_readback(source.request, |_, value| value.clone())
        })
        .await?;
    first.source_postcheck?;
    assert_eq!(first.outcome??, *completion);
    let registry_before = admin.frontier()?;
    drop(execution);
    let cut_before = memory.current_anchor().await?;
    memory.close().await;
    let memory = HostCurrentCutMemoryV1::open_current(&layout, authority, cut).await?;
    assert_eq!(memory.current_anchor().await?, cut_before);
    let routing = CellHeadSourceSetTrainingColdRouteV1::from_bytes(&std::fs::read(
        root.join("original-route.json"),
    )?)?;
    let journal = CellHeadSourceSetTrainingJournalV1::open(
        file(root, "fit.journal"),
        FileAnchorWitnessStore::open(
            file(&control, "fit.witness"),
            witness_scope(),
            generation,
            /*max_records*/ 2,
        )?,
        routing.owners,
    )?;
    assert_eq!(routing.request, original_request);
    let mut route =
        CellLearningCandidateRouteV1::recover_completed(journal, routing.request, uses)?;
    let calibration = capture_next(/*sequence*/ 3).await?;
    let cold_started = std::time::Instant::now();
    let mut cold = cold::prepare(
        root,
        identity,
        &memory,
        &consumer,
        budget,
        &mut route,
        &parent,
        &binding,
        request,
        &profile,
        &calibration.input,
        &admin,
        clock.as_ref(),
    )
    .await?;
    let cold_prepare_elapsed_nanos = cold_started.elapsed().as_nanos();
    // Submit a new real AuthBus task only after fitting, closing and restoring
    // the original Memory/journal. Its input did not exist at fit time.
    let task = capture_next(/*sequence*/ 4).await?;
    let fresh = &task.input;
    let request = descriptive_calibrated_request_from_bytes_v1(fresh.request_bytes())?;
    let activation = profile.encode(&request)?;
    let readout = route
        .with_source(&memory, &consumer, budget, |source| {
            source.journal.with_completed_readback(
                source.request,
                |usage, completion| -> std::result::Result<_, CellHeadTrainingErrorV1> {
                    source.replay.require_training_use(usage)?;
                    assert!(
                        usage
                            .source_rows_view()?
                            .rows()
                            .iter()
                            .all(|row| row.input_digest() != activation.input_digest())
                    );
                    let bytes = completion.artifact.as_ref().unwrap().to_bytes().unwrap();
                    assert_eq!(bytes, candidate);
                    let mut candidate_spec = usage.inputs().binding.spec.clone();
                    candidate_spec.artifact_digest = Digest32::of_bytes(&bytes);
                    let mut candidate_head =
                        FrozenCellActionHeadV1::from_activation_identity_bytes(
                            &bytes,
                            candidate_spec,
                        )
                        .unwrap();
                    let mut baseline = FrozenCellActionHeadV1::from_activation_identity_bytes(
                        &parent_bytes,
                        binding.spec.clone(),
                    )
                    .unwrap();
                    let input = |binding: &CellActionHeadBindingV1| CellActionHeadRequestV1 {
                        request_id: request.decision_id.clone(),
                        binding_digest: binding.binding_digest,
                        source_cell_id: id("actual-next-daemon-input"),
                        source_evidence_digest: fresh.anchor().checkpoint_digest,
                        source_profile_digest: activation.source_profile_digest(),
                        input_digest: activation.input_digest(),
                        input_q24: activation.values_q24().to_vec(),
                    };
                    let candidate_input = input(candidate_head.binding());
                    let baseline_input = input(baseline.binding());
                    let mut admission = file(root, "next-task.admitted");
                    admission
                        .write_all(
                            candidate_input
                                .digest_for(candidate_head.binding())
                                .unwrap()
                                .as_array(),
                        )
                        .unwrap();
                    admission.sync_all().unwrap();
                    source.replay.check_current()?;
                    let before = baseline.execute(&baseline_input);
                    let after = candidate_head.execute(&candidate_input);
                    source.replay.check_current()?;
                    Ok((before, after))
                },
            )?
        })
        .await?;
    readout.source_postcheck?;
    let (before, after) = readout.outcome??;
    assert_eq!(
        (
            before.cost.encoder_owner_attempts,
            before.cost.head_attempts,
            after.cost.encoder_owner_attempts,
            after.cost.head_attempts
        ),
        (1, 1, 1, 1)
    );
    let parent_cost = before.cost.clone();
    let candidate_cost = after.cost.clone();
    let before = before.outcome?;
    let after = after.outcome?;
    assert!(before.action_logits_q24[1] > before.action_logits_q24[0]);
    assert!(after.action_logits_q24[0] > after.action_logits_q24[1]);
    // Only the explicitly separate activation lease was issued during cold
    // preparation; no second ModelUpdate lease or fit is permitted.
    assert_eq!(
        admin.frontier()?.store_revision,
        registry_before.store_revision + 1
    );
    let template = cold::request_for(&cold, &request);
    let scored = route
        .with_source(&memory, &consumer, budget, |source| {
            cold.policy.score(
                source,
                &cold.owner,
                clock.as_ref(),
                fresh,
                &profile,
                template,
                |admission| {
                    let mut journal = file(root, "cold-policy-next-task.admitted");
                    journal.write_all(format!("{admission:?}").as_bytes())?;
                    journal.sync_all()?;
                    File::open(root)?.sync_all()?;
                    Ok(())
                },
            )
        })
        .await?;
    scored.source_postcheck?;
    let scored = scored.outcome??;
    let activated_cost = scored.numerical.numerical.cost.clone();
    let activation_elapsed_nanos = scored.numerical.elapsed_nanos;
    scored.activation_postcheck?;
    scored.selection_postcheck?;
    let scored = scored.scored?;
    assert_eq!(
        scored.scoring.model_artifact_digest,
        cold.policy.binding().spec.artifact_digest
    );
    assert!(scored.request.candidates[0].utility > scored.request.candidates[1].utility);
    let policy_started = std::time::Instant::now();
    let receipt = policy::commit(root, identity, &cold, scored, &task)?;
    let policy_commit_elapsed_nanos = policy_started.elapsed().as_nanos();
    assert_eq!(
        receipt.decision.decision.disposition,
        ProductionDispositionV1::Selected(id("action.read"))
    );
    assert!(receipt.learning.is_some());
    // A retained loaded model is not permission after the host revokes its
    // actual activation lease. Refuse before another admission or numeric call.
    admin.revoke(
        "dev-next-start-model-use",
        /*expected_revision*/ 1,
        digest("dev-post-test-revocation").into_array(),
    )?;
    let denied_template = cold::request_for(&cold, &request);
    let denied = route
        .with_source(&memory, &consumer, budget, |source| {
            cold.policy.score(
                source,
                &cold.owner,
                clock.as_ref(),
                fresh,
                &profile,
                denied_template,
                |_| panic!("revoked numerical use reached admission"),
            )
        })
        .await?;
    denied.source_postcheck?;
    assert!(denied.outcome?.is_err());
    let report = serde_json::json!({
        "scope":"actual-local-deterministic-teacher-functional-closure",
        "parent_digest":Digest32::of_bytes(&parent_bytes).to_string(), "candidate_digest":Digest32::of_bytes(&candidate).to_string(),
        "parent_logits_q24":before.action_logits_q24.as_ref(), "candidate_logits_q24":after.action_logits_q24.as_ref(),
        "parent_cost":format!("{parent_cost:?}"), "candidate_cost":format!("{candidate_cost:?}"),
        "activated_cost":format!("{activated_cost:?}"), "activation_elapsed_nanos":activation_elapsed_nanos,
        "cold_prepare_elapsed_nanos":cold_prepare_elapsed_nanos, "policy_commit_elapsed_nanos":policy_commit_elapsed_nanos,
        "pipeline_elapsed_nanos":pipeline_started.elapsed().as_nanos(), "pipeline_elapsed_excludes_initial_source_tasks":true,
        "training_elapsed_nanos":training_elapsed_nanos, "preprocessing_elapsed_nanos":dataset.preprocessing_elapsed_nanos(),
        "training_rows":dataset.data().training.len(), "retention_rows":dataset.data().retention.len(),
        "new_task_created_after_fit_and_adoption":true, "new_task_id":task.run.run_id.as_str(),
        "canonical_signed_decision":format!("{receipt:?}"), "revoked_use_refused_before_admission":true,
        "semantic_embedding_backend":false, "independent_population_gain":false, "rsi_established":false
    });
    let mut summary = file(root, "actual-closure-report.json");
    summary.write_all(&serde_json::to_vec_pretty(&report)?)?;
    summary.sync_all()?;
    println!(
        "actual_closure_report={}",
        root.join("actual-closure-report.json").display()
    );
    memory.close().await;
    Ok(())
}
