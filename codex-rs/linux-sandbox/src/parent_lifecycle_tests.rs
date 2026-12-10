use super::restore_parent_lifetime;
use pretty_assertions::assert_eq;
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Write;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::mpsc;
use std::time::Duration;
use std::time::Instant;

const CHILD_FD_ENV: &str = "HEPTA_SANDBOX_PARENT_LIFETIME_TEST_FD";
const CHILD_PID_MARKER: &str = "HEPTA_LIFECYCLE_CHILD_PID=";
const REGISTERED_MARKER: &str = "HEPTA_LIFECYCLE_REGISTERED=";
const TEST_NAME: &str =
    "parent_lifecycle::tests::parent_lifetime_covers_death_before_and_after_registration";
const LAUNCHER_SCRIPT: &str = r#"
exec 3</proc/self/status 4<&0
HEPTA_SANDBOX_PARENT_LIFETIME_TEST_FD=3 "$1" --exact "$2" --nocapture <&4 4<&- &
wait
"#;

#[derive(Clone, Copy)]
enum ParentExit {
    AfterRegistration,
    ZombieBeforeRegistration,
    ReapedBeforeRegistration,
}

struct Subreaper(libc::c_int);

impl Subreaper {
    fn new() -> Self {
        let mut previous = 0;
        assert_eq!(
            unsafe { libc::prctl(libc::PR_GET_CHILD_SUBREAPER, &mut previous) },
            0
        );
        assert_eq!(
            unsafe {
                libc::prctl(libc::PR_SET_CHILD_SUBREAPER, /*enabled*/ 1)
            },
            0
        );
        Self(previous)
    }
}

impl Drop for Subreaper {
    fn drop(&mut self) {
        unsafe { libc::prctl(libc::PR_SET_CHILD_SUBREAPER, self.0) };
    }
}

struct Processes {
    launcher: Option<Child>,
    inner: Option<libc::pid_t>,
}

impl Drop for Processes {
    fn drop(&mut self) {
        if let Some(mut launcher) = self.launcher.take() {
            let _ = launcher.kill();
            let _ = launcher.wait();
        }
        if let Some(inner) = self.inner.take() {
            // Once the launcher has exited, an unreaped inner process belongs
            // to this subreaper. ECHILD means the launcher already reaped it;
            // never signal that numeric PID after ownership was lost.
            let mut status = 0;
            if unsafe { libc::waitpid(inner, &mut status, libc::WNOHANG) } == 0 {
                unsafe {
                    libc::kill(inner, libc::SIGKILL);
                    libc::waitpid(inner, std::ptr::null_mut(), /*options*/ 0);
                }
            }
        }
    }
}

fn reap_inner(inner: &mut Option<libc::pid_t>) -> libc::c_int {
    let pid = inner.expect("inner process is still owned");
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let mut status = 0;
        let result = unsafe { libc::waitpid(pid, &mut status, libc::WNOHANG) };
        if result == pid {
            *inner = None;
            return status;
        }
        assert!(
            result >= 0,
            "waitpid failed: {}",
            std::io::Error::last_os_error()
        );
        assert!(
            Instant::now() < deadline,
            "child did not exit before timeout"
        );
        std::thread::sleep(Duration::from_millis(10));
    }
}

fn read_message(receiver: &mpsc::Receiver<String>, marker: &str) -> String {
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let line = receiver
            .recv_timeout(deadline.saturating_duration_since(Instant::now()))
            .expect("lifecycle fixture should report its next stage");
        if let Some((_, value)) = line.split_once(marker) {
            return value.to_string();
        }
    }
}

#[test]
fn parent_lifetime_covers_death_before_and_after_registration() {
    if let Ok(descriptor) = std::env::var(CHILD_FD_ENV) {
        println!("{CHILD_PID_MARKER}{}", std::process::id());
        std::io::stdout().flush().expect("flush inner identity");
        let mut release = [0];
        std::io::stdin()
            .read_exact(&mut release)
            .expect("wait for registration release");
        let descriptor = descriptor
            .parse()
            .expect("parse inherited status descriptor");
        let registered = restore_parent_lifetime(descriptor).is_ok();
        let descriptor_status = unsafe { libc::fcntl(descriptor, libc::F_GETFD) };
        let descriptor_error = std::io::Error::last_os_error().raw_os_error();
        assert_eq!(descriptor_status, -1);
        assert_eq!(descriptor_error, Some(libc::EBADF));
        println!("{REGISTERED_MARKER}{registered}");
        std::io::stdout()
            .flush()
            .expect("flush registration result");
        if registered {
            std::io::stdin()
                .read_to_end(&mut Vec::new())
                .expect("wait for launcher termination");
        }
        return;
    }

    // Command performs the fork/exec transition without running Rust allocation
    // or I/O in a forked copy of the multithreaded libtest process. The shell is
    // the inner fixture's actual parent and opens its own status before spawn.
    let _subreaper = Subreaper::new();
    for exit in [
        ParentExit::AfterRegistration,
        ParentExit::ZombieBeforeRegistration,
        ParentExit::ReapedBeforeRegistration,
    ] {
        let mut launcher = Command::new("/bin/sh")
            .args(["-c", LAUNCHER_SCRIPT, "hepta-parent-lifecycle"])
            .arg(std::env::current_exe().expect("find the current test harness"))
            .arg(TEST_NAME)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .expect("spawn lifecycle launcher");
        let mut input = launcher.stdin.take().expect("launcher input");
        let output = launcher.stdout.take().expect("launcher output");
        let (sender, receiver) = mpsc::channel();
        let reader = std::thread::spawn(move || {
            for line in BufReader::new(output).lines() {
                let Ok(line) = line else { break };
                if sender.send(line).is_err() {
                    break;
                }
            }
        });
        let mut processes = Processes {
            launcher: Some(launcher),
            inner: None,
        };
        let inner_pid = read_message(&receiver, CHILD_PID_MARKER)
            .parse()
            .expect("parse inner pid");
        assert!(inner_pid > 0, "inner process must have a positive PID");
        processes.inner = Some(inner_pid);

        if !matches!(exit, ParentExit::AfterRegistration) {
            let launcher = processes
                .launcher
                .as_mut()
                .expect("launcher is still owned");
            launcher.kill().expect("kill original launcher");
            if matches!(exit, ParentExit::ReapedBeforeRegistration) {
                processes
                    .launcher
                    .take()
                    .expect("launcher is still owned")
                    .wait()
                    .expect("reap original launcher");
            } else {
                let mut status: libc::siginfo_t = unsafe { std::mem::zeroed() };
                assert_eq!(
                    unsafe {
                        libc::waitid(
                            libc::P_PID,
                            launcher.id(),
                            &mut status,
                            libc::WEXITED | libc::WNOWAIT,
                        )
                    },
                    0
                );
            }
        }

        input.write_all(b"G").expect("release inner registration");
        let registered = read_message(&receiver, REGISTERED_MARKER);

        if matches!(exit, ParentExit::AfterRegistration) {
            assert_eq!(registered, "true");
            let mut launcher = processes.launcher.take().expect("launcher is still owned");
            launcher.kill().expect("kill original launcher");
            launcher.wait().expect("reap original launcher");
            let status = reap_inner(&mut processes.inner);
            assert!(libc::WIFSIGNALED(status));
            assert_eq!(libc::WTERMSIG(status), libc::SIGKILL);
        } else {
            assert_eq!(registered, "false");
            let status = reap_inner(&mut processes.inner);
            assert!(libc::WIFEXITED(status));
            assert_eq!(libc::WEXITSTATUS(status), 0);
            if let Some(mut launcher) = processes.launcher.take() {
                launcher.wait().expect("reap original launcher");
            }
        }
        drop(input);
        reader
            .join()
            .expect("lifecycle output reader should finish");
    }
}
