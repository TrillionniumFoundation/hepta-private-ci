//! Real child process with canonical Model and Parameters payloads; test authority only.
use super::super::comparison::support as pair_support;
use super::*;

#[tokio::test]
async fn stopping_ordinary_cli_consumes_both_real_heads_through_same_agentd() {
    // An external source-built executable is mandatory for this process test.
    let executable = std::env::var_os("HEPTA_TEST_LATTICE_WORKER_EXE")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| {
            if codex_utils_cargo_bin::runfiles_available() {
                codex_utils_cargo_bin::resolve_bazel_runfile(
                    Some("codex-rs/hepta-infer-worker-host"),
                    Path::new("hepta-infer-worker"),
                )
                .expect("declared source-built worker runfile")
            } else {
                codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")
                    .expect("source-built worker binary")
            }
        });
    assert!(executable.is_absolute() && executable.is_file());
    let mut f = Fixture::starting(WitnessMode::Writable).await;
    let pair = pair_support::publish(&mut f, pair_support::CANDIDATE);
    let p = &pair.candidate;
    let root = f.root.path().canonicalize().expect("root");
    // Restore an already acknowledged store. A zero/zero value is not a
    // valid Acknowledged frontier, and query startup must not weaken recovery.
    let original = crate::intuition_policy::shared_terminal_runtime_tests::support::decision(
        "stopping-existing-history",
    );
    let evidence = f.signing.sign(
        codex_hepta_learning_ledger::LearningEvidenceRoleV1::Generator,
        &codex_hepta_learning_ledger::decision_signing_payload_v2(&original)
            .expect("original payload"),
    );
    let acknowledged = f
        .learning
        .with_writer(|writer| {
            writer.append_decision(
                Digest32::ZERO,
                original,
                &evidence,
                crate::authbus_ingress::now_ms().expect("native append clock"),
            )
        })
        .expect("same writer")
        .expect("original signed fixture history");
    let learning = crate::shared_terminal_process_ledger::tests::descriptor(
        &f,
        LedgerAnchor {
            sequence: acknowledged.sequence.get(),
            chain_digest: acknowledged.chain_digest,
        },
    );
    let artifacts = artifact_descriptor(&f, &pair.baseline.current);
    let owner = write(
        &root,
        "shared-process.json",
        json!({
            "schema":"hepta.agentd.shared-terminal-process.v1",
            "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
            "workspace":f.identity.workspace,"queue_capacity":1,"parameter_scope":"native.terminal",
            "learning":write(&root,"learning.json",learning),"artifacts":write(&root,"artifacts.json",artifacts),
            "intuition":{"policy_profile_digest":digest("native-policy-profile").to_string(),
                "policy_digest":digest("native-policy").to_string(),"policy_generation":1,
                "objective_class_digest":digest("native-objective-class").to_string(),
                "model_artifact_digest":digest("native-model").to_string(),
                "scorer_contract_digest":digest("native-scorer").to_string(),
                "calibration_artifact_digest":digest("native-calibration").to_string(),
                "ood_artifact_digest":digest("native-ood").to_string(),
                "risk_rule_digest":digest("native-risk-rule").to_string(),"rng_owner_digest":null}
        }),
    );
    let manifest_bytes =
        crate::encode_hcsn_lattice_manifest_v1(&p.manifest).expect("complete manifest JSON");
    assert_eq!(
        crate::decode_hcsn_lattice_manifest_v1(&manifest_bytes).expect("roundtrip"),
        p.manifest
    );
    let manifest_path = root.join("manifest.json");
    std::fs::write(&manifest_path, manifest_bytes).expect("selected manifest");
    let baseline_manifest_path = root.join("baseline-manifest.json");
    std::fs::write(
        &baseline_manifest_path,
        crate::encode_hcsn_lattice_manifest_v1(&pair.baseline.manifest).expect("baseline manifest"),
    )
    .expect("manifest");
    let query = write(
        &root,
        "query.json",
        json!({
            "schema":"hepta.native-worker.hcsn-stopping-comparison.v1",
            "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
            "owner":owner,"registry_snapshot":pinned(&p.snapshot),
            "candidate":{"manifest":pinned(&manifest_path),"payload":pinned(&p.payload)},
            "baseline":{"manifest":pinned(&baseline_manifest_path),"payload":pinned(&pair.baseline.payload)},
            "startup_timeout_ms":20_000,"query_timeout_ms":5_000
        }),
    );
    let provider = wiremock::MockServer::start().await;
    std::fs::write(f.identity.home_root.join("config.toml"), format!(
        "model = \"lattice-query-unused-provider\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\nmodel_provider = \"lattice_fixture\"\n[model_providers.lattice_fixture]\nname = \"Unused lattice qualification provider\"\nbase_url = \"{}/v1\"\nwire_api = \"responses\"\nrequest_max_retries = 0\nstream_max_retries = 0\n", provider.uri(),
    )).expect("ordinary daemon config");
    let ledger_paths = [root.join("learning/ledger"), root.join("learning/witness")];
    let before = ledger_paths
        .each_ref()
        .map(|path| std::fs::read(path).expect("ledger"));
    // Release every fixture owner and lock before the real CLI cold acquisition.
    let (_root, identity, registry) = release(f);
    let mut child = Command::new(executable)
        .args([
            "--profile",
            "hcsn-stopping-comparison",
            "--query-config",
            query["path"].as_str().expect("path"),
            "--query-config-digest",
            query["digest"].as_str().expect("pin"),
        ])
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
    let client = crate::AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )
    .expect("client");
    let deadline = Instant::now() + Duration::from_secs(25);
    let mut promoted = false;
    loop {
        if child.try_wait().expect("worker status").is_some() {
            break;
        }
        assert!(Instant::now() < deadline, "actual worker did not finish");
        if let Ok(Ok(health)) = timeout(Duration::from_millis(250), client.health()).await
            && health.promotion_ready
            && !promoted
        {
            registry
                .compare_and_transition(
                    &identity.agent_id,
                    identity.spawn_generation,
                    AgentLifecycle::Running,
                )
                .expect("real readiness promotion");
            promoted = true;
        }
        sleep(Duration::from_millis(10)).await;
    }
    let output = timeout(Duration::from_secs(3), child.wait_with_output())
        .await
        .expect("finished worker")
        .expect("output");
    assert!(
        output.status.success(),
        "worker failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(promoted, "daemon must become promotion-ready before query");
    let output: Value = serde_json::from_slice(&output.stdout).expect("actual query result");
    assert_eq!(
        output["candidate"]["head_digest"],
        Digest32::of_bytes(support::HEAD).to_string()
    );
    assert_eq!(
        output["candidate"]["artifact_id"],
        p.manifest.artifact_id.as_str()
    );
    assert_eq!(output["candidate"]["state"], 3);
    assert_eq!(output["candidate"]["belief"], json!([1, 2]));
    assert_eq!(output["candidate"]["action"], 2);
    assert_eq!(output["candidate"]["value"], json!([1965, 2240]));
    assert_eq!(output["candidate"]["expected_steps"], json!([195, 35]));
    assert_eq!(output["authority"], "deny_all");
    assert_eq!(
        output["baseline"]["head_digest"],
        Digest32::of_bytes(pair_support::BASELINE).to_string()
    );
    assert_eq!(output["baseline"]["value"], json!([2065, 2560]));
    assert_eq!(output["baseline"]["expected_steps"], json!([19, 8]));
    assert_eq!(output["baseline"]["observation_count"], 0);
    assert_eq!(output["difference"], json!([253, 3584]));
    assert_eq!(
        output["objective_digest"],
        p.manifest.objective_class_digest.to_string()
    );
    assert_eq!(
        ledger_paths
            .each_ref()
            .map(|path| std::fs::read(path).expect("unchanged ledger")),
        before
    );
    assert!(
        provider
            .received_requests()
            .await
            .expect("provider log")
            .is_empty()
    );
    println!(
        "actual ordinary stopping comparison: both canonical HEADs, Rust exact CPU, same durable owner, same c=1/64, no provider call or ledger append"
    );
}
