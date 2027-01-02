#![cfg(unix)]

use std::collections::BTreeSet;
use std::error::Error;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;

use codex_app_server_protocol::TurnStartParams;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::native_app_server::NativeRunOutput;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::process::Command;
use tokio::time::timeout;

#[cfg(unix)]
#[path = "../src/final_use_process_identity_test_support.rs"]
mod issuer_process_fixture;

#[path = "../src/final_use_issuer_test_support.rs"]
mod issuer_fixture;

type Result<T> = std::result::Result<T, Box<dyn Error + Send + Sync>>;
const PROMPT: &str = "explicit local operator capture fixture; no training permission";
const ANSWER: &str = "observed fixture response; no correctness claim";

async fn invoke(mut command: Command) -> Result<Output> {
    let mut child = command
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()?;
    child
        .stdin
        .take()
        .ok_or("worker stdin")?
        .write_all(PROMPT.as_bytes())
        .await?;
    Ok(timeout(Duration::from_secs(30), child.wait_with_output()).await??)
}

fn worker(host: &CognitiveTestHost, root: &Path, request: &str) -> Result<Command> {
    let mut command = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?);
    command
        .args(["--profile", "native-app-server", "--agentd-socket"])
        .arg(host.control_socket())
        .arg("--agent-id")
        .arg(host.agent_id().as_str())
        .args(["--generation", "1", "--model", "mock-model", "--journal"])
        .arg(root.join("journal"))
        .args([
            "--request-id",
            request,
            "--maximum-in-flight",
            "1",
            "--timeout-ms",
            "20000",
            "--final-use-authority-config",
        ])
        .arg(root.join("authority.json"));
    Ok(command)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_cli_capture_requires_opt_in_and_a_fresh_settled_success() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = directory.path().canonicalize()?;
    let exports = root.join("exports");
    std::fs::create_dir(&exports)?;
    std::fs::set_permissions(&exports, std::fs::Permissions::from_mode(0o700))?;
    let server = responses::start_mock_server().await;
    let mut bodies = Vec::new();
    for answer in [ANSWER.to_string(), ANSWER.to_string(), "x".repeat(24_000)] {
        bodies.push(responses::sse(vec![
            responses::ev_response_created("fixture-response"),
            responses::ev_message_item_added("fixture-message", ""),
            responses::ev_output_text_delta(&answer),
            responses::ev_assistant_message("fixture-message", &answer),
            responses::ev_completed("fixture-response"),
        ]));
    }
    bodies.push(responses::sse(vec![responses::ev_response_created("failed-response"),
        serde_json::json!({"type":"response.failed","response":{"id":"failed-response","error":{"code":"insufficient_quota","message":"controlled fixture refusal"}}})]));
    bodies.push(responses::sse(vec![
        responses::ev_response_created("dev-owner-unconfigured"),
        responses::ev_message_item_added("dev-owner-message", ""),
        responses::ev_output_text_delta(ANSWER),
        responses::ev_assistant_message("dev-owner-message", ANSWER),
        responses::ev_completed("dev-owner-unconfigured"),
    ]));
    let requests = responses::mount_sse_sequence(&server, bodies).await;
    let codex = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        path.into()
    } else if codex_utils_cargo_bin::runfiles_available() {
        codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            Path::new(&format!("codex{}", std::env::consts::EXE_SUFFIX)),
        )?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    let host = CognitiveTestHost::start(
        root.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14")?,
        "mock-model",
        &format!("{}/v1", server.uri()),
        &codex,
    )
    .await?;
    let signer = SigningKey::from_bytes(&[91; 32]);
    let socket = root.join("authority.sock");
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    let config = FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "authority-owner".into(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: root.join("authority-state"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2_000,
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
    let config_path = root.join("authority.json");
    std::fs::write(&config_path, serde_json::to_vec(&config)?)?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o600))?;
    let issuer = tokio::spawn(async move {
        for nonce in 1..=5 {
            let (stream, _) = timeout(Duration::from_secs(30), listener.accept()).await??;
            let (reader, writer) = stream.into_split();
            drop(
                issuer_fixture::serve_connection(
                    reader,
                    writer,
                    Some(&signer),
                    FinalUseRevocations {
                        authority_epoch: 9,
                        revision: 1,
                        revoked_grant_ids: BTreeSet::new(),
                    },
                    nonce,
                    /*denial_reason*/ None,
                )
                .await?,
            );
        }
        Ok::<_, Box<dyn Error + Send + Sync>>(())
    });
    let default = invoke(worker(&host, &root, "capture-default-off")?).await?;
    assert!(
        default.status.success(),
        "{}",
        String::from_utf8_lossy(&default.stderr)
    );
    assert!(serde_json::from_slice::<NativeRunOutput>(&default.stdout)?.succeeded());
    assert_eq!(std::fs::read_dir(&exports)?.count(), 0);
    assert!(
        !String::from_utf8_lossy(&default.stderr).contains("hepta.native.observed-turn-export")
    );

    let record_path = exports.join("record.json");
    let mut command = worker(&host, &root, "capture-enabled")?;
    command
        .arg("--capture-native-turn-record")
        .arg(&record_path);
    let completed = invoke(command).await?;
    assert!(
        completed.status.success(),
        "{}",
        String::from_utf8_lossy(&completed.stderr)
    );
    let output: NativeRunOutput = serde_json::from_slice(&completed.stdout)?;
    assert!(output.succeeded());
    assert_eq!(output.output, ANSWER);
    let raw = std::fs::read(&record_path)?;
    let document: Value = serde_json::from_slice(&raw)?;
    assert_eq!(document["profile"], "hepta.native.observed-turn-memory.v1");
    assert_eq!(document["owner"], host.agent_id().as_str());
    assert_eq!(document["generation"], 1);
    let submitted: TurnStartParams = serde_json::from_slice(&serde_json::from_value::<Vec<u8>>(
        document["request_payload"].clone(),
    )?)?;
    assert_eq!(
        submitted.client_user_message_id.as_deref(),
        Some("capture-enabled")
    );
    assert!(submitted.additional_context.is_none());
    assert_eq!(submitted.environments, Some(Vec::new()));
    let stored: NativeRunOutput = serde_json::from_slice(&serde_json::from_value::<Vec<u8>>(
        document["output_payload"].clone(),
    )?)?;
    assert_eq!(stored, output);
    let metadata: Value = serde_json::from_slice(&completed.stderr)?;
    assert_eq!(
        metadata["record_sha256"],
        Digest32::of_bytes(&raw).to_string()
    );
    assert_eq!(metadata["bytes"], raw.len());
    assert!(!String::from_utf8_lossy(&completed.stderr).contains(PROMPT));
    assert!(!String::from_utf8_lossy(&completed.stderr).contains(ANSWER));
    assert_eq!(
        std::fs::metadata(&record_path)?.permissions().mode() & 0o7777,
        0o600
    );

    let replay_path = exports.join("replayed.json");
    let mut command = worker(&host, &root, "capture-enabled")?;
    command
        .arg("--capture-native-turn-record")
        .arg(&replay_path);
    let replayed = invoke(command).await?;
    assert!(!replayed.status.success());
    assert!(String::from_utf8_lossy(&replayed.stderr).contains("journal replay is not capture"));
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(&replayed.stdout)?,
        output
    );
    assert!(!replay_path.exists());
    assert_eq!(requests.requests().len(), 2);

    for (request, filename, expected_success) in [
        ("capture-expanded", "expanded.json", true),
        ("capture-failed", "failed.json", false),
    ] {
        let path = exports.join(filename);
        let mut command = worker(&host, &root, request)?;
        command.arg("--capture-native-turn-record").arg(&path);
        let result = invoke(command).await?;
        assert!(!result.status.success());
        assert_eq!(
            serde_json::from_slice::<NativeRunOutput>(&result.stdout)?.succeeded(),
            expected_success
        );
        assert!(!path.exists());
        assert!(
            !String::from_utf8_lossy(&result.stderr)
                .contains("hepta.native.observed-turn-export.v1")
        );
    }
    let mut command = worker(&host, &root, "dev-owner-unconfigured")?;
    command.arg("--remember-native-turn-with-dev-owner");
    let refused = invoke(command).await?;
    assert!(!refused.status.success());
    assert!(serde_json::from_slice::<NativeRunOutput>(&refused.stdout)?.succeeded());
    let error = String::from_utf8_lossy(&refused.stderr);
    assert!(error.contains("outcome unknown") && error.contains("do not repeat"));
    assert!(!error.contains(PROMPT) && !error.contains(ANSWER));
    assert!(!error.contains("hepta.native.dev-owner-stored-record-receipt"));
    // The model result remains visible, and the refused persistence does not rerun it.
    issuer.await??;
    assert_eq!(requests.requests().len(), 5);
    assert_eq!(std::fs::read_dir(&exports)?.count(), 1);
    assert_eq!(std::fs::read(&record_path)?, raw);
    host.shutdown().await;
    Ok(())
}

#[tokio::test]
async fn native_cli_capture_preflight_refuses_context_and_existing_destination() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = directory.path().canonicalize()?;
    let path = root.join("record.json");
    let binary = codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?;
    for flag in [
        "--context-query",
        "--intelligence-run-id",
        "--intelligence-revision",
        "--intelligence-context-digest",
        "--intelligence-envelope-digest",
    ] {
        let mut command = Command::new(&binary);
        command
            .args([
                "--profile",
                "native-app-server",
                "--capture-native-turn-record",
            ])
            .arg(&path)
            .args([flag, "1"]);
        let result =
            timeout(Duration::from_secs(30), command.kill_on_drop(true).output()).await??;
        assert!(!result.status.success());
        assert!(
            String::from_utf8_lossy(&result.stderr)
                .contains("cannot inherit context or intelligence permission"),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        assert!(result.stdout.is_empty());
        assert_eq!(std::fs::read_dir(&root)?.count(), 0);
    }
    for flag in [
        "--context-query",
        "--intelligence-run-id",
        "--intelligence-revision",
        "--intelligence-context-digest",
        "--intelligence-envelope-digest",
    ] {
        let mut command = Command::new(&binary);
        command.args([
            "--profile",
            "native-app-server",
            "--remember-native-turn-with-dev-owner",
            flag,
            "1",
        ]);
        let result =
            timeout(Duration::from_secs(30), command.kill_on_drop(true).output()).await??;
        assert!(!result.status.success());
        assert!(
            String::from_utf8_lossy(&result.stderr)
                .contains("cannot inherit context or intelligence permission")
        );
        assert!(result.stdout.is_empty());
        assert_eq!(std::fs::read_dir(&root)?.count(), 0);
    }
    let mut command = Command::new(&binary);
    command.args([
        "--profile",
        "native-app-server",
        "--remember-native-turn-with-dev-owner",
        "--remember-native-turn-with-dev-owner",
    ]);
    let duplicate = timeout(Duration::from_secs(30), command.kill_on_drop(true).output()).await??;
    assert!(!duplicate.status.success());
    assert!(String::from_utf8_lossy(&duplicate.stderr).contains("must be selected only once"));
    assert!(duplicate.stdout.is_empty());
    std::fs::write(&path, b"preserve existing record")?;
    let mut command = Command::new(binary);
    command
        .args([
            "--profile",
            "native-app-server",
            "--capture-native-turn-record",
        ])
        .arg(&path)
        // Complete syntax must pass before destination preflight performs I/O.
        .arg("--journal")
        .arg(root.join("must-not-open.journal"))
        .arg("--agentd-socket")
        .arg(root.join("must-not-connect.sock"))
        .args([
            "--agent-id",
            "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14",
            "--generation",
            "1",
            "--model",
            "mock-model",
            "--request-id",
            "existing-destination-preflight",
            "--maximum-in-flight",
            "1",
        ])
        .arg("--final-use-authority-config")
        .arg(root.join("must-not-open-authority.json"));
    let result = timeout(Duration::from_secs(30), command.kill_on_drop(true).output()).await??;
    assert!(!result.status.success());
    assert!(
        String::from_utf8_lossy(&result.stderr).contains("destination already exists"),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    assert_eq!(std::fs::read(&path)?, b"preserve existing record");
    assert_eq!(std::fs::read_dir(&root)?.count(), 1);
    assert!(result.stdout.is_empty());
    Ok(())
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn production_worker_rejects_missing_and_invalid_process_pins_before_owner_io() -> Result<()>
{
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = directory.path().canonicalize()?;
    let signer = SigningKey::from_bytes(&[93; 32]);
    let authority_path = root.join("authority.json");
    let journal = root.join("must-not-open.journal");
    let binary = codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?;
    for (pin, reason) in [
        (
            None,
            "Linux production final-use authority requires issuer process identity",
        ),
        (
            Some(
                codex_hepta_infer_worker_host::final_use_authorizer::IssuerProcessIdentityConfig {
                    executable_sha256: String::new(),
                    cgroup_sha256: "1".repeat(64),
                    boot_id_sha256: "2".repeat(64),
                },
            ),
            "invalid issuer executable SHA-256 digest",
        ),
    ] {
        let config = FinalUseAuthorizerConfig {
            issuer_socket: root.join("must-not-connect.sock"),
            issuer_uid: rustix::process::geteuid().as_raw(),
            signer_id: "authority-owner".into(),
            verifying_key: signer.verifying_key().to_bytes(),
            authority_state_dir: root.join("must-not-create-state"),
            authority_epoch: 9,
            revocation_revision: 1,
            revoked_grant_ids: BTreeSet::new(),
            issuer_timeout_ms: 2_000,
            issuer_process_identity: pin,
        };
        let raw = serde_json::to_vec(&config)?;
        std::fs::write(&authority_path, &raw)?;
        std::fs::set_permissions(&authority_path, std::fs::Permissions::from_mode(0o600))?;
        let mut command = Command::new(&binary);
        command
            .args(["--profile", "native-app-server", "--agentd-socket"])
            .arg(root.join("must-not-connect-agentd.sock"))
            .args([
                "--agent-id",
                "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14",
                "--generation",
                "1",
                "--model",
                "mock-model",
                "--journal",
            ])
            .arg(&journal)
            .args([
                "--request-id",
                "strict-process-pin-preflight",
                "--maximum-in-flight",
                "1",
                "--final-use-authority-config",
            ])
            .arg(&authority_path)
            .stdin(Stdio::null())
            .kill_on_drop(true);
        let output = timeout(Duration::from_secs(30), command.output()).await??;
        assert!(!output.status.success());
        assert!(
            String::from_utf8_lossy(&output.stderr).contains(reason),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(output.stdout.is_empty());
        assert!(!journal.exists());
        assert!(!root.join("must-not-create-state").exists());
        assert_eq!(std::fs::read(&authority_path)?, raw);
        assert_eq!(std::fs::read_dir(&root)?.count(), 1);
    }
    Ok(())
}
