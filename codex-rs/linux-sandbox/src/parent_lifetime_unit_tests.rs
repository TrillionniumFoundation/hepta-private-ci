use super::*;
use pretty_assertions::assert_eq;

#[test]
fn parent_stat_accepts_live_states_and_unusual_comm() {
    for state in [b'R', b'S', b'D', b'T', b't', b'W', b'P', b'I'] {
        let mut stat = b"123 (a (task) name) ".to_vec();
        stat.extend([state, b' ', b'1', b' ', b'2', b'\n']);
        verify_parent_stat(&stat, 123).expect("live parent with parentheses and spaces");
    }
    verify_parent_stat(b"123 (non-\xff\nutf8) S 1 2\n", 123)
        .expect("comm bytes do not affect process identity or state");
}

#[test]
fn parent_stat_rejects_dead_malformed_and_wrong_tasks() {
    for stat in [
        b"".as_slice(),
        b"123 (task) Z 1 2\n",
        b"123 (task) X 1 2\n",
        b"123 (task) x 1 2\n",
        b"123 (task) ? 1 2\n",
        b"124 (task) S 1 2\n",
        b"123 task S 1 2\n",
        b"123 (task) S ",
        b"123 (task) S nope",
    ] {
        assert!(verify_parent_stat(stat, 123).is_err(), "{stat:?}");
    }
}

#[test]
fn launcher_binds_the_task_that_will_exec_bubblewrap() {
    let mut argv = vec![
        "bwrap".to_string(),
        "--".to_string(),
        "sandbox-helper".to_string(),
        "--apply-seccomp-then-exec".to_string(),
        "--parent-lifetime".to_string(),
        PENDING_PARENT_LIFETIME.to_string(),
        "--".to_string(),
        "user-command".to_string(),
        "--parent-lifetime".to_string(),
        "user-argument".to_string(),
    ];
    let mut files = Vec::new();
    bind_parent_lifetime(&mut argv, &mut files).expect("bind launcher task");
    assert_eq!(files.len(), 1);
    let descriptor = files[0].as_raw_fd().to_string();
    assert_eq!(&argv[..4], ["bwrap", "--sync-fd", &descriptor, "--"]);
    assert_eq!(&argv[10..], ["--parent-lifetime", "user-argument"]);

    files[0].rewind().expect("reset bound task file");
    let mut stat = Vec::new();
    files[0].read_to_end(&mut stat).expect("read bound task");
    let pid_end = stat
        .iter()
        .position(|byte| *byte == b' ')
        .expect("task PID");
    let expected_pid = std::str::from_utf8(&stat[..pid_end])
        .expect("numeric task PID")
        .parse::<libc::pid_t>()
        .expect("positive task PID");
    assert_eq!(argv[7], format!("{descriptor}:{expected_pid}"));
    verify_parent_stat(&stat, expected_pid)
        .expect("descriptor matches the launcher in this proc mount's PID namespace");
}

#[test]
fn launcher_leaves_preflight_unchanged_and_rejects_unbound_inner_stage() {
    let mut preflight = vec![
        "bwrap".to_string(),
        "--".to_string(),
        "/bin/true".to_string(),
    ];
    let original = preflight.clone();
    let mut files = Vec::new();
    bind_parent_lifetime(&mut preflight, &mut files).expect("proc mount preflight");
    assert_eq!(preflight, original);
    assert!(files.is_empty());

    let mut inner = vec![
        "bwrap".to_string(),
        "--".to_string(),
        "sandbox-helper".to_string(),
        "--apply-seccomp-then-exec".to_string(),
        "--".to_string(),
        "/bin/true".to_string(),
    ];
    assert!(bind_parent_lifetime(&mut inner, &mut files).is_err());
    assert!(files.is_empty());
}

#[tokio::test]
async fn launcher_binding_survives_an_ancestor_proc_mount() {
    let Some(bwrap) = codex_sandboxing::find_system_bwrap_in_path() else {
        eprintln!("skipping parent lifetime test: no system bubblewrap for proc namespace case");
        return;
    };
    let case = "parent_lifetime::tests::launcher_binds_the_task_that_will_exec_bubblewrap";
    let output = tokio::time::timeout(
        std::time::Duration::from_secs(/*secs*/ 5),
        tokio::process::Command::new(bwrap)
            .args([
                "--as-pid-1",
                "--die-with-parent",
                "--unshare-user",
                "--unshare-pid",
                "--cap-drop",
                "ALL",
                "--ro-bind",
                "/",
                "/",
                "--",
            ])
            // Deliberately retain the ancestor /proc mount while giving the
            // child a new PID namespace. The exact inner test must really run.
            .arg(std::env::current_exe().expect("current unit test executable"))
            .args(["--exact", case, "--nocapture"])
            .stdin(std::process::Stdio::null())
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::piped())
            .kill_on_drop(true)
            .output(),
    )
    .await
    .expect("proc namespace regression must finish within five seconds")
    .expect("start owned bubblewrap regression");
    let stderr = String::from_utf8_lossy(&output.stderr);
    if !output.status.success()
        && (stderr.contains("Operation not permitted")
            || stderr.contains("No permissions to create"))
    {
        eprintln!("skipping parent lifetime test: PID namespaces are unavailable");
        return;
    }
    assert!(
        output.status.success(),
        "ancestor-proc binding failed: stdout={}, stderr={stderr}",
        String::from_utf8_lossy(&output.stdout)
    );
    let stdout = String::from_utf8_lossy(&output.stdout);
    assert!(stdout.contains("running 1 test") && stdout.contains(case));
    assert!(stdout.contains("1 passed; 0 failed"));
}
