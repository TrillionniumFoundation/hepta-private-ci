//! Actual models, actual OS draw, original native signatures/FinalUse/Observer,
//! and owner-derived OPE rows. Previously exposed fixtures give no new N.
use super::artifact_tests_support::Publisher;
use super::artifact_tests_support::files;
use super::live_tests::HostInputs;
use super::test_realm::ProspectiveIssuer;
use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use crate::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use serde::Deserialize;
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Inputs {
    model: HostInputs,
    sdk_root: PathBuf,
    sdk_manifest: PathBuf,
    sdk_manifest_sha256: String,
}

async fn activated(
    config: &HostInputs,
    realm: &Realm,
    parent: &ObservedGoalErrorModelV1,
    checkpoint: &[u8],
    candidate: &ObservedGoalErrorCandidateV1,
) -> TestResult<ObservedGoalErrorShadowV1> {
    let now = realm.clock.now_unix_ms()? / 1000;
    let publisher = Publisher::new(&config.output.join("artifact-owner"), now)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let runtime = std::fs::read(config.output.join("NATIVE_RUNTIME.json"))?;
    let cpu = std::fs::read(config.output.join("CPU_PROFILE.txt"))?;
    let mut pins = shadow_live_setup::pins(&runtime, &cpu);
    let parent_manifest =
        observed_goal_error_imported_parent_manifest_v1(parent, checkpoint, &pins, now, now + 300)?;
    owner.publish(publisher.request(
        &owner,
        "prospective-parent",
        parent_manifest.clone(),
        observed_goal_error_artifact_bytes_v1(parent)?,
        now,
    )?)?;
    pins.predecessor_closure = vec![validate_artifact_manifest_v2(parent_manifest, now)?];
    let source = shadow_live_setup::source(config, realm, parent, candidate).await?;
    let publication = ObservedGoalErrorPublicationV1::read_completed(
        config.output.join("fit"),
        candidate.completion_digest(),
        source,
        pins,
    )
    .await?;
    let manifest = validate_artifact_manifest_v2(publication.manifest(now, now + 300)?, now)?;
    let request = publisher.request(
        &owner,
        "prospective-candidate",
        manifest.manifest.clone(),
        publication.payload().to_vec(),
        now,
    )?;
    publication.publish(&mut owner, request).await?;
    let public =
        publisher.seal_selection(&owner, now, &config.output.join("ARTIFACT_PUBLIC.json"))?;
    let cfg = public.config(&config.output.join("artifact-owner"), now)?;
    let selection = public.selection(&cfg, &owner, now)?;
    let selector = public.verifier(&cfg)?;
    let verified = selector.verify(&selection, &owner.current_registry_view(now)?, now)?;
    let identity = daemon_tests::identity(
        &config.output.join("declared-development-host"),
        realm.access.agent_id(),
    )?;
    let binding = observed_goal_error_shadow_binding_v1(
        &identity,
        &publication,
        verified.selection_digest(),
    )?;
    let issued = realm.clock.now_unix_ms()?;
    realm.admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "prospective-goal-research-activation".into(),
            authority_epoch: 1,
            revision: 1,
            binding,
            issued_at_unix_ms: issued,
            expires_at_unix_ms: issued + 120_000,
        },
        0,
    )?;
    let (snapshot, payload) = files(&cfg.root, &owner, &manifest, now)?;
    ObservedGoalErrorShadowV1::load(
        identity,
        publication,
        manifest,
        Arc::new(Mutex::new(owner)),
        snapshot,
        payload,
        selector,
        selection,
        ObservedGoalErrorShadowAuthorityV1 {
            verifier: realm.admin.verifier(),
            lease_id: "prospective-goal-research-activation".into(),
            revision: 1,
        },
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires exact original model assets and b234 SDK; four real forwards, one training program and one random prospective program; no qualification"]
async fn actual_prospective_native_owners_record_only_and_original_ope() -> TestResult {
    let raw = std::fs::read(std::env::var("HEPTA_PROSPECTIVE_NATIVE_CONFIG")?)?;
    let input: Inputs = serde_json::from_slice(&raw)?;
    let config = &input.model;
    std::fs::create_dir(&config.output)?;
    let checkpoint = crate::cell_semantic_process::read_pinned(
        &config.checkpoint,
        config.checkpoint_sha256.parse()?,
        1024 * 1024,
    )?;
    let parent = ObservedGoalErrorModelV1::from_frozen_readout(
        &checkpoint,
        config.checkpoint_sha256.parse()?,
        config.readout_sha256.parse()?,
    )?;
    let realm = Realm::new_retained(&config.output.join("realm"), &parent).await?;
    crate::cell_semantic_process::write_new(
        &config.output.join("PROTOCOL.json"),
        &serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.actual-prospective-native-protocol.v1","config_sha256":Digest32::of_bytes(&raw).to_string(),"actual_planned_forwards":4,"actual_planned_programs":2,"training_programs":1,"prospective_programs":1,"behavior_probability":0.5,"prospective_learning":"record-only","new_scientific_cases":0,"authority":"DENY_ALL"}),
        )?,
    )?;
    crate::cell_semantic_process::write_new(
        &config.output.join("NATIVE_RUNTIME.json"),
        &serde_json::to_vec(
            &serde_json::json!({"os":std::env::consts::OS,"arch":std::env::consts::ARCH,"kernel":std::fs::read_to_string("/proc/version")?,"encoder":parent.encoder()}),
        )?,
    )?;
    crate::cell_semantic_process::write_new(
        &config.output.join("CPU_PROFILE.txt"),
        &std::fs::read("/proc/cpuinfo")?,
    )?;
    let candidate = shadow_live_setup::train(config, &realm, &parent, checkpoint.clone()).await?;
    let mut shadow = activated(config, &realm, &parent, &checkpoint, &candidate).await?;
    let workload: serde_json::Value = serde_json::from_slice(&std::fs::read(&config.workload)?)?;
    let public: SoftwareInferenceRequestV1 =
        serde_json::from_value(workload["episodes"][1]["public_request"].clone())?;
    let mut request = public.clone();
    request.request_id = format!(
        "native-prospective:{}",
        &Digest32::of_bytes(config.output.as_os_str().as_encoded_bytes()).to_string()[..16]
    );
    let prediction = Arc::new(
        config
            .predictor()?
            .predict_in_new_directory(request, &config.output.join("prospective-perception"))?,
    );
    let identity = daemon_tests::identity(
        &config.output.join("declared-development-host"),
        realm.access.agent_id(),
    )?;
    let policies = Arc::new(
        shadow
            .freeze_prospective_policies(
                &identity,
                digest("observed-test-objective"),
                prediction,
                public,
                &config.output.join("prospective-policies"),
            )
            .await?,
    );
    let source_bytes = crate::cell_semantic_process::read_pinned(
        &input.sdk_manifest,
        input.sdk_manifest_sha256.parse()?,
        65536,
    )?;
    let sources = serde_json::from_slice::<BTreeMap<PathBuf, String>>(&source_bytes)?
        .into_iter()
        .map(|(p, d)| Ok((p, d.parse()?)))
        .collect::<TestResult<_>>()?;
    let process = Arc::new(ProspectiveBehaviorProcessV1::new(
        ProspectiveBehaviorProcessConfigV1 {
            python: config.python.clone(),
            project_root: input.sdk_root,
            source_pins: sources,
            workload: config.workload.clone(),
            workload_digest: config.workload_sha256.parse()?,
            maximum_elapsed: std::time::Duration::from_secs(30),
        },
        realm.clock.clone(),
    )?);
    let outcomes = Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(),
        realm.access.clone(),
        realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?,
        realm.clock.clone(),
    )?);
    let (authority, issuer) = ProspectiveIssuer::open(&realm)?;
    let signer = realm.signer(LearningEvidenceRoleV1::Generator)?;
    let principal = ProspectiveBehaviorGeneratorV1::principal(signer.as_ref())
        .principal_id
        .to_string();
    let controller = ProspectiveGoalErrorControllerV1::new(
        process,
        Arc::new(tokio::sync::Mutex::new(shadow)),
        signer,
        outcomes,
        authority,
        issuer.clone(),
    )?;
    let effects = config.output.join("prospective-actors");
    std::fs::create_dir(&effects)?;
    let before = realm.admin.frontier()?;
    let prepared = controller
        .prepare_once(
            policies,
            ProspectiveBehaviorIntentV1 {
                action_id: "actual-prospective-random-program".into(),
                workload_episode_id: "registered-software/1".into(),
                owner_context: ProspectiveBehaviorOwnerContextV1 {
                    principal_id: principal,
                    fold_id: "development-only-no-independent-fold".into(),
                    window_id: "development-only-one-observed-window".into(),
                    episode_id: "actual-prospective-development-episode".into(),
                    objective_id: digest("observed-test-objective").to_string(),
                },
                directory: config.output.join("prospective-preparation"),
                actor_attempts: effects.clone(),
            },
        )
        .await?;
    let expected = prepared.final_use_binding()?;
    assert!(issuer.signed_grant(&expected).is_err());
    issuer.authorize_exact(&prepared)?;
    let mut wrong = expected.clone();
    wrong.scope_sha256 = digest("unrelated-read-scope").into_array();
    assert!(issuer.signed_grant(&wrong).is_err());
    let chosen = prepared.request().candidate_id.clone();
    let capture = controller.execute_prepared(prepared).await?;
    let evaluator = realm.signer(LearningEvidenceRoleV1::Evaluator)?;
    let evidence = capture
        .freeze_original_ips_evidence(id("actual-prospective-owner-snapshot"), evaluator.as_ref())
        .await?;
    assert_eq!(evidence.authority, AuthorityPosture::DENY_ALL);
    assert!(!evidence.scientific_independence_certified);
    assert_eq!(
        (
            &evidence.baseline.chosen_action,
            evidence.baseline.finalized_outcome,
            evidence.baseline.outcome_evidence
        ),
        (
            &evidence.candidate.chosen_action,
            evidence.candidate.finalized_outcome,
            evidence.candidate.outcome_evidence
        )
    );
    assert_eq!(evidence.baseline.chosen_action.as_str(), chosen);
    assert_eq!(realm.admin.frontier()?, before);
    let records=realm.learning.with_writer(|w|->TestResult<_>{let snapshot=w.snapshot()?;Ok((snapshot.records().len(),snapshot.records().iter().filter(|r|matches!(&r.event,LedgerEvent::AuthenticatedDecisionV2(d) if d.selected_propensity==ProbabilityQ32::from_raw(1_u64<<31).unwrap())).count()))})??;
    assert_eq!(records, (4, 1));
    let row = |r: &codex_hepta_intelligence_eval::OpeRow| serde_json::json!({"decision_id":r.decision_id.as_str(),"chosen_action":r.chosen_action.as_str(),"outcome":r.finalized_outcome.map(codex_hepta_types::FixedQ32::raw),"observed_at":r.outcome_observed_at,"outcome_evidence":r.outcome_evidence.to_string(),"actions":r.actions.iter().map(|a|serde_json::json!({"action_id":a.action_id.as_str(),"behavior_q32":a.behavior_probability.raw(),"evaluation_q32":a.evaluation_probability.raw()})).collect::<Vec<_>>()});
    let report = serde_json::json!({"schema":"hepta.actual-prospective-native-owner-result.v1","baseline":row(&evidence.baseline),"candidate":row(&evidence.candidate),"source_dataset_sha256":evidence.dataset.snapshot.dataset_digest.to_string(),"original_capture_sha256":evidence.original_capture_digest.to_string(),"actual_model_forwards":4,"actual_programs":2,"prospective_programs":1,"prospective_fits":0,"current_model_authority_unchanged":true,"unselected_target":null,"formal_qualification":"HOLD","authority":"DENY_ALL","candidate_adopted":false,"new_scientific_cases":0});
    crate::cell_semantic_process::write_new(
        &config.output.join("ACTUAL_PROSPECTIVE_RESULT.json"),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    println!("{report}");
    drop(evidence);
    drop(capture);
    drop(controller);
    drop(issuer);
    realm.close().await?;
    Ok(())
}
