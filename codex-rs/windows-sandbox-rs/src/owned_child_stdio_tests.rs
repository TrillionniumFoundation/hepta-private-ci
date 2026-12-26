use super::OwnedChildStdio;
use crate::process::ConsoleMode;
use crate::process::StderrMode;
use crate::process::StdinMode;
use crate::process::spawn_process_with_pipes;
use crate::token::get_current_token_for_restriction;
use anyhow::Result;
use anyhow::bail;
use anyhow::ensure;
use pretty_assertions::assert_eq;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use windows_sys::Win32::Foundation::CloseHandle;
use windows_sys::Win32::Foundation::ERROR_INSUFFICIENT_BUFFER;
use windows_sys::Win32::Foundation::GetHandleInformation;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::HANDLE_FLAG_INHERIT;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::Security::CreateRestrictedToken;
use windows_sys::Win32::Security::DISABLE_MAX_PRIVILEGE;
use windows_sys::Win32::Security::GetLengthSid;
use windows_sys::Win32::Security::GetTokenInformation;
use windows_sys::Win32::Security::IsValidSid;
use windows_sys::Win32::Security::SECURITY_ATTRIBUTES;
use windows_sys::Win32::Security::SID;
use windows_sys::Win32::Security::SID_AND_ATTRIBUTES;
use windows_sys::Win32::Security::TOKEN_GROUPS;
use windows_sys::Win32::Security::TOKEN_INFORMATION_CLASS;
use windows_sys::Win32::Security::TOKEN_USER;
use windows_sys::Win32::Security::TokenGroups;
use windows_sys::Win32::Security::TokenRestrictedSids;
use windows_sys::Win32::Security::TokenUser;
use windows_sys::Win32::Storage::FileSystem::ReadFile;
use windows_sys::Win32::System::Pipes::CreatePipe;
use windows_sys::Win32::System::Pipes::PeekNamedPipe;
use windows_sys::Win32::System::SystemServices::SE_GROUP_ENABLED;
use windows_sys::Win32::System::SystemServices::SE_GROUP_LOGON_ID;
use windows_sys::Win32::System::SystemServices::SE_GROUP_USE_FOR_DENY_ONLY;
use windows_sys::Win32::System::Threading::CreateEventW;
use windows_sys::Win32::System::Threading::GetExitCodeProcess;
use windows_sys::Win32::System::Threading::SetEvent;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

fn pipe() -> Result<(OwnedHandle, OwnedHandle)> {
    let mut read = 0;
    let mut write = 0;
    ensure!(
        unsafe {
            CreatePipe(
                &mut read,
                &mut write,
                std::ptr::null_mut(),
                /*nsize*/ 0,
            )
        } != 0
    );
    Ok(unsafe {
        (
            OwnedHandle::from_raw_handle(read as _),
            OwnedHandle::from_raw_handle(write as _),
        )
    })
}

fn flags(handle: HANDLE) -> Result<u32> {
    let mut flags = 0;
    ensure!(unsafe { GetHandleInformation(handle, &mut flags) } != 0);
    Ok(flags)
}

// Test-only transport fixture. These buffers hold only token information from
// this process; no SID, ACL, group attribute, or production admission is changed.
struct FixtureTokenInfo {
    words: Vec<usize>,
    returned: usize,
}

impl FixtureTokenInfo {
    fn query(token: HANDLE, class: TOKEN_INFORMATION_CLASS) -> Result<Self> {
        const MAX_TOKEN_INFO_BYTES: u32 = 1024 * 1024;
        let mut needed = 0;
        let sized = unsafe {
            GetTokenInformation(
                token,
                class,
                std::ptr::null_mut(),
                /*tokeninformationlength*/ 0,
                &mut needed,
            )
        };
        let size_error = std::io::Error::last_os_error();
        ensure!(
            sized == 0
                && size_error.raw_os_error() == Some(ERROR_INSUFFICIENT_BUFFER as i32)
                && needed != 0
                && needed <= MAX_TOKEN_INFO_BYTES,
            "size stdio fixture token information within 1 MiB: {size_error}"
        );
        let count = (needed as usize).div_ceil(std::mem::size_of::<usize>());
        let mut words = Vec::new();
        words.try_reserve_exact(count)?;
        words.resize(count, /*value*/ 0usize);
        let mut returned = 0;
        let queried = unsafe {
            GetTokenInformation(
                token,
                class,
                words.as_mut_ptr().cast(),
                needed,
                &mut returned,
            )
        };
        ensure!(
            queried != 0,
            "read stdio fixture token information: {}",
            std::io::Error::last_os_error()
        );
        ensure!(
            returned != 0 && returned <= needed,
            "stdio fixture token information returned an invalid length"
        );
        Ok(Self {
            words,
            returned: returned as usize,
        })
    }

    // Only Win32 POD headers (u32, TOKEN_USER, SID_AND_ATTRIBUTES) are read.
    fn header<T: Copy>(&self, offset: usize) -> Result<T> {
        ensure!(
            offset <= self.returned && std::mem::size_of::<T>() <= self.returned - offset,
            "stdio fixture token header is outside its returned buffer"
        );
        Ok(unsafe {
            self.words
                .as_ptr()
                .cast::<u8>()
                .add(offset)
                .cast::<T>()
                .read_unaligned()
        })
    }

    fn sid(&self, sid: *mut std::ffi::c_void) -> Result<*mut std::ffi::c_void> {
        let start = self.words.as_ptr() as usize;
        let address = sid as usize;
        let header = std::mem::offset_of!(SID, SubAuthority);
        ensure!(
            address >= start && address.is_multiple_of(std::mem::align_of::<u32>()),
            "stdio fixture SID pointer is outside or unaligned"
        );
        let offset = address - start;
        ensure!(
            offset <= self.returned && header <= self.returned - offset,
            "stdio fixture SID header is outside its returned buffer"
        );
        let count = unsafe { *self.words.as_ptr().cast::<u8>().add(offset + 1) } as usize;
        let length = header + count * std::mem::size_of::<u32>();
        ensure!(
            length <= self.returned - offset,
            "stdio fixture SID body is outside its returned buffer"
        );
        ensure!(
            unsafe { IsValidSid(sid) } != 0 && unsafe { GetLengthSid(sid) } as usize == length,
            "stdio fixture SID is invalid"
        );
        Ok(sid)
    }

    fn groups(&self) -> Result<Vec<SID_AND_ATTRIBUTES>> {
        let count = self.header::<u32>(/*offset*/ 0)? as usize;
        if count == 0 {
            return Ok(Vec::new());
        }
        let offset = std::mem::offset_of!(TOKEN_GROUPS, Groups);
        let stride = std::mem::size_of::<SID_AND_ATTRIBUTES>();
        ensure!(
            offset <= self.returned && count <= (self.returned - offset) / stride,
            "stdio fixture group array is outside its returned buffer"
        );
        (0..count)
            .map(|index| self.header::<SID_AND_ATTRIBUTES>(offset + index * stride))
            .collect()
    }
}

fn own_process_stdio_fixture_token() -> Result<OwnedHandle> {
    let base = unsafe { OwnedHandle::from_raw_handle(get_current_token_for_restriction()? as _) };
    let raw = base.as_raw_handle() as HANDLE;
    // CreateRestrictedToken intersects an already restricted parent's list.
    // That is a different fixture environment; fail explicitly, without a
    // privileged fallback, group changes, or a successful skipped test.
    let existing = FixtureTokenInfo::query(raw, TokenRestrictedSids)?;
    ensure!(
        existing.groups()?.is_empty(),
        "stdio transport fixture requires an unrestricted parent token"
    );
    let user = FixtureTokenInfo::query(raw, TokenUser)?;
    let groups = FixtureTokenInfo::query(raw, TokenGroups)?;
    let user_entry = user.header::<TOKEN_USER>(/*offset*/ 0)?.User;
    ensure!(
        user_entry.Attributes & (SE_GROUP_USE_FOR_DENY_ONLY as u32) == 0,
        "stdio transport fixture user is deny-only"
    );
    let mut restricting = vec![SID_AND_ATTRIBUTES {
        Sid: user.sid(user_entry.Sid)?,
        Attributes: 0,
    }];
    let mut has_logon = false;
    for entry in groups.groups()? {
        let enabled = entry.Attributes & (SE_GROUP_ENABLED as u32) != 0
            && entry.Attributes & (SE_GROUP_USE_FOR_DENY_ONLY as u32) == 0;
        let logon = entry.Attributes & (SE_GROUP_LOGON_ID as u32) == SE_GROUP_LOGON_ID as u32;
        ensure!(!logon || enabled, "stdio fixture logon SID is not enabled");
        if enabled {
            restricting.push(SID_AND_ATTRIBUTES {
                Sid: groups.sid(entry.Sid)?,
                Attributes: 0,
            });
            has_logon |= logon;
        }
    }
    ensure!(has_logon, "stdio fixture token has no enabled logon SID");
    // Keep the same own-process positive identities for the second DACL check,
    // including the actual logon SID required by current desktop admission.
    // This tests handle transport, not filesystem isolation qualification.
    let mut restricted = 0;
    let created = unsafe {
        CreateRestrictedToken(
            raw,
            DISABLE_MAX_PRIVILEGE,
            /*disablesidcount*/ 0,
            std::ptr::null(),
            /*deleteprivilegecount*/ 0,
            std::ptr::null(),
            u32::try_from(restricting.len())?,
            restricting.as_ptr(),
            &mut restricted,
        )
    };
    ensure!(
        created != 0,
        "create restricted stdio fixture token: {}",
        std::io::Error::last_os_error()
    );
    // user/groups own all referenced SID bytes until token creation returns.
    Ok(unsafe { OwnedHandle::from_raw_handle(restricted as _) })
}

#[test]
fn duplicates_exact_endpoints_without_changing_caller_inheritance() -> Result<()> {
    let (read, write) = pipe()?;
    let read = read.as_raw_handle() as HANDLE;
    let write = write.as_raw_handle() as HANDLE;
    let stdio = OwnedChildStdio::duplicate(Some((read, write, write)))?;
    assert_eq!(
        (flags(read)?, flags(write)?, stdio.handle_list().len()),
        (0, 0, 2)
    );
    assert_eq!(stdio.endpoints[1], stdio.endpoints[2]);
    for handle in stdio.handle_list() {
        assert_eq!(flags(handle)? & HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);
        assert!(![read, write].contains(&handle));
    }
    assert!(OwnedChildStdio::duplicate(Some((read, 0, write))).is_err());
    assert_eq!((flags(read)?, flags(write)?), (0, 0));
    let duplicates = stdio.handle_list();
    drop(stdio);
    for handle in duplicates {
        assert!(flags(handle).is_err());
    }
    Ok(())
}

#[test]
fn stdio_does_not_inherit_unrelated_sentinel() -> Result<()> {
    const CHILD: &str = "HEPTA_STDIO_SENTINEL_CHILD";
    const ATTEMPTED: &str = "HEPTA_STDIO_SENTINEL_ATTEMPTED";
    if let Ok(value) = std::env::var(CHILD) {
        let handle = value.parse::<isize>()?;
        // This deliberately attempts to mutate the parent's unrelated event.
        // The parent's observation, rather than a child-side handle number,
        // establishes whether the original kernel object was inherited.
        unsafe { SetEvent(handle) };
        println!("{ATTEMPTED}");
        return Ok(());
    }
    let security = SECURITY_ATTRIBUTES {
        nLength: std::mem::size_of::<SECURITY_ATTRIBUTES>() as u32,
        lpSecurityDescriptor: std::ptr::null_mut(),
        bInheritHandle: 1,
    };
    let raw = unsafe {
        CreateEventW(
            &security,
            /*bmanualreset*/ 1,
            /*binitialstate*/ 0,
            std::ptr::null(),
        )
    };
    ensure!(raw != 0);
    let sentinel = unsafe { OwnedHandle::from_raw_handle(raw as _) };
    let token = own_process_stdio_fixture_token()?;
    let executable = std::env::current_exe()?;
    let argv = vec![
        executable.to_string_lossy().into_owned(),
        "--exact".to_owned(),
        "process::owned_child_stdio::tests::stdio_does_not_inherit_unrelated_sentinel".to_owned(),
        "--nocapture".to_owned(),
    ];
    let mut environment = std::env::vars().collect::<std::collections::HashMap<_, _>>();
    environment.insert(CHILD.to_owned(), raw.to_string());
    let spawned = spawn_process_with_pipes(
        token.as_raw_handle() as HANDLE,
        &argv,
        &std::env::current_dir()?,
        &environment,
        StdinMode::Closed,
        StderrMode::MergeStdout,
        ConsoleMode::NoWindow,
        /*use_private_desktop*/ false,
        /*logs_base_dir*/ None,
    )?;
    let terminal = unsafe {
        WaitForSingleObject(spawned.process.hProcess, /*dwmilliseconds*/ 8000)
    };
    if terminal != WAIT_OBJECT_0 {
        let termination = spawned.job().terminate();
        unsafe {
            CloseHandle(spawned.process.hProcess);
            CloseHandle(spawned.process.hThread);
            CloseHandle(spawned.stdout_read);
        }
        termination?;
        bail!("stdio fixture child did not finish within its original wait budget: {terminal}");
    }
    let mut exit_code = 0;
    let observed = unsafe { GetExitCodeProcess(spawned.process.hProcess, &mut exit_code) };
    let mut available = 0;
    let peeked = unsafe {
        PeekNamedPipe(
            spawned.stdout_read,
            std::ptr::null_mut(),
            /*nbuffersize*/ 0,
            std::ptr::null_mut(),
            &mut available,
            std::ptr::null_mut(),
        )
    };
    let mut output = vec![
        0u8;
        if available <= 16 * 1024 {
            available as usize
        } else {
            0
        }
    ];
    let mut read = 0;
    // Read only the reported bytes after observing child termination. The
    // capture is limited to 16 KiB; no reader thread is created.
    let read_output = unsafe {
        ReadFile(
            spawned.stdout_read,
            output.as_mut_ptr(),
            output.len() as u32,
            &mut read,
            std::ptr::null_mut(),
        )
    };
    unsafe {
        CloseHandle(spawned.process.hProcess);
        CloseHandle(spawned.process.hThread);
        CloseHandle(spawned.stdout_read);
    }
    assert_eq!((terminal, observed, exit_code), (WAIT_OBJECT_0, 1, 0));
    assert_eq!((peeked, read_output), (1, 1));
    assert!(
        available <= 16 * 1024,
        "child stdout exceeded the 16 KiB budget"
    );
    assert!(String::from_utf8_lossy(&output[..read as usize]).contains(ATTEMPTED));
    assert_eq!(
        unsafe {
            WaitForSingleObject(
                sentinel.as_raw_handle() as HANDLE,
                /*dwmilliseconds*/ 0,
            )
        },
        WAIT_TIMEOUT
    );
    assert_eq!(flags(raw)? & HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT);
    Ok(())
}
