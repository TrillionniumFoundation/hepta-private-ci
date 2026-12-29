//! Two private, opt-in libtest processes. The supervisor never owns either daemon.
use std::fs::File;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;

use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerRecovery;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;

use super::*;

const CHILD: &str = "HEPTA_B04_CAPTURE_PROCESS";
const SELECTOR: &str = "process::exited_capture_owner_reopens_for_one_plain_request";
const EXE: &str = "HEPTA_COGNITIVE_TEST_CODEX_EXE";
const SOCKET_DIR: &str = "HEPTA_TEST_SOCKET_TMPDIR";
const JOURNAL: &str = "durable-native.journal";

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
struct Origin {
    fixture: String,
    pid: u32,
    physical: String,
    decision: String,
    policy: String,
    event: String,
}

fn save(path: &str, value: &impl serde::Serialize) -> TestResult<()> {
    let mut file = File::options()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(&serde_json::to_vec(value)?)?;
    file.sync_all()?;
    File::open(".")?.sync_all()?;
    Ok(())
}

pub(super) async fn start_origin(base_url: &str) -> TestResult<host::DriverHost> {
    Box::pin(host::ReadyHost::launch(
        base_url,
        /*claims*/ 1,
        |path, now| {
            let (writer, signing, _, public) = owners::learning_with_allocator(
                path,
                owners::WitnessMode::Writable,
                now,
                /*allocator*/ None,
            )?;
            save("public.json", &public)?;
            Ok((writer, signing, None))
        },
    ))
    .await?
    .admit_first()
    .await
}

pub(super) async fn preserve(
    mut host: host::DriverHost,
    physical: String,
    decision: Digest32,
    event: Digest32,
) -> TestResult<()> {
    // Keep the fixture under the supervisor's TempDir through both processes.
    let root = std::mem::replace(&mut host.root, tempfile::tempdir()?);
    let origin = Origin {
        fixture: root
            .path()
            .file_name()
            .and_then(|s| s.to_str())
            .ok_or("fixture")?
            .to_owned(),
        pid: std::process::id(),
        physical,
        decision: decision.to_string(),
        policy: host.policy.as_str().to_owned(),
        event: event.to_string(),
    };
    host.shutdown().await;
    save("origin.json", &origin)?;
    drop(root.keep());
    Ok(())
}

fn load(dir: &Path) -> TestResult<(Origin, PathBuf)> {
    let origin: Origin = serde_json::from_slice(&std::fs::read(dir.join("origin.json"))?)?;
    let root = dir.join(&origin.fixture).canonicalize()?;
    assert_eq!(root.parent(), Some(dir));
    assert!(origin.fixture.starts_with("ncap"));
    Ok((origin, root))
}

fn reopen(root: &Path) -> TestResult<(LedgerWriter, owners::Signing)> {
    let public: owners::QualificationTrust =
        serde_json::from_slice(&std::fs::read("public.json")?)?;
    let (trust, verifier) = public.activate(owners::now_ms()?)?;
    let path = root.join("learning");
    let binding = owners::digest("native-ledger-binding");
    let witness = LedgerWitnessStore::recover(File::open(path.join("witness"))?, binding)?;
    let frontier = witness.frontier()?;
    assert_eq!(frontier.anchor.sequence, 2);
    let ledger = DurableLedger::recover(
        File::open(path.join("ledger"))?,
        binding,
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(frontier.anchor),
    )?;
    let dir = owners::open_directory(&path)?;
    Ok((
        LedgerWriter::from_durable(ledger, witness, trust, &dir, &dir)?,
        verifier,
    ))
}

async fn plain() -> TestResult<()> {
    let (origin, root) = load(&std::env::current_dir()?)?;
    assert_ne!(origin.pid, std::process::id());
    let journal = root.join(JOURNAL);
    let old_bytes = std::fs::read(&journal)?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let first = control
        .native_capture_record(&origin.physical)?
        .ok_or("original capture")?
        .clone();
    let prior_authority = control
        .native_record(&origin.physical)
        .and_then(|r| r.dispatch.as_ref())
        .and_then(|d| d.codex_authority_witness_sha256.clone())
        .ok_or("missing first FinalUse witness")?;
    let original = original::read(
        &root.join("original-decision.json"),
        &origin.physical,
        origin.decision.parse()?,
    )?;
    let (writer, verifier) = reopen(&root)?;
    eprintln!("B04_STAGE history_open");
    let policy = Sha256Digest::parse(origin.policy)?;
    let server = responses::start_mock_server().await;
    let url = server.uri();
    let address: std::net::SocketAddr = url
        .strip_prefix("http://")
        .ok_or("fixture URL")?
        .trim_end_matches('/')
        .parse()?;
    assert!(address.ip().is_loopback());
    let second = response::mount_response(&server, "durable-next").await;
    // Fresh Fleet and FinalUse fixture. No fresh learning Decision or replay grant.
    let host = Box::pin(host::ReadyHost::launch(
        &url,
        /*claims*/ 1,
        move |_, _| Ok((writer, verifier, Some(policy))),
    ))
    .await?;
    eprintln!("B04_STAGE ready");
    let observer = root.join("observer");
    let socket = observer.join("observer.sock");
    assert!(!socket.try_exists()?);
    let client = UnixNativeTerminalObserverV1::new(UnixNativeObserverConfigV1 {
        socket,
        uid: std::fs::symlink_metadata(&observer)?.uid(),
        principal_id: host.signing.principals[1].principal_id.clone(),
        timeout: Duration::from_secs(5),
    })?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        original,
        client,
        Duration::from_secs(5),
    )?;
    let cancel = CancellationToken::new();
    let reference = learning
        .saved_outcome_event_digest(&control, &origin.physical, &cancel)
        .await?
        .ok_or("missing witnessed Outcome")?;
    assert_eq!(reference.to_string(), origin.event);
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("missing snapshot".into());
    };
    assert_eq!(snapshot.records().len(), 2);
    assert_eq!(snapshot.records()[1].event_digest, reference);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &snapshot.records()[1].event else {
        return Err("missing original Outcome".into());
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);
    assert_eq!(
        outcome.terminality,
        codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality::Censored
    );
    assert!(std::fs::read(&journal)? == old_bytes);
    assert!(second.requests().is_empty());

    eprintln!("B04_STAGE reference_checked");
    let id = "capture-plain-after-process.physical".to_owned();
    assert!(control.native_record(&id).is_none());
    let prompt = format!(
        "Return the qualification response. Prior local observation {reference} was censored."
    );
    let output = host
        .driver
        .run(
            &mut control,
            NativeAdmission {
                request_id: id.clone(),
                maximum_in_flight: 1,
            },
            prompt.clone(),
            /*context_query*/ None,
            &cancel,
        )
        .await?;
    assert!(output.succeeded());
    host.issuer.await??;
    eprintln!("B04_STAGE authorized_reply");
    let stored = control
        .native_record(&id)
        .ok_or("missing plain turn")?
        .clone();
    assert_eq!(stored.observation.as_ref(), Some(&output));
    let authority = stored
        .dispatch
        .as_ref()
        .and_then(|d| d.codex_authority_witness_sha256.as_ref())
        .ok_or("missing plain FinalUse witness")?;
    assert_eq!(authority.len(), 64);
    assert!(
        authority != &prior_authority,
        "plain request reused first FinalUse witness"
    );
    assert!(control.native_capture_record(&id)?.is_none());
    let bytes = std::fs::read(&journal)?;
    assert!(bytes.starts_with(&old_bytes) && bytes.len() > old_bytes.len());
    drop(control);
    let reopened = DurableInferenceControl::open(&journal, 8)?;
    assert_eq!(reopened.native_record(&id), Some(&stored));
    assert!(reopened.native_capture_record(&id)?.is_none());
    assert_eq!(
        reopened.native_capture_record(&origin.physical)?,
        Some(&first)
    );
    assert_eq!(
        learning
            .saved_outcome_event_digest(&reopened, &origin.physical, &cancel)
            .await?,
        Some(reference)
    );
    assert!(std::fs::read(&journal)? == bytes);
    assert_eq!(second.requests().len(), 1);
    assert!(
        second
            .single_request()
            .message_input_texts("user")
            .iter()
            .any(|s| s.contains(&prompt))
    );
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|r| r.url.path().ends_with("/responses"))
            .count(),
        1
    );
    host.runtime.abort();
    let _ = host.runtime.await;
    Ok(())
}

fn invoke(dir: &Path, mode: &str) -> TestResult<()> {
    let exe = PathBuf::from(std::env::var_os(EXE).ok_or("source-built CLI required")?);
    assert!(exe.is_absolute() && exe.is_file());
    let mut cmd = Command::new(std::env::current_exe()?);
    cmd.args([
        "--ignored",
        "--exact",
        SELECTOR,
        "--nocapture",
        "--test-threads",
        "1",
    ])
    .current_dir(dir)
    .env_clear()
    .env("HOME", dir)
    .env("TMPDIR", dir)
    .env("PATH", "/usr/bin:/bin")
    .env(SOCKET_DIR, dir)
    .env(EXE, exe)
    .env(CHILD, mode);
    if let Some(stack) = std::env::var_os("RUST_MIN_STACK") {
        cmd.env("RUST_MIN_STACK", stack);
    }
    let output = cmd.output()?;
    let done = format!("B04_PROCESS child={mode} complete=true");
    if !output.status.success() {
        let stages = [
            "B04_STAGE history_open",
            "B04_STAGE ready",
            "B04_STAGE reference_checked",
            "B04_STAGE authorized_reply",
        ];
        for line in String::from_utf8_lossy(&output.stderr)
            .lines()
            .filter(|s| stages.contains(s))
        {
            eprintln!("{line}");
        }
        return Err(format!("isolated {mode} child failed").into());
    }
    assert_eq!(
        String::from_utf8_lossy(&output.stderr)
            .lines()
            .filter(|s| *s == done)
            .count(),
        1
    );
    eprintln!("{done}");
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires a source-built local Codex executable and isolated loopback fixtures"]
async fn exited_capture_owner_reopens_for_one_plain_request() -> TestResult<()> {
    if let Some(mode) = std::env::var_os(CHILD) {
        let dir = std::env::current_dir()?;
        assert_eq!(
            std::env::var_os(SOCKET_DIR).as_deref(),
            Some(dir.as_os_str())
        );
        assert!(
            dir.file_name()
                .is_some_and(|s| s.to_string_lossy().starts_with("ncp"))
        );
        assert_eq!(std::fs::metadata(&dir)?.permissions().mode() & 0o777, 0o700);
        let local = tokio::task::LocalSet::new();
        let mode = mode.to_str().ok_or("child mode")?;
        match mode {
            "origin" => {
                local
                    .run_until(Box::pin(run_fixture(Continuation::Origin)))
                    .await?
            }
            "plain" => local.run_until(Box::pin(plain())).await?,
            _ => return Err("unknown child mode".into()),
        }
        eprintln!("B04_PROCESS child={mode} complete=true");
        return Ok(());
    }
    let base = std::env::var_os(SOCKET_DIR)
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/tmp"));
    assert!(base.is_absolute());
    let bucket = tempfile::Builder::new()
        .prefix("ncp")
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir_in(base)?;
    let dir = bucket.path().canonicalize()?;
    invoke(&dir, "origin")?;
    let (_, root) = load(&dir)?;
    let files = [
        dir.join("origin.json"),
        dir.join("public.json"),
        root.join("original-decision.json"),
        root.join("learning/ledger"),
        root.join("learning/witness"),
    ];
    let before = files
        .iter()
        .map(std::fs::read)
        .collect::<std::io::Result<Vec<_>>>()?;
    let journal = std::fs::read(root.join(JOURNAL))?;
    invoke(&dir, "plain")?;
    for (path, old) in files.iter().zip(before) {
        assert!(std::fs::read(path)? == old, "historical file changed");
    }
    let after = std::fs::read(root.join(JOURNAL))?;
    assert!(after.starts_with(&journal) && after.len() > journal.len());
    eprintln!(
        "B04_PROCESS origin_exited=true fresh_daemon=true ledger_read_only=true history_unchanged=true outcome=censored plain=1 issuer=1 distinct_witness=true reference_in_input=true new_capture=false journal_reopened=true"
    );
    Ok(())
}
