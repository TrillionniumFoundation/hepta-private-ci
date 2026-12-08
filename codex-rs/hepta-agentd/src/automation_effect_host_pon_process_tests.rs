//! Real local pipe exchanges; native executable authorization is tested separately.
use super::Outcome;
use super::run;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;

fn shell(script: &str) -> Command {
    let mut command = Command::new("/bin/sh");
    command.arg("-c").arg(script);
    command
}

#[tokio::test]
async fn pon_expired_deadline_prevents_child_entry() {
    let directory = tempfile::tempdir().expect("temporary marker directory");
    let marker = directory.path().join("entered");
    let mut command = shell("printf entered > \"$1\"");
    command.arg("pon-test").arg(&marker);
    let outcome = run(command, b"packet", Instant::now(), 65_536).await;
    assert!(matches!(outcome, Outcome::BeforeStart));
    assert!(!marker.exists());
}

#[tokio::test]
async fn pon_blocked_stdin_uses_the_original_operation_deadline() {
    let started = Instant::now();
    let outcome = run(
        shell("exec sleep 5"),
        &vec![1; 1024 * 1024],
        started + Duration::from_millis(150),
        65_536,
    )
    .await;
    assert!(matches!(outcome, Outcome::Unknown));
    assert!(started.elapsed() < Duration::from_secs(2));
}

#[tokio::test]
async fn pon_stderr_overrun_cannot_be_hidden_by_success_stdout() {
    let outcome = run(
        shell("cat >/dev/null; head -c 65537 /dev/zero >&2; printf '{\"ok\":true}'"),
        b"packet",
        Instant::now() + Duration::from_secs(2),
        65_536,
    )
    .await;
    assert!(matches!(outcome, Outcome::Unknown));
}

#[tokio::test]
async fn pon_success_drains_both_pipes_and_observes_stdin_eof() {
    let outcome = run(
        shell("cat >/dev/null; printf diagnostic >&2; printf '{\"ok\":true}'"),
        &vec![2; 1024 * 1024],
        Instant::now() + Duration::from_secs(2),
        65_536,
    )
    .await;
    match outcome {
        Outcome::Complete(bytes) => assert_eq!(bytes, br#"{"ok":true}"#),
        Outcome::BeforeStart | Outcome::Unknown => panic!("complete child output was lost"),
    }
}

#[tokio::test]
async fn pon_stdout_overrun_and_nonzero_exit_remain_unknown() {
    for script in [
        "cat >/dev/null; head -c 65537 /dev/zero",
        "cat >/dev/null; printf '{\"ok\":true}'; exit 7",
    ] {
        let outcome = run(
            shell(script),
            b"packet",
            Instant::now() + Duration::from_secs(2),
            65_536,
        )
        .await;
        assert!(matches!(outcome, Outcome::Unknown));
    }
}

#[tokio::test]
async fn pon_descendant_held_pipe_cannot_extend_the_exchange_deadline() {
    let started = Instant::now();
    let outcome = run(
        shell("sleep 5 & printf '{\"ok\":true}'"),
        b"",
        started + Duration::from_millis(150),
        65_536,
    )
    .await;
    assert!(matches!(outcome, Outcome::Unknown));
    assert!(started.elapsed() < Duration::from_secs(2));
}
