use std::process::Command;

use codex_utils_cargo_bin::cargo_bin;
use pretty_assertions::assert_eq;

#[cfg(unix)]
#[path = "../src/final_use_process_identity_test_support.rs"]
mod issuer_process_fixture;

#[cfg(unix)]
#[path = "../src/final_use_issuer_test_support.rs"]
mod issuer_fixture;

#[test]
fn installed_worker_help_exposes_the_generation_contract() -> Result<(), Box<dyn std::error::Error>>
{
    let output = Command::new(cargo_bin("hepta-infer-worker")?)
        .arg("--help")
        .output()?;
    assert!(output.status.success());
    assert_eq!(output.stderr, Vec::<u8>::new());
    insta::assert_snapshot!(String::from_utf8(output.stdout)?, @r"
hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--shared-learning-config ABSOLUTE_JSON --shared-learning-config-digest HEX] [--capture-native-turn-record ABSOLUTE_NEW_FILE] [--remember-native-turn-with-dev-owner] [--output-generation-profile ABSOLUTE_JSON --output-generation-session-id N]
Alternative numerical profile: --profile hcsn-lattice-query --query-config ABSOLUTE_JSON --query-config-digest HEX --state 0..8. Requires an already registered DatasetIndependent head and returns exact read-only advice.
Two-payload profile: --profile hcsn-stopping-comparison --query-config ABSOLUTE_JSON --query-config-digest HEX. Both registered payloads must share the exact c=1/64 objective; this returns mathematical advice only.
Direct parameter publication: --profile hcsn-authored-publication --publication-config ABSOLUTE_JSON --publication-config-digest HEX. Requires the original Generator Decision/ACK and external signed CURRENT. Use hcsn-authored-publication-history with a historical descriptor for read-only ACK lookup; neither profile grants selection or task effects.
Reads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch.
--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port.
Capture is opt-in, plain-input only, and requires an existing private canonical parent directory. File export grants no Memory, Replay or training permission. The explicit dev-owner option stores a private Provisional record through a separately configured owner; it grants no sharing or training permission.
Output generation executes a fixed text/JSON structure contract and cannot be combined with --context-query, --intelligence-*, shared learning, or native turn capture/persistence options.
Profile schema 1 generates on Emit; schema 2 explicitly seals the last observed native candidate locally without another model call.
");
    Ok(())
}

#[test]
fn missing_profile_schema_fails_before_authority_or_journal_io()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let profile = temporary.path().join("invalid.json");
    let journal = temporary.path().join("journal");
    std::fs::write(&profile, b"{}")?;
    let output = Command::new(cargo_bin("hepta-infer-worker")?)
        .args(["--profile", "native-app-server", "--agentd-socket"])
        .arg(temporary.path().join("absent.sock"))
        .args([
            "--agent-id",
            "00000000-0000-4000-8000-000000000001",
            "--generation",
            "1",
            "--model",
            "model",
            "--journal",
        ])
        .arg(&journal)
        .args([
            "--request-id",
            "invalid-profile",
            "--maximum-in-flight",
            "1",
            "--final-use-authority-config",
        ])
        .arg(temporary.path().join("absent-authority.json"))
        .arg("--output-generation-profile")
        .arg(&profile)
        .args(["--output-generation-session-id", "9"])
        .output()?;
    assert!(!output.status.success());
    assert_eq!(output.stdout, Vec::<u8>::new());
    assert!(String::from_utf8(output.stderr)?.contains("schema_version"));
    assert!(!journal.exists());
    Ok(())
}

#[cfg(unix)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn executable_runs_and_reopens_a_fixed_portfolio_without_new_provider_calls()
-> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    use codex_hepta_agentd::test_support::CognitiveTestHost;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_contracts::FinalUseRevocations;
    use codex_hepta_infer_core::durable_control::DurableInferenceControl;
    use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
    use codex_hepta_types::Digest32;
    use core_test_support::responses;
    use ed25519_dalek::SigningKey;
    use std::collections::BTreeMap;
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;
    use std::process::Stdio;
    use std::time::Duration;
    use tokio::io::AsyncWriteExt;
    use tokio::net::UnixListener;
    use tokio::time::timeout;

    const MODEL: &str = "mock-model";
    const CONTENT: &str = r#"{"answer":"provider output"}"#;
    let temporary = tempfile::tempdir()?;
    std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700))?;
    let server = responses::start_mock_server().await;
    let bodies = (0..3)
        .map(|index| {
            let id = format!("cli-generation-{index}");
            responses::sse(vec![
                responses::ev_response_created(&id),
                responses::ev_message_item_added(&id, ""),
                responses::ev_output_text_delta(CONTENT),
                responses::ev_assistant_message(&id, CONTENT),
                responses::ev_completed(&id),
            ])
        })
        .collect();
    let observed = responses::mount_sse_sequence(&server, bodies).await;
    let codex_executable = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        std::path::PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        let binary_name = format!("codex{}", std::env::consts::EXE_SUFFIX);
        codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            std::path::Path::new(&binary_name),
        )?
    } else {
        cargo_bin("codex")?
    };
    let host = CognitiveTestHost::start(
        temporary.path().join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14")?,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_executable,
    )
    .await?;
    let socket = temporary.path().join("authority.sock");
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let signer = SigningKey::from_bytes(&[80; 32]);
    let config = FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "authority-owner".into(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: temporary.path().join("authority-state"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2000,
        issuer_process_identity: issuer_process_fixture::current_issuer_identity()?.map(
            |observed| {
                codex_hepta_infer_worker_host::final_use_authorizer::IssuerProcessIdentityConfig {
                    executable_sha256: observed.executable_sha256,
                    cgroup_sha256: observed.cgroup_sha256,
                    boot_id_sha256: observed.boot_id_sha256,
                }
            },
        ),
    };
    let authority_file = temporary.path().join("authority.json");
    std::fs::write(&authority_file, serde_json::to_vec(&config)?)?;
    std::fs::set_permissions(&authority_file, std::fs::Permissions::from_mode(0o600))?;
    let issuer = tokio::spawn(async move {
        for nonce in 1..=3 {
            let (stream, _) = timeout(Duration::from_secs(30), listener.accept()).await??;
            let (read, write) = stream.into_split();
            issuer_fixture::serve_connection(
                read,
                write,
                Some(&signer),
                FinalUseRevocations {
                    authority_epoch: 9,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
                nonce,
                /*denial_reason*/ None,
            )
            .await?;
        }
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    });
    let profile = temporary.path().join("profile.json");
    std::fs::write(
        &profile,
        serde_json::to_vec(&serde_json::json!({
            "schema_version":1, "fields":[{"name":"answer", "required":true, "minimum_bytes":1, "maximum_bytes":128}],
            "states":[
                {"field_mask":0, "emission":null, "refinements":[{"cost_units":2, "utility_charge":0.0, "instruction":"write answer", "outcomes":[{"probability":1.0,"next_state":1}]}]},
                {"field_mask":1, "emission":{"utility":1.0,"cost_units":1,"instruction":"emit answer"}, "refinements":[]}
            ], "initial_state":0, "budget_units":3, "horizon":1, "utility":{"kind":"expected_value"}, "maximum_output_bytes":1024
        }))?,
    )?;
    let exact_profile = temporary.path().join("exact-profile.json");
    let exact_data = serde_json::json!({
        "schema_version": 2,
        "completion_mode": "seal_observed_native_candidate",
        "profile": serde_json::from_slice::<serde_json::Value>(&std::fs::read(&profile)?)?,
    });
    std::fs::write(&exact_profile, serde_json::to_vec(&exact_data)?)?;
    let changed_profile = temporary.path().join("changed-profile.json");
    let mut changed_data = exact_data.clone();
    // Change only utility, not the selected action or instruction. The full V2
    // digest must nevertheless make the original Refine payload conflict.
    changed_data["profile"]["states"][1]["emission"]["utility"] = serde_json::json!(0.75);
    std::fs::write(&changed_profile, serde_json::to_vec(&changed_data)?)?;
    let journal = temporary.path().join("journal");
    let mut original: BTreeMap<&str, Vec<u8>> = BTreeMap::new();
    let task = "write the requested answer";
    for (index, (profile_path, request_id, task, expected_status)) in [
        (&profile, "cli-portfolio", task, "completed"),
        (&profile, "cli-portfolio", task, "completed"),
        (&exact_profile, "cli-exact", task, "completed"),
        (&exact_profile, "cli-exact", task, "completed"),
        (&exact_profile, "cli-exact", task, "completed"),
        (&exact_profile, "cli-portfolio", task, "rejected"),
        (&profile, "cli-exact", task, "indeterminate"),
        (&changed_profile, "cli-exact", task, "rejected"),
        (&exact_profile, "cli-exact", "changed task", "rejected"),
    ]
    .into_iter()
    .enumerate()
    {
        let journal_before = std::fs::read(&journal).ok();
        let mut child = tokio::process::Command::new(cargo_bin("hepta-infer-worker")?)
            .args(["--profile", "native-app-server", "--agentd-socket"])
            .arg(host.control_socket())
            .arg("--agent-id")
            .arg(host.agent_id().to_string())
            .args(["--generation", "1", "--model", MODEL, "--journal"])
            .arg(&journal)
            .args([
                "--request-id",
                request_id,
                "--maximum-in-flight",
                "1",
                "--final-use-authority-config",
            ])
            .arg(&authority_file)
            .arg("--output-generation-profile")
            .arg(profile_path)
            .args([
                "--output-generation-session-id",
                "42",
                "--timeout-ms",
                "15000",
            ])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true)
            .spawn()?;
        let mut input = child.stdin.take().ok_or("worker stdin not piped")?;
        input.write_all(task.as_bytes()).await?;
        drop(input);
        let output = timeout(Duration::from_secs(40), child.wait_with_output()).await??;
        assert!(
            output.status.success() == (expected_status == "completed"),
            "worker failed: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        let report: serde_json::Value = serde_json::from_slice(&output.stdout)?;
        assert_eq!(report["status"], serde_json::json!(expected_status));
        if expected_status != "completed" {
            assert_eq!(report["steps"].as_array().ok_or("missing steps")?.len(), 1);
            assert!(report["steps"][0]["execution"].is_null());
            assert!(report["output_digest"].is_null());
            assert!(report["completion"].is_null());
            assert_eq!(Some(std::fs::read(&journal)?), journal_before);
            continue;
        }
        assert_eq!(
            (
                &report["status"],
                &report["remaining_units"],
                &report["output_digest"]
            ),
            (
                &serde_json::json!("completed"),
                &serde_json::json!(0),
                &serde_json::json!(Digest32::of_bytes(CONTENT.as_bytes()).to_string())
            )
        );
        assert_eq!(report["steps"].as_array().ok_or("missing steps")?.len(), 2);
        if report["schema_version"] == 2 {
            assert!(report["steps"][1]["execution"].is_null());
            if index != 4 {
                assert_eq!(
                    report["completion"]["source"]["observation"],
                    report["steps"][0]["execution"]
                );
            }
            assert_eq!(
                serde_json::json!({
                    "mode": report["completion_mode"],
                    "phase": report["completion"]["phase"],
                    "bytes": report["completion"]["output_bytes"],
                    "run": report["completion"]["binding"]["run_id"],
                    "source": report["completion"]["binding"]["source_request_id"],
                    "revision": report["completion"]["binding"]["source_revision"],
                    "profile": report["completion"]["binding"]["profile_digest"],
                    "task": report["completion"]["binding"]["task_digest"],
                    "version": report["completion"]["binding"]["decision_version"],
                }),
                serde_json::json!({
                    "mode": "seal_observed_native_candidate",
                    "phase": "committed",
                    "bytes": CONTENT.as_bytes(),
                    "run": report["steps"][1]["request_id"],
                    "source": report["steps"][0]["request_id"],
                    "revision": report["completion"]["source"]["revision"],
                    "profile": report["profile_digest"],
                    "task": report["task_digest"],
                    "version": report["steps"][1]["version"],
                })
            );
            assert!(
                observed.requests()[2].body_json().to_string().contains(
                    report["profile_digest"]
                        .as_str()
                        .ok_or("missing V2 digest")?
                )
            );
        }
        if let Some(first) = original.get(request_id) {
            if index == 4 {
                let first: serde_json::Value = serde_json::from_slice(first)?;
                assert_eq!(report["completion"], first["completion"]);
                assert_eq!(
                    report["steps"][0]["execution"]["observed_output_tokens"],
                    serde_json::json!(
                        first["steps"][0]["execution"]["observed_output_tokens"]
                            .as_u64()
                            .unwrap_or_default()
                            + 1
                    )
                );
                assert_eq!(Some(std::fs::read(&journal)?), journal_before);
            } else {
                assert_eq!(&output.stdout, first);
            }
        } else {
            original.insert(request_id, output.stdout);
        }
        if index == 3 {
            // A controlled local fixture update, not a second provider result.
            // Reopening must retain the already committed historical receipt.
            let mut durable = DurableInferenceControl::open(&journal, /*capacity*/ 16_384)?;
            let source_id = report["steps"][0]["request_id"]
                .as_str()
                .ok_or("missing native source ID")?;
            let mut observation = durable
                .native_record(source_id)
                .and_then(|source| source.observation.clone())
                .ok_or("missing real source observation")?;
            observation.observed_output_tokens =
                Some(observation.observed_output_tokens.unwrap_or_default() + 1);
            durable.settle_native(source_id, observation)?;
        }
    }
    let mut oversized: serde_json::Value = serde_json::from_slice(&std::fs::read(&profile)?)?;
    oversized["fields"][0]["maximum_bytes"] = serde_json::json!(10000);
    oversized["maximum_output_bytes"] = serde_json::json!(16384);
    let oversized_path = temporary.path().join("capacity-profile.json");
    std::fs::write(&oversized_path, serde_json::to_vec(&oversized)?)?;
    let before_rejection = std::fs::read(&journal)?;
    let mut child = tokio::process::Command::new(cargo_bin("hepta-infer-worker")?)
        .args(["--profile", "native-app-server", "--agentd-socket"])
        .arg(host.control_socket())
        .arg("--agent-id")
        .arg(host.agent_id().to_string())
        .args(["--generation", "1", "--model", MODEL, "--journal"])
        .arg(&journal)
        .args([
            "--request-id",
            "cli-capacity-rejected",
            "--maximum-in-flight",
            "1",
            "--final-use-authority-config",
        ])
        .arg(&authority_file)
        .arg("--output-generation-profile")
        .arg(&oversized_path)
        .args([
            "--output-generation-session-id",
            "42",
            "--timeout-ms",
            "15000",
        ])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()?;
    let mut input = child.stdin.take().ok_or("worker stdin not piped")?;
    let oversized_task = "x".repeat(24000);
    input.write_all(oversized_task.as_bytes()).await?;
    drop(input);
    let rejected = timeout(Duration::from_secs(40), child.wait_with_output()).await??;
    assert!(!rejected.status.success());
    assert_eq!(rejected.stdout, Vec::<u8>::new());
    insta::assert_snapshot!(String::from_utf8(rejected.stderr)?, @r#"
Error: generation task and output bounds exceed native prompt capacity
"#);
    assert_eq!(std::fs::read(&journal)?, before_rejection);
    assert_eq!(observed.requests().len(), 3);
    issuer.await??;
    host.shutdown().await;
    Ok(())
}

#[test]
fn authorized_worker_rejects_ordinary_profiles_before_owner_io()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let config = temporary.path().join("absent-config.json");
    let digest = "01".repeat(32);
    for profile in [
        "hcsn-lattice-query",
        "hcsn-stopping-comparison",
        "hcsn-authored-publication",
        "hcsn-authored-publication-history",
    ] {
        let mut command = Command::new(cargo_bin("hepta-infer-authorized-worker")?);
        command.args(["--profile", profile]);
        if profile.starts_with("hcsn-authored-") {
            command
                .arg("--publication-config")
                .arg(&config)
                .args(["--publication-config-digest", &digest]);
        } else {
            command
                .arg("--query-config")
                .arg(&config)
                .args(["--query-config-digest", &digest]);
        }
        if profile == "hcsn-lattice-query" {
            command.args(["--state", "0"]);
        }
        let output = command.output()?;
        assert!(!output.status.success(), "{profile}");
        assert_eq!(output.stdout, Vec::<u8>::new());
        assert!(
            String::from_utf8(output.stderr)?.contains("requires --profile native-app-server"),
            "{profile}"
        );
        assert_eq!(std::fs::read_dir(temporary.path())?.count(), 0);
    }
    Ok(())
}

#[test]
fn authorized_worker_rejects_shared_learning_before_owner_io()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let digest = "01".repeat(32);
    let output = Command::new(cargo_bin("hepta-infer-authorized-worker")?)
        .args(["--profile", "native-app-server", "--agentd-socket"])
        .arg(temporary.path().join("absent.sock"))
        .args([
            "--agent-id",
            "00000000-0000-4000-8000-000000000001",
            "--generation",
            "1",
            "--model",
            "model",
            "--journal",
        ])
        .arg(temporary.path().join("journal"))
        .args([
            "--request-id",
            "shared-learning-not-authorized",
            "--maximum-in-flight",
            "1",
            "--final-use-authority-config",
        ])
        .arg(temporary.path().join("authority.json"))
        .arg("--execution-trust-store")
        .arg(temporary.path().join("trust.json"))
        .arg("--execution-authority-bundle")
        .arg(temporary.path().join("execution.json"))
        .args([
            "--intelligence-run-id",
            "run",
            "--intelligence-revision",
            "1",
            "--intelligence-context-digest",
            &digest,
            "--intelligence-envelope-digest",
            &digest,
            "--shared-learning-config",
        ])
        .arg(temporary.path().join("shared.json"))
        .args(["--shared-learning-config-digest", &digest])
        .output()?;
    assert!(!output.status.success());
    assert_eq!(output.stdout, Vec::<u8>::new());
    assert!(
        String::from_utf8(output.stderr)?
            .contains("shared learning is only supported by hepta-infer-worker")
    );
    assert_eq!(std::fs::read_dir(temporary.path())?.count(), 0);
    Ok(())
}
