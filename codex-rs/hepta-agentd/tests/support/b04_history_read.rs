//! Read-only, fresh process for one disposable synthetic thread after an
//! orderly test-supervisor restart. No prompt, model, grant, expected answer
//! or finalized record crosses stdin.
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use super::AgentId;
use super::Digest32;
use super::DurableInferenceControl;
use super::TestResult;
use super::memory;
use super::reopen::Probe;
use super::reopen::RENEWED;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct ReadScope {
    consumer: String,
    workspace: PathBuf,
    source_root: PathBuf,
    policy: Sha256Digest,
    support: [u8; 32],
    control: PathBuf,
    old_generation: u64,
    new_generation: u64,
    prefix: [u8; 32],
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Readback {
    reader: u32,
    generation: u64,
    thread: [u8; 32],
    turn: [u8; 32],
    answer: [u8; 32],
}

fn digest(raw: &[u8]) -> [u8; 32] {
    Digest32::of_bytes(raw).into_array()
}

pub(super) fn check_history(
    probe: &Probe,
    control: &Path,
    old_generation: u64,
    new_generation: u64,
    prefix: &[u8],
    expected: Option<(
        u64,
        &codex_hepta_infer_core::durable_control::native::NativeRunOutput,
    )>,
) -> TestResult<()> {
    use std::os::unix::fs::OpenOptionsExt;
    use std::os::unix::fs::PermissionsExt;

    assert_eq!(prefix.is_empty(), expected.is_none());
    if let Some((revision, expected)) = expected {
        assert!(matches!(revision, 3 | 5));
        assert!(expected.terminal_observed && expected.succeeded());
        assert!(!expected.turn_id.is_empty() && !expected.output.is_empty());
    }
    let temp = tempfile::tempdir_in(&probe.root)?;
    std::fs::set_permissions(temp.path(), std::fs::Permissions::from_mode(0o700))?;
    let path = temp.path().join("pending.journal");
    if !prefix.is_empty() {
        let mut file = File::options()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&path)?;
        file.write_all(prefix)?;
        file.sync_all()?;
        drop(file);
    }
    let scope = ReadScope {
        consumer: probe.consumer.clone(),
        workspace: probe.workspace.clone(),
        source_root: probe.root.join("source-fleet"),
        policy: probe.policy.clone(),
        support: probe.support,
        control: control.to_path_buf(),
        old_generation,
        new_generation,
        prefix: digest(prefix),
    };
    let bytes = serde_json::to_vec(&scope)?;
    assert!(bytes.len() < 16 * 1024);
    let mut reader = Command::new(std::env::current_exe()?)
        .args(["--ignored", "--exact", "retained::cold_history_read"])
        .env_clear()
        .env("HOME", temp.path())
        .env("TMPDIR", temp.path())
        .current_dir(temp.path())
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()?;
    let pid = reader.id();
    assert_ne!(pid, std::process::id());
    let mut stdin = reader.stdin.take().ok_or("no history stdin")?;
    let sent = stdin.write_all(&bytes);
    drop(stdin);
    let status = reader.wait()?;
    sent?;
    assert!(status.success(), "isolated history lookup failed");
    let denied = temp.path().join("denied.json");
    let Some((revision, expected)) = expected else {
        let reader: u32 = serde_json::from_reader(File::open(denied)?.take(128))?;
        assert_eq!(pid, reader);
        assert!(!path.try_exists()? && !temp.path().join("readback.json").try_exists()?);
        temp.close()?;
        return Ok(());
    };
    assert!(!denied.try_exists()?);
    let (actual, observed): (u64, Readback) =
        serde_json::from_reader(File::open(temp.path().join("readback.json"))?.take(4096))?;
    assert_eq!(revision, actual);
    assert!(pid == observed.reader);
    assert_eq!(observed.generation, new_generation);
    assert!(observed.thread == digest(expected.thread_id.as_bytes()));
    assert!(observed.turn == digest(expected.turn_id.as_bytes()));
    assert!(observed.answer == digest(expected.output.as_bytes()));
    assert!(std::fs::read(path)? == prefix);
    temp.close()?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires an authorized temporary B04 history and a private dispatch prefix"]
async fn cold_history_read() -> TestResult<()> {
    let scope: ReadScope = serde_json::from_reader(std::io::stdin().lock().take(16 * 1024))?;
    assert!(scope.consumer == "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12");
    assert!(
        scope.workspace.ends_with("b04-consumer") && scope.source_root.ends_with("source-fleet")
    );
    assert!(scope.new_generation > scope.old_generation);
    let owner = AgentId::parse("00000000-0000-4000-8000-000000000031")
        .map_err(|error| error.to_string())?;
    let caller = AgentId::parse(&scope.consumer).map_err(|error| error.to_string())?;
    let layout = codex_hepta_paths::HeptaFleetRoot::parse(scope.source_root.clone())?
        .layout()
        .agent(&owner);
    let source = memory::CognitiveStore::open(&layout).await?;
    let access = memory::FederationConsumerAccess::new(
        caller.clone(),
        memory::workspace_binding_digest(&scope.workspace),
    );
    let purpose = memory::SharedExperiencePurposeV1::Replay {
        parameter_scope: super::SCOPE.to_owned(),
        artifact_consumer: caller.clone(),
    };
    let replay = match source
        .read_shared_experience(&access, &scope.policy, &purpose)
        .await
    {
        Err(memory::CognitiveStoreError::AccessDenied(_)) => {
            assert!(!Path::new("pending.journal").try_exists()?);
            assert!(scope.prefix == digest(&[]));
            let mut file = File::create_new("denied.json")?;
            serde_json::to_writer(&mut file, &std::process::id())?;
            file.sync_all()?;
            return Ok(());
        }
        result => result?,
    };
    assert!(matches!(replay.policy_revision(), 3 | 5));
    assert!(
        replay.source_support_digest().as_str() == Digest32::from_array(scope.support).to_string()
    );
    source.revalidate_shared_experience(&replay).await?;
    let reply = tokio::time::timeout(
        std::time::Duration::from_secs(10),
        read_history(&scope, caller),
    )
    .await??;
    source.revalidate_shared_experience(&replay).await?;
    let mut file = File::create_new("readback.json")?;
    serde_json::to_writer(&mut file, &(replay.policy_revision(), reply))?;
    file.sync_all()?;
    Ok(())
}

async fn read_history(scope: &ReadScope, caller: AgentId) -> TestResult<Readback> {
    use codex_app_server_protocol::ClientRequest;
    use codex_app_server_protocol::RequestId;
    use codex_app_server_protocol::ThreadItem;
    use codex_app_server_protocol::ThreadReadParams;
    use codex_app_server_protocol::ThreadReadResponse;
    use codex_app_server_protocol::TurnStatus;
    use codex_utils_absolute_path::AbsolutePathBuf;

    let file = std::env::current_dir()?.join("pending.journal");
    assert!(digest(&std::fs::read(&file)?) == scope.prefix);
    let pending = DurableInferenceControl::open(&file, /*capacity*/ 32)?;
    let row = pending.native_record(RENEWED).ok_or("missing dispatch")?;
    assert!(row.request.principal_id == scope.consumer);
    assert!(row.request.worker_generation == scope.old_generation && row.observation.is_none());
    assert!(pending.native_record(super::STOP).is_none());
    let dispatch = row.dispatch.as_ref().ok_or("no dispatch")?;
    let agent =
        codex_hepta_agentd::AgentdClient::new(scope.control.clone(), caller, scope.new_generation)?;
    let health = agent.health().await?;
    assert!(health.ready && !health.fenced && health.workspace == scope.workspace);
    let ingress = agent.session_ingress().await?;
    let socket = AbsolutePathBuf::from_absolute_path(ingress.socket_path)?;
    let client = super::fleet::connect_app_server_with_experimental(
        socket.as_ref(),
        "hepta-local-restart-reader",
        32,
        true,
    )
    .await?;
    let home = client.codex_home().ok_or("missing app home")?.to_string();
    assert!(Some(home.as_str()) == health.home_root.to_str());
    let home_digest = Digest32::of_bytes(home.as_bytes()).to_string();
    assert!(dispatch.codex_home_digest.as_deref() == Some(home_digest.as_str()));
    assert!(
        dispatch.app_server_version.is_some()
            && client.server_version() == dispatch.app_server_version.as_deref()
    );
    let view = client
        .request_typed_observed_response::<ThreadReadResponse>(ClientRequest::ThreadRead {
            request_id: RequestId::Integer(29),
            params: ThreadReadParams {
                thread_id: dispatch.thread_id.clone(),
                include_turns: true,
            },
        })
        .await
        .map_err(|_| "no restart thread response")?;
    let thread = &view.response().thread;
    assert!(thread.id == dispatch.thread_id && thread.model_provider == dispatch.model_provider);
    let [turn] = thread.turns.as_slice() else {
        return Err("expected just one synthetic turn".into());
    };
    assert!(turn.status == TurnStatus::Completed && !turn.id.is_empty());
    let mut output = String::new();
    for item in &turn.items {
        if let ThreadItem::AgentMessage { text, .. } = item {
            output.push_str(text);
        }
    }
    assert!(!output.is_empty());
    let receipt = Readback {
        reader: std::process::id(),
        generation: scope.new_generation,
        thread: digest(thread.id.as_bytes()),
        turn: digest(turn.id.as_bytes()),
        answer: digest(output.as_bytes()),
    };
    let _ = client.shutdown().await;
    Ok(receipt)
}

pub(super) async fn listener_pid(socket: &Path) -> TestResult<i32> {
    let stream = tokio::net::UnixStream::connect(socket).await?;
    let pid = stream
        .peer_cred()?
        .pid()
        .ok_or("local peer has no process id")?;
    Ok(pid)
}
