use super::setup_mutex::acquire_named_mutex;
use pretty_assertions::assert_eq;
use std::io::BufRead;
use std::io::Read;
use std::io::Write;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;
use windows_sys::Win32::Foundation::ERROR_INVALID_HANDLE;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_ABANDONED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::System::Threading::CreateEventW;
use windows_sys::Win32::System::Threading::CreateMutexExW;
use windows_sys::Win32::System::Threading::MUTEX_MODIFY_STATE;
use windows_sys::Win32::System::Threading::ReleaseMutex;
use windows_sys::Win32::System::Threading::SYNCHRONIZATION_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

const CHILD_MUTEX_ENV: &str = "HEPTA_SETUP_MUTEX_TEST_NAME";
const BLOCKED: &str = "setup-mutex-child-blocked";
const OWNED: &str = "setup-mutex-child-owned";
static NEXT_NAME: AtomicU64 = AtomicU64::new(/*v*/ 0);

fn unique_name() -> String {
    let process = std::process::id();
    let sequence = NEXT_NAME.fetch_add(/*val*/ 1, Ordering::Relaxed);
    format!("Global\\CodexSandboxSetupTest-{process}-{sequence}")
}

fn open_mutex(name: &str) -> OwnedHandle {
    let name = crate::winutil::to_wide(name);
    let handle = unsafe {
        CreateMutexExW(
            std::ptr::null(),
            name.as_ptr(),
            /*dwflags*/ 0,
            MUTEX_MODIFY_STATE | SYNCHRONIZATION_SYNCHRONIZE,
        )
    };
    assert_ne!(
        handle,
        0,
        "open test mutex: {}",
        std::io::Error::last_os_error()
    );
    unsafe { OwnedHandle::from_raw_handle(handle as _) }
}

fn try_ownership(name: &str) -> u32 {
    let handle = open_mutex(name);
    let raw = handle.as_raw_handle() as HANDLE;
    let outcome = unsafe {
        WaitForSingleObject(raw, /*dwmilliseconds*/ 0)
    };
    if matches!(outcome, WAIT_OBJECT_0 | WAIT_ABANDONED) {
        assert_ne!(unsafe { ReleaseMutex(raw) }, 0);
    }
    outcome
}

fn other_thread_ownership(name: &str) -> u32 {
    let name = name.to_owned();
    match std::thread::spawn(move || try_ownership(&name)).join() {
        Ok(status) => status,
        Err(payload) => std::panic::resume_unwind(payload),
    }
}

#[test]
fn nested_setup_mutex_stays_owned_until_the_outer_operation_finishes() {
    let name = unique_name();
    let outer = acquire_named_mutex(&name).expect("outer setup owner");
    let inner = acquire_named_mutex(&name).expect("nested synchronous setup owner");
    assert_eq!(other_thread_ownership(&name), WAIT_TIMEOUT);
    drop(inner);
    assert_eq!(other_thread_ownership(&name), WAIT_TIMEOUT);
    drop(outer);
    assert_eq!(other_thread_ownership(&name), WAIT_OBJECT_0);
}

#[test]
fn abandoned_setup_mutex_still_excludes_another_initializer() {
    let name = unique_name();
    let retained = open_mutex(&name);
    let owner_name = name.clone();
    std::thread::spawn(move || {
        let handle = open_mutex(&owner_name);
        assert_eq!(
            unsafe {
                WaitForSingleObject(handle.as_raw_handle() as HANDLE, /*dwmilliseconds*/ 0)
            },
            WAIT_OBJECT_0
        );
        // Closing this handle and ending the owning thread deliberately abandons ownership.
        // The retained handle keeps the same kernel object alive for recovery below.
        drop(handle);
    })
    .join()
    .expect("join abandoned owner");
    let recovered = acquire_named_mutex(&name).expect("acquire abandoned setup mutex");
    assert_eq!(other_thread_ownership(&name), WAIT_TIMEOUT);
    drop(recovered);
    assert_eq!(other_thread_ownership(&name), WAIT_OBJECT_0);
    drop(retained);
}

#[test]
fn setup_mutex_rejects_a_conflicting_kernel_object() {
    let name = unique_name();
    let wide = crate::winutil::to_wide(&name);
    let event = unsafe {
        CreateEventW(
            std::ptr::null(),
            /*bmanualreset*/ 0,
            /*binitialstate*/ 0,
            wide.as_ptr(),
        )
    };
    assert_ne!(event, 0, "create conflicting event");
    let event = unsafe { OwnedHandle::from_raw_handle(event as _) };
    let error = acquire_named_mutex(&name)
        .err()
        .expect("a conflicting non-mutex object must fail setup");
    assert_eq!(
        error
            .downcast_ref::<std::io::Error>()
            .expect("preserve the operating system error")
            .raw_os_error(),
        Some(ERROR_INVALID_HANDLE as i32)
    );
    drop(event);
}

struct ChildCleanup(Child);

impl Drop for ChildCleanup {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[test]
fn setup_mutex_serializes_a_real_second_process() {
    let name = unique_name();
    let owner = acquire_named_mutex(&name).expect("parent setup owner");
    let mut child = ChildCleanup(
        Command::new(std::env::current_exe().expect("current test executable"))
            .args([
                "--ignored",
                "--exact",
                "setup_mutex_tests::setup_mutex_child",
                "--nocapture",
            ])
            .env(CHILD_MUTEX_ENV, &name)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()
            .expect("start owned setup mutex child"),
    );
    let stdout = child.0.stdout.take().expect("child stdout");
    let (sender, receiver) = mpsc::channel();
    let reader = std::thread::spawn(move || {
        for line in std::io::BufReader::new(stdout).lines() {
            let line = line.expect("read child output");
            if line == BLOCKED || line == OWNED {
                sender.send(line).expect("report child phase");
            }
        }
    });
    assert_eq!(
        receiver
            .recv_timeout(Duration::from_secs(/*secs*/ 5))
            .expect("child contention result"),
        BLOCKED
    );
    drop(owner);
    child
        .0
        .stdin
        .as_mut()
        .expect("child stdin")
        .write_all(b"R")
        .expect("release child handshake");
    assert_eq!(
        receiver
            .recv_timeout(Duration::from_secs(/*secs*/ 5))
            .expect("child ownership result"),
        OWNED
    );
    assert!(child.0.wait().expect("wait for owned child").success());
    reader.join().expect("join child output reader");
}

#[test]
#[ignore = "invoked only by setup_mutex_serializes_a_real_second_process"]
fn setup_mutex_child() {
    let name = std::env::var(CHILD_MUTEX_ENV).expect("owned setup mutex child name");
    assert_eq!(try_ownership(&name), WAIT_TIMEOUT);
    let mut stdout = std::io::stdout().lock();
    writeln!(stdout, "\n{BLOCKED}").expect("write contention result");
    stdout.flush().expect("flush contention result");
    let mut release = [0];
    std::io::stdin()
        .lock()
        .read_exact(&mut release)
        .expect("read release handshake");
    assert_eq!(release, *b"R");
    let _owner = acquire_named_mutex(&name).expect("child setup owner after parent release");
    writeln!(stdout, "{OWNED}").expect("write ownership result");
    stdout.flush().expect("flush ownership result");
}
