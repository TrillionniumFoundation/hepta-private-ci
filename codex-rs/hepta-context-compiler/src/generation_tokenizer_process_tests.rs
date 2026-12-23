//! Real OS-process checks; fixed shell fixtures never stand in for tokenization.
use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(0);

struct PrivateDirectory(PathBuf);

impl PrivateDirectory {
    fn new() -> Self {
        for _ in 0..64 {
            let serial = NEXT_DIRECTORY.fetch_add(/*val*/ 1, Ordering::Relaxed);
            let path = std::env::temp_dir().join(format!(
                "hepta-generation-process-{}-{serial}",
                std::process::id()
            ));
            match std::fs::DirBuilder::new()
                .mode(/*mode*/ 0o700)
                .create(&path)
            {
                Ok(()) => return Self(path),
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
                Err(error) => panic!("private process fixture directory: {error}"),
            }
        }
        panic!("no new process fixture directory available");
    }

    fn command(&self, program: &str) -> Command {
        let mut command = Command::new("/bin/sh");
        command
            .env_clear()
            .args(["-c", program, "hepta-generation-process-fixture"])
            .arg(self.0.join("leader"))
            .arg(self.0.join("descendant"));
        command
    }

    fn assert_leader_reaped_and_group_absent(&self) {
        let raw: i32 = std::fs::read_to_string(self.0.join("leader"))
            .expect("actual leader PID")
            .parse()
            .expect("positive PID");
        let pid = Pid::from_raw(raw).expect("actual child PID");
        assert_ne!(pid, Pid::INIT);
        assert_eq!(test_kill_process_group(pid), Err(Errno::SRCH));
        assert!(matches!(
            waitid(
                WaitId::Pid(pid),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT
            ),
            Err(Errno::CHILD)
        ));
    }
}

impl Drop for PrivateDirectory {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn generation_process_drains_both_streams_while_writing_full_input() {
    let directory = PrivateDirectory::new();
    let mut command = directory.command("printf '%s' \"$$\" > \"$1\"; printf 'begin'; printf 'diagnostic' >&2; n=0; while IFS= read -r line; do n=$((n+1)); done; printf ':%s' \"$n\"");
    let payload = b"a complete input line\n".repeat(8192);
    let output = bounded_output(
        &mut command,
        &payload,
        /*wall_timeout*/ Duration::from_secs(5),
    )
    .expect("complete bounded operation");
    assert!(output.status.success());
    assert_eq!(output.stdout, b"begin:8192");
    assert_eq!(output.stderr, b"diagnostic");
    directory.assert_leader_reaped_and_group_absent();
}

#[test]
fn generation_process_parent_deadline_kills_and_reaps_a_noncooperating_helper() {
    let directory = PrivateDirectory::new();
    let mut command = directory.command("printf '%s' \"$$\" > \"$1\"; while :; do :; done");
    let started = Instant::now();
    let error = bounded_output(
        &mut command,
        b"unconsumed input",
        /*wall_timeout*/ Duration::from_millis(250),
    )
    .expect_err("parent must stop the helper");
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    assert!(started.elapsed() < Duration::from_secs(5));
    directory.assert_leader_reaped_and_group_absent();
}

#[test]
fn generation_process_enforces_both_stream_caps_before_accumulating_output() {
    for program in [
        "printf '%s' \"$$\" > \"$1\"; while :; do printf '0123456789012345678901234567890123456789'; done",
        "printf '%s' \"$$\" > \"$1\"; while :; do printf '0123456789012345678901234567890123456789' >&2; done",
    ] {
        let directory = PrivateDirectory::new();
        let error = bounded_output(
            &mut directory.command(program),
            b"",
            /*wall_timeout*/ Duration::from_secs(5),
        )
        .expect_err("stream must stop at its bound");
        assert!(error.to_string().contains("stream exceeded its bound"));
        directory.assert_leader_reaped_and_group_absent();
    }
}

#[test]
fn generation_process_keeps_exited_leader_identity_until_descendant_cleanup() {
    let directory = PrivateDirectory::new();
    let mut command = directory.command(
        "printf '%s' \"$$\" > \"$1\"; (while :; do :; done) & printf '%s' \"$!\" > \"$2\"; exit 0",
    );
    let error = bounded_output(
        &mut command,
        b"",
        /*wall_timeout*/ Duration::from_millis(250),
    )
    .expect_err("descendant retains the original pipes");
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    directory.assert_leader_reaped_and_group_absent();
    let descendant =
        std::fs::read_to_string(directory.0.join("descendant")).expect("actual descendant PID");
    assert!(!PathBuf::from("/proc").join(descendant).exists());
}
