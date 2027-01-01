//! Three actual child processes, real authored payloads, synthetic test authority.
use super::super::authored::support as authored_support;
use super::*;

fn executable() -> std::path::PathBuf {
    std::env::var_os("HEPTA_TEST_LATTICE_WORKER_EXE")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| {
            if codex_utils_cargo_bin::runfiles_available() {
                codex_utils_cargo_bin::resolve_bazel_runfile(
                    Some("codex-rs/hepta-infer-worker-host"),
                    Path::new("hepta-infer-worker"),
                )
                .expect("declared source-built worker")
            } else {
                codex_utils_cargo_bin::cargo_bin("hepta-infer-worker").expect("source-built worker")
            }
        })
}
fn head_value(current: &SignedCurrentArtifactHeadV1) -> Value {
    let w = &current.witness;
    json!({
        "withdrawal_scope_digest":current.withdrawal_scope_digest.to_string(),
        "binding":current.binding.to_string(),"signature":hex(&current.signature),
        "witness":{"registry_id":w.registry_id.to_string(),"generation":w.generation.get(),
            "head_digest":w.head_digest.to_string(),"predecessor_head_digest":w.predecessor_head_digest.to_string(),
            "authority_epoch":w.authority_epoch,"signer_id":w.signer_id.to_string(),
            "signing_key_digest":w.signing_key_digest.to_string(),"issued_at":w.issued_at,"expires_at":w.expires_at}
    })
}
fn owner_document(f: &Fixture, learning: Value, artifacts: Value) -> Value {
    json!({
        "schema":"hepta.agentd.shared-terminal-process.v1",
        "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
        "workspace":f.identity.workspace,"queue_capacity":1,"parameter_scope":"native.terminal",
        "learning":learning,"artifacts":artifacts,
        "intuition":{"policy_profile_digest":digest("native-policy-profile").to_string(),
            "policy_digest":digest("native-policy").to_string(),"policy_generation":1,
            "objective_class_digest":digest("native-objective-class").to_string(),
            "model_artifact_digest":digest("native-model").to_string(),
            "scorer_contract_digest":digest("native-scorer").to_string(),
            "calibration_artifact_digest":digest("native-calibration").to_string(),
            "ood_artifact_digest":digest("native-ood").to_string(),
            "risk_rule_digest":digest("native-risk-rule").to_string(),"rng_owner_digest":null}
    })
}
async fn run_worker(
    executable: &Path,
    args: &[String],
    identity: &crate::AgentdIdentity,
    registry: &codex_hepta_fleet::FleetRegistry,
) -> (Value, u32) {
    let mut child = Command::new(executable)
        .args(args)
        .current_dir(&identity.workspace)
        .env(
            codex_hepta_paths::HEPTA_FLEET_ROOT_ENV,
            &identity.fleet_root,
        )
        .env(
            crate::config::HEPTA_AGENT_ID_ENV,
            identity.agent_id.as_str(),
        )
        .env(
            crate::config::HEPTA_AGENT_GENERATION_ENV,
            identity.spawn_generation.to_string(),
        )
        .env(crate::config::HEPTA_AGENT_HOME_ENV, &identity.home_root)
        .env(crate::config::HEPTA_AGENT_RUN_ROOT_ENV, &identity.run_root)
        .env("CODEX_HOME", &identity.home_root)
        .env(
            crate::config::HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV,
            "compatibility",
        )
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()
        .expect("actual ordinary worker");
    let pid = child.id().expect("actual child ID");
    let client = crate::AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )
    .expect("client");
    let deadline = Instant::now() + Duration::from_secs(25);
    while child.try_wait().expect("status").is_none() {
        assert!(Instant::now() < deadline, "actual worker deadline");
        if let Ok(Ok(health)) = timeout(Duration::from_millis(250), client.health()).await
            && health.promotion_ready
            && !health.ready
        {
            registry
                .compare_and_transition(
                    &identity.agent_id,
                    identity.spawn_generation,
                    AgentLifecycle::Running,
                )
                .expect("actual initial Fleet promotion");
        }
        sleep(Duration::from_millis(10)).await;
    }
    let output = timeout(Duration::from_secs(3), child.wait_with_output())
        .await
        .expect("finished child")
        .expect("child output");
    assert!(
        output.status.success(),
        "worker failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    (
        serde_json::from_slice(&output.stdout).expect("actual worker JSON"),
        pid,
    )
}
fn arguments(profile: &str, config: &Value) -> Vec<String> {
    vec![
        "--profile".into(),
        profile.into(),
        "--publication-config".into(),
        config["path"].as_str().expect("path").into(),
        "--publication-config-digest".into(),
        config["digest"].as_str().expect("pin").into(),
    ]
}

fn next_process_owner(
    root: &Path,
    identity: &mut crate::AgentdIdentity,
    registry: &codex_hepta_fleet::FleetRegistry,
    owner_pin: &Value,
) -> Value {
    let current = registry
        .load_agent(&identity.agent_id)
        .expect("actual Fleet state")
        .lifecycle;
    assert_eq!(current.lifecycle, AgentLifecycle::Running);
    assert_eq!(current.generation, identity.spawn_generation + 1);
    let mut generation = current.generation;
    for state in [
        AgentLifecycle::Draining,
        AgentLifecycle::Stopped,
        AgentLifecycle::Starting,
    ] {
        generation = registry
            .compare_and_transition(&identity.agent_id, generation, state)
            .expect("normal Fleet restart transition")
            .generation;
    }
    identity.spawn_generation = generation;
    let read = |pin: &Value| {
        let bytes =
            std::fs::read(pin["path"].as_str().expect("descriptor path")).expect("descriptor");
        assert_eq!(
            Digest32::of_bytes(&bytes).to_string(),
            pin["digest"].as_str().expect("descriptor pin")
        );
        serde_json::from_slice::<Value>(&bytes).expect("descriptor JSON")
    };
    let mut owner = read(owner_pin);
    owner["spawn_generation"] = json!(generation);
    for part in ["learning", "artifacts"] {
        let mut descriptor = read(&owner[part]);
        descriptor["spawn_generation"] = json!(generation);
        owner[part] = write(
            root,
            &format!("{part}-generation-{generation}.json"),
            descriptor,
        );
    }
    write(root, &format!("owner-generation-{generation}.json"), owner)
}

#[tokio::test]
async fn authored_ordinary_cli_publishes_actual_parameters_then_new_process_queries_and_reconciles()
{
    let executable = executable();
    assert!(executable.is_absolute() && executable.is_file());
    let mut f =
        Fixture::starting_for_objective(WitnessMode::Writable, authored_support::objective()).await;
    let baseline = authored_support::baseline(&mut f);
    let intent = authored_support::intent(&f, &baseline);
    let ack = authored_support::append(&f, &intent);
    let root = f.root.path().canonicalize().expect("root");
    let ledger = crate::shared_terminal_process_ledger::tests::descriptor(
        &f,
        LedgerAnchor {
            sequence: ack.sequence.get(),
            chain_digest: ack.chain_digest,
        },
    );
    let learning = write(&root, "learning.json", ledger);
    let artifacts = artifact_descriptor(&f, &baseline.current);
    let mut successor = artifacts.clone();
    successor["recovery"]["current"] = head_value(&intent.publication.signed_current_head);
    let old_artifacts = write(&root, "artifacts-before.json", artifacts);
    let new_artifacts = write(&root, "artifacts-after.json", successor);
    let owner_before = write(
        &root,
        "owner-before.json",
        owner_document(&f, learning.clone(), old_artifacts),
    );
    let owner_after = write(
        &root,
        "owner-after.json",
        owner_document(&f, learning, new_artifacts),
    );
    let intent_path = root.join("authored-intent.json");
    std::fs::write(
        &intent_path,
        crate::encode_hcsn_authored_stopping_intent_v1(&intent).expect("retained exact intent"),
    )
    .expect("write intent");
    let payload_path = root.join("authored-input.json");
    std::fs::write(&payload_path, &intent.publication.payload).expect("actual hand-authored head");
    let publish = write(
        &root,
        "publish.json",
        json!({
            "schema":"hepta.native-worker.hcsn-authored-publication.v1","operation":"publish",
            "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
            "owner":owner_before,"intent":pinned(&intent_path),"candidate_payload":pinned(&payload_path),
            "baseline":{"snapshot":pinned(&baseline.snapshot),"payload":pinned(&baseline.payload)},
            "startup_timeout_ms":20_000,"operation_timeout_ms":5_000
        }),
    );
    let provider = wiremock::MockServer::start().await;
    std::fs::write(f.identity.home_root.join("config.toml"),format!(
        "model = \"authored-unused-provider\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\nmodel_provider = \"authored_fixture\"\n[model_providers.authored_fixture]\nname = \"Unused authored qualification provider\"\nbase_url = \"{}/v1\"\nwire_api = \"responses\"\nrequest_max_retries = 0\nstream_max_retries = 0\n",provider.uri(),
    )).expect("ordinary daemon config");
    let learning_before = authored_support::files(&root.join("learning"));
    let manifest = intent
        .publication
        .admission
        .validated_manifest
        .manifest
        .clone();
    let expected_current = intent.publication.signed_current_head.witness.head_digest;
    let expected_intent =
        crate::hcsn_authored_stopping_intent_digest_v1(&intent).expect("intent binding");
    let (_root, mut identity, registry) = release(f);
    let (published, first) = run_worker(
        &executable,
        &arguments("hcsn-authored-publication", &publish),
        &identity,
        &registry,
    )
    .await;
    assert_eq!(
        published["candidate_digest"],
        manifest.bytes_digest.to_string()
    );
    assert_eq!(
        published["baseline_digest"],
        baseline.manifest.bytes_digest.to_string()
    );
    assert_eq!(published["candidate_generation"], 2);
    assert_eq!(published["proposal_digest"], expected_intent.to_string());
    assert_eq!(
        published["decision_ack"]["event_digest"],
        ack.event_digest.to_string()
    );
    assert_eq!(
        published["publication_ack"]["registry_head_digest"],
        expected_current.to_string()
    );
    assert_eq!(published["effect"], "publication_only");
    assert_eq!(published["authority"], "deny_all");
    let manifest_path = root.join("published-manifest.json");
    std::fs::write(
        &manifest_path,
        crate::encode_hcsn_lattice_manifest_v1(&manifest).expect("actual complete manifest"),
    )
    .expect("manifest");
    let persisted_payload = root.join("artifacts/payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    let owner_after = next_process_owner(&root, &mut identity, &registry, &owner_after);
    let query = write(
        &root,
        "next-process-query.json",
        json!({
            "schema":"hepta.native-worker.hcsn-lattice-query.v1",
            "agent_id":identity.agent_id.as_str(),"spawn_generation":identity.spawn_generation,
            "owner":owner_after,"manifest":pinned(&manifest_path),
            "registry_snapshot":pinned(&authored_support::snapshot(&root,expected_current)),
            "payload":pinned(&persisted_payload),"startup_timeout_ms":20_000,"query_timeout_ms":5_000
        }),
    );
    let query_args = vec![
        "--profile".into(),
        "hcsn-lattice-query".into(),
        "--query-config".into(),
        query["path"].as_str().expect("path").into(),
        "--query-config-digest".into(),
        query["digest"].as_str().expect("pin").into(),
        "--state".into(),
        "3".into(),
    ];
    let (used, second) = run_worker(&executable, &query_args, &identity, &registry).await;
    assert_ne!(first, second);
    assert_eq!(used["head_digest"], manifest.bytes_digest.to_string());
    assert_eq!(used["artifact_id"], manifest.artifact_id.as_str());
    assert_eq!(used["value"], json!([1965, 2240]));
    assert_eq!(used["authority"], "deny_all");
    let owner_after = next_process_owner(&root, &mut identity, &registry, &owner_after);
    let historical = write(
        &root,
        "historical-next-process.json",
        json!({
            "schema":"hepta.native-worker.hcsn-authored-publication.v1","operation":"historical",
            "agent_id":identity.agent_id.as_str(),"spawn_generation":identity.spawn_generation,
            "owner":owner_after,"intent":pinned(&intent_path),"candidate_payload":pinned(&payload_path),
            "startup_timeout_ms":20_000,"operation_timeout_ms":5_000
        }),
    );
    let artifact_before_history = authored_support::files(&root.join("artifacts"));
    let (recovered, third) = run_worker(
        &executable,
        &arguments("hcsn-authored-publication-history", &historical),
        &identity,
        &registry,
    )
    .await;
    assert_ne!(first, third);
    assert_ne!(second, third);
    assert_eq!(recovered["found"], true);
    assert_eq!(recovered["receipt"], published);
    assert_eq!(recovered["effect"], "historical_read_only");
    assert_eq!(
        artifact_before_history,
        authored_support::files(&root.join("artifacts"))
    );
    assert_eq!(
        learning_before,
        authored_support::files(&root.join("learning"))
    );
    assert!(
        provider
            .received_requests()
            .await
            .expect("provider log")
            .is_empty()
    );
    println!(
        "actual authored CLI: original Decision ACK -> actual Parameters generation 2 publication -> distinct-process exact Rust CPU query -> read-only historical ACK; no independent evaluation or selection"
    );
}
