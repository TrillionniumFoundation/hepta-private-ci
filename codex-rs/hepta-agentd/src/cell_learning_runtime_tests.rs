//! Real AuthBus/RunStart input capture, executed local deterministic teacher,
//! source-owning fit, cold activation and a new signed canonical policy task.
//! This finite development test makes no external usefulness or RSI claim.

use super::*;
use crate::AgentdCellLearningObservationOwnerV1;
use crate::CellLearningObservationCapacityV1;
use crate::CellLearningSampleUseV1;
use pretty_assertions::assert_eq;

#[path = "cell_learning_pipeline_tests.rs"]
mod pipeline;

#[tokio::test]
async fn cell_learning_observation_retains_actual_input_and_refuses_rebinding_without_eviction() {
    let keep = std::env::var("HEPTA_CELL_LEARNING_KEEP_ARTIFACTS").as_deref() == Ok("1");
    let mut fixture = Fixture::with_profile(ServingProfile::Development).await;
    if keep {
        let original = std::mem::replace(&mut fixture._temp, tempfile::tempdir().unwrap());
        println!("retained_authbus_root={}", original.keep().display());
    }
    let identity = fixture.state.identity().clone();
    let uses = std::collections::BTreeMap::from([
        (id("run.capture.1"), CellLearningSampleUseV1::Training),
        (id("run.capture.2"), CellLearningSampleUseV1::Retention),
    ]);
    let owner = AgentdCellLearningObservationOwnerV1::new(
        identity.agent_id.clone(),
        identity.spawn_generation,
        CellLearningObservationCapacityV1 {
            maximum_records: 1,
            maximum_input_bytes: 1_048_576,
        },
    )
    .unwrap()
    .with_preassigned_uses(uses.clone())
    .unwrap();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 4,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let temp = tempfile::tempdir().unwrap();
    let input_root = temp.path().to_path_buf();
    let _cleanup = if keep {
        println!("retained_input_root={}", temp.keep().display());
        None
    } else {
        Some(temp)
    };
    let input_owner = Arc::new(open(&input_root, &scope(&source)).unwrap());
    // The live daemon admits each signed task at its original point in the
    // learning pipeline. Keep the standalone retained capture gate in a
    // separate fixture; installing only its capture owner on the live daemon
    // would correctly require a complete canonical invocation composition.
    let capture_fixture = Fixture::with_profile(ServingProfile::Development).await;
    let capture_identity = capture_fixture.state.identity();
    assert_eq!(&capture_identity.agent_id, &identity.agent_id);
    assert_eq!(capture_identity.spawn_generation, identity.spawn_generation);
    assert_ne!(capture_identity.home_root, identity.home_root);
    assert_ne!(capture_identity.run_root, identity.run_root);
    assert!(
        capture_fixture
            .state
            .objective_input_owner
            .set(Arc::clone(&objectives))
            .is_ok()
    );
    assert!(Arc::ptr_eq(
        capture_fixture.state.objective_input_owner.get().unwrap(),
        &objectives
    ));
    assert!(
        capture_fixture
            .state
            .predecision_input_owner
            .set(Arc::clone(&input_owner))
            .is_ok()
    );
    assert!(fixture.state.predecision_input_owner.get().is_none());
    let (run, mut request1) = policy_inputs(&source);
    request1.candidates[1].utility = FixedQ32::ZERO;
    request1.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request1.candidates).unwrap();
    let request1 = pipeline::teacher::prepare(request1).unwrap();
    let input = capture_input(&capture_fixture.state, source.record(), &run, &request1)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(input_owner.readback(&source).unwrap(), Some(input.clone()));
    let receipt = pipeline::teacher::receipt(
        &input_root.join("teacher-first"),
        &identity,
        &pipeline::Fresh {
            input: input.clone(),
            source: source.clone(),
            run: run.clone(),
        },
    )
    .unwrap();
    owner
        .observe(&identity, &run.run_id, input.clone(), &receipt)
        .unwrap();
    owner
        .observe(&identity, &run.run_id, input.clone(), &receipt)
        .unwrap();
    assert!(
        owner
            .observe(&identity, &id("other-run"), input.clone(), &receipt)
            .is_err()
    );
    let mut changed = receipt.clone();
    changed.service_receipt_digest = digest("substituted-receipt");
    assert!(
        owner
            .observe(&identity, &run.run_id, input.clone(), &changed)
            .is_err()
    );
    changed = receipt.clone();
    changed.learning = None;
    assert!(
        owner
            .observe(&identity, &run.run_id, input.clone(), &changed)
            .is_err()
    );

    client
        .objective_start(request(&fixture, /*sequence*/ 2, &["read"]))
        .await
        .unwrap();
    let second = objectives.get(&id("run.capture.2")).unwrap().unwrap();
    let (run2, mut request2) = policy_inputs(&second);
    request2.decision_id = id("second-observed-decision");
    request2.candidates[0].utility = FixedQ32::from_raw(1_i64 << 31);
    request2.candidates[1].utility = FixedQ32::ZERO;
    request2.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request2.candidates).unwrap();
    let request2 = pipeline::teacher::prepare(request2).unwrap();
    let input2 = input_owner
        .capture(&identity, &second, &run2, &request2)
        .unwrap();
    let receipt2 = pipeline::teacher::receipt(
        &input_root.join("teacher-second"),
        &identity,
        &pipeline::Fresh {
            input: input2.clone(),
            source: second.clone(),
            run: run2.clone(),
        },
    )
    .unwrap();
    owner
        .observe(&identity, &run2.run_id, input2.clone(), &receipt2)
        .unwrap();
    assert_eq!(owner.capacity_refusals().unwrap(), 1);
    assert!(owner.take(&run2.run_id).unwrap().is_none());
    let observed = owner.take(&run.run_id).unwrap().unwrap();
    assert_eq!(
        (
            observed.run_id(),
            observed.input(),
            observed.policy(),
            observed.authority()
        ),
        (&run.run_id, &input, &receipt, AuthorityPosture::DENY_ALL)
    );
    assert!(!observed.digest().is_zero());
    assert_eq!(
        observed.sample_use(),
        Some(CellLearningSampleUseV1::Training)
    );
    owner
        .observe(&identity, &run2.run_id, input2.clone(), &receipt2)
        .unwrap();
    let observed2 = owner.take(&run2.run_id).unwrap().unwrap();
    assert_eq!(
        (observed2.input(), observed2.policy()),
        (&input2, &receipt2)
    );
    assert_ne!(observed.digest(), observed2.digest());
    assert_eq!(
        observed2.sample_use(),
        Some(CellLearningSampleUseV1::Retention)
    );
    assert_eq!(observed.plan_digest(), observed2.plan_digest());
    assert!(owner.with_preassigned_uses(uses).is_err());
    // Close the two admitted observation tasks through the ordinary control
    // owner before submitting another task; do not widen runtime capacity.
    for run_id in [&run.run_id, &run2.run_id] {
        let state = client
            .run_status(run_id.to_string())
            .await
            .unwrap()
            .unwrap();
        client
            .run_cancel(
                run_id.to_string(),
                state.revision,
                "observation-complete-before-dispatch".into(),
            )
            .await
            .unwrap();
    }
    pipeline::exercise(
        vec![observed, observed2],
        &identity,
        &request1,
        |sequence| {
            let client = &client;
            let fixture = &fixture;
            let objectives = &objectives;
            let input_owner = &input_owner;
            let identity = &identity;
            async move {
                client
                    .objective_start(request(fixture, sequence, &["read"]))
                    .await?;
                let source = objectives
                    .get(&id(&format!("run.capture.{sequence}")))?
                    .ok_or("new task was not captured")?;
                let (run, mut policy) = policy_inputs(&source);
                policy.decision_id = id(&format!("fresh-post-learning-task-{sequence}"));
                policy.candidates[1].utility = FixedQ32::ZERO;
                policy.candidates[0].utility = FixedQ32::from_raw(if sequence == 3 {
                    3_i64 << 30
                } else {
                    5_i64 << 30
                });
                policy.completeness.candidate_set_digest =
                    canonical_candidate_set_digest_v1(&policy.candidates)?;
                let input = input_owner.capture(identity, &source, &run, &policy)?;
                Ok(pipeline::Fresh { input, source, run })
            }
        },
    )
    .await
    .unwrap();
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[test]
fn cell_learning_config_requires_original_canonical_owners() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().canonicalize().unwrap();
    let fleet = codex_hepta_paths::HeptaFleetRoot::parse(root.join("fleet")).unwrap();
    let registry = codex_hepta_fleet::FleetRegistry::initialize(fleet.clone()).unwrap();
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).unwrap();
    let agent =
        codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap();
    let registered = registry
        .register(
            codex_hepta_fleet::AgentManifest::new(
                agent.clone(),
                codex_hepta_fleet::WorkspaceBinding::new(&workspace, &fleet).unwrap(),
                codex_hepta_fleet::ResourceBudget::local_default(),
            )
            .unwrap(),
        )
        .unwrap();
    registry
        .compare_and_transition(
            &agent,
            /*expected_generation*/ 0,
            codex_hepta_fleet::AgentLifecycle::Starting,
        )
        .unwrap();
    let config = crate::AgentdConfig::load(
        fleet.as_path().to_path_buf(),
        agent,
        /*spawn_generation*/ 1,
        registered.layout.home_root().to_path_buf(),
        registered.layout.run_root().to_path_buf(),
        registered.layout.home_root().to_path_buf(),
        workspace,
    )
    .unwrap();
    let identity = config.identity().clone();
    let observer = Arc::new(
        AgentdCellLearningObservationOwnerV1::new(
            identity.agent_id,
            identity.spawn_generation,
            CellLearningObservationCapacityV1 {
                maximum_records: 1,
                maximum_input_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    assert!(matches!(
        config.with_cell_learning_observation_owner(Arc::clone(&observer)),
        Err(crate::AgentdError::Invalid(message))
            if message == "cell learning observation requires original capture and canonical product owners"
    ));
    assert!(observer.take(&id("run.capture.1")).unwrap().is_none());
}

#[tokio::test]
async fn cell_learning_partial_composition_cannot_reenter_the_compatibility_path() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity().clone();
    let objectives = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 1,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client
        .objective_start(request(&fixture, /*sequence*/ 1, &["read"]))
        .await
        .unwrap();
    let source = objectives.get(&id("run.capture.1")).unwrap().unwrap();
    let before = fixture.state.active_run_count().unwrap();
    let observer = Arc::new(
        AgentdCellLearningObservationOwnerV1::new(
            identity.agent_id,
            identity.spawn_generation,
            CellLearningObservationCapacityV1 {
                maximum_records: 1,
                maximum_input_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    assert!(
        fixture
            .state
            .cell_learning_observation_owner
            .set(Arc::clone(&observer))
            .is_ok()
    );
    let result = fixture
        .state
        .start_canonical_intelligence(source.record())
        .await;
    assert!(matches!(
        result,
        Err(crate::AgentdError::Protocol(message))
            if message == "agentd.intuition.service.canonical_composition_required"
    ));
    assert_eq!(fixture.state.active_run_count().unwrap(), before);
    assert!(
        observer
            .take(&source.record().snapshot.run_id)
            .unwrap()
            .is_none()
    );
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
