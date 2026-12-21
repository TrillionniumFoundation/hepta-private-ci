//! Mounted only in the qualification overlay as a child of the real
//! predecision_input_tests module. Uses its actual AuthBus and original capture;
//! no public/private constructor bypass and no trimmed Agentd implementation.
use super::*;
use crate::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_source_admission_research::*;
use codex_hepta_temporal_durable_research::*;
use std::os::unix::fs::PermissionsExt;

#[path = "authority_fixture.rs"]
mod authority_fixture;
#[path = "policy_commit.rs"]
mod policy_commit;
#[path = "projection.rs"]
mod projection;
#[path = "publication_fixture.rs"]
mod publication_fixture;
#[path = "qualification.rs"]
mod qualification;
#[path = "selection.rs"]
mod selection;
#[path = "source_adapter.rs"]
mod source_adapter;
#[path = "source_fixture.rs"]
mod source_fixture;
#[path = "temporal_fixture.rs"]
mod temporal_fixture;
use projection::projection;

type PipelineResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
struct Fresh {
    input: AgentdObservedInvocationInputV1,
    source: AgentdObservedObjectiveInputV1,
    run: CanonicalIntelligenceRunRequestV1,
}
fn private_dir(path: &Path) -> PipelineResult {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    Ok(())
}
fn write_bytes(root: &Path, name: &str, bytes: &[u8]) -> PipelineResult {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(root)?.sync_all()?;
    Ok(())
}
fn archive(source: &Path, target: &Path) -> PipelineResult {
    private_dir(target)?;
    for entry in std::fs::read_dir(source)? {
        let entry = entry?;
        if entry.file_type()?.is_dir() {
            archive(&entry.path(), &target.join(entry.file_name()))?;
        } else if entry.file_type()?.is_file() {
            std::fs::copy(entry.path(), target.join(entry.file_name()))?;
        } else {
            return Err("unexpected owner archive entry".into());
        }
    }
    Ok(())
}

#[tokio::test]
async fn temporal_consumer_real_source_hold_and_next_task_policy() -> PipelineResult {
    let mut fixture = Fixture::with_profile(ServingProfile::Development).await;
    let keep = std::env::var("HEPTA_CELL_LEARNING_KEEP_ARTIFACTS").as_deref() == Ok("1");
    if keep {
        let original = std::mem::replace(&mut fixture._temp, tempfile::tempdir()?);
        println!("temporal_authbus_root={}", original.keep().display());
    }
    let root = if let Some(path) = std::env::var_os("HEPTA_TEMPORAL_CONSUMER_ROOT") {
        let path = std::path::PathBuf::from(path);
        std::fs::create_dir(&path)?;
        path
    } else {
        tempfile::tempdir()?.keep()
    };
    private_dir(&root)?;
    println!("temporal_consumer_root={}", root.display());
    let identity = fixture.state.identity().clone();
    let objectives = Arc::new(AgentdObjectiveInputOwnerV1::new(
        identity.agent_id.clone(),
        identity.spawn_generation,
        ObjectiveInputCapacityV1 {
            maximum_records: 4,
            maximum_objective_bytes: 1_048_576,
        },
    )?);
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, 1, &["read"]))
        .await?;
    let first = objectives
        .get(&id("run.capture.1"))?
        .ok_or("first actual task absent")?;
    let (_, initial) = policy_inputs(&first);
    let encoder = CalibratedCellActivationProfileV1::new(CalibratedCellProfileSpecV1 {
        candidate_ids: [
            initial.candidates[0].candidate_id.clone(),
            initial.candidates[1].candidate_id.clone(),
        ],
        action_semantics_digest: digest("fixed-read-wait-actions-before-training"),
        score_semantics_digest: digest("fixed-existing-policy-coordinates"),
        policy_digest: initial.policy_digest,
        policy_generation: initial.policy_generation,
        objective_class_digest: initial.objective_class_digest,
        maximum_in_domain_ood_score: initial.ood.maximum_in_domain_score,
        utility_lower: FixedQ32::ZERO,
        utility_upper: FixedQ32::from_raw(2_i64 << 32),
    })?;
    let plan = serde_json::to_vec(&serde_json::json!({
        "reference_action":"action.read", "decision_rule":"strict-read-logit-greater-than-wait-and-no-abstain",
        "baseline_requirement":"baseline-incorrect-on-the-same-one-fresh-task",
        "holdout_tasks":1, "out_of_range_probe_utility_q32":3_i64 << 32,
        "numeric_profile":encoder.source_profile_digest().to_string(),
        "selection_before_measurement":false, "scope":"local-finite-functional-check",
        "generalization_or_RSI_claim":false,
    }))?;
    write_bytes(&root, "FROZEN_PLAN.json", &plan)?;
    let mut bad = temporal_fixture::TemporalCase::new(&root.join("bad"), &encoder, &initial, -1)?;
    let mut good = temporal_fixture::TemporalCase::new(&root.join("good"), &encoder, &initial, 1)?;
    assert_eq!(good.fixture.head, bad.fixture.head);
    let good_training = std::fs::read(good.root.join("training"))?;
    let bad_training = std::fs::read(bad.root.join("training"))?;
    let fit_calls = good.authority.consumer_entries;
    assert_eq!(fit_calls, 1);
    let input_root = root.join("task-inputs");
    private_dir(&input_root)?;
    let inputs = open(&input_root, &scope(&first))?;
    let status = client
        .run_status(first.record().snapshot.run_id.to_string())
        .await?
        .unwrap();
    client
        .run_cancel(
            first.record().snapshot.run_id.to_string(),
            status.revision,
            "frozen-plan-created".into(),
        )
        .await?;
    // This task does not exist until both real temporal training journals close.
    client
        .objective_start(request(&fixture, 2, &["read"]))
        .await?;
    let heldout = objectives
        .get(&id("run.capture.2"))?
        .ok_or("holdout absent")?;
    let (run, mut policy_input) = policy_inputs(&heldout);
    policy_input.decision_id = id("post-temporal-holdout");
    let holdout = Fresh {
        input: inputs.capture(&identity, &heldout, &run, &policy_input)?,
        source: heldout,
        run,
    };
    let plan_digest = Digest32::of_bytes(&plan);
    let bad_quality =
        qualification::evaluate(&mut bad, &holdout, &encoder, &selection::Clock, plan_digest)?;
    let good_quality = qualification::evaluate(
        &mut good,
        &holdout,
        &encoder,
        &selection::Clock,
        plan_digest,
    )?;
    assert!(!bad_quality.passed);
    assert!(good_quality.passed);
    let mut bad_selector = selection::Selector::new(&bad)?;
    assert!(bad_selector.select(&bad, &bad_quality)?.is_none());
    assert_eq!(bad_selector.issued, 0);
    assert!(bad
        .owner
        .acknowledged_publication_receipt(&bad.issued)?
        .is_some());
    let mut good_selector = selection::Selector::new(&good)?;
    let selected = good_selector
        .select(&good, &good_quality)?
        .ok_or("good was not selected")?;
    let (policy, _activation_owner) = selection::activate(
        &root,
        &identity,
        &mut good,
        &good_quality,
        &good_selector,
        selected,
    )?;
    assert_eq!(good_selector.issued, 1);
    let status = client
        .run_status(holdout.run.run_id.to_string())
        .await?
        .unwrap();
    client
        .run_cancel(
            holdout.run.run_id.to_string(),
            status.revision,
            "qualification-finished".into(),
        )
        .await?;
    // A different task is first created after selection and activation.
    client
        .objective_start(request(&fixture, 3, &["read"]))
        .await?;
    let source = objectives
        .get(&id("run.capture.3"))?
        .ok_or("next task absent")?;
    let (run, mut next_request) = policy_inputs(&source);
    next_request.decision_id = id("next-task-after-temporal-activation");
    next_request.candidates[0].utility = FixedQ32::from_raw(5_i64 << 30);
    next_request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&next_request.candidates)?;
    let next = Fresh {
        input: inputs.capture(&identity, &source, &run, &next_request)?,
        source,
        run,
    };
    assert_ne!(next.input.anchor(), holdout.input.anchor());
    let scored_request = qualification::request_for(policy.profile(), &next_request);
    let before = good.model.attempted_executions();
    let mut changed = scored_request.clone();
    changed.candidates.reverse();
    assert!(good
        .with_source(|source, owner| policy.score(
            source,
            owner,
            &selection::Clock,
            &next.input,
            &encoder,
            changed,
            |_| Ok(())
        ))
        .is_err());
    assert_eq!(good.model.attempted_executions(), before);
    let mut wrong_policy = scored_request.clone();
    wrong_policy.policy_digest = digest("another-policy");
    assert!(good
        .with_source(|source, owner| policy.score(
            source,
            owner,
            &selection::Clock,
            &next.input,
            &encoder,
            wrong_policy,
            |_| Ok(())
        ))
        .is_err());
    assert_eq!(good.model.attempted_executions(), before);
    assert!(bad
        .with_source(|source, owner| policy.score(
            source,
            owner,
            &selection::Clock,
            &next.input,
            &encoder,
            scored_request.clone(),
            |_| Ok(())
        ))
        .is_err());
    let attempt = good.with_source(|source, owner| {
        policy.score(
            source,
            owner,
            &selection::Clock,
            &next.input,
            &encoder,
            scored_request,
            |admission| {
                write_bytes(
                    &root,
                    "NEXT_TASK_ADMISSION.json",
                    &serde_json::to_vec(&serde_json::json!({
                        "source_use":admission.numerical.source_use_digest.to_string(),
                        "request":admission.numerical.request_digest.to_string(),
                        "model":admission.numerical.artifact_digest.to_string(),
                        "selection":admission.selection_digest.to_string(),
                        "activation":admission.activation_lease_digest.to_string(),
                        "profile":admission.policy_profile_digest.to_string(),
                        "task_input":next.input.anchor().checkpoint_digest.to_string(),
                    }))?,
                )
            },
        )
    })?;
    assert_eq!(good.model.attempted_executions(), before + 1);
    let scored = attempt.scored?;
    assert!(scored.request.candidates[0].utility > scored.request.candidates[1].utility);
    let receipt = policy_commit::commit_with_roles(
        &root,
        &identity,
        policy.profile(),
        &good_quality.bytes,
        scored,
        &next,
        |verifier, learning| policy.new_policy_host(verifier, learning),
    )?;
    assert!(receipt.learning.is_some());
    assert_eq!(good.authority.consumer_entries, fit_calls);
    assert_eq!(std::fs::read(good.root.join("training"))?, good_training);
    assert_eq!(std::fs::read(bad.root.join("training"))?, bad_training);
    // Revocation during admission must prevent another numerical entry and close
    // this instance. It does not erase either the ACK or previous real execution.
    let input = qualification::head_request(&next.input, &encoder, good.model.binding())?;
    let policy_path = good.root.join("source-policy.json");
    let before_revoke = good.model.attempted_executions();
    assert!(good
        .with_source(|source, owner| source.execute_current(
            owner,
            &selection::Clock,
            &input,
            |_| {
                authority_fixture::revoke(&policy_path, true);
                Ok(())
            }
        ))
        .is_err());
    assert_eq!(good.model.attempted_executions(), before_revoke);
    assert!(good
        .with_source(|source, owner| source.check_current(owner, &selection::Clock))
        .is_err());
    assert!(good
        .owner
        .acknowledged_publication_receipt(&good.issued)?
        .is_some());
    write_bytes(
        &root,
        "RESULT.json",
        &serde_json::to_vec_pretty(&serde_json::json!({
            "scope":"real-agentd-isolated-functional-source-extension",
            "bad_finite_gate":"HOLD", "bad_selector_signatures":bad_selector.issued,
            "good_selector_signatures":good_selector.issued, "missing_activation_refused":true,
            "candidate_order_substitution_refused":true, "source_substitution_refused":true,
            "next_task_original_run":next.input.run_id(), "actual_numerical_entries":good.model.attempted_executions(),
            "normal_role_qualified_policy_receipt":format!("{receipt:?}"),
            "revocation_during_admission_refused_without_execution":true,
            "source_update_entries":good.authority.consumer_entries, "training_bytes_unchanged":true,
            "artifact_reopen":"same-process-close-and-reopen", "activation_clock":"controlled-logical-realm",
            "production_config_installed":false, "effect_dispatched":false,
            "population_benefit_or_RSI_claim":false,
        }))?,
    )?;
    archive(&good.fixture.directory, &root.join("good-owner-files"))?;
    archive(&bad.fixture.directory, &root.join("bad-owner-files"))?;
    cancellation.cancel();
    task.await??;
    Ok(())
}
