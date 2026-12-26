//! Synchronous nonblocking local byte pipes for the native worker.
//!
//! Every parent I/O handle is created with PIPE_NOWAIT. No operation has a
//! pending OVERLAPPED or a borrowed buffer after it returns. The child receives
//! distinct blocking endpoints; it cannot change the parent's wait mode.

use std::io;
use std::io::Read;
use std::io::Write;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::ptr;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use windows_sys::Win32::Foundation::ERROR_BROKEN_PIPE;
use windows_sys::Win32::Foundation::ERROR_NO_DATA;
use windows_sys::Win32::Foundation::ERROR_PIPE_CONNECTED;
use windows_sys::Win32::Foundation::GENERIC_READ;
use windows_sys::Win32::Foundation::GENERIC_WRITE;
use windows_sys::Win32::Foundation::GetHandleInformation;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HANDLE_FLAG_INHERIT;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Storage::FileSystem::CreateFileW;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_FIRST_PIPE_INSTANCE;
use windows_sys::Win32::Storage::FileSystem::FILE_READ_ATTRIBUTES;
use windows_sys::Win32::Storage::FileSystem::OPEN_EXISTING;
use windows_sys::Win32::Storage::FileSystem::PIPE_ACCESS_DUPLEX;
use windows_sys::Win32::Storage::FileSystem::ReadFile;
use windows_sys::Win32::Storage::FileSystem::WriteFile;
use windows_sys::Win32::System::Pipes::ConnectNamedPipe;
use windows_sys::Win32::System::Pipes::CreateNamedPipeW;
use windows_sys::Win32::System::Pipes::GetNamedPipeClientProcessId;
use windows_sys::Win32::System::Pipes::GetNamedPipeHandleStateW;
use windows_sys::Win32::System::Pipes::PIPE_NOWAIT;
use windows_sys::Win32::System::Pipes::PIPE_READMODE_BYTE;
use windows_sys::Win32::System::Pipes::PIPE_READMODE_MESSAGE;
use windows_sys::Win32::System::Pipes::PIPE_REJECT_REMOTE_CLIENTS;
use windows_sys::Win32::System::Pipes::PIPE_TYPE_BYTE;

static PIPE_SEQUENCE: AtomicU64 = AtomicU64::new(/*v*/ 0);

enum ChildDirection {
    Read,
    Write,
}

pub(super) struct Pipes {
    stdin: PipeWriter,
    stdout: PipeReader,
    stderr: PipeReader,
}

impl Pipes {
    pub(super) fn configure(command: &mut Command) -> Result<Self, String> {
        let (stdin, child_stdin) = pipe_pair(ChildDirection::Read).map_err(|e| e.to_string())?;
        let (stdout, child_stdout) = pipe_pair(ChildDirection::Write).map_err(|e| e.to_string())?;
        let (stderr, child_stderr) = pipe_pair(ChildDirection::Write).map_err(|e| e.to_string())?;
        // OwnedHandle -> Stdio is the standard direct Handle path, not the
        // ChildStdout/ChildStdin pipe-relay path. All six originals are
        // non-inheritable. Command duplicates only its three child endpoints
        // as inheritable while holding the standard library's spawn lock.
        command
            .stdin(Stdio::from(child_stdin))
            .stdout(Stdio::from(child_stdout))
            .stderr(Stdio::from(child_stderr));
        Ok(Self {
            stdin: PipeWriter(stdin),
            stdout: PipeReader(stdout),
            stderr: PipeReader(stderr),
        })
    }

    pub(super) fn into_io(
        self,
        child: &mut Child,
    ) -> Result<(PipeWriter, PipeReader, PipeReader), String> {
        if child.stdin.is_some() || child.stdout.is_some() || child.stderr.is_some() {
            return Err("native child unexpectedly exposes ordinary pipe endpoints".to_string());
        }
        Ok((self.stdin, self.stdout, self.stderr))
    }
}

pub(super) struct PipeReader(OwnedHandle);
pub(super) struct PipeWriter(OwnedHandle);

fn pipe_pair(direction: ChildDirection) -> io::Result<(OwnedHandle, OwnedHandle)> {
    let sequence = PIPE_SEQUENCE
        .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
            value.checked_add(/*rhs*/ 1)
        })
        .map_err(|_| io::Error::other("native pipe name sequence exhausted"))?;
    let name: Vec<u16> = format!(
        r"\\.\pipe\hepta-native-memory-{}-{sequence}",
        std::process::id(),
    )
    .encode_utf16()
    .chain(std::iter::once(/*value*/ 0))
    .collect();
    // A live first-instance server and one maximum instance prevent a
    // different server from replacing this endpoint between creation/open.
    // The client PID below is verified before any request byte or child spawn.
    // The name is a collision key, never an authorization credential.
    let server_raw = unsafe {
        CreateNamedPipeW(
            name.as_ptr(),
            PIPE_ACCESS_DUPLEX | FILE_FLAG_FIRST_PIPE_INSTANCE,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_NOWAIT | PIPE_REJECT_REMOTE_CLIENTS,
            /*nmaxinstances*/ 1,
            /*noutbuffersize*/ 65_536,
            /*ninbuffersize*/ 65_536,
            /*ndefaulttimeout*/ 0,
            /*lpsecurityattributes*/ ptr::null(),
        )
    };
    let server = owned(server_raw)?;
    let child_access = match direction {
        ChildDirection::Read => GENERIC_READ,
        ChildDirection::Write => GENERIC_WRITE,
    } | FILE_READ_ATTRIBUTES;
    // Local CreateFile fails when the one instance is occupied; there is no
    // WaitNamedPipe, retry, remote path or wait-mode fallback.
    let client_raw = unsafe {
        CreateFileW(
            name.as_ptr(),
            child_access,
            /*dwsharemode*/ 0,
            /*lpsecurityattributes*/ ptr::null(),
            OPEN_EXISTING,
            /*dwflagsandattributes*/ 0,
            /*htemplatefile*/ 0,
        )
    };
    let client = owned(client_raw)?;
    let connected = unsafe { ConnectNamedPipe(raw(&server), ptr::null_mut()) };
    let connection_error = io::Error::last_os_error();
    if connected != 0 || connection_error.raw_os_error() != Some(ERROR_PIPE_CONNECTED as i32) {
        // In nonblocking mode only ERROR_PIPE_CONNECTED proves a connected
        // client; a successful call can merely make an instance available.
        return Err(io::Error::other(format!(
            "native pipe was not connected: {connection_error}"
        )));
    }
    let mut client_pid = 0;
    if unsafe { GetNamedPipeClientProcessId(raw(&server), &mut client_pid) } == 0 {
        return Err(io::Error::last_os_error());
    }
    if client_pid != std::process::id() {
        return Err(io::Error::other(
            "native pipe client differs from creating process",
        ));
    }
    for handle in [&server, &client] {
        let mut flags = 0;
        if unsafe { GetHandleInformation(raw(handle), &mut flags) } == 0 {
            return Err(io::Error::last_os_error());
        }
        if flags & HANDLE_FLAG_INHERIT != 0 {
            return Err(io::Error::other(
                "native pipe original must not be inheritable",
            ));
        }
    }
    let server_state = state(&server)?;
    let client_state = state(&client)?;
    if server_state & (PIPE_NOWAIT | PIPE_READMODE_MESSAGE) != PIPE_NOWAIT
        || client_state & (PIPE_NOWAIT | PIPE_READMODE_MESSAGE) != 0
    {
        return Err(io::Error::other(
            "native pipe wait/read modes differ from requested modes",
        ));
    }
    Ok((server, client))
}

fn raw(handle: &OwnedHandle) -> HANDLE {
    handle.as_raw_handle() as HANDLE
}

fn owned(handle: HANDLE) -> io::Result<OwnedHandle> {
    if handle == INVALID_HANDLE_VALUE {
        Err(io::Error::last_os_error())
    } else {
        // SAFETY: each successful API call transfers one new handle here.
        Ok(unsafe { OwnedHandle::from_raw_handle(handle as _) })
    }
}

fn state(handle: &OwnedHandle) -> io::Result<u32> {
    let mut state = 0;
    let success = unsafe {
        GetNamedPipeHandleStateW(
            raw(handle),
            &mut state,
            ptr::null_mut(),
            ptr::null_mut(),
            ptr::null_mut(),
            ptr::null_mut(),
            /*nmaxusernamesize*/ 0,
        )
    };
    if success == 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(state)
    }
}

impl Read for PipeReader {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        if buffer.is_empty() {
            return Ok(0);
        }
        let length = u32::try_from(buffer.len()).map_err(|_| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "native pipe read buffer too large",
            )
        })?;
        let mut read = 0;
        // SAFETY: this handle was verified synchronous + PIPE_NOWAIT; the
        // writable buffer remains valid for the whole immediate call. There
        // is no pending OVERLAPPED operation retaining a pointer to it.
        let success = unsafe {
            ReadFile(
                raw(&self.0),
                buffer.as_mut_ptr(),
                length,
                &mut read,
                ptr::null_mut(),
            )
        };
        if success != 0 {
            if read == 0 {
                // Zero bytes are not proof that every writer reference closed.
                return Err(io::ErrorKind::WouldBlock.into());
            }
            return Ok(read as usize);
        }
        let error = io::Error::last_os_error();
        match error.raw_os_error() {
            Some(code) if code == ERROR_NO_DATA as i32 => Err(io::ErrorKind::WouldBlock.into()),
            Some(code) if code == ERROR_BROKEN_PIPE as i32 => Ok(0),
            _ => Err(error),
        }
    }
}

impl Write for PipeWriter {
    fn write(&mut self, buffer: &[u8]) -> io::Result<usize> {
        if buffer.is_empty() {
            return Ok(0);
        }
        let length = u32::try_from(buffer.len()).map_err(|_| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "native pipe write buffer too large",
            )
        })?;
        let mut written = 0;
        // PIPE_NOWAIT byte writes report the bytes actually accepted, which
        // can be a strict prefix or zero when the peer has filled the buffer.
        let success = unsafe {
            WriteFile(
                raw(&self.0),
                buffer.as_ptr(),
                length,
                &mut written,
                ptr::null_mut(),
            )
        };
        if success == 0 {
            return Err(io::Error::last_os_error());
        }
        if written == 0 {
            Err(io::ErrorKind::WouldBlock.into())
        } else {
            Ok(written as usize)
        }
    }

    fn flush(&mut self) -> io::Result<()> {
        // There is no userspace buffering. FlushFileBuffers would wait for
        // the child to read and is intentionally not part of this protocol.
        Ok(())
    }
}
