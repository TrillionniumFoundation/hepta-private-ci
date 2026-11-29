use super::RunnerLogonError;
use super::retry_runner_spawn_once;
use crate::account_lease::AccountLease;
use crate::identity::SandboxCreds;
use crate::setup_process::SetupProcess;
use crate::winutil::resolve_sid;
use crate::winutil::string_from_sid_bytes;
use crate::winutil::to_wide;
use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use rand::RngCore;
use rand::SeedableRng;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::process::Command;
use windows_sys::Win32::Foundation::ERROR_MEMBER_IN_ALIAS;
use windows_sys::Win32::Foundation::FALSE;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::TRUE;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::NetworkManagement::NetManagement::LOCALGROUP_MEMBERS_INFO_3;
use windows_sys::Win32::NetworkManagement::NetManagement::NERR_Success;
use windows_sys::Win32::NetworkManagement::NetManagement::NetLocalGroupAddMembers;
use windows_sys::Win32::NetworkManagement::NetManagement::NetUserAdd;
use windows_sys::Win32::NetworkManagement::NetManagement::NetUserDel;
use windows_sys::Win32::NetworkManagement::NetManagement::NetUserSetInfo;
use windows_sys::Win32::NetworkManagement::NetManagement::UF_DONT_EXPIRE_PASSWD;
use windows_sys::Win32::NetworkManagement::NetManagement::UF_SCRIPT;
use windows_sys::Win32::NetworkManagement::NetManagement::USER_INFO_1;
use windows_sys::Win32::NetworkManagement::NetManagement::USER_INFO_1003;
use windows_sys::Win32::NetworkManagement::NetManagement::USER_PRIV_USER;
use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;
use windows_sys::Win32::System::Threading::CREATE_UNICODE_ENVIRONMENT;
use windows_sys::Win32::System::Threading::CreateEventW;
use windows_sys::Win32::System::Threading::CreateProcessWithLogonW;
use windows_sys::Win32::System::Threading::PROCESS_INFORMATION;
use windows_sys::Win32::System::Threading::STARTUPINFOW;
use windows_sys::Win32::System::Threading::SetEvent;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

struct FreshAccount {
    name: String,
    sid: Vec<u8>,
    deleted: bool,
}

impl FreshAccount {
    fn create(password: &str, rng: &mut rand::rngs::SmallRng) -> Result<Self> {
        let name = format!("HiaL{:012x}", rng.next_u64() & 0xffff_ffff_ffff);
        let wide = to_wide(&name);
        let password = to_wide(password);
        let info = USER_INFO_1 {
            usri1_name: wide.as_ptr().cast_mut(),
            usri1_password: password.as_ptr().cast_mut(),
            usri1_priv: USER_PRIV_USER,
            usri1_flags: UF_SCRIPT | UF_DONT_EXPIRE_PASSWD,
            ..unsafe { std::mem::zeroed() }
        };
        let result = unsafe {
            NetUserAdd(
                std::ptr::null(),
                /*level*/ 1,
                std::ptr::from_ref(&info).cast(),
                std::ptr::null_mut(),
            )
        };
        anyhow::ensure!(result == NERR_Success, "fresh account creation: {result}");
        let mut account = Self {
            name,
            sid: Vec::new(),
            deleted: false,
        };
        account.sid = resolve_sid(&account.name)?;
        // Resolve the built-in group by SID so the fixture is locale independent.
        let output = Command::new("powershell.exe")
            .args([
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "([Security.Principal.SecurityIdentifier]'S-1-5-32-545').Translate([Security.Principal.NTAccount]).Value",
            ])
            .output()?;
        anyhow::ensure!(output.status.success(), "resolve local Users group");
        let group = String::from_utf8(output.stdout)?;
        let group = to_wide(group.trim().rsplit('\\').next().context("Users group")?);
        let member = LOCALGROUP_MEMBERS_INFO_3 {
            lgrmi3_domainandname: wide.as_ptr().cast_mut(),
        };
        let result = unsafe {
            NetLocalGroupAddMembers(
                std::ptr::null(),
                group.as_ptr(),
                /*level*/ 3,
                std::ptr::from_ref(&member).cast(),
                /*totalentries*/ 1,
            )
        };
        anyhow::ensure!(
            result == NERR_Success || result == ERROR_MEMBER_IN_ALIAS,
            "fresh Users membership: {result}"
        );
        Ok(account)
    }

    fn rotate(&self, password: &str) -> Result<()> {
        anyhow::ensure!(resolve_sid(&self.name)? == self.sid, "fixture SID changed");
        let name = to_wide(&self.name);
        let password = to_wide(password);
        let info = USER_INFO_1003 {
            usri1003_password: password.as_ptr().cast_mut(),
        };
        let result = unsafe {
            NetUserSetInfo(
                std::ptr::null(),
                name.as_ptr(),
                /*level*/ 1003,
                std::ptr::from_ref(&info).cast(),
                std::ptr::null_mut(),
            )
        };
        anyhow::ensure!(result == NERR_Success, "owned account rotation: {result}");
        Ok(())
    }

    fn delete(&mut self) -> Result<()> {
        anyhow::ensure!(resolve_sid(&self.name)? == self.sid, "cleanup SID changed");
        let result = unsafe { NetUserDel(std::ptr::null(), to_wide(&self.name).as_ptr()) };
        anyhow::ensure!(result == NERR_Success, "owned account cleanup: {result}");
        self.deleted = true;
        Ok(())
    }
}

impl Drop for FreshAccount {
    fn drop(&mut self) {
        if !self.deleted
            && let Err(error) = self.delete()
        {
            eprintln!("owned fixture account cleanup failed: {error}");
        }
    }
}

fn launch(credentials: SandboxCreds) -> Result<()> {
    let system = std::env::var("SystemRoot").context("Windows system directory")?;
    let directory = to_wide(format!("{system}\\System32"));
    let application = to_wide(format!("{system}\\System32\\cmd.exe"));
    let mut command = to_wide(format!("\"{system}\\System32\\cmd.exe\" /d /c exit 0"));
    let mut startup: STARTUPINFOW = unsafe { std::mem::zeroed() };
    startup.cb = std::mem::size_of::<STARTUPINFOW>() as u32;
    let mut process: PROCESS_INFORMATION = unsafe { std::mem::zeroed() };
    let result = unsafe {
        CreateProcessWithLogonW(
            to_wide(credentials.username).as_ptr(),
            to_wide(".").as_ptr(),
            to_wide(credentials.password).as_ptr(),
            /*dwlogonflags*/ 0,
            application.as_ptr(),
            command.as_mut_ptr(),
            CREATE_NO_WINDOW | CREATE_UNICODE_ENVIRONMENT,
            std::ptr::null(),
            directory.as_ptr(),
            &startup,
            &mut process,
        )
    };
    if result == 0 {
        return Err(RunnerLogonError {
            code: unsafe { GetLastError() },
        }
        .into());
    }
    let _thread = unsafe { OwnedHandle::from_raw_handle(process.hThread as _) };
    let handle = unsafe { OwnedHandle::from_raw_handle(process.hProcess as _) };
    let code = SetupProcess::new(handle).wait()?;
    anyhow::ensure!(code == 0, "real logged-on child exit: {code}");
    Ok(())
}

#[test]
fn one_refresh_and_second_real_logon_exclude_another_home_rotation() -> Result<()> {
    let home = tempfile::TempDir::new()?;
    let other_home = tempfile::TempDir::new()?;
    let mut rng = rand::rngs::SmallRng::from_entropy();
    let passwords: Vec<_> = (0..4)
        .map(|_| format!("Aa9!{:016x}{:016x}Zz?", rng.next_u64(), rng.next_u64()))
        .collect();
    let mut account = FreshAccount::create(&passwords[1], &mut rng)?;
    let event_name = format!("Global\\{}Ready", account.name);
    let raw = unsafe {
        CreateEventW(
            std::ptr::null_mut(),
            TRUE,
            FALSE,
            to_wide(&event_name).as_ptr(),
        )
    };
    anyhow::ensure!(raw != 0, "owned rotation readiness event");
    let _event = unsafe { OwnedHandle::from_raw_handle(raw as _) };
    let attempt_name = format!("Global\\{}Attempt", account.name);
    let attempt = unsafe {
        CreateEventW(
            std::ptr::null_mut(),
            TRUE,
            FALSE,
            to_wide(&attempt_name).as_ptr(),
        )
    };
    anyhow::ensure!(attempt != 0, "owned rotation attempt event");
    let _attempt = unsafe { OwnedHandle::from_raw_handle(attempt as _) };
    let result_file = other_home.path().join("rotation.txt");
    let observation_file = other_home.path().join("rotation-observations.txt");
    let mut contender = None;
    let mut observations = Vec::new();
    let mut refreshes = 0;
    let result = retry_runner_spawn_once(
        SandboxCreds {
            username: account.name.clone(),
            password: passwords[0].clone(),
        },
        &["cmd.exe".to_string()],
        |credentials| {
            if observations.len() == 1 {
                // The nested refresh lease has returned. The competing process
                // now probes the outer transaction lease, before real logon #2.
                assert_ne!(unsafe { SetEvent(attempt) }, 0);
                assert_eq!(
                    unsafe {
                        WaitForSingleObject(raw, /*dwmilliseconds*/ 10_000)
                    },
                    WAIT_OBJECT_0,
                    "owned rotation stages: {:?}",
                    std::fs::read_to_string(&observation_file)
                );
            }
            let result = launch(credentials);
            observations.push(
                result
                    .as_ref()
                    .err()
                    .and_then(|error| error.downcast_ref::<RunnerLogonError>())
                    .map_or(/*default*/ 0, |error| error.code),
            );
            result
        },
        || {
            refreshes += 1;
            let _nested = AccountLease::acquire()?;
            account.rotate(&passwords[2])?;
            std::fs::write(home.path().join("refreshed"), &account.sid)?;
            let child = Command::new("powershell.exe")
                .args(["-NoProfile", "-NonInteractive", "-Command", ROTATOR])
                .env("CODEX_HOME", other_home.path())
                .env("HIA_LEASE_ACCOUNT", &account.name)
                .env("HIA_LEASE_PASSWORD", &passwords[3])
                .env("HIA_LEASE_EVENT", &event_name)
                .env("HIA_LEASE_ATTEMPT", &attempt_name)
                .env(
                    "HIA_LEASE_SID",
                    string_from_sid_bytes(&account.sid).map_err(anyhow::Error::msg)?,
                )
                .env("HIA_LEASE_RESULT", &result_file)
                .env("HIA_LEASE_OBSERVATIONS", &observation_file)
                .spawn()?;
            contender = Some(SetupProcess::new(child.into()));
            Ok(SandboxCreds {
                username: account.name.clone(),
                password: passwords[2].clone(),
            })
        },
    );
    // The contender needs the lease. Join it only after the retry transaction
    // has returned and dropped its thread-bound guard, including error paths.
    let contender_code = contender
        .as_mut()
        .context("actual other-home process")?
        .wait()?;
    let observed_rotation = std::fs::read_to_string(&result_file)?;
    let latest = launch(SandboxCreds {
        username: account.name.clone(),
        password: passwords[3].clone(),
    });
    account.delete()?;
    if let Some(path) = std::env::var_os("CODEX_ACCOUNT_LEASE_TEST_REPORT") {
        let report = serde_json::json!({
            "schema": "codex.windows.account-lease-actual-race.v1",
            "account": account.name,
            "sid": string_from_sid_bytes(&account.sid).map_err(anyhow::Error::msg)?,
            "home": home.path(),
            "other_home": other_home.path(),
            "spawn_windows_errors": observations,
            "refreshes": refreshes,
            "contender_exit_code": contender_code,
            "contender_observation": observed_rotation,
            "retry_succeeded": result.is_ok(),
            "latest_password_logon_succeeded": latest.is_ok(),
            "owned_account_deleted": account.deleted,
            "lease_released": !AccountLease::held_by_current_thread(),
        });
        std::fs::write(path, serde_json::to_vec_pretty(&report)?)?;
    }
    result?;
    latest?;
    assert_eq!(
        (observations, refreshes, contender_code),
        (vec![1326, 0], 1, 0)
    );
    assert_eq!(observed_rotation, "blocked,rotated");
    assert!(!AccountLease::held_by_current_thread());
    Ok(())
}

const ROTATOR: &str = r#"
$ErrorActionPreference='Stop'
$clock=[Diagnostics.Stopwatch]::StartNew()
function Observe([string]$phase) {
 try {[IO.File]::AppendAllText($env:HIA_LEASE_OBSERVATIONS, "$($clock.ElapsedMilliseconds) $phase`n")}
 catch {[Console]::Error.WriteLine("owned rotation observation failed: $($_.Exception.Message)")}
}
Observe 'powershell-started'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class OwnedAccountRotation {
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
 public struct Password { [MarshalAs(UnmanagedType.LPWStr)] public string Value; }
 [DllImport("Netapi32.dll",CharSet=CharSet.Unicode)]
 public static extern uint NetUserSetInfo(string server,string user,uint level,ref Password password,out uint error);
}
'@
Observe 'interop-compiled'
$mutex=[Threading.Mutex]::new($false,'Global\CodexSandboxAccountCredentials')
$event=[Threading.EventWaitHandle]::OpenExisting($env:HIA_LEASE_EVENT)
$attempt=[Threading.EventWaitHandle]::OpenExisting($env:HIA_LEASE_ATTEMPT)
Observe 'handles-open'
$owned=$false
try {
 if(-not $attempt.WaitOne(10000)){throw 'owned second-logon attempt did not arrive'}
 Observe 'second-logon-attempt-observed'
 $owned=$mutex.WaitOne(0)
 $state=if($owned){'acquired'}else{'blocked'}
 Observe "lease-probe-$state"
 if(-not $owned){$null=$event.Set();$owned=$mutex.WaitOne(10000)}
 if(-not $owned){throw 'owned rotation lease timed out'}
 Observe 'lease-acquired'
 $sid=([Security.Principal.NTAccount]::new([Environment]::MachineName,$env:HIA_LEASE_ACCOUNT)).Translate([Security.Principal.SecurityIdentifier]).Value
 if($sid -ne $env:HIA_LEASE_SID){throw 'owned rotation SID changed'}
 $password=[OwnedAccountRotation+Password]::new()
 $password.Value=$env:HIA_LEASE_PASSWORD
 [uint32]$parameter=0
 $status=[OwnedAccountRotation]::NetUserSetInfo($null,$env:HIA_LEASE_ACCOUNT,1003,[ref]$password,[ref]$parameter)
 if($status -ne 0){throw "owned rotation failed: $status/$parameter"}
 Observe 'password-rotated'
 [IO.File]::WriteAllText($env:HIA_LEASE_RESULT,"$state,rotated")
 $null=$event.Set()
} finally {if($owned){$mutex.ReleaseMutex()};$attempt.Dispose();$event.Dispose();$mutex.Dispose()}
"#;
