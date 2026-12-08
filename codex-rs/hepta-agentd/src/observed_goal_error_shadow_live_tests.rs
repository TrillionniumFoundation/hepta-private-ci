//! Opt-in actual backend through the normal control/RunStart/provider path,
//! original Artifact activation, separate-process cold owners and revocation.
//! The canonical composer intentionally retains the failed policy's HOLD.

use super::artifact_tests_support::Public;
use super::artifact_tests_support::Publisher;
use super::artifact_tests_support::files;
use super::live_tests::HostInputs;
use super::shadow_live_setup as setup;
use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use super::*;
use crate::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::path::Path;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::Mutex;

fn write(path: &Path, value: &serde_json::Value) -> TestResult {
    crate::cell_semantic_process::write_new(path, &serde_json::to_vec_pretty(value)?)?;
    File::open(path.parent().ok_or("receipt parent")?)?.sync_all()?;
    Ok(())
}

fn pins(
    config: &HostInputs,
    parent: &ObservedGoalErrorModelV1,
    public: &Public,
) -> TestResult<ObservedGoalErrorPublicationPinsV1> {
    let runtime = std::fs::read(config.output.join("NATIVE_RUNTIME.json"))?;
    let device = std::fs::read(config.output.join("CPU_PROFILE.txt"))?;
    let mut pins = setup::pins(&runtime, &device);
    let checkpoint = crate::cell_semantic_process::read_pinned(
        &config.checkpoint,
        config.checkpoint_sha256.parse()?,
        1024 * 1024,
    )?;
    pins.predecessor_closure = vec![validate_artifact_manifest_v2(
        observed_goal_error_imported_parent_manifest_v1(
            parent,
            &checkpoint,
            &pins,
            public.issued_at,
            public.issued_at + 300,
        )?,
        public.issued_at,
    )?];
    Ok(pins)
}

async fn load(
    config: &HostInputs,
    realm: &Realm,
    parent: &ObservedGoalErrorModelV1,
    candidate: &ObservedGoalErrorCandidateV1,
    public: &Public,
) -> TestResult<(ObservedGoalErrorShadowV1, Arc<ObservedGoalErrorReplayV1>)> {
    let source = setup::source(config, realm, parent, candidate).await?;
    let publication = ObservedGoalErrorPublicationV1::read_completed(
        config.output.join("fit"),
        candidate.completion_digest(),
        source.clone(),
        pins(config, parent, public)?,
    )
    .await?;
    let now = realm.clock.now_unix_ms()? / 1000;
    let config_owner = public.config(&config.output.join("artifact-owner"), now)?;
    let owner = LearningArtifactOwnerService::open(config_owner.clone())?;
    let manifest = validate_artifact_manifest_v2(
        publication.manifest(public.issued_at, public.issued_at + 300)?,
        now,
    )?;
    let selection = public.selection(&config_owner, &owner, now)?;
    let selector = public.verifier(&config_owner)?;
    let (snapshot, payload) = files(&config_owner.root, &owner, &manifest, now)?;
    let identity =
        super::daemon_tests::identity(&config.output.join("daemon"), realm.access.agent_id())?;
    let shadow = ObservedGoalErrorShadowV1::load(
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
            lease_id: "actual-goal-research-activation".into(),
            revision: 1,
        },
    )
    .await?;
    assert_eq!(
        shadow.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert!(!shadow.candidate_adopted());
    Ok((shadow, source))
}

async fn provider_host(
    config: &HostInputs,
    realm: &Realm,
    shadow: ObservedGoalErrorShadowV1,
) -> TestResult<super::daemon_tests::Host> {
    let requests = setup::requests(config)?;
    let signed: Vec<AuthBusObjectiveIngress> = serde_json::from_slice(&std::fs::read(
        config.output.join("daemon/signed-research-requests.json"),
    )?)?;
    let identity =
        super::daemon_tests::identity(&config.output.join("daemon"), realm.access.agent_id())?;
    let tasks = requests
        .into_iter()
        .zip(&signed)
        .map(|(prediction, signed)| super::daemon_tests::task(&identity, signed, prediction))
        .collect::<TestResult<Vec<_>>>()?;
    let sidecar = Arc::new(SoftwareGoalErrorResearchSidecarV1::new(
        tokio::runtime::Handle::current(),
        shadow,
    ));
    let provider = Arc::new(RegisteredSoftwareInvocationProviderV1::new(config.predictor()?, tasks, config.output.join("provider-attempts"),
        Arc::new(|_,_,_| Err(AgentdError::Invalid("original selected-policy qualification remains HOLD; research shadow grants no canonical execution".into()))))?
        .with_goal_error_research_shadow(sidecar)?);
    super::daemon_tests::Host::open(&config.output.join("daemon"), identity, provider).await
}

fn numerical(config: &HostInputs, index: usize) -> TestResult<serde_json::Value> {
    let request = setup::requests(config)?.remove(index);
    let name = Digest32::of_bytes(&request.canonical_bytes()?).to_string();
    Ok(serde_json::from_slice(&std::fs::read(
        config
            .output
            .join("provider-attempts")
            .join(name)
            .join("goal-error-research/completed.json"),
    )?)?)
}

async fn cold(config: &HostInputs, handoff_pin: Digest32) -> TestResult {
    let raw = crate::cell_semantic_process::read_pinned(
        &config.output.join("COLD_HANDOFF.json"),
        handoff_pin,
        65536,
    )?;
    let handoff: serde_json::Value = serde_json::from_slice(&raw)?;
    for (name, pin) in handoff["public_pins"]
        .as_object()
        .ok_or("public roots missing")?
    {
        crate::cell_semantic_process::read_pinned(
            &config.output.join(name),
            pin.as_str().ok_or("root pin")?.parse()?,
            1024 * 1024,
        )?;
    }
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
    let candidate = recover_observed_goal_error_candidate_v1(
        &config.output.join("fit"),
        handoff["completion_sha256"]
            .as_str()
            .ok_or("completion")?
            .parse()?,
    )?;
    let realm = Realm::open_retained(&config.output.join("realm"), &parent).await?;
    let public: Public =
        serde_json::from_slice(&std::fs::read(config.output.join("ARTIFACT_PUBLIC.json"))?)?;
    let (shadow, source) = load(config, &realm, &parent, &candidate, &public).await?;
    let host = provider_host(config, &realm, shadow).await?;
    let requests: Vec<AuthBusObjectiveIngress> = serde_json::from_slice(&std::fs::read(
        config.output.join("daemon/signed-research-requests.json"),
    )?)?;
    let error = host
        .client
        .objective_start(requests[1].clone())
        .await
        .unwrap_err()
        .to_string();
    assert!(error.contains("remains HOLD"), "{error}");
    let scores = numerical(config, 1)?;
    assert_eq!(scores["extra_model_forwards"], 0);
    assert!(
        scores["predictions"]
            .as_array()
            .ok_or("scores missing")?
            .iter()
            .any(|p| p["parent_f64_bits"] != p["candidate_f64_bits"])
    );
    let observation = host
        .objectives
        .get(&id(&requests[1].body.run_id))?
        .ok_or("original cold RunStart capture missing")?;
    let actual_record = serde_json::json!({"record_sha256":observation.record_digest().to_string(),"chain_sha256":observation.chain_digest().to_string(),
        "observation_sha256":observation.observation_digest().to_string(),"publication_sequence":observation.publication_sequence()});
    let binding = realm
        .admin
        .read_lease("actual-goal-research-activation")?
        .ok_or("activation missing")?
        .lease
        .binding;
    realm.admin.revoke(
        "actual-goal-research-activation",
        1,
        digest("actual cold-process research activation revocation").into_array(),
    )?;
    assert!(
        realm
            .admin
            .verifier()
            .verify_use("actual-goal-research-activation", 1, &binding)
            .is_err()
    );
    let refused = host
        .client
        .objective_start(requests[2].clone())
        .await
        .unwrap_err()
        .to_string();
    assert!(
        !refused.contains("remains HOLD"),
        "revocation must refuse before the canonical composer"
    );
    let request = setup::requests(config)?.remove(2);
    assert!(
        !config
            .output
            .join("provider-attempts")
            .join(Digest32::of_bytes(&request.canonical_bytes()?).to_string())
            .exists()
    );
    for usage in &source.uses {
        realm
            .memory
            .revoke_shared_experience(&realm.access, usage)
            .await?;
    }
    assert!(source.with_current(|check| check()).await.is_err());
    write(
        &config.output.join("COLD_SHADOW_RESULT.json"),
        &serde_json::json!({"schema":"hepta.actual-goal-error-cold-provider-shadow.v1",
        "pid":std::process::id(),"parent_pid":handoff["parent_pid"],"fresh_process":true,"original_owners_reopened":true,
        "private_signing_keys_reloaded":0,"new_leases_issued_on_reload":0,"original_request_capture":actual_record,
        "candidate_parameters_sha256":candidate.model().numerical_digest().to_string(),"scores":scores,
        "actual_activation_revoked":true,"revoked_provider_error":refused,"revoked_request_model_forwards":0,
        "actual_original_memory_replay_revoked":true,"source_use_after_revocation_refused":true,
        "candidate_adopted":false,"authority":"DENY_ALL","canonical_composer":"HOLD","new_independent_cases":0}),
    )?;
    host.stop().await?;
    drop(source);
    realm.close().await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires exact pinned model assets; executes six actual forwards, one real program, a control server and a cold OS process"]
async fn actual_normal_provider_shadow_cold_owners_and_revocation() -> TestResult {
    let config_path = std::env::var("HEPTA_OBSERVED_GOAL_LIVE_CONFIG")?;
    let config_bytes = std::fs::read(&config_path)?;
    let config: HostInputs = serde_json::from_slice(&config_bytes)?;
    if let Ok(pin) = std::env::var("HEPTA_GOAL_SHADOW_COLD_HANDOFF") {
        return cold(&config, pin.parse()?).await;
    }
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
    let requests = setup::requests(&config)?;
    let signed = super::daemon_tests::initialize(
        &config.output.join("daemon"),
        realm.access.agent_id(),
        &requests,
    )?;
    std::fs::create_dir(config.output.join("provider-attempts"))?;
    write(
        &config.output.join("PROTOCOL.json"),
        &serde_json::json!({"schema":"hepta.actual-normal-provider-shadow-protocol.v1",
        "host_inputs_sha256":Digest32::of_bytes(&config_bytes).to_string(),"fixed_training_program":"program.left","training_episode":"registered-software/0",
        "steps":1,"learning_rate":0.00001,"parent_anchor_l2":0.01,"planned_model_forwards":6,"planned_program_executions":1,
        "normal_control_requests":3,"last_request_after_activation_revocation":true,"model_forwards_after_revocation":0,
        "candidate_adopted":false,"authority":"DENY_ALL","canonical_composer":"HOLD","new_independent_cases":0,
        "scope":"controlled previously exposed development fixtures; actual normal perception, not a production App Server turn"}),
    )?;
    write(
        &config.output.join("NATIVE_RUNTIME.json"),
        &serde_json::json!({"os":std::env::consts::OS,"arch":std::env::consts::ARCH,
        "encoder":parent.encoder(),"research_abi":OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1,"kernel":std::fs::read_to_string("/proc/version")?}),
    )?;
    crate::cell_semantic_process::write_new(
        &config.output.join("CPU_PROFILE.txt"),
        &std::fs::read("/proc/cpuinfo")?,
    )?;
    let candidate = setup::train(&config, &realm, &parent, checkpoint.clone()).await?;
    let now = realm.clock.now_unix_ms()? / 1000;
    let publisher = Publisher::new(&config.output.join("artifact-owner"), now)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let runtime = std::fs::read(config.output.join("NATIVE_RUNTIME.json"))?;
    let device = std::fs::read(config.output.join("CPU_PROFILE.txt"))?;
    let mut publication_pins = setup::pins(&runtime, &device);
    let parent_manifest = observed_goal_error_imported_parent_manifest_v1(
        &parent,
        &checkpoint,
        &publication_pins,
        now,
        now + 300,
    )?;
    let request = publisher.request(
        &owner,
        "observed-parent-import",
        parent_manifest.clone(),
        observed_goal_error_artifact_bytes_v1(&parent)?,
        now,
    )?;
    owner.publish(request)?;
    publication_pins.predecessor_closure =
        vec![validate_artifact_manifest_v2(parent_manifest, now)?];
    let source = setup::source(&config, &realm, &parent, &candidate).await?;
    let publication = ObservedGoalErrorPublicationV1::read_completed(
        config.output.join("fit"),
        candidate.completion_digest(),
        source.clone(),
        publication_pins,
    )
    .await?;
    let manifest = publication.manifest(now, now + 300)?;
    let request = publisher.request(
        &owner,
        "observed-research-candidate",
        manifest,
        publication.payload().to_vec(),
        now,
    )?;
    publication.publish(&mut owner, request).await?;
    let public = publisher.seal_selection(
        &owner,
        realm.clock.now_unix_ms()? / 1000,
        &config.output.join("ARTIFACT_PUBLIC.json"),
    )?;
    let cfg = public.config(&config.output.join("artifact-owner"), now)?;
    let selection = public.selection(&cfg, &owner, now)?;
    let verified =
        public
            .verifier(&cfg)?
            .verify(&selection, &owner.current_registry_view(now)?, now)?;
    let identity =
        super::daemon_tests::identity(&config.output.join("daemon"), realm.access.agent_id())?;
    let binding = observed_goal_error_shadow_binding_v1(
        &identity,
        &publication,
        verified.selection_digest(),
    )?;
    let issued = realm.clock.now_unix_ms()?;
    realm.admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "actual-goal-research-activation".into(),
            authority_epoch: 1,
            revision: 1,
            binding,
            issued_at_unix_ms: issued,
            expires_at_unix_ms: issued + 120_000,
        },
        0,
    )?;
    drop(publication);
    drop(source);
    drop(owner);
    let (shadow, source) = load(&config, &realm, &parent, &candidate, &public).await?;
    let host = provider_host(&config, &realm, shadow).await?;
    let error = host
        .client
        .objective_start(signed[0].clone())
        .await
        .unwrap_err()
        .to_string();
    assert!(error.contains("remains HOLD"), "{error}");
    let scores = numerical(&config, 0)?;
    assert_eq!(scores["candidate_adopted"], false);
    assert!(host.objectives.get(&id(&signed[0].body.run_id))?.is_some());
    write(&config.output.join("WARM_SHADOW_RESULT.json"), &scores)?;
    host.stop().await?;
    drop(source);
    let mut public_pins = serde_json::Map::new();
    for path in [
        "ARTIFACT_PUBLIC.json",
        "realm/separate-control/original-learning-trust-public.json",
        "daemon/signed-research-requests.json",
        "NATIVE_RUNTIME.json",
        "CPU_PROFILE.txt",
    ] {
        public_pins.insert(
            path.into(),
            serde_json::json!(
                Digest32::of_bytes(&std::fs::read(config.output.join(path))?).to_string()
            ),
        );
    }
    write(
        &config.output.join("COLD_HANDOFF.json"),
        &serde_json::json!({"parent_pid":std::process::id(),"completion_sha256":candidate.completion_digest().to_string(),"public_pins":public_pins}),
    )?;
    let handoff = Digest32::of_bytes(&std::fs::read(config.output.join("COLD_HANDOFF.json"))?);
    realm.close().await?;
    let status = Command::new(std::env::current_exe()?).args(["--exact","observed_goal_error::shadow_live_tests::actual_normal_provider_shadow_cold_owners_and_revocation","--ignored","--nocapture"])
        .env("HEPTA_OBSERVED_GOAL_LIVE_CONFIG",config_path).env("HEPTA_GOAL_SHADOW_COLD_HANDOFF",handoff.to_string()).stdin(Stdio::null())
        .stdout(Stdio::from(File::create(config.output.join("cold-stdout.log"))?)).stderr(Stdio::from(File::create(config.output.join("cold-stderr.log"))?)).status()?;
    write(
        &config.output.join("COLD_PROCESS_TERMINAL.json"),
        &serde_json::json!({"exit_code":status.code(),"parent_pid":std::process::id()}),
    )?;
    assert!(
        status.success(),
        "cold process failed; inspect original retained stderr"
    );
    let cold: serde_json::Value = serde_json::from_slice(&std::fs::read(
        config.output.join("COLD_SHADOW_RESULT.json"),
    )?)?;
    assert_ne!(cold["pid"], cold["parent_pid"]);
    assert_eq!(
        cold["candidate_parameters_sha256"],
        candidate.model().numerical_digest().to_string()
    );
    println!(
        "actual normal signed control -> current research Artifact -> two actual forward next request -> cold original owners -> actual revoke refused; DENY_ALL, candidate_adopted=false"
    );
    Ok(())
}
