use super::run_git_command_with_timeout;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::process::Command;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

const FIXTURE_MODE: &str = "CODEX_MARKETPLACE_OUTPUT_FIXTURE_MODE";
const FIXTURE_DIR: &str = "CODEX_MARKETPLACE_OUTPUT_FIXTURE_DIR";
const FIXTURE_TEST: &str = "marketplace_upgrade::git::output_tests::git_output_fixture";
const STREAM_BYTES: usize = 1024 * 1024;

fn fixture_command(mode: &str) -> Command {
    let mut command = Command::new(std::env::current_exe().expect("locate test binary"));
    command
        .args(["--exact", FIXTURE_TEST, "--nocapture"])
        .env(FIXTURE_MODE, mode);
    command
}

#[test]
fn git_output_fixture() {
    let Ok(mode) = std::env::var(FIXTURE_MODE) else {
        return;
    };
    match mode.as_str() {
        "both-streams" => {
            for _ in 0..(STREAM_BYTES / 4096) {
                std::io::stdout()
                    .write_all(&[0xab; 4096])
                    .expect("write fixture stdout");
                std::io::stderr()
                    .write_all(&[0xcd; 4096])
                    .expect("write fixture stderr");
            }
        }
        "deadline" => {
            std::io::stderr()
                .write_all(b"marketplace timeout diagnostic\n")
                .expect("write fixture diagnostic");
            std::thread::sleep(Duration::from_secs(/*secs*/ 30));
        }
        "overflow" => {
            std::io::stdout()
                .write_all(&vec![0xab; 17 * 1024 * 1024])
                .expect("write oversized fixture stdout");
        }
        "failure" => {
            std::io::stderr()
                .write_all(b"marketplace fixture failed\n")
                .expect("write fixture error");
            std::process::exit(/*code*/ 23);
        }
        "pipe-owner" | "pipe-holder" => {
            let directory = std::path::PathBuf::from(
                std::env::var_os(FIXTURE_DIR).expect("locate pipe fixture directory"),
            );
            if mode == "pipe-owner" {
                #[expect(
                    clippy::zombie_processes,
                    reason = "this fixture parent must exit before its descendant; the test releases the descendant"
                )]
                let _child = fixture_command("pipe-holder")
                    .spawn()
                    .expect("spawn descendant with inherited output");
                let start = Instant::now();
                while !directory.join("ready").exists() {
                    assert!(start.elapsed() < Duration::from_secs(/*secs*/ 5));
                    std::thread::sleep(Duration::from_millis(/*millis*/ 10));
                }
            } else {
                std::fs::write(directory.join("ready"), []).expect("publish descendant readiness");
                let start = Instant::now();
                while !directory.join("release").exists() {
                    assert!(start.elapsed() < Duration::from_secs(/*secs*/ 10));
                    std::thread::sleep(Duration::from_millis(/*millis*/ 10));
                }
                std::fs::write(directory.join("released"), []).expect("publish descendant release");
            }
        }
        _ => panic!("unknown marketplace output fixture"),
    }
}

#[test]
fn marketplace_git_collects_both_streams_beyond_pipe_capacity() {
    let output = run_git_command_with_timeout(
        &mut fixture_command("both-streams"),
        "marketplace output fixture",
        Duration::from_secs(/*secs*/ 5),
    )
    .expect("large finite output must not turn into a timeout");
    assert!(output.status.success());
    assert_eq!(
        (
            output.stdout.iter().filter(|byte| **byte == 0xab).count(),
            output.stderr.iter().filter(|byte| **byte == 0xcd).count(),
        ),
        (STREAM_BYTES, STREAM_BYTES),
    );
}

#[test]
fn marketplace_git_timeout_keeps_its_stderr_diagnostic() {
    let error = run_git_command_with_timeout(
        &mut fixture_command("deadline"),
        "marketplace deadline fixture",
        Duration::from_secs(/*secs*/ 1),
    )
    .expect_err("the original command deadline must remain enforced");
    assert_eq!(
        error,
        "marketplace deadline fixture timed out after 1s: marketplace timeout diagnostic",
    );
}

#[test]
fn marketplace_git_preserves_failure_status_and_stderr() {
    let output = run_git_command_with_timeout(
        &mut fixture_command("failure"),
        "marketplace failure fixture",
        Duration::from_secs(/*secs*/ 5),
    )
    .expect("a command failure still returns its actual output");
    assert_eq!(
        (output.status.code(), output.stderr),
        (Some(23), b"marketplace fixture failed\n".to_vec()),
    );
}

#[test]
fn marketplace_git_rejects_oversized_output_without_truncated_success() {
    let error = run_git_command_with_timeout(
        &mut fixture_command("overflow"),
        "marketplace overflow fixture",
        Duration::from_secs(/*secs*/ 5),
    )
    .expect_err("oversized output cannot produce a successful truncated result");
    assert_eq!(
        error,
        "marketplace overflow fixture output exceeded 16777216 bytes per stream",
    );
}

#[test]
fn marketplace_git_exit_does_not_wait_for_descendant_output_eof() {
    let directory = tempfile::tempdir().expect("create output fixture directory");
    let release = directory.path().join("release");
    let watchdog_used = Arc::new(AtomicBool::new(/*v*/ false));
    let watchdog_flag = Arc::clone(&watchdog_used);
    let watchdog_release = release.clone();
    let watchdog = std::thread::spawn(move || {
        let start = Instant::now();
        while !watchdog_release.exists() {
            if start.elapsed() >= Duration::from_secs(/*secs*/ 3) {
                watchdog_flag.store(/*val*/ true, Ordering::Release);
                std::fs::write(watchdog_release, []).expect("release pipe holder after deadline");
                break;
            }
            std::thread::sleep(Duration::from_millis(/*millis*/ 10));
        }
    });
    let result = run_git_command_with_timeout(
        fixture_command("pipe-owner").env(FIXTURE_DIR, directory.path()),
        "marketplace inherited output fixture",
        Duration::from_secs(/*secs*/ 1),
    );
    std::fs::write(release, []).expect("release owned fixture descendant");
    watchdog.join().expect("join output fixture watchdog");
    let start = Instant::now();
    while !directory.path().join("released").exists() {
        assert!(start.elapsed() < Duration::from_secs(/*secs*/ 5));
        std::thread::sleep(Duration::from_millis(/*millis*/ 10));
    }
    assert!(
        result
            .expect("the command exited successfully")
            .status
            .success()
    );
    assert!(!watchdog_used.load(Ordering::Acquire));
}
