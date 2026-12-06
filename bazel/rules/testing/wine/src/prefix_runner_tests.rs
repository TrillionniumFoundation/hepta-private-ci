use std::fs;
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::net::UnixListener;
use std::path::Path;
use std::process::Child;
use std::process::ChildStdout;
use std::process::Stdio;

use anyhow::Context;
use anyhow::Result;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::copy_prefix;
use super::WineRuntime;

#[test]
fn copied_prefixes_do_not_share_writable_files_or_drive_state() -> Result<()> {
    let source = TempDir::new()?;
    fs::create_dir(source.path().join("drive_c"))?;
    fs::create_dir(source.path().join("dosdevices"))?;
    fs::write(source.path().join("drive_c/state"), b"pristine")?;
    std::os::unix::fs::symlink("../drive_c", source.path().join("dosdevices/c:"))?;
    let a = TempDir::new()?;
    let b = TempDir::new()?;
    copy_prefix(source.path(), a.path())?;
    copy_prefix(source.path(), b.path())?;
    let original = fs::metadata(source.path().join("drive_c/state"))?;
    let copied = fs::metadata(a.path().join("drive_c/state"))?;
    assert_ne!(
        (original.dev(), original.ino()),
        (copied.dev(), copied.ino())
    );
    fs::write(a.path().join("dosdevices/c:/state"), b"changed-a")?;
    assert_eq!(fs::read(a.path().join("drive_c/state"))?, b"changed-a");
    assert_eq!(fs::read(b.path().join("drive_c/state"))?, b"pristine");
    assert_eq!(fs::read(source.path().join("drive_c/state"))?, b"pristine");
    assert_eq!(
        fs::read_link(b.path().join("dosdevices/c:"))?,
        Path::new("../drive_c")
    );
    Ok(())
}

#[test]
fn copying_a_live_socket_is_rejected() -> Result<()> {
    let source = TempDir::new()?;
    let _socket = UnixListener::bind(source.path().join("live-socket"))?;
    let destination = TempDir::new()?;
    assert!(copy_prefix(source.path(), destination.path()).is_err());
    Ok(())
}

struct PrefixCleanup<'a> {
    runtime: &'a WineRuntime,
    prefix: &'a Path,
}

impl Drop for PrefixCleanup<'_> {
    fn drop(&mut self) {
        let _ = self.runtime.stop(self.prefix);
    }
}

struct HeldProcess {
    child: Child,
    stdout: BufReader<ChildStdout>,
}

impl HeldProcess {
    fn start(runtime: &WineRuntime, prefix: &Path) -> Result<Self> {
        let mut child = runtime
            .command(&runtime.wine, prefix)
            .args([
                "cmd.exe",
                "/D",
                "/Q",
                "/C",
                "echo PREFIX_READY & set /p TOKEN= & exit /b 0",
            ])
            .current_dir(prefix)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let mut stdout = BufReader::new(child.stdout.take().context("take held-process stdout")?);
        let mut ready = String::new();
        stdout.read_line(&mut ready)?;
        assert_eq!(ready.trim(), "PREFIX_READY");
        Ok(Self { child, stdout })
    }
}

impl Drop for HeldProcess {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn registry_command(
    runtime: &WineRuntime,
    prefix: &Path,
    args: &[&str],
) -> Result<std::process::Output> {
    runtime
        .command(&runtime.wine, prefix)
        .arg("reg.exe")
        .args(args)
        .current_dir(prefix)
        .output()
        .context("run registry command")
}

#[test]
fn prepared_prefix_registry_and_wineserver_lifetimes_are_independent() -> Result<()> {
    let runtime = WineRuntime::from_runfiles(codex_utils_cargo_bin::cargo_bin("wine")?)?;
    let template = TempDir::new()?;
    let initialized = runtime.initialize(template.path());
    let stopped = runtime.stop(template.path());
    initialized?;
    stopped?;
    let registry_files = ["system.reg", "user.reg", "userdef.reg"];
    let before = registry_files
        .iter()
        .map(|name| fs::read(template.path().join(name)))
        .collect::<std::io::Result<Vec<_>>>()?;
    let a = TempDir::new()?;
    let b = TempDir::new()?;
    let _cleanup_a = PrefixCleanup {
        runtime: &runtime,
        prefix: a.path(),
    };
    let _cleanup_b = PrefixCleanup {
        runtime: &runtime,
        prefix: b.path(),
    };
    copy_prefix(template.path(), a.path())?;
    copy_prefix(template.path(), b.path())?;
    runtime.initialize(a.path())?;
    runtime.initialize(b.path())?;
    let mut held_a = HeldProcess::start(&runtime, a.path())?;
    let mut held_b = HeldProcess::start(&runtime, b.path())?;
    let b_pid = held_b.child.id();
    let key = r"HKCU\Software\CodexPrefixIsolation";
    let added = registry_command(
        &runtime,
        a.path(),
        &[
            "add", key, "/v", "Marker", "/t", "REG_SZ", "/d", "value-a", "/f",
        ],
    )?;
    assert!(added.status.success(), "{added:?}");
    let absent = registry_command(&runtime, b.path(), &["query", key, "/v", "Marker"])?;
    assert!(matches!(absent.status.code(), Some(1)), "{absent:?}");
    assert!(
        String::from_utf8_lossy(&absent.stderr).contains("Unable to find")
            || String::from_utf8_lossy(&absent.stdout).contains("Unable to find"),
        "{absent:?}"
    );
    let added = registry_command(
        &runtime,
        b.path(),
        &[
            "add", key, "/v", "Marker", "/t", "REG_SZ", "/d", "value-b", "/f",
        ],
    )?;
    assert!(added.status.success(), "{added:?}");
    let changed = registry_command(
        &runtime,
        a.path(),
        &[
            "add",
            key,
            "/v",
            "Marker",
            "/t",
            "REG_SZ",
            "/d",
            "changed-a",
            "/f",
        ],
    )?;
    assert!(changed.status.success(), "{changed:?}");
    runtime.stop(a.path())?;
    assert!(!held_a.child.wait()?.success());
    assert_eq!(held_b.child.id(), b_pid);
    assert!(held_b.child.try_wait()?.is_none());
    let remaining = registry_command(&runtime, b.path(), &["query", key, "/v", "Marker"])?;
    assert!(remaining.status.success(), "{remaining:?}");
    let remaining = String::from_utf8(remaining.stdout)?;
    assert!(
        remaining.contains("value-b") && !remaining.contains("changed-a"),
        "{remaining}"
    );
    held_b
        .child
        .stdin
        .take()
        .context("take held-process stdin")?
        .write_all(b"finish\r\n")?;
    assert!(held_b.child.wait()?.success());
    let mut tail = String::new();
    held_b.stdout.read_to_string(&mut tail)?;
    let after = registry_files
        .iter()
        .map(|name| fs::read(template.path().join(name)))
        .collect::<std::io::Result<Vec<_>>>()?;
    assert_eq!(before, after);
    Ok(())
}
