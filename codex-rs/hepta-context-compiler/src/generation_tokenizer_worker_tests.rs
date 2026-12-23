//! Real framed OS-pipe checks. These shell fixtures never count model tokens.
use super::*;
use pretty_assertions::assert_eq;
use rustix::io::Errno;
use rustix::process::Pid;
use rustix::process::WaitId;
use rustix::process::WaitIdOptions;
use rustix::process::test_kill_process_group;
use rustix::process::waitid;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static NEXT_DIRECTORY: AtomicU64 = AtomicU64::new(0);

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        for _ in 0..64 {
            let serial = NEXT_DIRECTORY.fetch_add(/*val*/ 1, Ordering::Relaxed);
            let path = std::env::temp_dir().join(format!(
                "hepta-generation-worker-{}-{serial}",
                std::process::id()
            ));
            match std::fs::DirBuilder::new()
                .mode(/*mode*/ 0o700)
                .create(&path)
            {
                Ok(()) => return Self(path),
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
                Err(error) => panic!("private worker fixture directory: {error}"),
            }
        }
        panic!("no new worker fixture directory available");
    }

    fn command(&self, program: &str) -> Command {
        let mut command = Command::new("/bin/sh");
        let script = format!("printf '%s' \"$$\" > \"$1\"; : > \"$2\"; : > \"$3\"; {program}");
        command
            .env_clear()
            .args(["-c", &script, "hepta-generation-worker-fixture"])
            .arg(self.0.join("leader"))
            .arg(self.0.join("first"))
            .arg(self.0.join("second"));
        command
    }

    fn input(&self, name: &str) -> Vec<u8> {
        std::fs::read(self.0.join(name)).expect("actual complete pipe input")
    }

    fn assert_reaped_and_absent(&self) {
        let raw: i32 = std::fs::read_to_string(self.0.join("leader"))
            .expect("actual worker PID")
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

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn frame(payload: &[u8]) -> Vec<u8> {
    let mut bytes = (payload.len() as u32).to_be_bytes().to_vec();
    bytes.extend_from_slice(payload);
    bytes
}

#[test]
fn generation_worker_preserves_binary_request_frames_and_reuses_original_process() {
    let fixture = Fixture::new();
    let first = b"a\0b\n\"\\";
    let second = "complete UTF-8: 你好\n".as_bytes();
    let script = format!(
        "printf '\\000\\000\\000\\005ready'; /bin/dd bs=1 count={} status=none of=\"$2\"; printf '\\000\\000\\000\\005ack-a'; /bin/dd bs=1 count={} status=none of=\"$3\"; printf '\\000\\000\\000\\005ack-b'; while IFS= read -r line; do :; done",
        first.len() + 4,
        second.len() + 4,
    );
    let (mut worker, observation) =
        Worker::start(&mut fixture.command(&script)).expect("prepared original worker");
    assert_eq!(observation, b"ready");
    let original_expiry = worker
        .assert_ready()
        .expect("ready for the original one-second window");
    assert_eq!(
        worker
            .request(first, Instant::now() + Duration::from_secs(1))
            .expect("first response"),
        b"ack-a"
    );
    assert_eq!(
        worker
            .request(second, Instant::now() + Duration::from_secs(1))
            .expect("second response"),
        b"ack-b"
    );
    assert_eq!(fixture.input("first"), frame(first));
    assert_eq!(fixture.input("second"), frame(second));
    assert_eq!(
        worker.assert_ready().expect("same prepared process"),
        original_expiry
    );
    worker.abort().expect("checked close");
    worker.abort().expect("idempotent already successful close");
    assert!(
        worker
            .request(b"after close", Instant::now() + Duration::from_secs(1))
            .is_err()
    );
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_rechecks_observation_without_renewing_its_lifetime() {
    let fixture = Fixture::new();
    let script = "printf '\\000\\000\\000\\005ready'; /bin/dd bs=1 count=4 status=none of=\"$2\"; printf '\\000\\000\\000\\005ready'; while IFS= read -r line; do :; done";
    let (mut worker, initial) =
        Worker::start(&mut fixture.command(script)).expect("prepared original worker");
    let expiry = worker.assert_ready().expect("initial readiness");
    assert_eq!(
        worker
            .observation(Instant::now() + Duration::from_secs(1))
            .expect("same owner observation"),
        initial
    );
    assert_eq!(fixture.input("first"), u32::MAX.to_be_bytes());
    assert_eq!(worker.assert_ready().expect("rechecked readiness"), expiry);
    worker.abort().expect("checked close");
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_parent_timeout_closes_the_original_process_without_restart() {
    let fixture = Fixture::new();
    let script = "printf '\\000\\000\\000\\005ready'; while IFS= read -r line; do :; done";
    let (mut worker, _) =
        Worker::start(&mut fixture.command(script)).expect("prepared original worker");
    let started = Instant::now();
    let error = worker
        .request(b"no response", Instant::now() + Duration::from_millis(100))
        .expect_err("parent-owned timeout");
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    assert!(started.elapsed() < Duration::from_secs(3));
    assert!(worker.assert_ready().is_err());
    assert!(
        worker
            .request(b"must not restart", Instant::now() + Duration::from_secs(1))
            .is_err()
    );
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_expired_readiness_refuses_without_sending_another_request() {
    let fixture = Fixture::new();
    let script = "printf '\\000\\000\\000\\005ready'; while IFS= read -r line; do :; done";
    let (mut worker, _) =
        Worker::start(&mut fixture.command(script)).expect("prepared original worker");
    // Move this private clock to its already expired boundary; production has
    // no setter and the original 30-second expiry remains fixed.
    worker.deadline = Instant::now();
    assert!(worker.assert_ready().is_err());
    assert!(
        worker
            .observation(Instant::now() + Duration::from_secs(1))
            .is_err()
    );
    assert!(fixture.input("first").is_empty());
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_rejects_invalid_initial_frames_and_checks_each_cleanup() {
    for output in [
        "printf '\\000\\000\\000\\000'",
        "printf '\\000\\000\\100\\000'",
        "printf '\\000\\000\\000\\005ready-extra'",
        "printf 'unexpected diagnostic' >&2",
    ] {
        let fixture = Fixture::new();
        let script = format!("{output}; while IFS= read -r line; do :; done");
        assert!(Worker::start(&mut fixture.command(&script)).is_err());
        fixture.assert_reaped_and_absent();
    }
}

#[test]
fn generation_worker_rejects_a_response_before_consuming_the_complete_payload() {
    let fixture = Fixture::new();
    let script = "printf '\\000\\000\\000\\005ready'; /bin/dd bs=1 count=1 status=none of=\"$2\"; printf '\\000\\000\\000\\005early'; while IFS= read -r line; do :; done";
    let (mut worker, _) =
        Worker::start(&mut fixture.command(script)).expect("prepared original worker");
    let payload = vec![b'x'; 2 * 1024 * 1024];
    let error = worker
        .request(&payload, Instant::now() + Duration::from_secs(1))
        .expect_err("early response is not a count");
    assert!(error.to_string().contains("preceded the complete request"));
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_exited_child_cannot_produce_a_reusable_readiness() {
    let fixture = Fixture::new();
    let script =
        "printf '\\000\\000\\000\\005ready'; /bin/dd bs=1 count=4 status=none of=\"$2\"; exit 0";
    let (mut worker, _) =
        Worker::start(&mut fixture.command(script)).expect("prepared original worker");
    assert!(
        worker
            .observation(Instant::now() + Duration::from_secs(1))
            .is_err()
    );
    assert!(worker.assert_ready().is_err());
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_cancels_cold_preparation_and_checks_cleanup() {
    let fixture = Fixture::new();
    let cancelled = std::sync::Arc::new(AtomicBool::new(false));
    let signal = cancelled.clone();
    let cancel = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(100));
        signal.store(/*val*/ true, Ordering::Release);
    });
    let error = Worker::start_until(
        &mut fixture.command("while IFS= read -r line; do :; done"),
        Instant::now() + Duration::from_secs(5),
        &cancelled,
    )
    .expect_err("cancelled initial observation");
    cancel.join().expect("cancellation owner completed");
    assert_eq!(error.kind(), io::ErrorKind::Interrupted);
    fixture.assert_reaped_and_absent();
}

#[test]
fn generation_worker_refuses_an_expired_or_cancelled_preparation_before_spawn() {
    for (deadline, cancelled) in [
        (Instant::now(), false),
        (Instant::now() + Duration::from_secs(5), true),
    ] {
        let fixture = Fixture::new();
        assert!(
            Worker::start_until(
                &mut fixture.command("exit 0"),
                deadline,
                &AtomicBool::new(cancelled)
            )
            .is_err()
        );
        assert!(!fixture.0.join("leader").exists());
    }
}
