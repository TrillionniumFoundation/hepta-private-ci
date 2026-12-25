use super::setup_mutex::acquire_named_mutex;
use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use serde::Deserialize;
use serde::Serialize;
use std::collections::HashMap;
use std::io::Read;
use std::io::Write;
use std::net::SocketAddr;
use std::net::TcpListener;
use std::net::TcpStream;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::time::Duration;
use std::time::Instant;
use windows_sys::Win32::Foundation::ERROR_ALREADY_EXISTS;
use windows_sys::Win32::Foundation::ERROR_INSUFFICIENT_BUFFER;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::SetLastError;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::Security::Cryptography::BCRYPT_USE_SYSTEM_PREFERRED_RNG;
use windows_sys::Win32::Security::Cryptography::BCryptGenRandom;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::LUID_AND_ATTRIBUTES;
use windows_sys::Win32::Security::LookupPrivilegeValueW;
use windows_sys::Win32::Security::SE_PRIVILEGE_ENABLED;
use windows_sys::Win32::Security::TOKEN_ASSIGN_PRIMARY;
use windows_sys::Win32::Security::TOKEN_DEFAULT_DACL;
use windows_sys::Win32::Security::TOKEN_DUPLICATE;
use windows_sys::Win32::Security::TOKEN_INFORMATION_CLASS;
use windows_sys::Win32::Security::TOKEN_LINKED_TOKEN;
use windows_sys::Win32::Security::TOKEN_MANDATORY_LABEL;
use windows_sys::Win32::Security::TOKEN_PRIVILEGES;
use windows_sys::Win32::Security::TOKEN_QUERY;
use windows_sys::Win32::Security::TOKEN_USER;
use windows_sys::Win32::Security::TokenDefaultDacl;
use windows_sys::Win32::Security::TokenElevationType;
use windows_sys::Win32::Security::TokenElevationTypeFull;
use windows_sys::Win32::Security::TokenElevationTypeLimited;
use windows_sys::Win32::Security::TokenIntegrityLevel;
use windows_sys::Win32::Security::TokenLinkedToken;
use windows_sys::Win32::Security::TokenPrimary;
use windows_sys::Win32::Security::TokenPrivileges;
use windows_sys::Win32::Security::TokenType;
use windows_sys::Win32::Security::TokenUser;
use windows_sys::Win32::System::StationsAndDesktops::GetProcessWindowStation;
use windows_sys::Win32::System::StationsAndDesktops::GetThreadDesktop;
use windows_sys::Win32::System::StationsAndDesktops::GetUserObjectInformationW;
use windows_sys::Win32::System::StationsAndDesktops::UOI_NAME;
use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;
use windows_sys::Win32::System::Threading::CREATE_UNICODE_ENVIRONMENT;
use windows_sys::Win32::System::Threading::CreateMutexExW;
use windows_sys::Win32::System::Threading::CreateProcessWithTokenW;
use windows_sys::Win32::System::Threading::GetCurrentProcess;
use windows_sys::Win32::System::Threading::GetCurrentThreadId;
use windows_sys::Win32::System::Threading::GetExitCodeProcess;
use windows_sys::Win32::System::Threading::MUTEX_MODIFY_STATE;
use windows_sys::Win32::System::Threading::OpenProcessToken;
use windows_sys::Win32::System::Threading::ReleaseMutex;
use windows_sys::Win32::System::Threading::STARTUPINFOW;
use windows_sys::Win32::System::Threading::SYNCHRONIZATION_SYNCHRONIZE;
use windows_sys::Win32::System::Threading::TerminateProcess;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

const CHILD_ENV: &str = "HEPTA_SETUP_MUTEX_SPLIT_TOKEN_CHILD";
const CHILD_NAME: &str = "setup_mutex_split_token_tests::split_token_mutex_child";
const HANDSHAKE: Duration = Duration::from_secs(/*secs*/ 5);
const MEDIUM_RID: u32 = 0x2000;
const HIGH_RID: u32 = 0x3000;
const START: u8 = 1;
const HELD: u8 = 2;
const BLOCKED: u8 = 3;
const RELEASE: u8 = 4;
const RELEASED: u8 = 5;
const ACQUIRE: u8 = 6;
const ACQUIRED: u8 = 7;
const FINISH: u8 = 8;
const DONE: u8 = 9;
const FAILED: u8 = 10;

#[derive(Debug)]
struct NativeError {
    phase: &'static str,
    code: i32,
}

impl std::fmt::Display for NativeError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{}: os_code={}", self.phase, self.code)
    }
}
impl std::error::Error for NativeError {}

fn io_result<T>(phase: &'static str, value: std::io::Result<T>) -> Result<T> {
    value.map_err(|error| {
        NativeError {
            phase,
            code: error.raw_os_error().unwrap_or(/*default*/ -1),
        }
        .into()
    })
}

fn win_ok(phase: &'static str, result: i32) -> Result<()> {
    if result == 0 {
        return Err(NativeError {
            phase,
            code: unsafe { GetLastError() } as i32,
        }
        .into());
    }
    Ok(())
}

fn wait(handle: HANDLE, milliseconds: u32) -> Result<u32> {
    let result = unsafe { WaitForSingleObject(handle, milliseconds) };
    if result == WAIT_FAILED {
        return Err(NativeError {
            phase: "wait",
            code: unsafe { GetLastError() } as i32,
        }
        .into());
    }
    Ok(result)
}

struct TokenBuffer {
    words: Vec<usize>,
    len: usize,
}

impl TokenBuffer {
    fn query(token: HANDLE, class: TOKEN_INFORMATION_CLASS) -> Result<Self> {
        let mut len = 0;
        let result = unsafe {
            GetTokenInformation(
                token,
                class,
                std::ptr::null_mut(),
                /*tokeninformationlength*/ 0,
                &mut len,
            )
        };
        let error = unsafe { GetLastError() };
        ensure!(
            result == 0 && error == ERROR_INSUFFICIENT_BUFFER,
            "token_size: class={class} os_code={error}"
        );
        ensure!(
            (1..=65_536).contains(&len),
            "token_size_bound: class={class}"
        );
        let mut words = vec![0_usize; (len as usize).div_ceil(std::mem::size_of::<usize>())];
        let capacity = len;
        win_ok("token_read", unsafe {
            GetTokenInformation(token, class, words.as_mut_ptr().cast(), capacity, &mut len)
        })?;
        ensure!(len <= capacity, "token_return_length");
        Ok(Self {
            words,
            len: len as usize,
        })
    }

    fn bytes(&self) -> &[u8] {
        // The zero-initialized allocation stays alive, aligned, and at least len bytes long.
        unsafe { std::slice::from_raw_parts(self.words.as_ptr().cast(), self.len) }
    }

    fn value<T: Copy>(&self) -> Result<T> {
        ensure!(self.len >= std::mem::size_of::<T>(), "token_struct_length");
        Ok(unsafe { std::ptr::read_unaligned(self.words.as_ptr().cast::<T>()) })
    }

    fn pointed_bytes(&self, address: *const u8, len: usize) -> Result<&[u8]> {
        let offset = (address as usize)
            .checked_sub(self.words.as_ptr() as usize)
            .context("token_pointer_start")?;
        let end = offset.checked_add(len).context("token_pointer_end")?;
        self.bytes()
            .get(offset..end)
            .context("token_pointer_bounds")
    }

    fn sid(&self, address: *const u8) -> Result<Vec<u8>> {
        let header = self.pointed_bytes(address, /*len*/ 8)?;
        ensure!(header[0] == 1 && header[1] <= 15, "token_sid_header");
        Ok(self
            .pointed_bytes(address, 8 + usize::from(header[1]) * 4)?
            .to_vec())
    }
}

#[derive(PartialEq, Eq)]
struct TokenSnapshot {
    elevation: i32,
    integrity: u32,
    user: Vec<u8>,
    default_dacl: Vec<u8>,
    privileges: Vec<u8>,
}

impl TokenSnapshot {
    fn read(token: HANDLE) -> Result<Self> {
        ensure!(
            TokenBuffer::query(token, TokenType)?.value::<i32>()? == TokenPrimary,
            "qualification_unavailable: primary_token_required"
        );
        let elevation = TokenBuffer::query(token, TokenElevationType)?.value()?;
        let label = TokenBuffer::query(token, TokenIntegrityLevel)?;
        let label_value: TOKEN_MANDATORY_LABEL = label.value()?;
        let sid = label.sid(label_value.Label.Sid.cast())?;
        ensure!(
            sid.len() == 12 && sid[2..8] == [0, 0, 0, 0, 0, 16],
            "integrity_sid_shape"
        );
        let integrity = u32::from_le_bytes(sid[8..12].try_into()?);
        let user = TokenBuffer::query(token, TokenUser)?;
        let user_value: TOKEN_USER = user.value()?;
        let user = user.sid(user_value.User.Sid.cast())?;
        let dacl = TokenBuffer::query(token, TokenDefaultDacl)?;
        let dacl_value: TOKEN_DEFAULT_DACL = dacl.value()?;
        ensure!(
            !dacl_value.DefaultDacl.is_null(),
            "qualification_unavailable: null_default_dacl"
        );
        let header = dacl.pointed_bytes(dacl_value.DefaultDacl.cast(), /*len*/ 8)?;
        let size = usize::from(u16::from_le_bytes([header[2], header[3]]));
        ensure!(size >= 8, "default_dacl_size");
        let default_dacl = dacl
            .pointed_bytes(dacl_value.DefaultDacl.cast(), size)?
            .to_vec();
        let privileges = TokenBuffer::query(token, TokenPrivileges)?.bytes().to_vec();
        Ok(Self {
            elevation,
            integrity,
            user,
            default_dacl,
            privileges,
        })
    }

    fn require_identity(&self, elevation: i32, integrity: u32, user: &[u8]) -> Result<()> {
        ensure!(
            self.elevation == elevation && self.integrity == integrity && self.user == user,
            "token_identity_mismatch: elevation={} integrity={} same_user={}",
            self.elevation,
            self.integrity,
            self.user == user
        );
        Ok(())
    }

    fn report(&self, phase: u32, pid: u32, same_user: bool) {
        let aces = u16::from_le_bytes([self.default_dacl[4], self.default_dacl[5]]);
        eprintln!(
            "SETUP_MUTEX_TOKEN phase={phase} pid={pid} elevation={} integrity={} same_user={same_user} default_dacl_aces={aces}",
            self.elevation, self.integrity
        );
    }
}

fn process_token(process: HANDLE, access: u32) -> Result<OwnedHandle> {
    let mut token = 0;
    win_ok("open_process_token", unsafe {
        OpenProcessToken(process, access, &mut token)
    })?;
    Ok(unsafe { OwnedHandle::from_raw_handle(token as _) })
}

fn require_enabled_impersonate(token: HANDLE) -> Result<()> {
    let name = crate::winutil::to_wide("SeImpersonatePrivilege");
    let mut wanted = unsafe { std::mem::zeroed() };
    win_ok("lookup_existing_privilege", unsafe {
        LookupPrivilegeValueW(std::ptr::null(), name.as_ptr(), &mut wanted)
    })?;
    let info = TokenBuffer::query(token, TokenPrivileges)?;
    let count = u32::from_le_bytes(
        info.bytes()
            .get(..4)
            .context("privilege_count")?
            .try_into()?,
    );
    let offset = std::mem::offset_of!(TOKEN_PRIVILEGES, Privileges);
    let width = std::mem::size_of::<LUID_AND_ATTRIBUTES>();
    ensure!(
        info.len >= offset && count as usize <= (info.len - offset) / width,
        "privilege_array_bounds"
    );
    let enabled = (0..count as usize).any(|index| {
        let value = unsafe {
            std::ptr::read_unaligned(
                info.bytes()
                    .as_ptr()
                    .add(offset + index * width)
                    .cast::<LUID_AND_ATTRIBUTES>(),
            )
        };
        value.Luid.LowPart == wanted.LowPart
            && value.Luid.HighPart == wanted.HighPart
            && value.Attributes & SE_PRIVILEGE_ENABLED != 0
    });
    ensure!(
        enabled,
        "qualification_unavailable: existing_impersonate_privilege_not_enabled"
    );
    Ok(())
}

fn existing_desktop() -> Result<Vec<u16>> {
    let station = unsafe { GetProcessWindowStation() };
    let desktop = unsafe { GetThreadDesktop(GetCurrentThreadId()) };
    ensure!(
        station != 0 && desktop != 0,
        "qualification_unavailable: desktop_handle"
    );
    let mut names = Vec::new();
    for handle in [station, desktop] {
        let mut name = [0_u16; 256];
        let mut bytes = 0;
        win_ok("existing_desktop_name", unsafe {
            GetUserObjectInformationW(
                handle,
                UOI_NAME,
                name.as_mut_ptr().cast(),
                std::mem::size_of_val(&name) as u32,
                &mut bytes,
            )
        })?;
        ensure!(
            bytes >= 2 && bytes as usize <= std::mem::size_of_val(&name) && bytes % 2 == 0,
            "desktop_name_length"
        );
        let count = bytes as usize / 2;
        ensure!(
            name[count - 1] == 0 && !name[..count - 1].contains(&0),
            "desktop_name_termination"
        );
        names.push(String::from_utf16(&name[..count - 1])?);
    }
    // An explicit existing desktop avoids CreateProcessWithTokenW's documented
    // permission changes when lpDesktop is null or empty. No ACL is repaired here.
    Ok(crate::winutil::to_wide(format!(
        "{}\\{}",
        names[0], names[1]
    )))
}

fn random_bytes<const N: usize>() -> Result<[u8; N]> {
    let mut bytes = [0; N];
    let status = unsafe {
        BCryptGenRandom(
            /*halgorithm*/ std::ptr::null_mut(),
            bytes.as_mut_ptr(),
            N as u32,
            BCRYPT_USE_SYSTEM_PREFERRED_RNG,
        )
    };
    ensure!(status >= 0, "random_bytes: ntstatus={status}");
    Ok(bytes)
}

fn unique_name() -> Result<String> {
    let bytes = random_bytes::<16>()?;
    let suffix: String = bytes.iter().map(|value| format!("{value:02x}")).collect();
    Ok(format!(
        "Global\\CodexSandboxSetupSplit-{}-{suffix}",
        std::process::id()
    ))
}

fn read_bytes<const N: usize>(stream: &mut TcpStream) -> Result<[u8; N]> {
    read_until(stream, Instant::now() + HANDSHAKE)
}

fn read_until<const N: usize>(stream: &mut TcpStream, deadline: Instant) -> Result<[u8; N]> {
    let mut bytes = [0; N];
    let mut offset = 0;
    while offset < N {
        let remaining = deadline
            .checked_duration_since(Instant::now())
            .context("read_handshake_deadline")?;
        io_result("set_read_timeout", stream.set_read_timeout(Some(remaining)))?;
        let count = io_result("read_handshake", stream.read(&mut bytes[offset..]))?;
        ensure!(count != 0, "handshake_eof");
        offset += count;
    }
    Ok(bytes)
}

fn write_bytes(stream: &mut TcpStream, bytes: &[u8]) -> Result<()> {
    let deadline = Instant::now() + HANDSHAKE;
    let mut offset = 0;
    while offset < bytes.len() {
        let remaining = deadline
            .checked_duration_since(Instant::now())
            .context("write_handshake_deadline")?;
        io_result(
            "set_write_timeout",
            stream.set_write_timeout(Some(remaining)),
        )?;
        let count = io_result("write_handshake", stream.write(&bytes[offset..]))?;
        ensure!(count != 0, "handshake_write_zero");
        offset += count;
    }
    Ok(())
}

fn report(stream: &mut TcpStream, phase: u8, code: i32) -> Result<()> {
    let mut frame = [phase, 0, 0, 0, 0];
    frame[1..].copy_from_slice(&code.to_le_bytes());
    write_bytes(stream, &frame)
}

fn expect(stream: &mut TcpStream, expected: u8) -> Result<()> {
    let frame = read_bytes::<5>(stream)?;
    let code = i32::from_le_bytes(frame[1..].try_into()?);
    ensure!(
        frame[0] == expected && code == 0,
        "child_phase: expected={expected} actual={} os_code={code}",
        frame[0]
    );
    Ok(())
}

#[derive(Clone, Copy, Serialize, Deserialize)]
enum Role {
    Creator,
    Contender,
}

#[derive(Serialize, Deserialize)]
struct ChildConfig {
    endpoint: SocketAddr,
    nonce: [u8; 32],
    mutex_name: String,
    role: Role,
    elevation: i32,
    integrity: u32,
}

struct NativeChild {
    process: OwnedHandle,
    pid: u32,
    finished: bool,
}

impl NativeChild {
    fn start(token: HANDLE, config: &ChildConfig, desktop: &mut [u16]) -> Result<Self> {
        let executable = io_result("current_executable", std::env::current_exe())?;
        let executable = executable.to_str().context("executable_not_unicode")?;
        let app = crate::winutil::to_wide(executable);
        let args = [
            executable,
            "--ignored",
            "--exact",
            CHILD_NAME,
            "--nocapture",
        ]
        .map(str::to_owned);
        let mut command = crate::winutil::to_wide(crate::winutil::argv_to_command_line(&args));
        ensure!(command.len() <= 1024, "token_command_line_bound");
        let mut environment: HashMap<String, String> = std::env::vars_os()
            .map(|(key, value)| {
                let key = key
                    .into_string()
                    .map_err(|_| anyhow::anyhow!("environment_key_not_unicode"))?;
                let value = value
                    .into_string()
                    .map_err(|_| anyhow::anyhow!("environment_value_not_unicode"))?;
                Ok((key, value))
            })
            .collect::<Result<_>>()?;
        environment.insert(CHILD_ENV.to_owned(), serde_json::to_string(config)?);
        let environment = crate::process::make_env_block(&environment);
        let mut startup: STARTUPINFOW = unsafe { std::mem::zeroed() };
        startup.cb = std::mem::size_of::<STARTUPINFOW>() as u32;
        startup.lpDesktop = desktop.as_mut_ptr();
        let mut child = unsafe { std::mem::zeroed() };
        win_ok("create_existing_token_child", unsafe {
            CreateProcessWithTokenW(
                token,
                /*dwlogonflags*/ 0,
                app.as_ptr(),
                command.as_mut_ptr(),
                CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW,
                environment.as_ptr().cast(),
                std::ptr::null(),
                &startup,
                &mut child,
            )
        })?;
        let process = unsafe { OwnedHandle::from_raw_handle(child.hProcess as _) };
        let thread = unsafe { OwnedHandle::from_raw_handle(child.hThread as _) };
        drop(thread);
        Ok(Self {
            process,
            pid: child.dwProcessId,
            finished: false,
        })
    }

    fn finish(&mut self) -> Result<()> {
        let handle = self.process.as_raw_handle() as HANDLE;
        let wait = wait(handle, HANDSHAKE.as_millis() as u32)?;
        ensure!(
            wait == WAIT_OBJECT_0,
            "child_exit_wait: pid={} result={wait}",
            self.pid
        );
        self.finished = true;
        let mut code = 0;
        win_ok("child_exit_code", unsafe {
            GetExitCodeProcess(handle, &mut code)
        })?;
        ensure!(code == 0, "child_exit: pid={} code={code}", self.pid);
        Ok(())
    }
}

impl Drop for NativeChild {
    fn drop(&mut self) {
        if self.finished {
            return;
        }
        let handle = self.process.as_raw_handle() as HANDLE;
        let wait = unsafe {
            WaitForSingleObject(handle, /*dwmilliseconds*/ 0)
        };
        if wait == WAIT_OBJECT_0 {
            return;
        }
        let terminated = unsafe {
            TerminateProcess(handle, /*uexitcode*/ 125)
        };
        let error = unsafe { GetLastError() };
        let reaped = unsafe { WaitForSingleObject(handle, HANDSHAKE.as_millis() as u32) };
        if reaped != WAIT_OBJECT_0 {
            eprintln!(
                "SETUP_MUTEX_CLEANUP pid={} terminated={terminated} os_code={error} wait={reaped}",
                self.pid
            );
            assert!(std::thread::panicking(), "owned child cleanup failed");
        }
    }
}

fn launch(
    token: HANDLE,
    identity: &TokenSnapshot,
    role: Role,
    name: &str,
    desktop: &mut [u16],
    phase: u32,
) -> Result<(NativeChild, TcpStream)> {
    let listener = io_result("bind_handshake", TcpListener::bind("127.0.0.1:0"))?;
    io_result(
        "listener_nonblocking",
        listener.set_nonblocking(/*nonblocking*/ true),
    )?;
    let config = ChildConfig {
        endpoint: io_result("handshake_address", listener.local_addr())?,
        nonce: random_bytes()?,
        mutex_name: name.to_owned(),
        role,
        elevation: identity.elevation,
        integrity: identity.integrity,
    };
    let child = NativeChild::start(token, &config, desktop)?;
    let deadline = Instant::now() + HANDSHAKE;
    let child_token = process_token(child.process.as_raw_handle() as HANDLE, TOKEN_QUERY)?;
    let observed = TokenSnapshot::read(child_token.as_raw_handle() as HANDLE)?;
    observed.require_identity(identity.elevation, identity.integrity, &identity.user)?;
    ensure!(&observed == identity, "child_token_snapshot_mismatch");
    observed.report(phase, child.pid, /*same_user*/ true);
    let mut stream = loop {
        match listener.accept() {
            Ok((stream, address)) => {
                ensure!(address.ip().is_loopback(), "handshake_not_loopback");
                break stream;
            }
            Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                ensure!(Instant::now() < deadline, "accept_handshake_deadline");
                let wait = wait(
                    child.process.as_raw_handle() as HANDLE,
                    /*milliseconds*/ 0,
                )?;
                ensure!(
                    wait == WAIT_TIMEOUT,
                    "child_before_handshake: pid={} wait={wait}",
                    child.pid
                );
                std::thread::sleep(Duration::from_millis(/*millis*/ 5));
            }
            Err(error) => return io_result("accept_handshake", Err(error)),
        }
    };
    let hello = read_until::<36>(&mut stream, deadline)?;
    ensure!(
        hello[..32] == config.nonce && u32::from_le_bytes(hello[32..].try_into()?) == child.pid,
        "handshake_owner_mismatch"
    );
    report(&mut stream, START, /*code*/ 0)?;
    Ok((child, stream))
}

fn open_test_mutex(name: &str, role: Role) -> Result<OwnedHandle> {
    let name = crate::winutil::to_wide(name);
    unsafe {
        SetLastError(/*dwerrcode*/ 0);
    }
    let handle = unsafe {
        CreateMutexExW(
            std::ptr::null(),
            name.as_ptr(),
            /*dwflags*/ 0,
            MUTEX_MODIFY_STATE | SYNCHRONIZATION_SYNCHRONIZE,
        )
    };
    let code = unsafe { GetLastError() };
    if handle == 0 {
        return Err(NativeError {
            phase: "open_mutex",
            code: code as i32,
        }
        .into());
    }
    let handle = unsafe { OwnedHandle::from_raw_handle(handle as _) };
    ensure!(
        matches!(role, Role::Contender) == (code == ERROR_ALREADY_EXISTS),
        "mutex_creation_disposition: os_code={code}"
    );
    Ok(handle)
}

fn exercise_handoff(
    creator: (HANDLE, &TokenSnapshot),
    contender: (HANDLE, &TokenSnapshot),
    desktop: &mut [u16],
    phase: u32,
) -> Result<()> {
    let name = unique_name()?;
    let (mut creator_child, mut creator_stream) =
        launch(creator.0, creator.1, Role::Creator, &name, desktop, phase)?;
    expect(&mut creator_stream, HELD)?;
    let (mut contender_child, mut contender_stream) = launch(
        contender.0,
        contender.1,
        Role::Contender,
        &name,
        desktop,
        phase + 1,
    )?;
    expect(&mut contender_stream, BLOCKED)?;
    report(&mut creator_stream, RELEASE, /*code*/ 0)?;
    expect(&mut creator_stream, RELEASED)?;
    report(&mut contender_stream, ACQUIRE, /*code*/ 0)?;
    expect(&mut contender_stream, ACQUIRED)?;
    report(&mut contender_stream, FINISH, /*code*/ 0)?;
    expect(&mut contender_stream, DONE)?;
    contender_child.finish()?;
    // The creator's raw handle remains open until this final command. Every open,
    // contention probe, production acquisition, and release therefore uses one object.
    report(&mut creator_stream, FINISH, /*code*/ 0)?;
    expect(&mut creator_stream, DONE)?;
    creator_child.finish()
}

#[test]
#[ignore = "explicit real split-token qualification; absent capability is an error, never a pass"]
fn setup_mutex_default_dacl_cross_identity_handoff() -> Result<()> {
    ensure!(
        std::env::var_os(CHILD_ENV).is_none(),
        "qualification_parent_has_child_configuration"
    );
    let high = process_token(
        unsafe { GetCurrentProcess() },
        TOKEN_QUERY | TOKEN_DUPLICATE | TOKEN_ASSIGN_PRIMARY,
    )?;
    let high_handle = high.as_raw_handle() as HANDLE;
    let high_before = TokenSnapshot::read(high_handle)?;
    ensure!(
        high_before.elevation == TokenElevationTypeFull && high_before.integrity == HIGH_RID,
        "qualification_unavailable: elevated_split_token_required"
    );
    require_enabled_impersonate(high_handle)?;
    let linked: TOKEN_LINKED_TOKEN = TokenBuffer::query(high_handle, TokenLinkedToken)
        .context("qualification_unavailable: linked_token_required")?
        .value()?;
    ensure!(
        linked.LinkedToken != 0,
        "qualification_unavailable: null_linked_token"
    );
    let medium = unsafe { OwnedHandle::from_raw_handle(linked.LinkedToken as _) };
    let medium_handle = medium.as_raw_handle() as HANDLE;
    let medium_before = TokenSnapshot::read(medium_handle)?;
    medium_before.require_identity(TokenElevationTypeLimited, MEDIUM_RID, &high_before.user)?;
    high_before.report(
        /*phase*/ 0,
        std::process::id(),
        /*same_user*/ true,
    );
    let mut desktop = existing_desktop()?;
    exercise_handoff(
        (medium_handle, &medium_before),
        (high_handle, &high_before),
        &mut desktop,
        /*phase*/ 1,
    )?;
    exercise_handoff(
        (high_handle, &high_before),
        (medium_handle, &medium_before),
        &mut desktop,
        /*phase*/ 3,
    )?;
    // Full and ProvisionOnly enter the same writer mutex before mode dispatch.
    // Exercise their token/access-mask handoff while the separate operation lock
    // is held. This does not provision accounts or execute either setup mode.
    let operation_name = unique_name()?;
    let operation = acquire_named_mutex(&operation_name)?;
    exercise_handoff(
        (high_handle, &high_before),
        (high_handle, &high_before),
        &mut desktop,
        /*phase*/ 5,
    )?;
    drop(operation);
    ensure!(
        TokenSnapshot::read(high_handle)? == high_before,
        "parent_token_changed"
    );
    ensure!(
        TokenSnapshot::read(medium_handle)? == medium_before,
        "linked_token_changed"
    );
    Ok(())
}

#[test]
#[ignore = "owned child of the explicitly selected real split-token qualification"]
fn split_token_mutex_child() -> Result<()> {
    let configuration = std::env::var(CHILD_ENV)
        .map_err(|_| anyhow::anyhow!("owned_child_configuration_required"))?;
    let config: ChildConfig = serde_json::from_str(&configuration)
        .map_err(|_| anyhow::anyhow!("owned_child_configuration_invalid"))?;
    ensure!(
        config.endpoint.ip().is_loopback(),
        "child_endpoint_not_loopback"
    );
    let mut stream = io_result(
        "connect_handshake",
        TcpStream::connect_timeout(&config.endpoint, HANDSHAKE),
    )?;
    let mut hello = [0; 36];
    hello[..32].copy_from_slice(&config.nonce);
    hello[32..].copy_from_slice(&std::process::id().to_le_bytes());
    write_bytes(&mut stream, &hello)?;
    expect(&mut stream, START)?;
    let result = (|| -> Result<()> {
        let token = process_token(unsafe { GetCurrentProcess() }, TOKEN_QUERY)?;
        let snapshot = TokenSnapshot::read(token.as_raw_handle() as HANDLE)?;
        ensure!(
            snapshot.elevation == config.elevation && snapshot.integrity == config.integrity,
            "child_token_identity"
        );
        let retained = open_test_mutex(&config.mutex_name, config.role)?;
        let raw = retained.as_raw_handle() as HANDLE;
        match config.role {
            Role::Creator => {
                let owner = acquire_named_mutex(&config.mutex_name)?;
                report(&mut stream, HELD, /*code*/ 0)?;
                expect(&mut stream, RELEASE)?;
                drop(owner);
                report(&mut stream, RELEASED, /*code*/ 0)?;
                expect(&mut stream, FINISH)?;
                let wait = wait(raw, /*milliseconds*/ 0)?;
                ensure!(wait == WAIT_OBJECT_0, "creator_final_probe: result={wait}");
                win_ok("creator_release_probe", unsafe { ReleaseMutex(raw) })?;
            }
            Role::Contender => {
                let wait = wait(raw, /*milliseconds*/ 0)?;
                ensure!(wait == WAIT_TIMEOUT, "contender_probe: result={wait}");
                report(&mut stream, BLOCKED, /*code*/ 0)?;
                expect(&mut stream, ACQUIRE)?;
                let owner = acquire_named_mutex(&config.mutex_name)?;
                report(&mut stream, ACQUIRED, /*code*/ 0)?;
                expect(&mut stream, FINISH)?;
                drop(owner);
            }
        }
        report(&mut stream, DONE, /*code*/ 0)?;
        drop(retained);
        Ok(())
    })();
    if let Err(error) = &result {
        let code = error
            .downcast_ref::<NativeError>()
            .map(|failure| failure.code)
            .or_else(|| {
                error
                    .downcast_ref::<std::io::Error>()
                    .and_then(std::io::Error::raw_os_error)
            })
            .unwrap_or(/*default*/ -1);
        let _ = report(&mut stream, FAILED, code);
    }
    result
}
