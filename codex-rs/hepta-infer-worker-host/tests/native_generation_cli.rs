use std::process::Command;

use codex_utils_cargo_bin::cargo_bin;
use pretty_assertions::assert_eq;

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
hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--context-delivery attach|withhold] [--timeout-ms N] [--observed-turn-output ABSOLUTE_NEW_PATH] [--capture-native-turn-record ABSOLUTE_NEW_FILE] [--remember-native-turn-with-dev-owner] [--output-generation-profile ABSOLUTE_JSON --output-generation-session-id N]
Reads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch.
--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port. Withhold retains retrieval and final owner revalidation; only explicit context attachment is suppressed.
--journal must name an absolute private Unix WAL; its sibling metrics journal must recover before serving.
--observed-turn-output opts into a private Unix file under an existing private owner directory with no symlink ancestors. Its capture status is reported separately on stderr; stdout remains the model result. Journal replay never creates a fresh capture. Export failure does not retry the model.
--capture-native-turn-record is plain-input only and publishes a bounded private record in an existing canonical mode 0700 owner directory. File export grants no Memory, Replay or training permission. --remember-native-turn-with-dev-owner makes one explicit private Provisional write through a separately configured owner; an unknown result must never be retried automatically.
Output generation executes a fixed text/JSON structure contract and cannot be combined with --context-query, --intelligence-*, or native turn observation/capture/persistence options.
Profile schema 1 generates on Emit; schema 2 explicitly seals the last observed native candidate locally without another model call.
Native process capture is an explicit intelligence-only opt-in: --native-capture-config ABSOLUTE_JSON --native-capture-config-digest HEX. It requires the existing capture owner, Replay source, original Generator Decision and independent Observer. In this mode stdout wraps the original physical output with a separate capture status; a capture receipt grants no new model use.
Linux explicit Generator intent: hepta-infer-worker capture-decision --operation admit|history --config ABSOLUTE_JSON --config-digest HEX. This separate command never dispatches a provider or creates a Generator signature; retain the original configuration for history after any unknown reply.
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
    #[cfg(target_os = "linux")]
    use tokio::io::AsyncBufReadExt;
    #[cfg(target_os = "linux")]
    use tokio::io::AsyncReadExt;
    use tokio::io::AsyncWriteExt;
    #[cfg(target_os = "linux")]
    use tokio::io::BufReader;
    #[cfg(not(target_os = "linux"))]
    use tokio::net::UnixListener;
    use tokio::time::timeout;

    const MODEL: &str = "mock-model";
    const CONTENT: &str = r#"{"answer":"provider output"}"#;
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().canonicalize()?;
    std::fs::set_permissions(root.as_path(), std::fs::Permissions::from_mode(0o700))?;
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
        root.as_path().join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14")?,
        MODEL,
        &format!("{}/v1", server.uri()),
        &codex_executable,
    )
    .await?;
    let socket = root.as_path().join("authority.sock");
    #[cfg(not(target_os = "linux"))]
    let listener = UnixListener::bind(&socket)?;
    // Use the existing small relay so the fixed production deadline measures
    // the signed exchange and real peer checks, without hashing this large
    // integration-test harness twice. Signing stays in the test process.
    #[cfg(target_os = "linux")]
    let (mut issuer_process, mut issuer_reader, mut issuer_writer, issuer_process_identity) = {
        use codex_hepta_infer_worker_host::final_use_authorizer::IssuerProcessIdentityConfig;
        use sha2::Digest;
        use std::io::Read;

        let executable = codex_utils_cargo_bin::cargo_bin("test_final_use_issuer")?;
        let mut process = tokio::process::Command::new(executable)
            .arg(&socket)
            .arg("3")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .kill_on_drop(true)
            .spawn()?;
        let mut reader = BufReader::new(
            process
                .stdout
                .take()
                .ok_or("test issuer stdout was not piped")?,
        );
        let writer = process
            .stdin
            .take()
            .ok_or("test issuer stdin was not piped")?;
        let mut ready = [0_u8; 6];
        timeout(
            Duration::from_secs(/*secs*/ 30),
            reader.read_exact(&mut ready),
        )
        .await??;
        if ready != *b"ready\n" {
            return Err("unexpected test issuer readiness message".into());
        }
        let pid = process
            .id()
            .ok_or("test issuer exited before identity capture")?;
        let proc_root = std::path::PathBuf::from(format!("/proc/{pid}"));
        // Pin this actual child before the worker connects. Never derive the
        // configured identity from a peer selected by the connecting client.
        let mut executable = std::fs::File::open(proc_root.join("exe"))?;
        assert!(executable.metadata()?.len() <= 512 * 1024 * 1024);
        let mut executable_digest = sha2::Sha256::new();
        let mut buffer = [0_u8; 64 * 1024];
        loop {
            let length = executable.read(&mut buffer)?;
            if length == 0 {
                break;
            }
            executable_digest.update(&buffer[..length]);
        }
        let canonical_proc_text =
            |path: &std::path::Path| -> Result<Vec<u8>, Box<dyn std::error::Error + Send + Sync>> {
                let mut bytes = std::fs::read(path)?;
                while bytes.last().is_some_and(u8::is_ascii_whitespace) {
                    bytes.pop();
                }
                Ok(bytes)
            };
        let identity = IssuerProcessIdentityConfig {
            executable_sha256: format!("{:x}", executable_digest.finalize()),
            cgroup_sha256: format!(
                "{:x}",
                sha2::Sha256::digest(canonical_proc_text(&proc_root.join("cgroup"))?)
            ),
            boot_id_sha256: format!(
                "{:x}",
                sha2::Sha256::digest(canonical_proc_text(std::path::Path::new(
                    "/proc/sys/kernel/random/boot_id"
                ))?)
            ),
        };
        (process, reader, writer, Some(identity))
    };
    #[cfg(not(target_os = "linux"))]
    let issuer_process_identity = None;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let signer = SigningKey::from_bytes(&[80; 32]);
    let config = FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "authority-owner".into(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: root.as_path().join("authority-state"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2000,
        issuer_process_identity,
    };
    let authority_file = root.as_path().join("authority.json");
    std::fs::write(&authority_file, serde_json::to_vec(&config)?)?;
    std::fs::set_permissions(&authority_file, std::fs::Permissions::from_mode(0o600))?;
    #[cfg(target_os = "linux")]
    let issuer = tokio::spawn(async move {
        for nonce in 1..=3 {
            if timeout(Duration::from_secs(/*secs*/ 30), issuer_reader.fill_buf())
                .await??
                .is_empty()
            {
                return Err("test issuer closed before the next request".into());
            }
            issuer_fixture::serve_connection(
                &mut issuer_reader,
                &mut issuer_writer,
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
        // Keep the peer alive through the final client's post-exchange check.
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(issuer_writer)
    });
    #[cfg(not(target_os = "linux"))]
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
    let profile = root.as_path().join("profile.json");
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
    let exact_profile = root.as_path().join("exact-profile.json");
    let exact_data = serde_json::json!({
        "schema_version": 2,
        "completion_mode": "seal_observed_native_candidate",
        "profile": serde_json::from_slice::<serde_json::Value>(&std::fs::read(&profile)?)?,
    });
    std::fs::write(&exact_profile, serde_json::to_vec(&exact_data)?)?;
    let changed_profile = root.as_path().join("changed-profile.json");
    let mut changed_data = exact_data.clone();
    // Change only utility, not the selected action or instruction. The full V2
    // digest must nevertheless make the original Refine payload conflict.
    changed_data["profile"]["states"][1]["emission"]["utility"] = serde_json::json!(0.75);
    std::fs::write(&changed_profile, serde_json::to_vec(&changed_data)?)?;
    let journal = root.as_path().join("journal");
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
    let oversized_path = root.as_path().join("capacity-profile.json");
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
Error: "generation task and output bounds exceed native prompt capacity"
"#);
    assert_eq!(std::fs::read(&journal)?, before_rejection);
    assert_eq!(observed.requests().len(), 3);
    #[cfg(target_os = "linux")]
    {
        drop(issuer.await??);
        if !timeout(Duration::from_secs(/*secs*/ 5), issuer_process.wait())
            .await??
            .success()
        {
            return Err("test issuer process failed".into());
        }
    }
    #[cfg(not(target_os = "linux"))]
    issuer.await??;
    host.shutdown().await;
    Ok(())
}
