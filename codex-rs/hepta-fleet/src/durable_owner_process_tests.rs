//! Real subprocess fences and process-death recovery. These fixtures kill only
//! their own identity-checked Child; they do not model a host power failure.

use super::index_tests::FixedObserver;
use super::index_tests::ManualClock;
use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::MetadataExt;
use std::os::unix::process::ExitStatusExt;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

const CHILD_ROOT: &str = "HEPTA_FLEET_OWNER_FIXTURE_ROOT";
const CHILD_CASE: &str = "HEPTA_FLEET_OWNER_FIXTURE_CASE";
const HANDSHAKE_LIMIT: Duration = Duration::from_secs(10);

thread_local! {
    static CUT: std::cell::RefCell<Option<(String, PathBuf)>> = const { std::cell::RefCell::new(None) };
}

pub(super) fn pause_at_cut(phase: &str) -> std::io::Result<()> {
    let root = CUT.with(|current| {
        let mut current = current.borrow_mut();
        if current
            .as_ref()
            .is_some_and(|(requested, _)| requested == phase)
        {
            current.take().map(|(_, root)| root)
        } else {
            None
        }
    });
    if let Some(root) = root {
        signal_and_wait(&root)?;
    }
    Ok(())
}

fn signal_and_wait(root: &Path) -> std::io::Result<()> {
    let pending = root.join("fixture-ready.pending");
    std::fs::write(&pending, std::process::id().to_string())?;
    std::fs::rename(pending, root.join("fixture-ready"))?;
    let deadline = Instant::now() + Duration::from_secs(20);
    while !root.join("fixture-release").exists() {
        if Instant::now() >= deadline {
            return Err(std::io::Error::other(
                "fixture parent did not release the owned child",
            ));
        }
        std::thread::sleep(Duration::from_millis(10));
    }
    Ok(())
}

struct FixtureChild(Child);

impl FixtureChild {
    fn start(root: &Path, case: &str) -> Self {
        Self(
            Command::new(std::env::current_exe().expect("current test binary"))
                .args(["--exact", case, "--nocapture"])
                .env(CHILD_ROOT, root)
                .env(CHILD_CASE, case)
                .stdin(Stdio::null())
                .stdout(Stdio::inherit())
                .stderr(Stdio::inherit())
                .spawn()
                .expect("spawn only the requested fixture child"),
        )
    }

    fn wait_ready(&mut self, root: &Path) {
        let deadline = Instant::now() + HANDSHAKE_LIMIT;
        while !root.join("fixture-ready").exists() {
            assert!(
                self.0.try_wait().expect("fixture process state").is_none(),
                "child exited before its actual commit cut"
            );
            assert!(
                Instant::now() < deadline,
                "child did not reach its cut within the handshake bound"
            );
            std::thread::sleep(Duration::from_millis(10));
        }
        let reported = std::fs::read_to_string(root.join("fixture-ready"))
            .expect("child readiness")
            .parse::<u32>()
            .expect("child identity");
        assert_eq!(reported, self.0.id());
        assert_ne!(reported, std::process::id());
    }

    fn wait_exit(&mut self) -> std::process::ExitStatus {
        let deadline = Instant::now() + HANDSHAKE_LIMIT;
        loop {
            if let Some(status) = self.0.try_wait().expect("fixture terminal state") {
                return status;
            }
            assert!(Instant::now() < deadline, "fixture child did not exit");
            std::thread::sleep(Duration::from_millis(10));
        }
    }
}

impl Drop for FixtureChild {
    fn drop(&mut self) {
        if matches!(self.0.try_wait(), Ok(None)) {
            let _ = self.0.kill();
            let deadline = Instant::now() + Duration::from_secs(2);
            while Instant::now() < deadline && matches!(self.0.try_wait(), Ok(None)) {
                std::thread::sleep(Duration::from_millis(10));
            }
        }
    }
}

fn child_root(case: &str) -> Option<PathBuf> {
    let root = std::env::var_os(CHILD_ROOT)?;
    assert_eq!(
        std::env::var(CHILD_CASE).expect("explicit fixture selector"),
        case
    );
    Some(PathBuf::from(root))
}

#[test]
fn owner_lock_excludes_an_independent_process() {
    const CASE: &str = "durable_owner::process_tests::owner_lock_excludes_an_independent_process";
    if let Some(root) = child_root(CASE) {
        let mut owner =
            DurableFleetOwner::open_supervisor_state_root(&root, Arc::new(ManualClock::new(2_000)))
                .expect("child opens existing store");
        let _guard = owner
            .lock_and_recover()
            .expect("child owns complete transaction");
        signal_and_wait(&root).expect("parent releases child");
        return;
    }
    let directory = tempfile::tempdir().expect("private root");
    let root = directory.path().canonicalize().expect("canonical root");
    let mut owner =
        DurableFleetOwner::create_supervisor_state_root(&root, Arc::new(ManualClock::new(2_000)))
            .expect("initialize fixture");
    let before = serde_json::to_value(owner.state()).expect("complete state");
    let mut child = FixtureChild::start(&root, CASE);
    child.wait_ready(&root);
    for _ in 0..2 {
        assert!(matches!(
            owner.try_lock_and_recover(),
            Err(DurableFleetError::OwnerBusy)
        ));
    }
    assert_eq!(
        serde_json::to_value(owner.state()).expect("unchanged state"),
        before
    );
    std::fs::write(root.join("fixture-release"), b"release").expect("release only fixture owner");
    assert!(child.wait_exit().success());
    let guard = owner
        .try_lock_and_recover()
        .expect("released cross-process owner");
    assert_eq!(
        serde_json::to_value(owner.state()).expect("same state after release"),
        before
    );
    drop(guard);
}

fn killed_commit_case(case: &str, cut: &str) {
    if let Some(root) = child_root(case) {
        let clock = Arc::new(ManualClock::new(2_000));
        let mut owner = DurableFleetOwner::open_supervisor_state_root(&root, clock.clone())
            .expect("child opens provisioned store");
        let authority_root =
            tempfile::tempdir_in(&root).expect("child authority fixture within parent-owned root");
        let grant = index_tests::grant();
        let port = index_tests::authority_port(&authority_root, clock, &grant);
        CUT.with(|requested| *requested.borrow_mut() = Some((cut.to_owned(), root)));
        let _ = owner.issue_with_authority("process-cut-issue", &port, "fleet-issue-one", 1, grant);
        panic!("parent must kill its child at the requested commit cut");
    }
    let directory = tempfile::tempdir().expect("private fixture root");
    let root = index_tests::state_root(&directory);
    let clock = Arc::new(ManualClock::new(2_000));
    let mut owner = DurableFleetOwner::create_supervisor_state_root(&root, clock.clone())
        .expect("initialize fixture");
    owner
        .refresh_capacity("initial-capacity", &FixedObserver)
        .expect("durable capacity");
    let previous_head = std::fs::read(root.join(CORE_STATE_DIRECTORY).join("head-v2.json"))
        .expect("previous sealed head");
    drop(owner);

    let mut child = FixtureChild::start(&root, case);
    child.wait_ready(&root);
    let generation_path = root
        .join(CORE_STATE_DIRECTORY)
        .join("generation-00000000000000000002.json");
    let pending: DurableFleetStateV1 = serde_json::from_slice(
        &std::fs::read(&generation_path).expect("actually published child generation"),
    )
    .expect("child state encoding");
    assert_eq!(pending.generation, 2);
    assert_eq!(
        pending.fleet_grants.active_grants.get("allocation-one"),
        Some(&index_tests::grant())
    );
    assert_eq!(
        std::fs::read(root.join(CORE_STATE_DIRECTORY).join("head-v2.json"))
            .expect("unadvanced head at cut"),
        previous_head
    );
    assert!(!index_path(&root.join(OPERATION_INDEX_DIRECTORY), "process-cut-issue").exists());
    assert_eq!(
        index_path(&root.join(ALLOCATION_INDEX_DIRECTORY), "allocation-one").exists(),
        cut == "allocation_index"
    );
    if cut == "state_link" {
        assert_eq!(
            std::fs::metadata(&generation_path)
                .expect("publication inode")
                .nlink(),
            2
        );
    }

    child
        .0
        .kill()
        .expect("kill only identity-checked fixture child");
    assert_eq!(child.wait_exit().signal(), Some(9));
    let expected = operation_index_entry(
        pending
            .fleet_operation_receipts
            .back()
            .expect("original receipt")
            .clone(),
        pending.content_sha256.clone(),
    )
    .expect("original exact index");
    let original_receipt =
        issue_from_index(expected.clone()).expect("original complete issue receipt");
    let mut recovered = DurableFleetOwner::open_supervisor_state_root(&root, clock.clone())
        .expect("recover generation, both indexes and head after actual process death");
    assert_eq!(
        serde_json::to_value(recovered.state()).expect("recovered whole state"),
        serde_json::to_value(&pending).expect("original whole state")
    );
    assert_eq!(
        recovered
            .read_operation_index("process-cut-issue")
            .expect("operation index"),
        Some(expected)
    );
    assert_eq!(
        std::fs::metadata(&generation_path)
            .expect("recovered publication inode")
            .nlink(),
        1
    );
    let head: serde_json::Value = serde_json::from_slice(
        &std::fs::read(root.join(CORE_STATE_DIRECTORY).join("head-v2.json"))
            .expect("recovered durable head"),
    )
    .expect("head encoding");
    assert_eq!(head["generation"], 2);
    assert_eq!(head["state_sha256"], pending.content_sha256);
    let grant = index_tests::grant();
    let authority = index_tests::authority_port(&directory, clock.clone(), &grant);
    for sequence in 0..20 {
        clock.set(2_100 + sequence);
        recovered
            .reconcile_expired(&format!("after-kill-{sequence}"))
            .expect("later durable generation");
    }
    assert!(!generation_path.exists());
    let replay = recovered
        .issue_with_authority(
            "process-cut-issue",
            &authority,
            "fleet-issue-one",
            1,
            grant.clone(),
        )
        .expect("original receipt survives pruning");
    assert_eq!(replay, original_receipt);
    assert_eq!(recovered.state().generation, 22);
    assert!(matches!(
        recovered.issue_with_authority(
            "new-operation-same-allocation",
            &authority,
            "fleet-issue-one",
            1,
            grant
        ),
        Err(DurableFleetError::OperationConflict(_))
    ));
}

#[test]
fn killed_state_publisher_recovers_the_same_receipt_after_pruning() {
    killed_commit_case(
        "durable_owner::process_tests::killed_state_publisher_recovers_the_same_receipt_after_pruning",
        "state_link",
    );
}

#[test]
fn killed_allocation_index_publisher_recovers_the_same_receipt_after_pruning() {
    killed_commit_case(
        "durable_owner::process_tests::killed_allocation_index_publisher_recovers_the_same_receipt_after_pruning",
        "allocation_index",
    );
}
