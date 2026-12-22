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
hepta-infer-worker --profile native-app-server --agentd-socket PATH --agent-id ID --generation N --model MODEL --journal PATH --request-id ID --maximum-in-flight N --final-use-authority-config ABSOLUTE_JSON [--intelligence-run-id ID --intelligence-revision N --intelligence-context-digest HEX --intelligence-envelope-digest HEX] [--context-query TEXT] [--timeout-ms N] [--capture-native-turn-record ABSOLUTE_NEW_FILE] [--remember-native-turn-with-dev-owner] [--output-generation-profile ABSOLUTE_JSON --output-generation-session-id N]
Reads one prompt from stdin; an independent final-use authority must sign the exact turn/start binding before model dispatch. Capture is opt-in, plain-input only, and requires an existing private canonical parent directory. File export grants no Memory, Replay or training permission. The explicit dev-owner option stores a private Provisional record through a separately configured owner; it grants no sharing or training permission.
--context-query and --intelligence-* are mutually exclusive until the owner provides a combined final-use port.
Output generation executes a fixed text/JSON structure contract and cannot be combined with --context-query, --intelligence-*, or native turn capture/persistence options.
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
    use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
    use codex_hepta_types::Digest32;
    use core_test_support::responses;
    use ed25519_dalek::SigningKey;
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
    let bodies = (0..2)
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
        issuer_process_identity: None,
    };
    let authority_file = temporary.path().join("authority.json");
    std::fs::write(&authority_file, serde_json::to_vec(&config)?)?;
    std::fs::set_permissions(&authority_file, std::fs::Permissions::from_mode(0o600))?;
    let issuer = tokio::spawn(async move {
        for nonce in 1..=2 {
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
    let journal = temporary.path().join("journal");
    let mut original = None;
    for _ in 0..2 {
        let mut child = tokio::process::Command::new(cargo_bin("hepta-infer-worker")?)
            .args(["--profile", "native-app-server", "--agentd-socket"])
            .arg(host.control_socket())
            .arg("--agent-id")
            .arg(host.agent_id().to_string())
            .args(["--generation", "1", "--model", MODEL, "--journal"])
            .arg(&journal)
            .args([
                "--request-id",
                "cli-portfolio",
                "--maximum-in-flight",
                "1",
                "--final-use-authority-config",
            ])
            .arg(&authority_file)
            .arg("--output-generation-profile")
            .arg(&profile)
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
        input.write_all(b"write the requested answer").await?;
        drop(input);
        let output = timeout(Duration::from_secs(40), child.wait_with_output()).await??;
        assert!(
            output.status.success(),
            "worker failed: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        let report: serde_json::Value = serde_json::from_slice(&output.stdout)?;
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
        if let Some(first) = &original {
            assert_eq!(&output.stdout, first);
        } else {
            original = Some(output.stdout);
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
Error: "generation task and output bounds exceed native prompt capacity"
"#);
    assert_eq!(std::fs::read(&journal)?, before_rejection);
    assert_eq!(observed.requests().len(), 2);
    issuer.await??;
    host.shutdown().await;
    Ok(())
}
