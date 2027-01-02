use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use std::env;
use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Stdio;
use std::thread;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use tempfile::TempDir;

use codex_hepta_paths::HeptaFleetRoot;

use crate::CognitiveStore;
use crate::CompactCheckpoint;
use crate::CompactFence;
use crate::CompactLease;
use crate::CompactLossReport;
use crate::CompactParentSnapshot;
use crate::CompactPersistenceAppend;
use crate::CompactPersistenceJournal;
use crate::CompactPersistenceState;
use crate::CompactProtectedRef;
use crate::CompactReconcileOutcome;
use crate::CompactSummaryReceipt;
use crate::LOCAL_COMPACT_EXECUTOR_EXTERNAL_EFFECTS;
use crate::LOCAL_COMPACT_EXECUTOR_KG_WRITE_AUTHORITY;
use crate::LOCAL_COMPACT_EXECUTOR_NAMESPACE;
use crate::LocalCompactExecutorError;
use crate::LocalLeaseAcquire;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::compact_persistence::checkpoint_digest;

// These environment variables are intentionally test-only.  The process
// soak is an ignored qualification harness and never participates in the
// runtime/production path.
const PROCESS_SOAK_MODE_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_MODE";
const PROCESS_SOAK_FLEET_ROOT_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_FLEET_ROOT";
const PROCESS_SOAK_MARKER_DIR_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_MARKER_DIR";
const PROCESS_SOAK_OPERATION_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_OPERATION";
const PROCESS_SOAK_STAGE_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_STAGE";
const PROCESS_SOAK_EXPECTED_STATE_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_EXPECTED_STATE";
const PROCESS_SOAK_OPERATIONS_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_OPERATIONS";
const PROCESS_SOAK_CHILD_TIMEOUT_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_CHILD_TIMEOUT_SECS";
const PROCESS_SOAK_CHILD_EVIDENCE_ENV: &str = "HEPTA_MEMORY_PROCESS_SOAK_CHILD_EVIDENCE";
const MEMORY_CRASH_EVIDENCE_ROOT_ENV: &str = "HEPTA_MEMORY_CRASH_EVIDENCE_ROOT";
const PROCESS_SOAK_JOURNAL_ID: &str = "journal:host-process-soak";
const PROCESS_SOAK_OWNER_NUMBER: u8 = 97;
const PROCESS_SOAK_DEFAULT_OPERATIONS: usize = 1_000;
const PROCESS_SOAK_SEED: u64 = 0x4853_544f_5053_4f41;
const PROCESS_SOAK_HELPER_TEST: &str =
    "local_compact_executor_tests::host_restart_replay_process_helper";

fn fence(generation: u64, token: &str) -> CompactFence {
    CompactFence::new(
        /*authority_epoch*/ 3, /*owner_epoch*/ 8, generation, token,
    )
    .expect("fence")
}

fn snapshot(fence: CompactFence) -> CompactParentSnapshot {
    CompactParentSnapshot::new(
        "ctx:local-authoritative",
        /*parent_event_start*/ 20,
        /*parent_event_end*/ 30,
        /*expected_parent_revision*/ 7,
        Sha256Digest::for_bytes(b"parent-state"),
        fence,
    )
    .expect("snapshot")
}

fn checkpoint(fence: CompactFence) -> CompactCheckpoint {
    CompactCheckpoint::new(
        "ctxcp:local-authoritative",
        CompactLease::from_snapshot(snapshot(fence)),
        vec![CompactProtectedRef::new("approval:1", "approval", /*required*/ true).expect("ref")],
        CompactSummaryReceipt::new(
            Sha256Digest::for_bytes(b"summary"),
            Sha256Digest::for_bytes(b"model"),
            Sha256Digest::for_bytes(b"policy"),
        ),
        CompactLossReport::new(
            vec!["event:29".to_string()],
            /*omitted_span_count*/ 1,
            Vec::new(),
            /*semantic_loss_score_ppm*/ 0,
        )
        .expect("loss"),
        /*checkpoint_revision*/ 0,
    )
    .expect("checkpoint")
}

fn unix_seconds() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("clock")
        .as_secs()
}

async fn open_bound_executor(
    owner_number: u8,
    expiry_offset_seconds: u64,
) -> (
    TempDir,
    CognitiveStore,
    crate::LocalLeaseOutbox,
    crate::LocalCompactExecutor,
    CompactFence,
    CompactCheckpoint,
) {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(owner_number);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 1, "bound-fence");
    let expires_at = unix_seconds() + expiry_offset_seconds;
    let lease = match store
        .acquire_local_lease_bound(
            "lease:bound-executor",
            current_fence.authority_epoch,
            current_fence.owner_epoch,
            current_fence.generation,
            current_fence.fencing_token.clone(),
            expires_at,
        )
        .await
        .expect("bound lease")
    {
        LocalLeaseAcquire::Acquired(lease) | LocalLeaseAcquire::Replay(lease) => lease,
    };
    let executor = store
        .open_local_compact_executor_bound("journal:bound-executor", current_fence.clone(), &lease)
        .await
        .expect("bound executor");
    let checkpoint = checkpoint(current_fence.clone());
    (temp, store, lease, executor, current_fence, checkpoint)
}

/// Small dependency-free generator for reproducible persistence stress.
///
/// This is deliberately not a fuzz source: a fixed seed keeps the exact
/// reopen/unknown-outcome schedule replayable in CI and in qualification
/// receipts.
struct SeededChoices(u64);

impl SeededChoices {
    fn next(&mut self) -> u64 {
        // xorshift64*: the test seed is non-zero, so the state cannot become
        // trapped at zero.
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545_f491_4f6c_dd1d)
    }
}

fn process_soak_marker_path(marker_dir: &Path, operation_index: usize, phase: &str) -> PathBuf {
    marker_dir.join(format!("operation-{operation_index:04}-{phase}"))
}

fn process_soak_trace(phase: &str) {
    if env::var_os(PROCESS_SOAK_CHILD_EVIDENCE_ENV).is_none() {
        return;
    }
    eprintln!(
        "PROCESS_SOAK_PHASE {}",
        serde_json::json!({
            "pid": std::process::id(),
            "phase": phase,
            "unix_millis": SystemTime::now().duration_since(UNIX_EPOCH).ok().map(|elapsed| elapsed.as_millis()),
            "mode": env::var(PROCESS_SOAK_MODE_ENV).ok(),
            "operation": env::var(PROCESS_SOAK_OPERATION_ENV).ok(),
            "stage": env::var(PROCESS_SOAK_STAGE_ENV).ok(),
        })
    );
}

/// Publish a marker with a create-new temporary file and a rename.  The
/// parent only treats a fully published marker as permission to kill the
/// child, so a partially written marker cannot create a false crash point.
fn publish_process_soak_marker(path: &Path, payload: &str) {
    process_soak_trace("marker-publish-start");
    let parent = path.parent().expect("process soak marker parent");
    fs::create_dir_all(parent).expect("create process soak marker directory");
    let file_name = path
        .file_name()
        .expect("process soak marker file name")
        .to_string_lossy();
    let temporary = parent.join(format!(".{file_name}.tmp-{}", std::process::id()));
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&temporary)
        .expect("create process soak marker temporary file");
    file.write_all(payload.as_bytes())
        .expect("write process soak marker");
    file.sync_all().expect("sync process soak marker");
    drop(file);
    fs::rename(&temporary, path).expect("publish process soak marker");
    process_soak_trace("marker-publish-returned");
}

async fn open_process_soak_executor(
    fleet_root: &Path,
) -> (
    CognitiveStore,
    crate::LocalCompactExecutor,
    CompactParentSnapshot,
    CompactCheckpoint,
    Sha256Digest,
) {
    let fleet = HeptaFleetRoot::parse(fleet_root.to_path_buf()).expect("process soak fleet root");
    let owner = agent_id(PROCESS_SOAK_OWNER_NUMBER);
    let layout = fleet.layout().agent(&owner);
    process_soak_trace("store-open-start");
    let store = CognitiveStore::open(&layout)
        .await
        .expect("process soak store");
    process_soak_trace("store-open-returned");
    let current_fence = fence(/*generation*/ 77, "fence:host-process-soak");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let checkpoint_sha256 = checkpoint_digest(&checkpoint).expect("process soak checkpoint digest");
    process_soak_trace("executor-open-start");
    let executor = store
        .open_local_compact_executor(PROCESS_SOAK_JOURNAL_ID, current_fence)
        .await
        .expect("process soak executor");
    process_soak_trace("executor-open-returned");
    (store, executor, current, checkpoint, checkpoint_sha256)
}

fn process_soak_operations_from_env() -> usize {
    env::var(PROCESS_SOAK_OPERATIONS_ENV)
        .ok()
        .map(|value| {
            value
                .parse::<usize>()
                .expect("process soak operations must be an integer")
        })
        .unwrap_or(PROCESS_SOAK_DEFAULT_OPERATIONS)
}

fn process_soak_child_timeout() -> Duration {
    Duration::from_secs(
        env::var(PROCESS_SOAK_CHILD_TIMEOUT_ENV)
            .ok()
            .map(|value| {
                value
                    .parse::<u64>()
                    .expect("process soak child timeout must be an integer")
            })
            .unwrap_or(30),
    )
}

#[allow(clippy::too_many_arguments)]
fn process_soak_child_command(
    executable: &Path,
    mode: &str,
    fleet_root: &Path,
    marker_dir: &Path,
    operation_index: Option<usize>,
    stage: Option<u8>,
    expected_state: Option<&str>,
    operations: usize,
) -> Command {
    let mut command = Command::new(executable);
    command
        .arg("--exact")
        .arg(PROCESS_SOAK_HELPER_TEST)
        .arg("--nocapture")
        .env(PROCESS_SOAK_MODE_ENV, mode)
        .env(PROCESS_SOAK_FLEET_ROOT_ENV, fleet_root)
        .env(PROCESS_SOAK_MARKER_DIR_ENV, marker_dir)
        .env(PROCESS_SOAK_OPERATIONS_ENV, operations.to_string())
        .env("RUST_BACKTRACE", "1")
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    if let Some(operation_index) = operation_index {
        command.env(PROCESS_SOAK_OPERATION_ENV, operation_index.to_string());
    }
    if let Some(stage) = stage {
        command.env(PROCESS_SOAK_STAGE_ENV, stage.to_string());
    }
    if let Some(expected_state) = expected_state {
        command.env(PROCESS_SOAK_EXPECTED_STATE_ENV, expected_state);
    }
    if env::var_os(MEMORY_CRASH_EVIDENCE_ROOT_ENV).is_some() {
        let logs = marker_dir
            .parent()
            .expect("process soak root")
            .join("child-logs");
        fs::create_dir_all(&logs).expect("process soak child logs");
        let identity = format!(
            "{mode}-{}",
            operation_index.map_or_else(|| "final".to_string(), |index| format!("{index:04}"))
        );
        let evidence = logs.join(identity);
        fs::create_dir(&evidence).expect("unique process soak child evidence");
        let stdout = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(evidence.join("stdout.log"))
            .expect("process soak child stdout");
        let stderr = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(evidence.join("stderr.log"))
            .expect("process soak child stderr");
        command
            .env(PROCESS_SOAK_CHILD_EVIDENCE_ENV, &evidence)
            .stdout(Stdio::from(stdout))
            .stderr(Stdio::from(stderr));
    }
    command
}

/// Small RAII wrapper so a failed qualification assertion cannot leave a
/// child that waits forever at a deterministic kill marker.
struct ProcessSoakChild {
    child: Option<Child>,
    evidence: Option<PathBuf>,
    pid: u32,
    started: Instant,
}

impl ProcessSoakChild {
    fn spawn(mut command: Command) -> Self {
        let evidence = command.get_envs().find_map(|(key, value)| {
            (key == PROCESS_SOAK_CHILD_EVIDENCE_ENV)
                .then(|| value.map(PathBuf::from))
                .flatten()
        });
        let child = command.spawn().expect("spawn process soak child");
        let started = Instant::now();
        Self {
            pid: child.id(),
            child: Some(child),
            evidence,
            started,
        }
    }

    fn record(
        &self,
        phase: &str,
        status: Option<&ExitStatus>,
        marker: Option<&Path>,
    ) -> std::io::Result<()> {
        let Some(evidence) = self.evidence.as_ref() else {
            return Ok(());
        };
        let mut stream = OpenOptions::new()
            .create(true)
            .append(true)
            .open(evidence.join("parent.jsonl"))?;
        writeln!(
            stream,
            "{}",
            serde_json::json!({
                "pid": self.pid,
                "phase": phase,
                "elapsed_seconds": self.started.elapsed().as_secs_f64(),
                "unix_millis": SystemTime::now().duration_since(UNIX_EPOCH).ok().map(|elapsed| elapsed.as_millis()),
                "status": status.map(ToString::to_string),
                "marker": marker,
            })
        )
    }

    fn record_failed_process(&self) -> std::io::Result<()> {
        let Some(evidence) = self.evidence.as_ref() else {
            return Ok(());
        };
        let observations = serde_json::Map::new();
        // These are failure-time observations, never claims about past scheduling.
        #[cfg(target_os = "linux")]
        let observations = {
            let mut observations = observations;
            for path in [
                format!("/proc/{}/status", self.pid),
                format!("/proc/{}/stat", self.pid),
                format!("/proc/{}/schedstat", self.pid),
                format!("/proc/{}/wchan", self.pid),
                format!("/proc/{}/io", self.pid),
                format!("/proc/{}/cgroup", self.pid),
                "/proc/loadavg".to_string(),
                "/proc/pressure/cpu".to_string(),
                "/proc/pressure/io".to_string(),
                "/proc/pressure/memory".to_string(),
            ] {
                let value = match fs::read_to_string(&path) {
                    Ok(content) => serde_json::json!({ "content": content }),
                    Err(error) => serde_json::json!({ "read_error": error.to_string() }),
                };
                observations.insert(path, value);
            }
            observations
        };
        let value = serde_json::json!({ "pid": self.pid, "observations": observations });
        let mut output = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(evidence.join("failure-process.json"))?;
        writeln!(output, "{value}")?;
        output.sync_all()
    }

    fn record_failure(&self, phase: &str, status: Option<&ExitStatus>, marker: Option<&Path>) {
        // Keep the original assertion/panic primary if failure-time evidence I/O fails.
        for (kind, result) in [
            ("event", self.record(phase, status, marker)),
            ("process", self.record_failed_process()),
        ] {
            if let Err(error) = result {
                let _ = writeln!(
                    std::io::stderr(),
                    "process soak {kind} evidence unavailable: {error}"
                );
            }
        }
    }

    fn wait_for_marker(&mut self, marker: &Path, timeout: Duration) -> String {
        let deadline = Instant::now() + timeout;
        self.record("spawned", None, None)
            .expect("retain process soak spawn");
        loop {
            if marker.is_file() {
                self.record("marker-observed", None, Some(marker))
                    .expect("retain process soak marker observation");
                return fs::read_to_string(marker).expect("read process soak marker");
            }
            if let Some(status) = self
                .child
                .as_mut()
                .expect("process soak child handle")
                .try_wait()
                .expect("poll process soak child")
            {
                self.record_failure("exited-before-marker", Some(&status), Some(marker));
                panic!(
                    "process soak child exited before marker {}: {status}",
                    marker.display()
                );
            }
            let deadline_reached = Instant::now() >= deadline;
            if deadline_reached {
                self.record_failure("marker-timeout", None, Some(marker));
            }
            assert!(
                !deadline_reached,
                "process soak child did not publish marker {} within {:?}",
                marker.display(),
                timeout
            );
            thread::sleep(Duration::from_millis(5));
        }
    }

    fn wait(&mut self, timeout: Duration) -> ExitStatus {
        let deadline = Instant::now() + timeout;
        self.record("spawned", None, None)
            .expect("retain process soak spawn");
        loop {
            if let Some(status) = self
                .child
                .as_mut()
                .expect("process soak child handle")
                .try_wait()
                .expect("poll process soak child")
            {
                if status.success() {
                    self.record("exited", Some(&status), None)
                        .expect("retain process soak child exit");
                } else {
                    self.record_failure("exited", Some(&status), None);
                }
                self.child.take();
                return status;
            }
            if Instant::now() >= deadline {
                self.record_failure("exit-timeout", None, None);
                let _ = self
                    .child
                    .as_mut()
                    .expect("process soak child handle")
                    .kill();
                let status = self
                    .child
                    .as_mut()
                    .expect("process soak child handle")
                    .wait()
                    .expect("wait timed-out process soak child");
                self.child.take();
                panic!("process soak child timed out after {timeout:?}: {status}");
            }
            thread::sleep(Duration::from_millis(5));
        }
    }

    fn kill_and_wait(&mut self) -> ExitStatus {
        self.record("marker-kill-requested", None, None)
            .expect("retain selected process soak kill");
        let _ = self
            .child
            .as_mut()
            .expect("process soak child handle")
            .kill();
        let status = self
            .child
            .as_mut()
            .expect("process soak child handle")
            .wait()
            .expect("wait killed process soak child");
        self.record("marker-kill-completed", Some(&status), None)
            .expect("retain selected process soak exit");
        self.child.take();
        status
    }
}

impl Drop for ProcessSoakChild {
    fn drop(&mut self) {
        let Some(mut child) = self.child.take() else {
            return;
        };
        let _ = self.record("cleanup-started", None, None);
        if child.try_wait().ok().flatten().is_none() {
            let _ = child.kill();
        }
        if let Ok(status) = child.wait() {
            let _ = self.record("cleanup-completed", Some(&status), None);
        }
    }
}

async fn restart_unbound_executor(
    store: CognitiveStore,
    executor: crate::LocalCompactExecutor,
    temp: &TempDir,
    owner: &AgentId,
    journal_id: &str,
    current_fence: &CompactFence,
) -> (CognitiveStore, crate::LocalCompactExecutor) {
    store.pool.close().await;
    drop(executor);
    drop(store);

    let reopened_store = CognitiveStore::open(&layout(temp, owner))
        .await
        .expect("stress reopen store");
    let reopened_executor = reopened_store
        .open_local_compact_executor(journal_id, current_fence.clone())
        .await
        .expect("stress reopen executor");
    (reopened_store, reopened_executor)
}

#[tokio::test]
async fn bound_compact_replay_is_idempotent_while_lease_active() {
    let (_temp, store, lease, executor, current_fence, checkpoint) = open_bound_executor(
        /*owner_number*/ 201, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    assert!(executor.is_bound());
    let current = snapshot(current_fence);
    let operation_id = "op:bound-replay";
    assert_eq!(
        executor
            .append_intent(operation_id, &checkpoint, &current)
            .await
            .expect("bound intent"),
        CompactPersistenceAppend::Appended { sequence: 1 }
    );
    let digest = checkpoint_digest(&checkpoint).expect("checkpoint digest");
    assert_eq!(
        executor
            .commit_checkpoint(operation_id, &digest)
            .await
            .expect("bound commit"),
        CompactPersistenceAppend::Appended { sequence: 2 }
    );

    let first = executor
        .rehydrate(operation_id, &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("bound rehydrate");
    assert_eq!(first.status, crate::RehydrationStatus::Complete);
    let replay = executor
        .rehydrate(operation_id, &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("bound rehydrate replay");
    assert_eq!(replay.status, crate::RehydrationStatus::Complete);
    let durable = executor.snapshot().await.expect("bound replay snapshot");
    assert_eq!(durable.entries.len(), 3);
    assert_eq!(
        durable.entries.last().map(|entry| &entry.kind),
        Some(&crate::CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: digest,
            expected_revision: 0,
        })
    );
    lease.verify_current().await.expect("active bound lease");
    store.pool.close().await;
}

#[tokio::test]
async fn bound_compact_mutations_reject_released_lease_without_compact_rows() {
    let (_temp, store, lease, executor, current_fence, checkpoint) = open_bound_executor(
        /*owner_number*/ 202, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    assert!(executor.is_bound());
    let current = snapshot(current_fence);
    let operation_id = "op:bound-release";
    executor
        .append_intent(operation_id, &checkpoint, &current)
        .await
        .expect("bound intent");
    let digest = checkpoint_digest(&checkpoint).expect("checkpoint digest");
    executor
        .commit_checkpoint(operation_id, &digest)
        .await
        .expect("bound commit");
    let before = executor.snapshot().await.expect("before release snapshot");
    let before_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?")
            .bind(executor.journal_id())
            .fetch_one(&store.pool)
            .await
            .expect("before release row count");

    lease.release().await.expect("release bound lease");

    assert!(matches!(
        executor
            .append_intent("op:after-release", &checkpoint, &current)
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    assert!(matches!(
        executor.commit_checkpoint(operation_id, &digest).await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    assert!(matches!(
        executor
            .mark_indeterminate(operation_id, "after-release")
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    assert!(matches!(
        executor
            .reconcile(operation_id, CompactReconcileOutcome::Committed)
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    assert!(matches!(
        executor
            .rehydrate(operation_id, &checkpoint, /*expected_revision*/ 0)
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));

    let after = executor.snapshot().await.expect("after release snapshot");
    let after_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?")
            .bind(executor.journal_id())
            .fetch_one(&store.pool)
            .await
            .expect("after release row count");
    assert_eq!(after.entries, before.entries);
    assert_eq!(after.head_sha256, before.head_sha256);
    assert_eq!(after_count, before_count);
    store.pool.close().await;
}

#[tokio::test]
async fn bound_lease_terminalization_without_compact_journal_is_allowed() {
    let (_temp, store, lease, _executor, _fence, _checkpoint) = open_bound_executor(
        /*owner_number*/ 129, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    // Opening a bound executor does not create a journal row.  The lifecycle
    // audit must treat that empty case as valid rather than requiring a
    // compact witness that was never started.
    let released = lease.release().await.expect("release without compact rows");
    assert_eq!(released.state, crate::LocalLeaseState::Released);
    let compact_rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_compact_events")
        .fetch_one(&store.pool)
        .await
        .expect("compact row count");
    assert_eq!(compact_rows, 0);
    store.pool.close().await;
}

#[tokio::test]
async fn terminal_bound_lease_transitions_audit_compact_journal_atomically() {
    // E.25: a damaged compact row must prevent every terminal lease path
    // from appending its terminal row.  The compact journal is tampered only
    // through a test-only trigger drop; the lifecycle transaction itself must
    // still leave the lease row count and compact row count unchanged.
    for (index, transition) in ["release", "rollback", "expire"].into_iter().enumerate() {
        let (_temp, store, lease, executor, current_fence, checkpoint) =
            open_bound_executor(130 + index as u8, /*expiry_offset_seconds*/ 3_600).await;
        let current = snapshot(current_fence);
        executor
            .append_intent("op:terminal-compact-tamper", &checkpoint, &current)
            .await
            .expect("bound compact intent");

        let lease_rows_before: i64 =
            sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_leases WHERE lease_id = ?")
                .bind(lease.lease_id())
                .fetch_one(&store.pool)
                .await
                .expect("lease rows before");
        let compact_rows_before: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?",
        )
        .bind(executor.journal_id())
        .fetch_one(&store.pool)
        .await
        .expect("compact rows before");

        // Corrupt the serialized event while retaining the immutable row
        // shape.  The compact loader must reject the digest/metadata mismatch
        // inside the same transaction as terminalization.
        sqlx::query("DROP TRIGGER cognitive_compact_events_no_update")
            .execute(&store.pool)
            .await
            .expect("drop compact update trigger");
        sqlx::query(
            "UPDATE cognitive_compact_events
             SET event_json = '{}'
             WHERE journal_id = ? AND sequence = 1",
        )
        .bind(executor.journal_id())
        .execute(&store.pool)
        .await
        .expect("tamper compact event");

        let result = match transition {
            "release" => lease.release().await.map(|_| ()),
            "rollback" => lease.rollback_lease().await.map(|_| ()),
            // Keep setup independent of wall-clock timing. The test-only
            // seam executes the same transaction at the persisted deadline.
            "expire" => {
                let expiry = lease
                    .binding()
                    .expect("bound lease binding")
                    .lease_expires_at_unix_seconds;
                lease.expire_lease_at_unix_seconds(expiry).await.map(|_| ())
            }
            _ => unreachable!("test transition"),
        };
        assert!(
            matches!(
                result,
                Err(crate::LocalLeaseOutboxError::Corrupt(ref message))
                    if message.contains("compact journal")
            ),
            "{transition} must fail closed on a tampered compact journal: {result:?}"
        );

        let lease_rows_after: i64 =
            sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_leases WHERE lease_id = ?")
                .bind(lease.lease_id())
                .fetch_one(&store.pool)
                .await
                .expect("lease rows after");
        let compact_rows_after: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?",
        )
        .bind(executor.journal_id())
        .fetch_one(&store.pool)
        .await
        .expect("compact rows after");
        assert_eq!(
            lease_rows_after, lease_rows_before,
            "{transition} appended lease"
        );
        assert_eq!(
            compact_rows_after, compact_rows_before,
            "{transition} changed compact row count"
        );
        let state: String = sqlx::query_scalar(
            "SELECT state FROM cognitive_local_leases
             WHERE lease_id = ? ORDER BY lease_sequence DESC LIMIT 1",
        )
        .bind(lease.lease_id())
        .fetch_one(&store.pool)
        .await
        .expect("lease state after");
        assert_eq!(state, "active", "{transition} changed lease state");
        store.pool.close().await;
    }
}

#[tokio::test]
async fn terminal_bound_lease_transition_rejects_foreign_compact_row() {
    let (_temp, store, lease, executor, current_fence, checkpoint) = open_bound_executor(
        /*owner_number*/ 133, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    let current = snapshot(current_fence);
    executor
        .append_intent("op:foreign-terminal", &checkpoint, &current)
        .await
        .expect("bound compact intent");

    let event_json: String = sqlx::query_scalar(
        "SELECT event_json FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind(executor.journal_id())
    .fetch_one(&store.pool)
    .await
    .expect("event json");
    let previous_sha256: String = sqlx::query_scalar(
        "SELECT previous_sha256 FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind(executor.journal_id())
    .fetch_one(&store.pool)
    .await
    .expect("previous digest");
    sqlx::query(
        "INSERT INTO cognitive_compact_events (
            journal_id, owner_agent_id, authority_epoch, owner_epoch,
            sequence, generation, fencing_token, event_json,
            previous_sha256, event_sha256, recorded_at_unix_seconds
         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(executor.journal_id())
    .bind(agent_id(/*suffix*/ 134).as_str())
    .bind(3_i64)
    .bind(8_i64)
    .bind(2_i64)
    .bind(i64::try_from(1_u64).expect("generation"))
    .bind("bound-fence")
    .bind(event_json)
    .bind(previous_sha256)
    .bind("f".repeat(64))
    .bind(i64::try_from(unix_seconds()).expect("timestamp"))
    .execute(&store.pool)
    .await
    .expect("foreign compact row");

    let lease_rows_before: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_leases WHERE lease_id = ?")
            .bind(lease.lease_id())
            .fetch_one(&store.pool)
            .await
            .expect("lease rows before");
    let result = lease.release().await;
    assert!(matches!(
        result,
        Err(crate::LocalLeaseOutboxError::Corrupt(_))
    ));
    let lease_rows_after: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_leases WHERE lease_id = ?")
            .bind(lease.lease_id())
            .fetch_one(&store.pool)
            .await
            .expect("lease rows after");
    assert_eq!(lease_rows_after, lease_rows_before);
    store.pool.close().await;
}

#[tokio::test]
async fn explicit_expiry_fences_bound_executor() -> Result<(), Box<dyn std::error::Error>> {
    // Use the normal live-lease fixture for successful compact writer setup,
    // then drive the deadline boundary through the existing private clock seam.
    // The extension owner separately calls real-clock expiry on an expired
    // bound lease; no clock override becomes part of its public API.
    let (_temp, store, lease, executor, current_fence, checkpoint) = open_bound_executor(
        /*owner_number*/ 207, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    assert!(executor.is_bound());
    let current = snapshot(current_fence);
    executor
        .append_intent("op:before-explicit-expiry", &checkpoint, &current)
        .await?;
    let before = executor.snapshot().await?;
    assert_eq!(before.entries.len(), 1);
    let expires_at = lease
        .binding()
        .ok_or("missing explicit lease binding")?
        .lease_expires_at_unix_seconds;

    assert!(matches!(
        lease.expire_lease_at_unix_seconds(expires_at - 1).await,
        Err(crate::LocalLeaseOutboxError::StaleFence(message))
            if message.contains("has not expired")
    ));
    let terminal = lease.expire_lease_at_unix_seconds(expires_at).await?;
    assert_eq!(terminal.state, crate::LocalLeaseState::RolledBack);
    let replay = lease.expire_lease_at_unix_seconds(expires_at).await?;
    assert_eq!(replay, terminal);

    assert!(matches!(
        executor
            .append_intent("op:after-explicit-expiry", &checkpoint, &current)
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    assert!(matches!(
        lease
            .admit("occurrence:after-explicit-expiry", "topic", "payload")
            .await,
        Err(crate::LocalLeaseOutboxError::StaleFence(_))
    ));
    let after = executor.snapshot().await?;
    assert_eq!(after, before);
    store.pool.close().await;
    Ok(())
}

#[tokio::test]
async fn bound_compact_mutation_rejects_lease_expiry_after_open() {
    let (_temp, store, lease, executor, current_fence, checkpoint) =
        open_bound_executor(/*owner_number*/ 203, /*expiry_offset_seconds*/ 3).await;
    assert!(executor.is_bound());
    let current = snapshot(current_fence);
    let operation_id = "op:bound-expiry";
    executor
        .append_intent(operation_id, &checkpoint, &current)
        .await
        .expect("bound intent before expiry");
    let before = executor.snapshot().await.expect("before expiry snapshot");
    let expiry = lease
        .binding()
        .expect("explicit lease binding")
        .lease_expires_at_unix_seconds;
    for _ in 0..240 {
        if unix_seconds() >= expiry {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(
        unix_seconds() >= expiry,
        "test lease did not expire in time"
    );

    assert!(matches!(
        executor
            .append_intent("op:after-expiry", &checkpoint, &current)
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    assert!(matches!(
        executor
            .commit_checkpoint(
                operation_id,
                &checkpoint_digest(&checkpoint).expect("digest")
            )
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));

    // E20 closes the expired bound lease only through the explicit host
    // timeout transition.  The already-open compact writer remains fenced
    // after that terminal append; expiry never grants a takeover or a retry.
    let expired = lease
        .expire_lease()
        .await
        .expect("explicit expiry terminalization");
    assert_eq!(expired.state, crate::LocalLeaseState::RolledBack);
    assert!(matches!(
        executor
            .append_intent("op:after-explicit-expiry", &checkpoint, &current)
            .await,
        Err(crate::LocalCompactExecutorError::Lease(
            crate::LocalLeaseOutboxError::StaleFence(_)
        ))
    ));
    let after = executor.snapshot().await.expect("after expiry snapshot");
    assert_eq!(after.entries, before.entries);
    assert_eq!(after.head_sha256, before.head_sha256);
    store.pool.close().await;
}

#[tokio::test]
async fn compact_rotation_rejects_old_journal_and_accepts_new_journal_id() {
    let (_temp, store, lease, old_executor, old_fence, old_checkpoint) =
        open_bound_executor(/*owner_number*/ 205, /*expiry_offset_seconds*/ 10).await;
    let old_current = snapshot(old_fence.clone());
    old_executor
        .append_intent("op:rotation-old", &old_checkpoint, &old_current)
        .await
        .expect("old generation intent");

    let expires_at = lease
        .binding()
        .expect("explicit old lease binding")
        .lease_expires_at_unix_seconds;
    for _ in 0..240 {
        if unix_seconds() >= expires_at {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(unix_seconds() >= expires_at, "old lease did not expire");
    let terminal = lease
        .expire_lease()
        .await
        .expect("old timeout terminalization");

    let next_fence = fence(/*generation*/ 2, "bound-fence-next");
    let next_expiry = unix_seconds() + 3_600;
    let next = match store
        .acquire_local_lease_after_head_bound(
            "lease:bound-executor",
            terminal,
            next_fence.authority_epoch,
            next_fence.owner_epoch,
            next_fence.generation,
            next_fence.fencing_token.clone(),
            next_expiry,
        )
        .await
        .expect("next generation lease")
    {
        LocalLeaseAcquire::Acquired(lease) | LocalLeaseAcquire::Replay(lease) => lease,
    };

    // Reusing the old journal id would mix generation-1 rows with the new
    // fence.  The opener must reject that history rather than rotate it
    // implicitly or overwrite it.
    assert!(matches!(
        store
            .open_local_compact_executor_bound("journal:bound-executor", next_fence.clone(), &next,)
            .await,
        Err(LocalCompactExecutorError::Corrupt(_))
    ));

    // Rotation is explicit at the host seam: a fresh journal id gives the
    // next generation an empty, independently bound compact history.
    let next_executor = store
        .open_local_compact_executor_bound(
            "journal:bound-executor-generation-2",
            next_fence.clone(),
            &next,
        )
        .await
        .expect("new journal id accepts next generation");
    assert!(next_executor.is_bound());
    let next_checkpoint = checkpoint(next_fence.clone());
    let next_current = snapshot(next_fence);
    next_executor
        .append_intent("op:rotation-next", &next_checkpoint, &next_current)
        .await
        .expect("next generation intent");
    store.pool.close().await;
}

#[tokio::test]
async fn sqlite_checkpoint_commit_reopen_and_rehydrate_replay() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 91);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 19, "fence:19");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:local-authoritative", current_fence.clone())
        .await
        .expect("executor");
    assert!(!executor.is_bound());
    assert_eq!(
        executor
            .append_intent("op:commit", &checkpoint, &current)
            .await
            .expect("intent"),
        CompactPersistenceAppend::Appended { sequence: 1 }
    );
    let digest = checkpoint_digest(&checkpoint).expect("checkpoint digest");
    assert_eq!(
        executor
            .commit_checkpoint("op:commit", &digest)
            .await
            .expect("commit"),
        CompactPersistenceAppend::Appended { sequence: 2 }
    );
    store.pool.close().await;
    drop(executor);
    drop(store);

    let reopened_store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("reopen store");
    let reopened = reopened_store
        .open_local_compact_executor("journal:local-authoritative", current_fence)
        .await
        .expect("reopen executor");
    assert_eq!(
        reopened.state("op:commit").await.expect("state"),
        Some(CompactPersistenceState::Committed)
    );
    let plan = reopened
        .rehydrate("op:commit", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("rehydration");
    assert_eq!(plan.status, crate::RehydrationStatus::Complete);
    assert_eq!(plan.checkpoint_id, checkpoint.checkpoint_id);
    let first_snapshot = reopened.snapshot().await.expect("snapshot after rehydrate");
    assert_eq!(first_snapshot.entries.len(), 3);
    assert!(matches!(
        first_snapshot.entries.last().map(|entry| &entry.kind),
        Some(crate::CompactPersistenceEventKind::Rehydrated {
            checkpoint_sha256: _,
            expected_revision: 0,
        })
    ));
    assert_eq!(
        reopened
            .rehydration("op:commit")
            .await
            .expect("rehydration witness")
            .expect("witness")
            .sequence,
        3
    );
    let replay_plan = reopened
        .rehydrate("op:commit", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("idempotent rehydration replay");
    assert_eq!(replay_plan.status, crate::RehydrationStatus::Complete);
    assert_eq!(
        reopened
            .snapshot()
            .await
            .expect("replay snapshot")
            .entries
            .len(),
        3
    );
    let replay_row_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?")
            .bind("journal:local-authoritative")
            .fetch_one(&reopened_store.pool)
            .await
            .expect("replay row count");
    assert_eq!(replay_row_count, 3);

    reopened_store.pool.close().await;
    drop(reopened);
    drop(reopened_store);
    let restarted_store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("restart store");
    let restarted = restarted_store
        .open_local_compact_executor(
            "journal:local-authoritative",
            fence(/*generation*/ 19, "fence:19"),
        )
        .await
        .expect("restart executor");
    restarted
        .rehydrate("op:commit", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("restart rehydration replay");
    assert_eq!(
        restarted
            .snapshot()
            .await
            .expect("restart snapshot")
            .entries
            .len(),
        3
    );
    let restart_row_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?")
            .bind("journal:local-authoritative")
            .fetch_one(&restarted_store.pool)
            .await
            .expect("restart row count");
    assert_eq!(restart_row_count, 3);
}

/// Qualification-only persistence stress.  This exercises one thousand
/// unique compact operations against the real Agent-local SQLite journal.
/// Every operation closes and reopens the store at a deterministic seeded
/// state-machine boundary, then idempotently replays a seeded historical
/// operation.  It is intentionally ignored by the ordinary unit gate because
/// loading and verifying the complete append-only chain is quadratic across
/// this many events.
///
/// This is not evidence of one thousand host kills: the test does not kill an
/// OS process, interrupt SQLite syscalls, or exercise agentd supervision.  It
/// proves the narrower deterministic close/reopen/hash-chain/replay boundary.
#[tokio::test]
#[ignore = "qualification stress: 1000 SQLite operations with deterministic reopen/replay"]
async fn sqlite_1000_operation_seeded_reopen_replay_stress() {
    const OPERATIONS: usize = 1_000;
    const SEED: u64 = 0x4845_5054_415f_5250;
    const JOURNAL_ID: &str = "journal:seeded-1000-reopen-replay";

    let probe_started = Instant::now();
    eprintln!("MEMORY_COMPACT_PHASE phase=initial_open_begin elapsed_ns=0");
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 96);
    let current_fence = fence(/*generation*/ 77, "fence:seeded-1000");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let checkpoint_sha256 = checkpoint_digest(&checkpoint).expect("checkpoint digest");
    let mut store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("stress store");
    eprintln!(
        "MEMORY_COMPACT_PHASE phase=initial_store_open_end elapsed_ns={}",
        probe_started.elapsed().as_nanos(),
    );
    let mut executor = store
        .open_local_compact_executor(JOURNAL_ID, current_fence.clone())
        .await
        .expect("stress executor");
    eprintln!(
        "MEMORY_COMPACT_PHASE phase=initial_executor_open_end elapsed_ns={}",
        probe_started.elapsed().as_nanos(),
    );
    let mut choices = SeededChoices(SEED);
    let mut expected_events = 0_usize;
    let mut intent_sequences = Vec::with_capacity(OPERATIONS);
    let mut witness_sequences = Vec::with_capacity(OPERATIONS);
    let mut direct_operations = 0_usize;
    let mut indeterminate_operations = 0_usize;
    let mut operation_reopens = 0_usize;

    for operation_index in 0..OPERATIONS {
        let operation_started = Instant::now();
        if (operation_index + 1).is_power_of_two() || operation_index + 1 == OPERATIONS {
            eprintln!(
                "MEMORY_COMPACT_PHASE phase=operation_begin index={operation_index} elapsed_ns={}",
                probe_started.elapsed().as_nanos(),
            );
        }
        let choice = choices.next();
        let reopen_stage = choice & 0b11;
        let becomes_indeterminate = choice & 0b100 != 0;
        let operation_id = format!("op:seeded:{operation_index:04}");

        let intent_sequence = expected_events as u64 + 1;
        assert_eq!(
            executor
                .append_intent(&operation_id, &checkpoint, &current)
                .await
                .expect("append seeded intent"),
            CompactPersistenceAppend::Appended {
                sequence: intent_sequence,
            }
        );
        expected_events += 1;
        intent_sequences.push(intent_sequence);
        assert_eq!(
            executor
                .append_intent(&operation_id, &checkpoint, &current)
                .await
                .expect("replay seeded intent"),
            CompactPersistenceAppend::Replay {
                sequence: intent_sequence,
            }
        );

        if reopen_stage == 0 {
            (store, executor) = restart_unbound_executor(
                store,
                executor,
                &temp,
                &owner,
                JOURNAL_ID,
                &current_fence,
            )
            .await;
            operation_reopens += 1;
            assert_eq!(
                executor.state(&operation_id).await.expect("pending state"),
                Some(CompactPersistenceState::Pending)
            );
        }

        if becomes_indeterminate {
            indeterminate_operations += 1;
            assert_eq!(
                executor
                    .mark_indeterminate(&operation_id, "seeded-unknown-outcome")
                    .await
                    .expect("mark seeded operation indeterminate"),
                CompactPersistenceAppend::Appended {
                    sequence: expected_events as u64 + 1,
                }
            );
            expected_events += 1;
            if reopen_stage == 1 {
                (store, executor) = restart_unbound_executor(
                    store,
                    executor,
                    &temp,
                    &owner,
                    JOURNAL_ID,
                    &current_fence,
                )
                .await;
                operation_reopens += 1;
                assert_eq!(
                    executor
                        .state(&operation_id)
                        .await
                        .expect("indeterminate state"),
                    Some(CompactPersistenceState::Indeterminate)
                );
            }
            assert_eq!(
                executor
                    .reconcile(&operation_id, CompactReconcileOutcome::Committed)
                    .await
                    .expect("reconcile seeded operation"),
                CompactPersistenceAppend::Appended {
                    sequence: expected_events as u64 + 1,
                }
            );
            expected_events += 1;
        } else {
            direct_operations += 1;
            assert_eq!(
                executor
                    .commit_checkpoint(&operation_id, &checkpoint_sha256)
                    .await
                    .expect("commit seeded operation"),
                CompactPersistenceAppend::Appended {
                    sequence: expected_events as u64 + 1,
                }
            );
            expected_events += 1;
            if reopen_stage == 1 {
                (store, executor) = restart_unbound_executor(
                    store,
                    executor,
                    &temp,
                    &owner,
                    JOURNAL_ID,
                    &current_fence,
                )
                .await;
                operation_reopens += 1;
            }
        }

        if reopen_stage == 2 {
            (store, executor) = restart_unbound_executor(
                store,
                executor,
                &temp,
                &owner,
                JOURNAL_ID,
                &current_fence,
            )
            .await;
            operation_reopens += 1;
        }
        assert_eq!(
            executor
                .state(&operation_id)
                .await
                .expect("committed state"),
            Some(CompactPersistenceState::Committed)
        );
        assert_eq!(
            executor
                .rehydrate(&operation_id, &checkpoint, /*expected_revision*/ 0)
                .await
                .expect("rehydrate seeded operation")
                .status,
            crate::RehydrationStatus::Complete
        );
        expected_events += 1;
        witness_sequences.push(expected_events as u64);

        if reopen_stage == 3 {
            (store, executor) = restart_unbound_executor(
                store,
                executor,
                &temp,
                &owner,
                JOURNAL_ID,
                &current_fence,
            )
            .await;
            operation_reopens += 1;
        }

        // Replay a seeded historical operation after this operation's chosen
        // reopen boundary.  None of these calls may append another row or
        // advance the digest-chain head.
        let replay_index = (choices.next() as usize) % (operation_index + 1);
        let replay_operation_id = format!("op:seeded:{replay_index:04}");
        let before_replay = executor.snapshot().await.expect("before replay snapshot");
        assert_eq!(before_replay.entries.len(), expected_events);
        assert_eq!(
            executor
                .append_intent(&replay_operation_id, &checkpoint, &current)
                .await
                .expect("replay historical intent"),
            CompactPersistenceAppend::Replay {
                sequence: intent_sequences[replay_index],
            }
        );
        assert_eq!(
            executor
                .commit_checkpoint(&replay_operation_id, &checkpoint_sha256)
                .await
                .expect("replay historical commit"),
            CompactPersistenceAppend::Replay {
                sequence: witness_sequences[replay_index],
            }
        );
        assert_eq!(
            executor
                .rehydrate(
                    &replay_operation_id,
                    &checkpoint,
                    /*expected_revision*/ 0
                )
                .await
                .expect("replay historical rehydration")
                .status,
            crate::RehydrationStatus::Complete
        );
        let after_replay = executor.snapshot().await.expect("after replay snapshot");
        assert_eq!(after_replay.entries.len(), expected_events);
        assert_eq!(after_replay.head_sha256, before_replay.head_sha256);
        if (operation_index + 1).is_power_of_two() || operation_index + 1 == OPERATIONS {
            eprintln!(
                "MEMORY_COMPACT_PHASE phase=operation_complete completed={} reopens={operation_reopens} events={expected_events} last_operation_ns={} elapsed_ns={}",
                operation_index + 1,
                operation_started.elapsed().as_nanos(),
                probe_started.elapsed().as_nanos(),
            );
        }
    }

    assert_eq!(operation_reopens, OPERATIONS);
    assert!(direct_operations > 0);
    assert!(indeterminate_operations > 0);
    assert_eq!(expected_events, OPERATIONS * 3 + indeterminate_operations);
    // The executor rejects journals over 4096 rows on reopen.  The fixed
    // schedule leaves at least 96 rows of margin below that production guard.
    assert!(expected_events <= 4_000);

    eprintln!(
        "MEMORY_COMPACT_PHASE phase=final_audit_begin elapsed_ns={}",
        probe_started.elapsed().as_nanos(),
    );
    let before_final_reopen = executor.snapshot().await.expect("final stress snapshot");
    assert_eq!(before_final_reopen.entries.len(), expected_events);
    (store, executor) =
        restart_unbound_executor(store, executor, &temp, &owner, JOURNAL_ID, &current_fence).await;
    let after_final_reopen = executor
        .snapshot()
        .await
        .expect("post-restart stress snapshot");
    assert_eq!(after_final_reopen.entries, before_final_reopen.entries);
    assert_eq!(
        after_final_reopen.head_sha256,
        before_final_reopen.head_sha256
    );
    let reopened = CompactPersistenceJournal::reopen(after_final_reopen.clone())
        .expect("reopen final in-memory journal");
    for (operation_index, witness_sequence) in witness_sequences
        .iter()
        .copied()
        .enumerate()
        .take(OPERATIONS)
    {
        let operation_id = format!("op:seeded:{operation_index:04}");
        assert_eq!(
            reopened.state(&operation_id),
            Some(CompactPersistenceState::Committed)
        );
        assert_eq!(
            reopened
                .rehydration(&operation_id)
                .expect("final rehydration witness")
                .sequence,
            witness_sequence
        );
    }
    let row_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_compact_events WHERE journal_id = ?")
            .bind(JOURNAL_ID)
            .fetch_one(&store.pool)
            .await
            .expect("final compact event row count");
    assert_eq!(row_count, expected_events as i64);
    store.pool.close().await;
    eprintln!(
        "MEMORY_COMPACT_PHASE phase=complete operations={OPERATIONS} elapsed_ns={}",
        probe_started.elapsed().as_nanos(),
    );
}

/// Child entrypoint for [`host_restart_reopen_replay_process_soak`].
///
/// The helper is present in the ordinary test binary but is inert unless the
/// parent sets `PROCESS_SOAK_MODE_ENV`.  Running it in a fresh OS process is
/// what makes this harness different from the in-process stress test above:
/// each worker opens a new SQLite pool, and kill stages terminate that worker
/// before a later worker reopens the same Agent-local journal.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn host_restart_replay_process_helper() {
    let Some(mode) = env::var(PROCESS_SOAK_MODE_ENV).ok() else {
        return;
    };
    process_soak_trace("helper-entry");
    let fleet_root = PathBuf::from(
        env::var(PROCESS_SOAK_FLEET_ROOT_ENV).expect("process soak fleet root environment"),
    );
    let marker_dir = PathBuf::from(
        env::var(PROCESS_SOAK_MARKER_DIR_ENV).expect("process soak marker directory environment"),
    );
    let operations = process_soak_operations_from_env();
    let (store, executor, current, checkpoint, checkpoint_sha256) =
        open_process_soak_executor(&fleet_root).await;

    match mode.as_str() {
        "worker" => {
            let operation_index = env::var(PROCESS_SOAK_OPERATION_ENV)
                .expect("process soak operation environment")
                .parse::<usize>()
                .expect("process soak operation index");
            let stage = env::var(PROCESS_SOAK_STAGE_ENV)
                .expect("process soak stage environment")
                .parse::<u8>()
                .expect("process soak stage");
            let operation_id = format!("op:host-process:{operation_index:04}");
            process_soak_trace("intent-start");
            assert!(matches!(
                executor
                    .append_intent(&operation_id, &checkpoint, &current)
                    .await
                    .expect("process soak append intent"),
                CompactPersistenceAppend::Appended { .. }
            ));
            process_soak_trace("intent-returned");
            if stage == 1 {
                publish_process_soak_marker(
                    &process_soak_marker_path(&marker_dir, operation_index, "after-intent"),
                    &format!("pid={} phase=after-intent\n", std::process::id()),
                );
                // The parent sends an OS-level kill after this marker.  The
                // pending future ensures the process remains alive until the
                // kill, rather than turning this into an ordinary clean exit.
                std::future::pending::<()>().await;
            }

            process_soak_trace("commit-start");
            assert!(matches!(
                executor
                    .commit_checkpoint(&operation_id, &checkpoint_sha256)
                    .await
                    .expect("process soak commit checkpoint"),
                CompactPersistenceAppend::Appended { .. }
            ));
            process_soak_trace("commit-returned");
            if stage == 2 {
                publish_process_soak_marker(
                    &process_soak_marker_path(&marker_dir, operation_index, "after-commit"),
                    &format!("pid={} phase=after-commit\n", std::process::id()),
                );
                std::future::pending::<()>().await;
            }

            process_soak_trace("rehydrate-start");
            assert_eq!(
                executor
                    .rehydrate(&operation_id, &checkpoint, /*expected_revision*/ 0)
                    .await
                    .expect("process soak rehydrate")
                    .status,
                crate::RehydrationStatus::Complete
            );
            process_soak_trace("rehydrate-returned");
            if stage == 3 {
                publish_process_soak_marker(
                    &process_soak_marker_path(&marker_dir, operation_index, "after-rehydrate"),
                    &format!("pid={} phase=after-rehydrate\n", std::process::id()),
                );
                std::future::pending::<()>().await;
            }

            publish_process_soak_marker(
                &process_soak_marker_path(&marker_dir, operation_index, "done"),
                &format!("pid={} phase=done\n", std::process::id()),
            );
        }
        "recover" => {
            process_soak_trace("recovery-start");
            let operation_index = env::var(PROCESS_SOAK_OPERATION_ENV)
                .expect("process soak operation environment")
                .parse::<usize>()
                .expect("process soak operation index");
            let expected_state = env::var(PROCESS_SOAK_EXPECTED_STATE_ENV)
                .expect("process soak expected state environment");
            let operation_id = format!("op:host-process:{operation_index:04}");
            let state = executor
                .state(&operation_id)
                .await
                .expect("process soak recovery state")
                .expect("process soak recovery operation state");
            match expected_state.as_str() {
                "pending" => assert_eq!(state, CompactPersistenceState::Pending),
                "committed" => assert_eq!(state, CompactPersistenceState::Committed),
                other => panic!("invalid process soak expected state {other}"),
            }

            // Reopening always starts with an idempotent replay.  A killed
            // after-intent worker needs the commit append; later kill stages
            // must receive Replay for both intent and commit.
            assert!(matches!(
                executor
                    .append_intent(&operation_id, &checkpoint, &current)
                    .await
                    .expect("process soak recovery intent replay"),
                CompactPersistenceAppend::Replay { .. }
            ));
            let commit = executor
                .commit_checkpoint(&operation_id, &checkpoint_sha256)
                .await
                .expect("process soak recovery commit");
            match expected_state.as_str() {
                "pending" => assert!(matches!(commit, CompactPersistenceAppend::Appended { .. })),
                "committed" => assert!(matches!(commit, CompactPersistenceAppend::Replay { .. })),
                _ => unreachable!(),
            }
            assert_eq!(
                executor
                    .rehydrate(&operation_id, &checkpoint, /*expected_revision*/ 0)
                    .await
                    .expect("process soak recovery rehydrate")
                    .status,
                crate::RehydrationStatus::Complete
            );

            // A second replay in the same fresh process makes the no-new-row
            // guarantee explicit instead of relying only on the first replay.
            assert!(matches!(
                executor
                    .append_intent(&operation_id, &checkpoint, &current)
                    .await
                    .expect("process soak second intent replay"),
                CompactPersistenceAppend::Replay { .. }
            ));
            assert!(matches!(
                executor
                    .commit_checkpoint(&operation_id, &checkpoint_sha256)
                    .await
                    .expect("process soak second commit replay"),
                CompactPersistenceAppend::Replay { .. }
            ));
            assert_eq!(
                executor
                    .rehydrate(&operation_id, &checkpoint, /*expected_revision*/ 0)
                    .await
                    .expect("process soak second rehydrate replay")
                    .status,
                crate::RehydrationStatus::Complete
            );
            publish_process_soak_marker(
                &process_soak_marker_path(&marker_dir, operation_index, "recovered"),
                &format!("pid={} phase=recovered\n", std::process::id()),
            );
        }
        "audit" => {
            process_soak_trace("audit-start");
            let snapshot = executor
                .snapshot()
                .await
                .expect("process soak audit snapshot");
            assert_eq!(snapshot.entries.len(), operations * 3);
            let reopened = CompactPersistenceJournal::reopen(snapshot.clone())
                .expect("process soak audit hash-chain reopen");
            for operation_index in 0..operations {
                let operation_id = format!("op:host-process:{operation_index:04}");
                let operation_events = reopened
                    .entries()
                    .iter()
                    .filter(|entry| entry.operation_id == operation_id)
                    .count();
                assert_eq!(operation_events, 3, "event count for {operation_id}");
                assert_eq!(
                    reopened.state(&operation_id),
                    Some(CompactPersistenceState::Committed),
                    "state for {operation_id}"
                );
                assert!(
                    reopened.rehydration(&operation_id).is_some(),
                    "rehydration witness for {operation_id}"
                );
            }
            publish_process_soak_marker(
                &marker_dir.join("audit"),
                &format!(
                    "operations={} events={} head={} pid={}\n",
                    operations,
                    snapshot.entries.len(),
                    snapshot.head_sha256.as_str(),
                    std::process::id()
                ),
            );
        }
        other => panic!("unknown process soak helper mode {other}"),
    }

    process_soak_trace("store-close-start");
    store.pool.close().await;
    process_soak_trace("helper-complete");
}

/// Qualification-only process restart/reopen/replay soak.
///
/// The default run launches 1,000 independent helper processes.  A
/// deterministic schedule gives the first four operations one each of the
/// clean, kill-after-intent, kill-after-commit, and kill-after-rehydrate
/// paths; subsequent operations use the fixed xorshift seed.  Kill stages
/// publish an fsync'd marker, are terminated with `Child::kill`, and are
/// followed by a new process that reopens the same SQLite journal and checks
/// idempotent replay.  A final audit child reopens and validates the complete
/// hash chain and all operation witnesses.
///
/// This is intentionally ignored by the ordinary unit gate.  It is local
/// qualification evidence only: the kill occurs after the selected API call
/// has returned, so this does not claim interruption in the middle of a
/// SQLite syscall, host/VM power-loss durability, supervisor semantics, an
/// arbitrary fleet, provider effects, or production authority.
#[test]
#[ignore = "qualification stress: 1000 real child-process kill/reopen/replay operations"]
fn host_restart_reopen_replay_process_soak() {
    let probe_started = Instant::now();
    eprintln!("MEMORY_PROCESS_SOAK_PHASE phase=setup_begin elapsed_ns=0");
    let operations = process_soak_operations_from_env();
    assert!(
        (1..=PROCESS_SOAK_DEFAULT_OPERATIONS).contains(&operations),
        "process soak operations must be in 1..={PROCESS_SOAK_DEFAULT_OPERATIONS}"
    );
    let child_timeout = process_soak_child_timeout();
    let evidence_root = env::var_os(MEMORY_CRASH_EVIDENCE_ROOT_ENV);
    let temp = match evidence_root.as_ref() {
        Some(root) => {
            fs::create_dir_all(root).expect("process soak evidence root");
            tempfile::Builder::new()
                .prefix("process-soak-")
                .tempdir_in(fs::canonicalize(root).expect("canonical process soak evidence root"))
                .expect("unique process soak evidence")
        }
        None => TempDir::new().expect("process soak temp dir"),
    };
    let root = temp.path().to_path_buf();
    // The existing qualification opt-in retains the exact fleet, markers and
    // child diagnostics on success and panic. Ordinary unit runs still clean up.
    let _cleanup = if evidence_root.is_some() {
        let _ = temp.keep();
        let mut parameters = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(root.join("parameters.json"))
            .expect("process soak parameters");
        writeln!(parameters, "{}", serde_json::json!({
            "parent_pid": std::process::id(), "operations": operations,
            "seed": format!("{PROCESS_SOAK_SEED:#018x}"), "child_deadline_seconds": child_timeout.as_secs(),
            "production_authority": false,
        })).expect("retain process soak parameters");
        parameters.sync_all().expect("sync process soak parameters");
        eprintln!("process soak retained evidence: {}", root.display());
        None
    } else {
        Some(temp)
    };
    let fleet_root = root.join("fleet");
    let marker_dir = root.join("markers");
    #[cfg(not(windows))]
    fs::create_dir_all(&fleet_root).expect("process soak fleet root");
    #[cfg(windows)]
    crate::cognitive_test_support::prepare_private_fleet_root(&fleet_root)
        .expect("process soak fleet root");
    fs::create_dir_all(&marker_dir).expect("process soak marker root");
    let executable = env::current_exe().expect("process soak test executable");
    let mut choices = SeededChoices(PROCESS_SOAK_SEED);
    let mut stage_counts = [0_usize; 4];

    for operation_index in 0..operations {
        let operation_started = Instant::now();
        if (operation_index + 1).is_power_of_two() || operation_index + 1 == operations {
            eprintln!(
                "MEMORY_PROCESS_SOAK_PHASE phase=worker_begin index={operation_index} elapsed_ns={}",
                probe_started.elapsed().as_nanos(),
            );
        }
        let choice = choices.next();
        let stage = if operation_index < 4 {
            operation_index as u8
        } else {
            (choice & 0b11) as u8
        };
        stage_counts[stage as usize] += 1;
        let mut worker = ProcessSoakChild::spawn(process_soak_child_command(
            &executable,
            "worker",
            &fleet_root,
            &marker_dir,
            Some(operation_index),
            Some(stage),
            /*expected_state*/ None,
            operations,
        ));
        if stage == 0 {
            let status = worker.wait(child_timeout);
            assert!(
                status.success(),
                "clean process soak worker failed at operation {operation_index}: {status}"
            );
            assert!(
                process_soak_marker_path(&marker_dir, operation_index, "done").is_file(),
                "clean process soak worker omitted done marker at operation {operation_index}"
            );
            if (operation_index + 1).is_power_of_two() || operation_index + 1 == operations {
                eprintln!(
                    "MEMORY_PROCESS_SOAK_PHASE phase=operation_complete completed={} stage={stage} last_operation_ns={} elapsed_ns={}",
                    operation_index + 1,
                    operation_started.elapsed().as_nanos(),
                    probe_started.elapsed().as_nanos(),
                );
            }
            continue;
        }

        let phase = match stage {
            1 => "after-intent",
            2 => "after-commit",
            3 => "after-rehydrate",
            _ => unreachable!(),
        };
        let marker = process_soak_marker_path(&marker_dir, operation_index, phase);
        let marker_contents = worker.wait_for_marker(&marker, child_timeout);
        assert!(
            marker_contents.contains(&format!("phase={phase}")),
            "unexpected process soak marker for operation {operation_index}: {marker_contents}"
        );
        let killed_status = worker.kill_and_wait();
        assert!(
            !killed_status.success(),
            "kill stage unexpectedly exited successfully at operation {operation_index}: {killed_status}"
        );

        let expected_state = if stage == 1 { "pending" } else { "committed" };
        if (operation_index + 1).is_power_of_two() || operation_index + 1 == operations {
            eprintln!(
                "MEMORY_PROCESS_SOAK_PHASE phase=recovery_begin index={operation_index} stage={stage} elapsed_ns={}",
                probe_started.elapsed().as_nanos(),
            );
        }
        let mut recovery = ProcessSoakChild::spawn(process_soak_child_command(
            &executable,
            "recover",
            &fleet_root,
            &marker_dir,
            Some(operation_index),
            Some(stage),
            Some(expected_state),
            operations,
        ));
        let recovery_status = recovery.wait(child_timeout);
        assert!(
            recovery_status.success(),
            "process soak recovery failed at operation {operation_index}: {recovery_status}"
        );
        assert!(
            process_soak_marker_path(&marker_dir, operation_index, "recovered").is_file(),
            "process soak recovery omitted marker at operation {operation_index}"
        );
        if (operation_index + 1).is_power_of_two() || operation_index + 1 == operations {
            eprintln!(
                "MEMORY_PROCESS_SOAK_PHASE phase=operation_complete completed={} stage={stage} last_operation_ns={} elapsed_ns={}",
                operation_index + 1,
                operation_started.elapsed().as_nanos(),
                probe_started.elapsed().as_nanos(),
            );
        }
    }

    if operations >= 4 {
        assert!(stage_counts.iter().all(|count| *count > 0));
    }
    eprintln!(
        "MEMORY_PROCESS_SOAK_PHASE phase=audit_begin operations={operations} elapsed_ns={}",
        probe_started.elapsed().as_nanos(),
    );
    let mut audit = ProcessSoakChild::spawn(process_soak_child_command(
        &executable,
        "audit",
        &fleet_root,
        &marker_dir,
        /*operation_index*/ None,
        /*stage*/ None,
        /*expected_state*/ None,
        operations,
    ));
    let audit_status = audit.wait(child_timeout);
    assert!(
        audit_status.success(),
        "process soak audit failed: {audit_status}"
    );
    eprintln!(
        "MEMORY_PROCESS_SOAK_PHASE phase=audit_end operations={operations} elapsed_ns={}",
        probe_started.elapsed().as_nanos(),
    );
    let audit_receipt =
        fs::read_to_string(marker_dir.join("audit")).expect("read process soak audit marker");
    assert!(audit_receipt.contains(&format!("operations={operations}")));
    assert!(audit_receipt.contains(&format!("events={}", operations * 3)));
    eprintln!(
        "host process soak qualification passed: operations={operations} stages={stage_counts:?}; \
         local-only, no production/host-power-loss claim"
    );
}

#[tokio::test]
async fn read_rehydration_is_pure_until_explicit_rehydrate() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 95);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 35, "fence:35");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:read-only", current_fence)
        .await
        .expect("executor");
    executor
        .append_intent("op:read-only", &checkpoint, &current)
        .await
        .expect("intent");
    let digest = checkpoint_digest(&checkpoint).expect("digest");
    executor
        .commit_checkpoint("op:read-only", &digest)
        .await
        .expect("commit");

    let before = executor.snapshot().await.expect("before snapshot");
    let read = executor
        .read_rehydration("op:read-only", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("read-only plan");
    assert_eq!(read.plan.status, crate::RehydrationStatus::NotStarted);
    assert!(read.witness.is_none());
    assert_eq!(read.checkpoint_sha256, digest);
    let after = executor.snapshot().await.expect("after snapshot");
    assert_eq!(after.entries, before.entries);
    assert_eq!(after.head_sha256, before.head_sha256);

    executor
        .rehydrate("op:read-only", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("explicit rehydrate");
    let complete = executor
        .read_rehydration("op:read-only", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("completed read-only plan");
    assert_eq!(complete.plan.status, crate::RehydrationStatus::Complete);
    assert_eq!(
        complete
            .witness
            .as_ref()
            .expect("witness")
            .checkpoint_sha256,
        digest
    );
    let complete_again = executor
        .read_rehydration("op:read-only", &checkpoint, /*expected_revision*/ 0)
        .await
        .expect("replay read-only plan");
    assert_eq!(complete_again, complete);
}

#[tokio::test]
async fn unknown_outcome_survives_reopen_until_explicit_reconcile() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 92);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 21, "fence:21");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:unknown", current_fence.clone())
        .await
        .expect("executor");
    executor
        .append_intent("op:unknown", &checkpoint, &current)
        .await
        .expect("intent");
    executor
        .mark_indeterminate("op:unknown", "lost-local-ack")
        .await
        .expect("quarantine");
    assert_eq!(
        executor.state("op:unknown").await.expect("state"),
        Some(CompactPersistenceState::Indeterminate)
    );
    store.pool.close().await;
    drop(executor);
    drop(store);

    let reopened_store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("reopen store");
    let reopened = reopened_store
        .open_local_compact_executor("journal:unknown", current_fence)
        .await
        .expect("reopen executor");
    assert!(
        reopened
            .rehydrate("op:unknown", &checkpoint, /*expected_revision*/ 0)
            .await
            .is_err()
    );
    reopened
        .reconcile("op:unknown", CompactReconcileOutcome::Committed)
        .await
        .expect("reconcile");
    assert_eq!(
        reopened.state("op:unknown").await.expect("state"),
        Some(CompactPersistenceState::Committed)
    );
    assert_eq!(
        reopened
            .rehydrate("op:unknown", &checkpoint, /*expected_revision*/ 0)
            .await
            .expect("rehydrate after reconcile")
            .status,
        crate::RehydrationStatus::Complete
    );
}

#[tokio::test]
async fn stale_fence_and_sqlite_tamper_fail_closed() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 93);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let old_fence = fence(/*generation*/ 31, "fence:31");
    let current = snapshot(old_fence.clone());
    let checkpoint = checkpoint(old_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:tamper", old_fence.clone())
        .await
        .expect("executor");
    executor
        .append_intent("op:tamper", &checkpoint, &current)
        .await
        .expect("intent");

    let stale = store
        .open_local_compact_executor("journal:tamper", fence(/*generation*/ 32, "fence:32"))
        .await;
    assert!(matches!(
        stale,
        Err(crate::LocalCompactExecutorError::Corrupt(_))
    ));

    // Test-only tamper: remove the immutable trigger, alter the serialized
    // event, and ensure the executor's digest-chain reopen still rejects it.
    sqlx::query("DROP TRIGGER cognitive_compact_events_no_update")
        .execute(&store.pool)
        .await
        .expect("drop test trigger");
    sqlx::query(
        "UPDATE cognitive_compact_events
         SET event_json = replace(event_json, 'op:tamper', 'op:changed')
         WHERE journal_id = 'journal:tamper'",
    )
    .execute(&store.pool)
    .await
    .expect("tamper event");
    let corrupt = store
        .open_local_compact_executor("journal:tamper", old_fence)
        .await;
    assert!(matches!(
        corrupt,
        Err(crate::LocalCompactExecutorError::Persistence(_))
            | Err(crate::LocalCompactExecutorError::Corrupt(_))
            | Err(crate::LocalCompactExecutorError::Serialization(_))
    ));
}

#[tokio::test]
async fn compact_reopen_rejects_foreign_owner_row_sharing_journal_id() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 97);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 43, "fence:foreign-owner");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:foreign-owner", current_fence.clone())
        .await
        .expect("executor");
    executor
        .append_intent("op:foreign-owner", &checkpoint, &current)
        .await
        .expect("intent");

    // Test-only insertion: the foreign row uses a distinct event digest and
    // a later sequence, so an owner-filtered loader would silently ignore it.
    let event_json: String = sqlx::query_scalar(
        "SELECT event_json FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind("journal:foreign-owner")
    .fetch_one(&store.pool)
    .await
    .expect("event json");
    let previous_sha256: String = sqlx::query_scalar(
        "SELECT previous_sha256 FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind("journal:foreign-owner")
    .fetch_one(&store.pool)
    .await
    .expect("previous digest");
    let foreign_owner = agent_id(/*suffix*/ 98);
    sqlx::query(
        "INSERT INTO cognitive_compact_events (
            journal_id, owner_agent_id, authority_epoch, owner_epoch,
            sequence, generation, fencing_token, event_json,
            previous_sha256, event_sha256, recorded_at_unix_seconds
         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind("journal:foreign-owner")
    .bind(foreign_owner.as_str())
    .bind(i64::from(current_fence.authority_epoch as u32))
    .bind(i64::from(current_fence.owner_epoch as u32))
    .bind(2_i64)
    .bind(i64::try_from(current_fence.generation).expect("generation"))
    .bind(&current_fence.fencing_token)
    .bind(event_json)
    .bind(previous_sha256)
    .bind("f".repeat(64))
    .bind(i64::try_from(unix_seconds()).expect("timestamp"))
    .execute(&store.pool)
    .await
    .expect("foreign compact row");

    let reopened = store
        .open_local_compact_executor("journal:foreign-owner", current_fence)
        .await;
    assert!(matches!(
        reopened,
        Err(crate::LocalCompactExecutorError::Corrupt(message))
            if message.contains("owner")
    ));
    let audit = crate::local_compact_executor::verify_local_compact_events(
        &store.pool,
        store.owner_agent_id(),
    )
    .await;
    assert!(
        matches!(audit, Err(crate::CognitiveStoreError::Corrupt(message)) if message.contains("owner"))
    );
}

#[tokio::test]
async fn compact_reopen_rejects_orphan_bound_lease_head() {
    let (_temp, store, _lease, executor, current_fence, checkpoint) = open_bound_executor(
        /*owner_number*/ 99, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    let current = snapshot(current_fence);
    executor
        .append_intent("op:orphan-bound", &checkpoint, &current)
        .await
        .expect("bound intent");

    // Test-only tamper: preserve the row's shape but point its immutable
    // binding at a lease head that was never granted by this owner/fence.
    sqlx::query("DROP TRIGGER cognitive_compact_events_no_update")
        .execute(&store.pool)
        .await
        .expect("drop test trigger");
    sqlx::query(
        "UPDATE cognitive_compact_events
         SET lease_id = 'lease:does-not-exist'
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind(executor.journal_id())
    .execute(&store.pool)
    .await
    .expect("orphan lease id");

    let audit = crate::local_compact_executor::verify_local_compact_events(
        &store.pool,
        store.owner_agent_id(),
    )
    .await;
    assert!(
        matches!(audit, Err(crate::CognitiveStoreError::Corrupt(message)) if message.contains("historical lease head"))
    );
}

#[tokio::test]
async fn bound_compact_journal_survives_terminal_lease_and_store_reopen() {
    let (temp, store, lease, executor, current_fence, checkpoint) = open_bound_executor(
        /*owner_number*/ 100, /*expiry_offset_seconds*/ 3_600,
    )
    .await;
    let current = snapshot(current_fence);
    executor
        .append_intent("op:terminal-reopen", &checkpoint, &current)
        .await
        .expect("bound intent");
    lease.release().await.expect("explicit terminal release");
    store.pool.close().await;
    drop(executor);
    drop(lease);
    drop(store);

    // The compact event remains valid historical evidence after the host has
    // explicitly terminalized the lease; reopening must not require an
    // active lease or silently discard the bound journal.
    let reopened_store = CognitiveStore::open(&layout(&temp, &agent_id(/*suffix*/ 100)))
        .await
        .expect("reopen store with terminal lease");
    let audit = crate::local_compact_executor::verify_local_compact_events(
        &reopened_store.pool,
        reopened_store.owner_agent_id(),
    )
    .await;
    assert!(audit.is_ok(), "terminal bound compact journal must verify");
}

#[tokio::test]
async fn compact_reopen_binds_authority_and_owner_epochs_and_rejects_legacy_nulls() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 96);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 41, "fence:41");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:fence-epochs", current_fence.clone())
        .await
        .expect("executor");
    executor
        .append_intent("op:fence-epochs", &checkpoint, &current)
        .await
        .expect("intent");

    let stored_authority: i64 = sqlx::query_scalar(
        "SELECT authority_epoch FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind("journal:fence-epochs")
    .fetch_one(&store.pool)
    .await
    .expect("authority epoch");
    let stored_owner: i64 = sqlx::query_scalar(
        "SELECT owner_epoch FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 1",
    )
    .bind("journal:fence-epochs")
    .fetch_one(&store.pool)
    .await
    .expect("owner epoch");
    assert_eq!(stored_authority, 3);
    assert_eq!(stored_owner, 8);

    let authority_changed = store
        .open_local_compact_executor(
            "journal:fence-epochs",
            CompactFence::new(
                /*authority_epoch*/ 4, /*owner_epoch*/ 8, /*generation*/ 41,
                "fence:41",
            )
            .expect("authority-changed fence"),
        )
        .await;
    assert!(matches!(
        authority_changed,
        Err(crate::LocalCompactExecutorError::Corrupt(_))
    ));
    let owner_changed = store
        .open_local_compact_executor(
            "journal:fence-epochs",
            CompactFence::new(
                /*authority_epoch*/ 3, /*owner_epoch*/ 9, /*generation*/ 41,
                "fence:41",
            )
            .expect("owner-changed fence"),
        )
        .await;
    assert!(matches!(
        owner_changed,
        Err(crate::LocalCompactExecutorError::Corrupt(_))
    ));

    // A v1 row migrated through 0006 has NULL epoch columns.  It must not be
    // guessed or silently adopted by a v2 executor.
    sqlx::query("DROP TRIGGER cognitive_compact_events_no_update")
        .execute(&store.pool)
        .await
        .expect("drop test trigger");
    sqlx::query(
        "UPDATE cognitive_compact_events
         SET authority_epoch = NULL
         WHERE journal_id = 'journal:fence-epochs' AND sequence = 1",
    )
    .execute(&store.pool)
    .await
    .expect("null legacy epoch");
    let legacy_null = store
        .open_local_compact_executor("journal:fence-epochs", current_fence)
        .await;
    assert!(matches!(
        legacy_null,
        Err(crate::LocalCompactExecutorError::Corrupt(_))
    ));
}

#[tokio::test]
async fn rehydration_marker_tamper_fails_closed_on_restart() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(/*suffix*/ 94);
    let store = CognitiveStore::open(&layout(&temp, &owner))
        .await
        .expect("store");
    let current_fence = fence(/*generation*/ 33, "fence:33");
    let current = snapshot(current_fence.clone());
    let checkpoint = checkpoint(current_fence.clone());
    let executor = store
        .open_local_compact_executor("journal:rehydration-tamper", current_fence.clone())
        .await
        .expect("executor");
    executor
        .append_intent("op:rehydration-tamper", &checkpoint, &current)
        .await
        .expect("intent");
    let digest = checkpoint_digest(&checkpoint).expect("digest");
    executor
        .commit_checkpoint("op:rehydration-tamper", &digest)
        .await
        .expect("commit");
    executor
        .rehydrate(
            "op:rehydration-tamper",
            &checkpoint,
            /*expected_revision*/ 0,
        )
        .await
        .expect("rehydrate");

    let event_json: String = sqlx::query_scalar(
        "SELECT event_json FROM cognitive_compact_events
         WHERE journal_id = ? AND sequence = 3",
    )
    .bind("journal:rehydration-tamper")
    .fetch_one(&store.pool)
    .await
    .expect("rehydration event");
    let mut event: serde_json::Value = serde_json::from_str(&event_json).expect("event json");
    event["kind"]["expected_revision"] = serde_json::Value::from(1_u64);
    sqlx::query("DROP TRIGGER cognitive_compact_events_no_update")
        .execute(&store.pool)
        .await
        .expect("drop test trigger");
    sqlx::query(
        "UPDATE cognitive_compact_events SET event_json = ?
         WHERE journal_id = ? AND sequence = 3",
    )
    .bind(serde_json::to_string(&event).expect("tampered event json"))
    .bind("journal:rehydration-tamper")
    .execute(&store.pool)
    .await
    .expect("tamper event");

    let corrupt = store
        .open_local_compact_executor("journal:rehydration-tamper", current_fence)
        .await;
    assert!(matches!(
        corrupt,
        Err(crate::LocalCompactExecutorError::Persistence(_))
            | Err(crate::LocalCompactExecutorError::Corrupt(_))
            | Err(crate::LocalCompactExecutorError::Serialization(_))
    ));
}

#[test]
fn local_executor_keeps_production_boundaries_closed() {
    assert_eq!(LOCAL_COMPACT_EXECUTOR_NAMESPACE, "local_development_only");
    const {
        assert!(!LOCAL_COMPACT_EXECUTOR_EXTERNAL_EFFECTS);
        assert!(!LOCAL_COMPACT_EXECUTOR_KG_WRITE_AUTHORITY);
    }
}
