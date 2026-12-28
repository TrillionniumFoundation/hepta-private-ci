use super::*;
use std::assert_eq;

fn budget() -> Instant {
    Instant::now() + Duration::from_secs(2)
}

#[test]
fn duplex_io_returns_all_original_bytes_without_pipe_deadlock() {
    let packet = vec![0x35; 65_536];
    let output = run(
        Command::new("/bin/cat"),
        &packet,
        budget(),
        &AtomicBool::new(false),
    )
    .expect("bounded duplex native fixture");
    assert!(output.success);
    assert_eq!(output.stdout, packet);
}

#[test]
fn blocked_stdin_is_inside_the_same_absolute_deadline() {
    let mut command = Command::new("/bin/sleep");
    command.arg("10");
    let start = Instant::now();
    let error = run(
        command,
        &vec![1; 65_536],
        start + Duration::from_millis(100),
        &AtomicBool::new(false),
    )
    .err()
    .expect("blocked stdin must expire");
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    assert!(start.elapsed() < Duration::from_secs(2));
}

#[test]
fn exit_without_closing_descendant_pipes_kills_the_original_group() {
    let temporary = tempfile::tempdir().expect("fixture directory");
    let pidfile = temporary.path().join("descendant.pid");
    let mut command = Command::new("/bin/sh");
    command.args([
        "-c",
        "sleep 10 & printf '%s' \"$!\" > \"$1\"; exit 0",
        "native-fixture",
    ]);
    command.arg(&pidfile);
    let start = Instant::now();
    assert!(
        run(
            command,
            &[],
            start + Duration::from_millis(150),
            &AtomicBool::new(false)
        )
        .is_err()
    );
    let pid = std::fs::read_to_string(&pidfile).expect("fixture child pid");
    let stat = std::path::PathBuf::from(format!("/proc/{pid}/stat"));
    // A reparented zombie is already dead; the init process owns its reaping.
    // A running/sleeping descendant would demonstrate a leaked process group.
    for _ in 0..50 {
        match std::fs::read_to_string(&stat) {
            Ok(value) if value.split_whitespace().nth(2) == Some("Z") => return,
            Err(error) if error.kind() == io::ErrorKind::NotFound => return,
            Ok(_) => thread::sleep(Duration::from_millis(10)),
            Err(error) => panic!("read descendant status: {error}"),
        }
    }
    panic!("native fixture descendant survived the group deadline");
}

#[test]
fn combined_output_is_bounded_even_when_child_keeps_writing() {
    let mut command = Command::new("/bin/sh");
    command.args([
        "-c",
        "while :; do printf '0123456789abcdefghijklmnopqrstuvwxyz'; done",
    ]);
    let error = run(command, &[], budget(), &AtomicBool::new(false))
        .err()
        .expect("output bound");
    assert!(error.to_string().contains("combined output bound"));
}

#[test]
fn expired_queue_budget_and_cancellation_never_spawn_a_new_process() {
    let temporary = tempfile::tempdir().expect("fixture directory");
    let marker = temporary.path().join("spawned");
    for (deadline, cancelled) in [(Instant::now(), false), (budget(), true)] {
        let mut command = Command::new("/bin/touch");
        command.arg(&marker);
        assert!(run(command, &[], deadline, &AtomicBool::new(cancelled)).is_err());
        assert!(!marker.exists());
    }
}

#[test]
fn cancellation_interrupts_blocked_io_and_reaps_child() {
    let flag = Arc::new(AtomicBool::new(false));
    let signal = Arc::clone(&flag);
    let cancel = thread::spawn(move || {
        thread::sleep(Duration::from_millis(50));
        signal.store(true, Ordering::Release);
    });
    let mut command = Command::new("/bin/sleep");
    command.arg("10");
    let start = Instant::now();
    assert!(run(command, &vec![1; 65_536], budget(), &flag).is_err());
    cancel.join().expect("cancel worker");
    assert!(start.elapsed() < Duration::from_secs(2));
}
