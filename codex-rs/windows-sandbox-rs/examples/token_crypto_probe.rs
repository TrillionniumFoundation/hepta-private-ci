//! Measure fresh crypto initialization with the original sandbox token APIs.
//! Results diagnose an existing failure; they are not a sandbox qualification.

#[cfg(not(windows))]
fn main() {
    eprintln!("this diagnostic requires Windows");
    std::process::exit(2);
}

#[cfg(windows)]
fn main() -> anyhow::Result<()> {
    windows::run()
}

#[cfg(windows)]
mod windows {
    use anyhow::Context;
    use anyhow::Result;
    use anyhow::ensure;
    use codex_windows_sandbox::ConsoleMode;
    use codex_windows_sandbox::LocalSid;
    use codex_windows_sandbox::StderrMode;
    use codex_windows_sandbox::StdinMode;
    use codex_windows_sandbox::create_readonly_token_with_caps_from;
    use codex_windows_sandbox::create_workspace_write_token_with_caps_from;
    use codex_windows_sandbox::get_current_token_for_restriction;
    use codex_windows_sandbox::spawn_process_with_pipes;
    use serde_json::Value;
    use serde_json::json;
    use std::collections::HashMap;
    use std::fs::File;
    use std::io::Read;
    use std::os::windows::io::AsRawHandle;
    use std::os::windows::io::FromRawHandle;
    use std::os::windows::io::OwnedHandle;
    use std::path::PathBuf;
    use std::process::Command;
    use std::process::Stdio;
    use windows_sys::Win32::Foundation::GetLastError;
    use windows_sys::Win32::Foundation::HANDLE;
    use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
    use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
    use windows_sys::Win32::System::Threading::GetExitCodeProcess;
    use windows_sys::Win32::System::Threading::TerminateProcess;
    use windows_sys::Win32::System::Threading::WaitForSingleObject;

    fn collect(handle: HANDLE, stdout: impl Read + Send + 'static) -> Result<Value> {
        let reader = std::thread::spawn(move || {
            let mut bytes = Vec::new();
            stdout.take(65_537).read_to_end(&mut bytes)?;
            Ok::<_, std::io::Error>(bytes)
        });
        // The native child only queries local APIs. Bound failure cleanup too.
        let wait = unsafe {
            WaitForSingleObject(handle, /*dwmilliseconds*/ 30_000)
        };
        let wait_error = unsafe { GetLastError() };
        if wait != WAIT_OBJECT_0 {
            let terminated = unsafe {
                TerminateProcess(handle, /*uexitcode*/ 99)
            };
            let cleanup = unsafe {
                WaitForSingleObject(handle, /*dwmilliseconds*/ 5_000)
            };
            anyhow::bail!(
                "probe wait failed: wait={wait}, error={wait_error}, timeout={}, terminated={terminated}, cleanup={cleanup}",
                wait == WAIT_TIMEOUT
            );
        }
        let mut code = 0;
        ensure!(
            unsafe { GetExitCodeProcess(handle, &mut code) } != 0,
            "GetExitCodeProcess: {}",
            unsafe { GetLastError() }
        );
        let bytes = reader
            .join()
            .map_err(|_| anyhow::anyhow!("probe reader panicked"))??;
        ensure!(bytes.len() <= 65_536, "probe output exceeds bound");
        let text = String::from_utf8(bytes)?;
        let observation = serde_json::from_str::<Value>(&text).ok();
        Ok(json!({"exit_code": code, "stdout": text, "observation": observation}))
    }

    pub fn run() -> Result<()> {
        let args = std::env::args_os().skip(1).collect::<Vec<_>>();
        ensure!(args.len() == 2, "expected native child and report path");
        let executable = PathBuf::from(&args[0]).canonicalize()?;
        let report_path = PathBuf::from(&args[1]);
        let cwd = executable.parent().context("child has no parent")?;
        let env = std::env::vars().collect::<HashMap<_, _>>();
        // All tokens are constructed by the unchanged public implementation.
        let base =
            unsafe { OwnedHandle::from_raw_handle(get_current_token_for_restriction()? as _) };
        let capability = LocalSid::from_string("S-1-5-21-163-263-363-463")?;
        let caps = [capability.as_ptr()];
        let readonly = unsafe {
            OwnedHandle::from_raw_handle(create_readonly_token_with_caps_from(
                base.as_raw_handle() as HANDLE,
                &caps,
            )? as _)
        };
        let workspace = unsafe {
            OwnedHandle::from_raw_handle(create_workspace_write_token_with_caps_from(
                base.as_raw_handle() as HANDLE,
                &caps,
            )? as _)
        };
        let mut rows = Vec::new();
        for mode in ["base", "readonly", "workspace"] {
            for operation in ["cng", "prng", "device"] {
                let observation = if mode == "base" {
                    let mut child = Command::new(&executable)
                        .arg(operation)
                        .current_dir(cwd)
                        .stdin(Stdio::null())
                        .stdout(Stdio::piped())
                        .stderr(Stdio::null())
                        .spawn()?;
                    let output = child.stdout.take().context("base stdout missing")?;
                    let result = collect(child.as_raw_handle() as HANDLE, output)?;
                    child.wait()?;
                    result
                } else {
                    let (token, private_desktop) = if mode == "readonly" {
                        (&readonly, false)
                    } else {
                        (&workspace, true)
                    };
                    let handles = spawn_process_with_pipes(
                        token.as_raw_handle() as HANDLE,
                        &[
                            executable.to_string_lossy().into_owned(),
                            operation.to_owned(),
                        ],
                        cwd,
                        &env,
                        StdinMode::Closed,
                        StderrMode::MergeStdout,
                        ConsoleMode::NoWindow,
                        private_desktop,
                        /*logs_base_dir*/ None,
                    )?;
                    ensure!(handles.stdin_write.is_none() && handles.stderr_read.is_none());
                    // Own the returned handles while keeping its job/desktop live.
                    let process =
                        unsafe { OwnedHandle::from_raw_handle(handles.process.hProcess as _) };
                    let thread =
                        unsafe { OwnedHandle::from_raw_handle(handles.process.hThread as _) };
                    let stdout = unsafe { File::from_raw_handle(handles.stdout_read as _) };
                    let result = collect(process.as_raw_handle() as HANDLE, stdout)?;
                    drop(thread);
                    drop(process);
                    drop(handles);
                    result
                };
                rows.push(json!({"mode": mode, "operation": operation, "result": observation}));
                std::fs::write(
                    &report_path,
                    serde_json::to_vec_pretty(&json!({
                        "schema": "codex.windows.original-token-crypto-observation.v1",
                        "original_token_and_spawn_apis": true,
                        "external_acl_modified": false,
                        "fresh_child_per_operation": true,
                        "qualification_claimed": false,
                        "observations": rows,
                    }))?,
                )?;
            }
        }
        ensure!(
            rows.len() == 9,
            "not all fresh child observations completed"
        );
        for row in &rows {
            let actual = &row["result"]["observation"];
            ensure!(row["result"]["exit_code"] == 0, "child failed: {row}");
            ensure!(
                actual["operation"] == row["operation"],
                "invalid child output: {row}"
            );
            if row["mode"] == "base" && row["operation"] != "device" {
                let expected = if row["operation"] == "cng" { 0 } else { 1 };
                ensure!(
                    actual["module_loaded"] == 1
                        && actual["function_found"] == 1
                        && actual["result_u32"] == expected,
                    "unrestricted crypto baseline failed: {row}"
                );
            }
        }
        println!("completed 9 actual observations; no product qualification claimed");
        Ok(())
    }
}
