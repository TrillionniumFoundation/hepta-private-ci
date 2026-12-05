use super::codex_linux_sandbox_exe;
use super::create_env_from_core_vars;
use super::should_skip_bwrap_tests;
use codex_protocol::models::PermissionProfile;
use codex_protocol::permissions::NetworkSandboxPolicy;
use codex_utils_absolute_path::AbsolutePathBuf;
use std::fs::File;
use std::os::fd::AsRawFd;
use std::os::unix::fs::MetadataExt;
use std::process::Stdio;
use std::time::Duration;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::BufReader;
use tokio::process::Command;

const DEADLINE: Duration = Duration::from_secs(5);

async fn run_inner_with_parent_file(
    parent: &File,
    expected_pid: u32,
    user_command: &[&str],
) -> std::process::Output {
    let descriptor = parent.as_raw_fd();
    let mut command = Command::new(codex_linux_sandbox_exe());
    command
        .args(["--sandbox-policy-cwd", "/", "--permission-profile"])
        .arg(serde_json::to_string(&PermissionProfile::read_only()).unwrap())
        .args(["--apply-seccomp-then-exec", "--parent-lifetime"])
        .arg(format!("{descriptor}:{expected_pid}"))
        .arg("--")
        .args(user_command)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    // SAFETY: only async-signal-safe fcntl calls run after fork. The parent's
    // descriptor remains owned until the child has completed.
    unsafe {
        command.pre_exec(move || {
            let flags = libc::fcntl(descriptor, libc::F_GETFD);
            if flags < 0 || libc::fcntl(descriptor, libc::F_SETFD, flags & !libc::FD_CLOEXEC) < 0 {
                return Err(std::io::Error::last_os_error());
            }
            Ok(())
        });
    }
    tokio::time::timeout(DEADLINE, command.output())
        .await
        .expect("inner helper must complete within five seconds")
        .expect("inner helper should start")
}

#[tokio::test]
async fn inner_stage_rejects_parent_reaped_before_rearm() {
    // Keep subreaper state inside an owned fixture process, never the test
    // runner. The helper's actual parent opens its own task file, forks the
    // helper, and exits. Only after reaping that parent does the fixture let
    // the helper cross exec and restore its parent-death signal.
    let output = tokio::time::timeout(
        DEADLINE,
        Command::new("python3")
            .args([
                "-c",
                r#"import ctypes, os, sys
libc = ctypes.CDLL(None, use_errno=True)
assert libc.prctl(36, 1, 0, 0, 0) == 0  # PR_SET_CHILD_SUBREAPER, fixture only
release_read, release_write = os.pipe()
parent = os.fork()
if parent == 0:
    task = os.open("/proc/self/stat", os.O_RDONLY | os.O_CLOEXEC)
    os.set_inheritable(task, True)
    parent_pid = os.getpid()
    helper = os.fork()
    if helper == 0:
        os.close(release_write)
        assert os.read(release_read, 1) == b"r"
        os.close(release_read)
        os.execv(sys.argv[1], [
            sys.argv[1], "--sandbox-policy-cwd", "/", "--permission-profile", sys.argv[2],
            "--apply-seccomp-then-exec", "--parent-lifetime", f"{task}:{parent_pid}",
            "--", "/bin/sh", "-c", "printf user-command-ran",
        ])
    os._exit(0)
os.close(release_read)
assert os.waitpid(parent, 0)[0] == parent
os.write(release_write, b"r")
os.close(release_write)
_, status = os.waitpid(-1, 0)
code = os.waitstatus_to_exitcode(status)
os._exit(code if code >= 0 else 128 - code)
"#,
            ])
            .arg(codex_linux_sandbox_exe())
            .arg(serde_json::to_string(&PermissionProfile::read_only()).unwrap())
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true)
            .output(),
    )
    .await
    .expect("dead-parent fixture must complete within five seconds")
    .expect("dead-parent fixture should start");
    assert!(!output.status.success());
    assert!(
        output.stdout.is_empty(),
        "user command ran after parent exit"
    );
    assert!(
        String::from_utf8_lossy(&output.stderr)
            .contains("failed to restore sandbox parent lifetime"),
        "unexpected stderr: {}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[tokio::test]
async fn inner_stage_rejects_non_proc_parent_evidence() {
    let evidence = tempfile::tempfile().expect("create forged regular file");
    let output = run_inner_with_parent_file(
        &evidence,
        std::process::id(),
        &["/bin/sh", "-c", "printf user-command-ran"],
    )
    .await;
    assert!(!output.status.success());
    assert!(output.stdout.is_empty());
    assert!(
        String::from_utf8_lossy(&output.stderr)
            .contains("parent lifetime descriptor is not a proc task file"),
        "unexpected stderr: {}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[tokio::test]
async fn inner_stage_closes_parent_descriptor_before_user_fork() {
    let task = File::open("/proc/self/stat").expect("open live test task");
    let metadata = task.metadata().expect("stat parent task descriptor");
    let device = metadata.dev().to_string();
    let inode = metadata.ino().to_string();
    let output = run_inner_with_parent_file(
        &task,
        std::process::id(),
        &[
            "python3",
            "-c",
            r#"import os, sys
expected = (int(sys.argv[1]), int(sys.argv[2]))
for entry in os.listdir("/proc/self/fd"):
    try:
        actual = os.fstat(int(entry))
    except OSError:
        continue
    assert (actual.st_dev, actual.st_ino) != expected, "host parent task descriptor leaked"
print("parent-handle-closed")
"#,
            &device,
            &inode,
        ],
    )
    .await;
    assert!(
        output.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(output.stdout, b"parent-handle-closed\n");
}

async fn assert_children_terminate_with_outer(synthetic_mounts: bool) {
    if should_skip_bwrap_tests().await {
        eprintln!("skipping parent lifetime test: bwrap sandbox prerequisites are unavailable");
        return;
    }
    for no_proc in [false, true] {
        let temp = tempfile::tempdir().expect("tempdir");
        let workspace = temp.path().join("workspace");
        let sandbox_tmp = temp.path().join("sandbox-tmp");
        std::fs::create_dir(&workspace).expect("create workspace");
        std::fs::create_dir(&sandbox_tmp).expect("create private sandbox temp directory");
        let cwd = AbsolutePathBuf::try_from(workspace.as_path()).expect("absolute workspace");
        let permission_profile = if synthetic_mounts {
            // Missing protected .git/.codex paths require the cleanup-wrapper
            // fork. The read-only case has no synthetic writable mount targets.
            PermissionProfile::workspace_write_with(
                std::slice::from_ref(&cwd),
                NetworkSandboxPolicy::Restricted,
                /*exclude_tmpdir_env_var*/ true,
                /*exclude_slash_tmp*/ true,
            )
        } else {
            PermissionProfile::read_only()
        };
        let mut command = Command::new(codex_linux_sandbox_exe());
        command
            .args(["--sandbox-policy-cwd"])
            .arg(&workspace)
            .arg("--permission-profile")
            .arg(serde_json::to_string(&permission_profile).unwrap())
            .current_dir(&workspace)
            .env_clear()
            .envs(create_env_from_core_vars())
            .env("TMPDIR", &sandbox_tmp)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true);
        if no_proc {
            command.arg("--no-proc");
        }
        command.args([
            "--",
            "python3",
            "-u",
            "-c",
            "import sys; print('ready', flush=True); sys.stdin.buffer.read()",
        ]);
        let mut child = command.spawn().expect("start genuine sandbox helper");
        let stdin = child.stdin.take().expect("owned command input");
        let mut stdout = BufReader::new(child.stdout.take().expect("owned command output"));
        let mut stderr = child.stderr.take().expect("owned command errors");
        let mut ready = String::new();
        tokio::time::timeout(DEADLINE, stdout.read_line(&mut ready))
            .await
            .expect("sandbox command must become ready within five seconds")
            .expect("read sandbox readiness");
        assert_eq!(ready, "ready\n");

        child
            .kill()
            .await
            .expect("terminate and reap owned outer helper");
        let mut remaining_output = Vec::new();
        let closed =
            tokio::time::timeout(DEADLINE, stdout.read_to_end(&mut remaining_output)).await;
        // The user child deliberately holds stdout open while waiting for this
        // still-open stdin. EOF therefore proves the parent's death terminated
        // it; dropping stdin only afterwards also cleans up a failing baseline.
        drop(stdin);
        if closed.is_err() {
            let _ = tokio::time::timeout(DEADLINE, stdout.read_to_end(&mut remaining_output)).await;
        }
        let mut errors = String::new();
        let _ = tokio::time::timeout(DEADLINE, stderr.read_to_string(&mut errors)).await;
        assert!(
            matches!(closed, Ok(Ok(_))),
            "sandbox descendants outlived their outer helper: synthetic_mounts={synthetic_mounts}, no_proc={no_proc}, result={closed:?}, stderr={errors}"
        );
        assert!(remaining_output.is_empty());
    }
}

#[tokio::test]
async fn sandbox_parent_death_terminates_without_synthetic_mounts() {
    assert_children_terminate_with_outer(false).await;
}

#[tokio::test]
async fn sandbox_parent_death_terminates_with_synthetic_mount_cleanup() {
    assert_children_terminate_with_outer(true).await;
}
