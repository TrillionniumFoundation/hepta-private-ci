#![cfg(all(unix, feature = "production-authority"))]

use std::path::Path;
use std::time::Duration;

use anyhow::Context;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_memory::H7ArtifactSigner;
use codex_hepta_memory::H7QualificationRuntime;
use codex_hepta_memory::H7SignedArtifactTransition;
use codex_hepta_supervisor::ControlStateDigest;
use codex_hepta_supervisor::H7H89ProductionGrantSigner;
use codex_hepta_supervisor::H7H89ProductionTransition;
use codex_hepta_supervisor::ProductionCallerRequest;
use codex_hepta_supervisor::SupervisorEpoch;
use codex_hepta_supervisor::SupervisorError;
use codex_hepta_supervisor::SupervisordControlFence;
use codex_hepta_supervisor::SupervisordMethod;
use codex_hepta_supervisor::SupervisordPayload;
use codex_hepta_supervisor::SupervisordRequest;
use codex_hepta_supervisor::SupervisordResponse;
use codex_hepta_supervisor::execute_production_caller;
use codex_uds::UnixListener;
use pretty_assertions::assert_eq;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

fn signed_request() -> anyhow::Result<ProductionCallerRequest> {
    let agent =
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").map_err(anyhow::Error::msg)?;
    let mut runtime = H7QualificationRuntime::new();
    let event = codex_hepta_memory::H7TrajectoryEvent::new(
        "caller-request-trajectory",
        /*event_seq*/ 1,
        "reload",
        /*reward_bps*/ 100,
        /*safety_ok*/ true,
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        Sha256Digest::for_bytes(b"caller-request-fence"),
    )?;
    runtime.append_trajectory_event(event)?;
    runtime.evaluate_trajectory("caller-request-trajectory")?;
    let artifact = runtime.propose_artifact(
        "caller-request-artifact",
        "caller-request-trajectory",
        /*generation*/ 1,
    )?;
    let h7_envelope = H7ArtifactSigner::from_seed("caller-h7", /*signer_epoch*/ 1, [7; 32])?.sign(
        &artifact,
        /*ope*/ None,
        H7SignedArtifactTransition::Reload,
        /*expected_runtime_generation*/ 0,
        /*predecessor_artifact_sha256*/ None,
        /*issued_at_unix_seconds*/ 100,
        /*expires_at_unix_seconds*/ 200,
    )?;
    let grant =
        H7H89ProductionGrantSigner::from_seed("caller-policy", /*signer_epoch*/ 4, [9; 32])?.sign(
            &agent,
            "release-v1",
            "release-v2",
            H7H89ProductionTransition::Upgrade,
            &h7_envelope,
            /*expected_control_revision*/ 7,
            /*expected_lifecycle_generation*/ 9,
            /*authority_epoch*/ 11,
            /*issued_at_unix_seconds*/ 100,
            /*expires_at_unix_seconds*/ 200,
        )?;
    Ok(ProductionCallerRequest {
        fence: SupervisordControlFence {
            agent_id: agent,
            supervisor_epoch: SupervisorEpoch::parse("018f4f72-5f8f-4cc1-8f55-df9fb3aa2c12")
                .map_err(anyhow::Error::msg)?,
            lifecycle: AgentLifecycle::Running,
            lifecycle_generation: 7,
            spawn_generation: Some(5),
            runtime_generation: Some(7),
            current_release: Some(ReleaseId::parse("release-v1").map_err(anyhow::Error::msg)?),
            previous_release: None,
            release_change_pending: false,
            state_digest: ControlStateDigest::parse(
                Sha256Digest::for_bytes(b"caller-control-state").as_str(),
            )
            .map_err(anyhow::Error::msg)?,
        },
        grant,
        h7_envelope,
    })
}

#[test]
fn normal_signed_request_preserves_its_json_and_shape() -> anyhow::Result<()> {
    let request = signed_request()?;
    request.validate()?;
    let encoded = serde_json::to_vec(&request)?;
    let restored: ProductionCallerRequest = serde_json::from_slice(&encoded)?;
    restored.validate()?;
    assert_eq!(restored, request);
    Ok(())
}

async fn observe_request(
    mut listener: UnixListener,
    expected: ProductionCallerRequest,
) -> anyhow::Result<()> {
    let stream = tokio::time::timeout(Duration::from_secs(10), listener.accept()).await??;
    let (reader, mut writer) = tokio::io::split(stream);
    let mut frame = Vec::new();
    let mut reader = tokio::io::BufReader::new(reader).take(65_537);
    tokio::time::timeout(
        Duration::from_secs(10),
        reader.read_until(b'\n', &mut frame),
    )
    .await??;
    anyhow::ensure!(frame.ends_with(b"\n"));
    let request: SupervisordRequest = serde_json::from_slice(&frame)?;
    request
        .validate()
        .map_err(|_| anyhow::anyhow!("fixture received an invalid request"))?;
    match request.method {
        SupervisordMethod::SignedUpgrade {
            fence,
            grant,
            h7_envelope,
        } => {
            assert_eq!(fence, expected.fence);
            assert_eq!(grant, expected.grant);
            assert_eq!(h7_envelope, expected.h7_envelope);
        }
        _ => anyhow::bail!("fixture received the wrong method"),
    }
    // The fixture observes transport only; it never manufactures an authority
    // receipt or pretends to execute a production lifecycle transition.
    let response = SupervisordResponse {
        schema_version: request.schema_version,
        request_id: request.request_id,
        payload: SupervisordPayload::Error {
            code: "caller_observed".to_string(),
            message: "the normal fixture observed the exact request".to_string(),
            actual: None,
        },
    };
    let mut bytes = serde_json::to_vec(&response)?;
    bytes.push(b'\n');
    writer.write_all(&bytes).await?;
    Ok(())
}

async fn listener(path: &Path) -> anyhow::Result<UnixListener> {
    Ok(UnixListener::bind(path).await?)
}

#[tokio::test]
async fn caller_forwards_signed_bytes_and_preserves_the_daemon_outcome() -> anyhow::Result<()> {
    let temp = tempfile::Builder::new()
        .prefix("hsup-caller-")
        .tempdir_in("/tmp")?;
    let socket = temp.path().join("control.sock");
    let request = signed_request()?;
    let server = tokio::spawn(observe_request(listener(&socket).await?, request.clone()));
    let result = execute_production_caller(socket, request).await;
    server.await??;
    assert!(matches!(
        result,
        Err(SupervisorError::Invalid(message)) if message.contains("(caller_observed)")
    ));
    Ok(())
}

#[tokio::test]
async fn caller_cli_reads_normal_request_file_and_reports_daemon_outcome() -> anyhow::Result<()> {
    let temp = tempfile::Builder::new()
        .prefix("hsup-caller-")
        .tempdir_in("/tmp")?;
    let socket = temp.path().join("control.sock");
    let request_path = temp.path().join("signed-request.json");
    let request = signed_request()?;
    std::fs::write(&request_path, serde_json::to_vec(&request)?)?;
    let server = tokio::spawn(observe_request(listener(&socket).await?, request));
    let binary = codex_utils_cargo_bin::cargo_bin("hepta-supervisor-production-caller")?;
    let output = tokio::task::spawn_blocking(move || {
        std::process::Command::new(binary)
            .arg("--socket")
            .arg(socket)
            .arg("--request")
            .arg(request_path)
            .output()
    })
    .await??;
    server.await??;
    assert!(!output.status.success());
    assert!(output.stdout.is_empty());
    assert!(
        std::str::from_utf8(&output.stderr)
            .context("caller stderr is UTF-8")?
            .contains("(caller_observed)")
    );
    Ok(())
}
