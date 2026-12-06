//! Runs the existing Wine tests with one stopped, pristine prefix snapshot.
//!
//! Every application receives a full copy with its own registry, writable files,
//! and wineserver. Snapshot creation and per-prefix initialization happen inside
//! the enclosing Bazel test's deadline.

#[cfg(not(target_os = "linux"))]
compile_error!("the Wine prefix runner only supports Linux");

use std::ffi::OsString;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::ExitCode;
use std::process::ExitStatus;
use std::process::Stdio;
use std::time::Instant;

use anyhow::Context;
use anyhow::Result;
use std::os::unix::process::CommandExt;
use tempfile::TempDir;

const TEMPLATE_ENV: &str = "CODEX_WINE_PRISTINE_PREFIX";
const WINE_ENV: &str = "CODEX_WINE_REAL_EXECUTABLE";

struct WineRuntime {
    wine: PathBuf,
    wineserver: PathBuf,
    dll_path: PathBuf,
}

impl WineRuntime {
    fn from_runfiles(wine: PathBuf) -> Result<Self> {
        let marker = codex_utils_cargo_bin::cargo_bin("wine-runtime-marker")?;
        Ok(Self {
            wine,
            wineserver: codex_utils_cargo_bin::cargo_bin("wineserver")?,
            dll_path: marker
                .parent()
                .context("locate Wine DLL directory")?
                .to_path_buf(),
        })
    }

    fn command(&self, executable: &Path, prefix: &Path) -> Command {
        let mut command = Command::new(executable);
        command
            .env_remove("DISPLAY")
            .env("HOME", prefix)
            .env("XDG_RUNTIME_DIR", prefix)
            .env("WINEARCH", "win64")
            .env("WINEPREFIX", prefix)
            .env("WINEDLLPATH", &self.dll_path)
            .env("WINESERVER", &self.wineserver)
            .env("WINEDEBUG", "-all")
            .env("WINEDLLOVERRIDES", "mscoree,mshtml,winegstreamer=")
            .env("LANG", "C.UTF-8")
            .env("LC_ALL", "C.UTF-8")
            .env("LC_CTYPE", "C.UTF-8")
            .env("TEMP", r"C:\windows\temp")
            .env("TMP", r"C:\windows\temp");
        command
    }

    fn initialize(&self, prefix: &Path) -> Result<()> {
        // Wine's service processes can outlive wineboot. Give them file-backed
        // diagnostics, never the application's PTY or a pipe whose EOF is part
        // of the application assertion.
        let log_path = prefix.join(".wine-bootstrap.log");
        let log = fs::File::create(&log_path).context("create Wine initialization log")?;
        let status = self
            .command(&self.wine, prefix)
            .args(["wineboot.exe", "--init"])
            .current_dir(prefix)
            .stdin(Stdio::null())
            .stdout(Stdio::from(log.try_clone()?))
            .stderr(Stdio::from(log))
            .status()
            .context("initialize isolated Wine prefix");
        let diagnostics = fs::read(&log_path).context("read Wine initialization diagnostics")?;
        if !diagnostics.is_empty() {
            eprint!("{}", String::from_utf8_lossy(&diagnostics));
        }
        let status = status?;
        anyhow::ensure!(status.success(), "Wine initialization exited with {status}");
        Ok(())
    }

    fn stop(&self, prefix: &Path) -> Result<()> {
        let status = self
            .command(&self.wineserver, prefix)
            .args(["-k", "-w"])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .status()
            .context("stop isolated wineserver")?;
        anyhow::ensure!(
            status.success() || matches!(status.code(), Some(1)),
            "wineserver exited with {status}"
        );
        Ok(())
    }
}

fn copy_prefix(source: &Path, destination: &Path) -> Result<()> {
    fs::create_dir_all(destination)?;
    for entry in fs::read_dir(source)? {
        let entry = entry?;
        let source_path = entry.path();
        let destination_path = destination.join(entry.file_name());
        let kind = entry.file_type()?;
        if kind.is_symlink() {
            // Keep DOS drive links relative to the new prefix. Following them
            // would copy the host filesystem through Wine's Z: drive.
            std::os::unix::fs::symlink(fs::read_link(&source_path)?, &destination_path)?;
        } else if kind.is_dir() {
            copy_prefix(&source_path, &destination_path)?;
        } else if kind.is_file() {
            // Each writable file must have a separate inode. Hard links would
            // let one case change another case's registry or pristine image.
            anyhow::ensure!(
                !destination_path.exists(),
                "prefix file already exists: {}",
                destination_path.display()
            );
            fs::copy(&source_path, &destination_path)?;
        } else {
            anyhow::bail!(
                "unexpected live entry in stopped Wine prefix: {}",
                source_path.display()
            );
        }
    }
    Ok(())
}

fn run_wine(template: OsString) -> Result<()> {
    let started = Instant::now();
    let prefix =
        PathBuf::from(std::env::var_os("WINEPREFIX").context("missing isolated Wine prefix")?);
    let template = PathBuf::from(template);
    anyhow::ensure!(
        fs::canonicalize(&prefix)? != fs::canonicalize(&template)?,
        "application cannot run in the pristine Wine prefix"
    );
    let wine = PathBuf::from(std::env::var_os(WINE_ENV).context("missing pinned Wine executable")?);
    let runtime = WineRuntime::from_runfiles(wine)?;
    copy_prefix(&template, &prefix).context("copy pristine Wine prefix")?;
    // Initialize this prefix's independent services with detached stdio before
    // exec replaces the proxy with the actual application.
    runtime.initialize(&prefix)?;
    eprintln!(
        "Wine isolated prefix prepared after {:.3}s",
        started.elapsed().as_secs_f64()
    );
    let error = Command::new(&runtime.wine)
        .args(std::env::args_os().skip(/*n*/ 1))
        .exec();
    Err(error).context("execute Windows application with prepared Wine prefix")
}

fn run_tests() -> Result<ExitStatus> {
    let started = Instant::now();
    let wine = codex_utils_cargo_bin::cargo_bin("wine")?;
    let runtime = WineRuntime::from_runfiles(wine)?;
    let template = TempDir::new().context("create pristine Wine prefix")?;
    let initialized = runtime.initialize(template.path());
    let stopped = runtime.stop(template.path());
    initialized?;
    stopped?;
    eprintln!(
        "Wine pristine prefix initialized and stopped after {:.3}s",
        started.elapsed().as_secs_f64()
    );

    let case_root = TempDir::new().context("create Wine test prefix directory")?;
    let executable = std::env::current_exe().context("locate Wine prefix runner")?;
    let test = codex_utils_cargo_bin::cargo_bin("wine-test-body")?;
    let result = Command::new(test)
        .args(std::env::args_os().skip(/*n*/ 1))
        .env(TEMPLATE_ENV, template.path())
        .env(WINE_ENV, &runtime.wine)
        .env("CARGO_BIN_EXE_wine", executable)
        .env("TMPDIR", case_root.path())
        .status()
        .context("run original Wine test suite");

    // A failed test may leave a prefix behind. Clean up only children of this
    // invocation's owned directory; the test's own teardown assertions have
    // already run and its exit status remains authoritative.
    let mut cleanup_errors = Vec::new();
    for entry in fs::read_dir(case_root.path())? {
        let entry = entry?;
        if !entry.file_type()?.is_dir() {
            continue;
        }
        if let Err(error) = runtime.stop(&entry.path()) {
            cleanup_errors.push(format!("{error:#}"));
        }
    }
    let status = result?;
    case_root.close().context("remove Wine test prefixes")?;
    template.close().context("remove pristine Wine prefix")?;
    anyhow::ensure!(
        cleanup_errors.is_empty(),
        "Wine cleanup failed: {cleanup_errors:?}"
    );
    eprintln!(
        "Wine suite and prefix cleanup completed after {:.3}s with {status}",
        started.elapsed().as_secs_f64()
    );
    Ok(status)
}

fn main() -> ExitCode {
    let result = match std::env::var_os(TEMPLATE_ENV) {
        Some(template) => run_wine(template).map(|()| ExitCode::SUCCESS),
        None => run_tests().map(|status| {
            if status.success() {
                ExitCode::SUCCESS
            } else {
                ExitCode::from(
                    status
                        .code()
                        .and_then(|code| u8::try_from(code).ok())
                        .unwrap_or(/*default*/ 1),
                )
            }
        }),
    };
    match result {
        Ok(code) => code,
        Err(error) => {
            eprintln!("{error:#}");
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
#[path = "prefix_runner_tests.rs"]
mod tests;
