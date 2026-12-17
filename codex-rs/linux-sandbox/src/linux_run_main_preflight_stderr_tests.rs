use super::exit_with_wait_status;
use super::run_bwrap_in_child_capture_stderr;
use crate::bwrap::BwrapArgs;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::CommandExt;
use std::os::unix::process::ExitStatusExt;
use std::process::Command;

const WORKER_ENV: &str = "CODEX_BWRAP_PREFLIGHT_STDERR_TEST_WORKER";
const MARKER: &str = "codex-preflight-captured-stderr\n";
const WORKER_COMPLETED: &str = "codex-preflight-capture-worker-completed";

#[test]
fn preserves_captured_stderr_and_sigabrt() {
    assert_preflight_capture(
        "preserves_captured_stderr_and_sigabrt",
        "kill -ABRT \"$$\"\nexit 99",
        Some(libc::SIGABRT),
    );
}

#[test]
fn preserves_captured_stderr_and_sigterm() {
    assert_preflight_capture(
        "preserves_captured_stderr_and_sigterm",
        "kill -TERM \"$$\"\nexit 99",
        Some(libc::SIGTERM),
    );
}

#[test]
fn propagates_sigabrt_from_blocked_worker_thread() {
    let test_id =
        "linux_run_main::preflight_stderr_tests::propagates_sigabrt_from_blocked_worker_thread";
    if std::env::var(WORKER_ENV).ok().as_deref() == Some(test_id) {
        // Exercise the exit helper on a worker while every thread inherited the
        // blocked signal. A process-directed kill followed by exit(134) cannot
        // pass this test: the kernel must report actual SIGABRT termination.
        std::thread::spawn(|| exit_with_wait_status(libc::SIGABRT))
            .join()
            .expect("signal propagation must terminate the process");
        panic!("signal propagation unexpectedly returned");
    }

    let mut command = Command::new(std::env::current_exe().expect("locate test executable"));
    command
        .args(["--exact", test_id, "--nocapture", "--test-threads=1"])
        .env(WORKER_ENV, test_id);
    // SAFETY: this pre-exec callback uses only async-signal-safe libc functions
    // and modifies only the disposable child, before it starts any test threads.
    unsafe {
        command.pre_exec(|| {
            let core_limit = libc::rlimit {
                rlim_cur: 0,
                rlim_max: 0,
            };
            if libc::setrlimit(libc::RLIMIT_CORE, &core_limit) != 0 {
                return Err(std::io::Error::last_os_error());
            }
            let mut signal_set = std::mem::zeroed();
            libc::sigemptyset(&mut signal_set);
            libc::sigaddset(&mut signal_set, libc::SIGABRT);
            if libc::sigprocmask(libc::SIG_BLOCK, &signal_set, std::ptr::null_mut()) != 0 {
                return Err(std::io::Error::last_os_error());
            }
            Ok(())
        });
    }
    let output = command.output().expect("run blocked-signal worker");
    assert_eq!(
        output.status.signal(),
        Some(libc::SIGABRT),
        "status: {}; stderr: {}",
        output.status,
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn zero_exit_returns_captured_stderr_without_printing() {
    assert_preflight_capture(
        "zero_exit_returns_captured_stderr_without_printing",
        "exit 0",
        /*expected_signal*/ None,
    );
}

#[test]
fn nonzero_exit_returns_captured_stderr_without_printing() {
    assert_preflight_capture(
        "nonzero_exit_returns_captured_stderr_without_printing",
        "exit 23",
        /*expected_signal*/ None,
    );
}

fn assert_preflight_capture(test_name: &str, action: &str, expected_signal: Option<i32>) {
    let test_id = format!("linux_run_main::preflight_stderr_tests::{test_name}");
    if std::env::var(WORKER_ENV).ok().as_deref() == Some(test_id.as_str()) {
        run_preflight_capture_worker();
    }

    let fixture = tempfile::tempdir().expect("create preflight fixture");
    let fake_bwrap = fixture.path().join("bwrap");
    std::fs::write(
        &fake_bwrap,
        format!(
            "#!/bin/sh\n\
             if [ \"$1\" = \"--help\" ]; then\n\
               printf '%s\\n' '--as-pid-1 --perms --argv0 --ro-bind-fd'\n\
               exit 0\n\
             fi\n\
             printf '%s\\n' 'codex-preflight-captured-stderr' >&2\n\
             {action}\n"
        ),
    )
    .expect("write controlled preflight executable");
    std::fs::set_permissions(&fake_bwrap, std::fs::Permissions::from_mode(0o755))
        .expect("make controlled preflight executable");

    // Re-exec only this test so launcher/registry OnceLocks and signal handlers are fresh.
    // The production preflight still performs its real pipe/fork/wait/cleanup sequence.
    let output = Command::new(std::env::current_exe().expect("locate test executable"))
        .args(["--exact", &test_id, "--nocapture", "--test-threads=1"])
        .env(WORKER_ENV, &test_id)
        .env("PATH", fixture.path())
        .env("TMPDIR", fixture.path())
        // System-bwrap lookup rejects executables under a non-root working directory.
        .current_dir("/")
        .output()
        .expect("run isolated preflight supervisor");

    assert_eq!(
        output.status.signal(),
        expected_signal,
        "status: {}; stderr: {}",
        output.status,
        String::from_utf8_lossy(&output.stderr)
    );
    if expected_signal.is_some() {
        assert_eq!(output.stderr, MARKER.as_bytes());
    } else {
        assert!(output.status.success(), "worker status: {}", output.status);
        assert_eq!(
            String::from_utf8_lossy(&output.stdout)
                .matches(WORKER_COMPLETED)
                .count(),
            1,
            "worker completion marker missing or duplicated: {}",
            String::from_utf8_lossy(&output.stdout)
        );
        assert!(
            output.stderr.is_empty(),
            "normal preflight printed captured stderr: {}",
            String::from_utf8_lossy(&output.stderr)
        );
    }
}

fn run_preflight_capture_worker() -> ! {
    let core_limit = libc::rlimit {
        rlim_cur: 0,
        rlim_max: 0,
    };
    // SAFETY: the limit points to a valid value; only this disposable test process
    // and its child are affected. SIGABRT still terminates them with SIGABRT.
    assert_eq!(
        unsafe { libc::setrlimit(libc::RLIMIT_CORE, &core_limit) },
        0,
        "disable core files for deliberate signal fixtures"
    );
    let captured = run_bwrap_in_child_capture_stderr(BwrapArgs {
        args: vec![
            "bwrap".to_string(),
            "--".to_string(),
            "/bin/true".to_string(),
        ],
        preserved_files: Vec::new(),
        synthetic_mount_targets: Vec::new(),
        protected_create_targets: Vec::new(),
    });
    // Both normal zero and nonzero exits already return their captured text. The
    // supervisor must not print it; the outer test checks that stderr stays empty.
    assert_eq!(captured, MARKER);
    println!("{WORKER_COMPLETED}");
    std::io::stdout()
        .flush()
        .expect("flush worker completion marker");
    std::process::exit(0);
}
