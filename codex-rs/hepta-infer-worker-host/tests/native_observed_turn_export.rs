#![cfg(unix)]

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Output;
use std::process::Stdio;
use std::str::FromStr;
use std::time::Duration;

use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnStartParams;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
#[cfg(target_os = "linux")]
use codex_hepta_infer_worker_host::final_use_authorizer::IssuerProcessIdentityConfig;
use codex_hepta_infer_worker_host::native_app_server::NativeRunOutput;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use serde_json::Value;
#[cfg(target_os = "linux")]
use sha2::Digest;
#[cfg(target_os = "linux")]
use sha2::Sha256;
#[cfg(target_os = "linux")]
use tokio::io::AsyncBufReadExt;
#[cfg(target_os = "linux")]
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
#[cfg(target_os = "linux")]
use tokio::io::BufReader;
#[cfg(not(target_os = "linux"))]
use tokio::net::UnixListener;
use tokio::process::Command;
use tokio::time::timeout;

#[path = "../src/final_use_issuer_test_support.rs"]
mod issuer_fixture;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;
const PROMPT: &str = "retain the actual \"quoted\" turn 雪";
const MODEL: &str = "mock-observation-model";

struct WorkerCli<'a> {
    host: &'a CognitiveTestHost,
    journal: &'a Path,
    authority: &'a Path,
}

impl WorkerCli<'_> {
    async fn run(&self, request_id: &str, observed_output: Option<&Path>) -> Result<Output> {
        let executable = codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?;
        let mut command = Command::new(executable);
        command
            .args(["--profile", "native-app-server", "--agentd-socket"])
            .arg(self.host.control_socket())
            .args([
                "--agent-id",
                self.host.agent_id().as_str(),
                "--generation",
                "1",
                "--model",
                MODEL,
                "--journal",
            ])
            .arg(self.journal)
            .args([
                "--request-id",
                request_id,
                "--maximum-in-flight",
                "1",
                "--final-use-authority-config",
            ])
            .arg(self.authority)
            .args(["--timeout-ms", "20000"])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true);
        if let Some(path) = observed_output {
            command.arg("--observed-turn-output").arg(path);
        }
        let mut child = command.spawn()?;
        let mut stdin = child.stdin.take().ok_or("missing worker stdin")?;
        stdin.write_all(PROMPT.as_bytes()).await?;
        drop(stdin);
        Ok(timeout(Duration::from_secs(/*secs*/ 40), child.wait_with_output()).await??)
    }
}

fn capture_status(output: &Output) -> Option<Value> {
    String::from_utf8_lossy(&output.stderr)
        .lines()
        .filter_map(|line| serde_json::from_str::<Value>(line).ok())
        .find(|value| value["schema"] == "hepta.native.observed-turn-export-status.v1")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_cli_exports_only_fresh_settled_turn_and_preserves_model_outcome() -> Result<()> {
    let provider = responses::start_mock_server().await;
    let replies = (1..=3)
        .map(|index| {
            let response_id = format!("observation-response-{index}");
            let message_id = format!("observation-message-{index}");
            responses::sse(vec![
                responses::ev_response_created(&response_id),
                responses::ev_message_item_added(&message_id, ""),
                responses::ev_output_text_delta("native CLI observation ✓"),
                responses::ev_assistant_message(&message_id, "native CLI observation ✓"),
                responses::ev_completed(&response_id),
            ])
        })
        .collect();
    let model_calls = responses::mount_sse_sequence(&provider, replies).await;
    // Keep Unix sockets in an existing absolute disk root, as in the current
    // process-bound issuer fixture. Canonicalize before exercising real guards.
    let socket_tmp = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR")
        .or_else(|| std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR"))
        .or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/tmp"));
    if !socket_tmp.is_absolute() {
        return Err("native capture fixture requires an absolute socket root".into());
    }
    let temporary = tempfile::Builder::new()
        .prefix("hw")
        .tempdir_in(socket_tmp.canonicalize()?)?;
    std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = temporary.path().canonicalize()?;
    let codex = if let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE") {
        PathBuf::from(path)
    } else if codex_utils_cargo_bin::runfiles_available() {
        codex_utils_cargo_bin::resolve_bazel_runfile(Some("codex-rs/cli"), Path::new("codex"))?
    } else {
        codex_utils_cargo_bin::cargo_bin("codex")?
    };
    let host = CognitiveTestHost::start(
        root.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        MODEL,
        &format!("{}/v1", provider.uri()),
        &codex,
    )
    .await?;

    // Test-only independent signer. Neither the executable nor its export
    // receives a private key or constructs a final-use/learning grant.
    let signer = SigningKey::from_bytes(&[79; 32]);
    let socket = root.join("authority.sock");
    #[cfg(not(target_os = "linux"))]
    let listener = UnixListener::bind(&socket)?;
    // The test owns the small relay process, as in final_use_process. Provision
    // its expected identity before the production worker connects. The debug
    // integration harness may exceed the production executable-size bound.
    #[cfg(target_os = "linux")]
    let (mut issuer_process, mut issuer_reader, mut issuer_writer, issuer_process_identity) = {
        let executable = codex_utils_cargo_bin::cargo_bin("test_final_use_issuer")?;
        let mut process = Command::new(executable)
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
            Duration::from_secs(/*secs*/ 40),
            reader.read_exact(&mut ready),
        )
        .await??;
        if ready != *b"ready\n" {
            return Err("unexpected test issuer readiness message".into());
        }
        let pid = process
            .id()
            .ok_or("test issuer exited before identity capture")?;
        let proc_root = PathBuf::from(format!("/proc/{pid}"));
        let identity = IssuerProcessIdentityConfig {
            executable_sha256: format!(
                "{:x}",
                Sha256::digest(std::fs::read(proc_root.join("exe"))?)
            ),
            cgroup_sha256: format!(
                "{:x}",
                Sha256::digest(std::fs::read(proc_root.join("cgroup"))?.trim_ascii_end())
            ),
            boot_id_sha256: format!(
                "{:x}",
                Sha256::digest(std::fs::read("/proc/sys/kernel/random/boot_id")?.trim_ascii_end())
            ),
        };
        (process, reader, writer, Some(identity))
    };
    #[cfg(not(target_os = "linux"))]
    let issuer_process_identity = None;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    let authority = root.join("authority.json");
    std::fs::write(
        &authority,
        serde_json::to_vec(&FinalUseAuthorizerConfig {
            issuer_socket: socket,
            issuer_uid: rustix::process::geteuid().as_raw(),
            signer_id: "authority-owner".to_string(),
            verifying_key: signer.verifying_key().to_bytes(),
            authority_state_dir: root.join("authority-state"),
            authority_epoch: 9,
            revocation_revision: 1,
            revoked_grant_ids: BTreeSet::new(),
            issuer_timeout_ms: 30_000,
            issuer_process_identity,
        })?,
    )?;
    std::fs::set_permissions(&authority, std::fs::Permissions::from_mode(0o600))?;
    let failed_path = root.join("failed.json");
    let retained_path = root.join("retained-pending.json");
    let replaced_path = failed_path.clone();
    #[cfg(target_os = "linux")]
    let issuer = tokio::spawn(async move {
        for nonce in 1..=3 {
            // Waiting for the next frame preserves the original after-preflight
            // replacement point without consuming any of the signed protocol.
            if timeout(Duration::from_secs(/*secs*/ 40), issuer_reader.fill_buf())
                .await??
                .is_empty()
            {
                return Err("test issuer closed before the next request".into());
            }
            if nonce == 3 {
                std::fs::rename(&replaced_path, &retained_path)?;
                std::fs::write(&replaced_path, b"replacement must survive")?;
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
        // Retain stdin until the client's post-exchange process check completes.
        Ok::<_, Box<dyn StdError + Send + Sync>>(issuer_writer)
    });
    #[cfg(not(target_os = "linux"))]
    let issuer = tokio::spawn(async move {
        for nonce in 1..=3 {
            let (stream, _) =
                timeout(Duration::from_secs(/*secs*/ 40), listener.accept()).await??;
            if nonce == 3 {
                // Fail the export after preflight while leaving the real model
                // request authorized. The CLI must still return its model result.
                std::fs::rename(&replaced_path, &retained_path)?;
                std::fs::write(&replaced_path, b"replacement must survive")?;
            }
            let (reader, writer) = stream.into_split();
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
            .await?;
        }
        Ok::<(), Box<dyn StdError + Send + Sync>>(())
    });
    let journal = root.join("journal");
    let cli = WorkerCli {
        host: &host,
        journal: &journal,
        authority: &authority,
    };
    let observed_path = root.join("observed.json");
    let first = cli.run("fresh-request", Some(&observed_path)).await?;
    assert!(
        first.status.success(),
        "{}",
        String::from_utf8_lossy(&first.stderr)
    );
    let output: NativeRunOutput = serde_json::from_slice(&first.stdout)?;
    assert!(output.succeeded());
    let status = capture_status(&first).ok_or("missing capture status")?;
    assert_eq!(status["status"], "exported");
    let observed: Value = serde_json::from_slice(&std::fs::read(&observed_path)?)?;
    assert_eq!(
        std::fs::metadata(&observed_path)?.permissions().mode() & 0o777,
        0o600
    );
    assert_eq!(observed["capture_status"], "observed");
    assert_eq!(observed["authority"], "deny_all");
    assert_eq!(observed["grants_any_authority"], false);
    assert_eq!(observed["owner"], host.agent_id().as_str());
    assert_eq!(
        observed["observed_turn_digest"],
        status["observed_turn_digest"]
    );
    for stem in ["request", "terminal", "output"] {
        let payload = observed[format!("{stem}_payload_json")]
            .as_str()
            .ok_or("missing payload")?;
        assert_eq!(
            Digest32::of_bytes(payload.as_bytes()).to_string(),
            observed[format!("{stem}_payload_digest")]
        );
    }
    let submitted: TurnStartParams = serde_json::from_str(
        observed["request_payload_json"]
            .as_str()
            .ok_or("missing request")?,
    )?;
    let terminal: TurnCompletedNotification = serde_json::from_str(
        observed["terminal_payload_json"]
            .as_str()
            .ok_or("missing terminal")?,
    )?;
    let captured_output: NativeRunOutput = serde_json::from_str(
        observed["output_payload_json"]
            .as_str()
            .ok_or("missing output")?,
    )?;
    assert_eq!(captured_output, output);
    assert_eq!(submitted.thread_id, output.thread_id);
    assert_eq!(
        submitted.client_user_message_id.as_deref(),
        Some("fresh-request")
    );
    assert_eq!(terminal.turn.id, output.turn_id);
    assert!(
        observed["request_payload_json"]
            .as_str()
            .unwrap()
            .contains("雪")
    );
    let operation_digest = Digest32::from_str(
        observed["operation_binding"]["request_digest"]
            .as_str()
            .ok_or("missing binding digest")?,
    )?;
    let request_digest = Digest32::from_str(observed["request_payload_digest"].as_str().unwrap())?;
    let terminal_digest =
        Digest32::from_str(observed["terminal_payload_digest"].as_str().unwrap())?;
    let output_digest = Digest32::from_str(observed["output_payload_digest"].as_str().unwrap())?;
    assert_eq!(
        Digest32::of_parts(&[
            b"hepta.native.observed-turn.v1",
            host.agent_id().as_str().as_bytes(),
            &1_u64.to_be_bytes(),
            operation_digest.as_array(),
            request_digest.as_array(),
            terminal_digest.as_array(),
            output_digest.as_array(),
        ])
        .to_string(),
        observed["observed_turn_digest"]
    );

    let replay_path = root.join("replay.json");
    let replay = cli.run("fresh-request", Some(&replay_path)).await?;
    assert!(
        replay.status.success(),
        "{}",
        String::from_utf8_lossy(&replay.stderr)
    );
    assert_eq!(
        serde_json::from_slice::<NativeRunOutput>(&replay.stdout)?,
        output
    );
    assert_eq!(capture_status(&replay).unwrap()["status"], "unavailable");
    let unavailable: Value = serde_json::from_slice(&std::fs::read(&replay_path)?)?;
    assert_eq!(unavailable["capture_status"], "unavailable");
    assert!(unavailable.get("request_payload_json").is_none());
    assert_eq!(model_calls.requests().len(), 1);

    let before = std::fs::read(&observed_path)?;
    let refused = cli.run("must-not-dispatch", Some(&observed_path)).await?;
    assert!(!refused.status.success());
    assert!(refused.stdout.is_empty());
    assert_eq!(std::fs::read(&observed_path)?, before);
    assert_eq!(model_calls.requests().len(), 1);
    let ordinary = cli.run("without-export", /*observed_output*/ None).await?;
    assert!(
        ordinary.status.success(),
        "{}",
        String::from_utf8_lossy(&ordinary.stderr)
    );
    assert!(serde_json::from_slice::<NativeRunOutput>(&ordinary.stdout)?.succeeded());
    assert!(capture_status(&ordinary).is_none());
    let failed = cli.run("export-failure", Some(&failed_path)).await?;
    assert!(
        failed.status.success(),
        "{}",
        String::from_utf8_lossy(&failed.stderr)
    );
    assert!(serde_json::from_slice::<NativeRunOutput>(&failed.stdout)?.succeeded());
    assert_eq!(capture_status(&failed).unwrap()["status"], "failed");
    assert_eq!(std::fs::read(&failed_path)?, b"replacement must survive");
    assert_eq!(model_calls.requests().len(), 3);
    #[cfg(target_os = "linux")]
    {
        drop(timeout(Duration::from_secs(/*secs*/ 5), issuer).await???);
        if !timeout(Duration::from_secs(/*secs*/ 5), issuer_process.wait())
            .await??
            .success()
        {
            return Err("test issuer process failed".into());
        }
    }
    #[cfg(not(target_os = "linux"))]
    timeout(Duration::from_secs(/*secs*/ 5), issuer).await???;
    host.shutdown().await;
    Ok(())
}
