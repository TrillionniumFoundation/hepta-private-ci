//! Real private-child transport lifecycle regressions, without a Browser engine.
use std::env;
use std::fs;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use sha2::Digest;
use sha2::Sha256;

use super::BrowserServoProcessConfig;
use super::BrowserServoTransport;
use super::ChildBrowserTransport;

const CHILD_CASE_ENV: &str = "HEPTA_BROWSER_TRANSPORT_REGRESSION_CASE";
const CHILD_COMPLETED_ENV: &str = "HEPTA_BROWSER_TRANSPORT_REGRESSION_COMPLETED";
const CASE_DEADLINE: Duration = Duration::from_secs(/*secs*/ 25);
const READY_DEADLINE: Duration = Duration::from_secs(/*secs*/ 5);
const POLL_INTERVAL: Duration = Duration::from_millis(/*millis*/ 5);
const SERVICE: &[u8] = br#"printf '\000\000\000\001A\000\000\000\001B'
printf ready > "$HEPTA_BROWSER_PROFILE_ROOT/frames-ready"
IFS= read -r hold
"#;
const WORKER: &[u8] = b"unused transport-only fixture\n";

#[derive(Clone, Copy)]
enum ReceiveMode {
    LeaveQueued,
    ReadBoth,
}

// Re-run only this test in an owned harness process. A regression in Drop is
// bounded by the parent, rather than leaving a stuck reader in the test runner.
fn run_isolated(test_name: &str, mode: ReceiveMode) {
    if env::var_os(CHILD_CASE_ENV).as_deref() == Some(std::ffi::OsStr::new(test_name)) {
        let temp = tempfile::tempdir().expect("transport fixture directory");
        let root = temp.path().canonicalize().expect("canonical fixture root");
        let service_path = root.join("service.sh");
        let worker_path = root.join("worker.fixture");
        fs::write(&service_path, SERVICE).expect("write service fixture");
        fs::write(&worker_path, WORKER).expect("write worker fixture");
        let config = BrowserServoProcessConfig {
            node_path: "/bin/sh".into(),
            service_path,
            service_sha256: Sha256::digest(SERVICE).into(),
            worker_path,
            worker_sha256: Sha256::digest(WORKER).into(),
            profile_root: root.clone(),
            journal_path: root.join("unused-journal"),
            bwrap_path: "/bin/sh".into(),
            driver_timeout_ms: 1_000,
        };
        let mut transport = ChildBrowserTransport::spawn(&config).expect("spawn private child");
        let ready = root.join("frames-ready");
        let deadline = Instant::now() + READY_DEADLINE;
        loop {
            match fs::read(&ready) {
                Ok(bytes) if bytes == b"ready" => break,
                Ok(_) => {}
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(error) => panic!("read ready marker: {error}"),
            }
            assert!(
                Instant::now() < deadline,
                "child did not emit its two frames"
            );
            thread::sleep(POLL_INTERVAL);
        }

        // The marker follows both writes in the child. Even if the reader has
        // not yet been scheduled, an unread first frame fills its one-slot
        // queue; the next frame cannot be sent until the receiver disconnects.
        match mode {
            ReceiveMode::LeaveQueued => {}
            ReceiveMode::ReadBoth => {
                assert!(matches!(
                    transport
                        .read_frame()
                        .expect("first private frame")
                        .as_slice(),
                    [0, 0, 0, 1, b'A']
                ));
                assert!(matches!(
                    transport
                        .read_frame()
                        .expect("second private frame")
                        .as_slice(),
                    [0, 0, 0, 1, b'B']
                ));
            }
        }
        drop(transport);
        let completion = env::var_os(CHILD_COMPLETED_ENV).expect("parent completion path");
        fs::write(completion, b"drop-completed").expect("record completed drop");
        return;
    }

    let completion_root = tempfile::tempdir().expect("completion directory");
    let completion = completion_root.path().join("child-completed");
    let mut child = OwnedHarness(
        Command::new(env::current_exe().expect("current test harness"))
            .arg("--exact")
            .arg(test_name)
            .arg("--nocapture")
            .env(CHILD_CASE_ENV, test_name)
            .env(CHILD_COMPLETED_ENV, &completion)
            .stdin(Stdio::null())
            .stdout(Stdio::inherit())
            .stderr(Stdio::inherit())
            .spawn()
            .expect("spawn isolated transport test"),
    );
    let deadline = Instant::now() + CASE_DEADLINE;
    loop {
        if let Some(status) = child.0.try_wait().expect("poll isolated transport test") {
            assert!(status.success(), "isolated transport test failed: {status}");
            assert!(
                fs::read(&completion).expect("child actually ran and completed drop")
                    == b"drop-completed"
            );
            return;
        }
        assert!(
            Instant::now() < deadline,
            "ChildBrowserTransport::drop did not finish within the fixture deadline"
        );
        thread::sleep(POLL_INTERVAL);
    }
}

struct OwnedHarness(Child);

impl Drop for OwnedHarness {
    fn drop(&mut self) {
        // This owns only the isolated test harness. In the deadlock regression
        // the Browser child has already been killed and reaped by production
        // Drop; the parent bounds the remaining blocked join.
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
fn drop_with_unread_child_frames_completes() {
    run_isolated(
        "browser_servo::transport_tests::drop_with_unread_child_frames_completes",
        ReceiveMode::LeaveQueued,
    );
}

#[test]
fn ordinary_child_frames_remain_readable_before_drop() {
    run_isolated(
        "browser_servo::transport_tests::ordinary_child_frames_remain_readable_before_drop",
        ReceiveMode::ReadBoth,
    );
}
