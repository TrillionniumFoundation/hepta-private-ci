//! Run the opt-in process policy in the current native test executable.
//! The parent never enables process exit and always reaps its bounded children.

use super::*;
use pretty_assertions::assert_eq;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;

const CHILD_MODE: &str = "HEPTA_INTELLIGENCE_HARD_TIMEOUT_TEST_CHILD";

struct TestChild(Child);

impl Drop for TestChild {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
fn explicit_hard_timeout_terminates_a_real_child_process() {
    if let Some(mode) = std::env::var_os(CHILD_MODE) {
        let completing = match mode.to_str() {
            Some("exit") => false,
            Some("completion") => true,
            _ => panic!("unexpected hard-timeout child mode"),
        };
        let directory = authority_test_directory().expect("authority directory");
        let grace = if completing {
            Duration::from_secs(2)
        } else {
            Duration::from_millis(250)
        };
        let runner = fixture_runner(
            directory.path().join("authority.json"),
            authority_verifier(),
        )
        .expect("runner")
        .with_hard_timeout_process_exit(grace)
        .expect("explicit host policy");
        let runtime = tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .expect("child runtime");
        runtime.block_on(async {
            let (release, finish) = std::sync::mpsc::sync_channel::<()>(1);
            let worker = runner
                .spawn_owner_work_until(
                    Instant::now() + Duration::from_millis(50),
                    move || {
                        finish
                            .recv_timeout(Duration::from_secs(10))
                            .expect("completion child releases worker");
                    },
                )
                .expect("supervised worker");
            // Losing the requester must not disarm the real worker's policy.
            drop(worker);
            if completing {
                timeout(Duration::from_secs(1), async {
                    while runner.worker_telemetry().timed_out_active_workers == 0 {
                        tokio::time::sleep(Duration::from_millis(1)).await;
                    }
                })
                .await
                .expect("soft timeout observed");
                release.send(()).expect("release within grace");
                timeout(Duration::from_secs(1), async {
                    while runner.worker_telemetry().active_workers != 0
                        || runner.worker_slots.available_permits()
                            != MAX_CANONICAL_OWNER_WORKERS
                    {
                        tokio::time::sleep(Duration::from_millis(1)).await;
                    }
                })
                .await
                .expect("completion joins observer before releasing capacity");
                tokio::time::sleep(grace + Duration::from_millis(100)).await;
                let snapshot = runner.worker_telemetry();
                assert_eq!(snapshot.hard_timeout_trips, 0);
                assert_eq!(snapshot.request_timeouts, 1);
                assert_eq!(snapshot.late_worker_completions, 1);
            } else {
                // Keep both channel endpoints and the worker alive until exit 70.
                tokio::time::sleep(Duration::from_secs(10)).await;
                drop(release);
                panic!("explicit hard deadline did not terminate the child");
            }
        });
        return;
    }

    // This is the already-running libtest executable, not a separately located
    // workspace binary. Its exact test identity works under Cargo and Bazel.
    let (_, module) = module_path!().split_once("::").expect("test module");
    let test_name =
        format!("{module}::explicit_hard_timeout_terminates_a_real_child_process");
    for (mode, expected) in [("exit", 70), ("completion", 0)] {
        let mut child = TestChild(
            Command::new(std::env::current_exe().expect("native test executable"))
                .args(["--exact", &test_name, "--nocapture"])
                .env(CHILD_MODE, mode)
                .stdin(Stdio::null())
                .spawn()
                .expect("start exact native child"),
        );
        let deadline = Instant::now() + Duration::from_secs(15);
        let status = loop {
            if let Some(status) = child.0.try_wait().expect("child status") {
                break status;
            }
            assert!(Instant::now() < deadline, "native {mode} child timed out");
            std::thread::sleep(Duration::from_millis(5));
        };
        assert_eq!(status.code(), Some(expected), "native {mode} child");
    }
}

#[test]
fn host_hard_timeout_policy_rejects_unbounded_grace() {
    for grace in [Duration::ZERO, Duration::from_secs(301)] {
        let directory = authority_test_directory().expect("authority directory");
        let runner = fixture_runner(
            directory.path().join("authority.json"),
            authority_verifier(),
        )
        .expect("runner");
        assert!(matches!(
            runner.with_hard_timeout_process_exit(grace),
            Err(AgentdIntelligenceProductError::InvalidWorkerPolicy)
        ));
    }
}
