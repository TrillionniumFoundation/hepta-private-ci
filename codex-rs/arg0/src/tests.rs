use super::Arg0DispatchPaths;
use super::Arg0PathEntryGuard;
use super::LOCK_FILENAME;
use super::janitor_cleanup;
use super::linux_sandbox_exe_path;
#[cfg(unix)]
use super::run_main_with_arg0_guard;
#[cfg(unix)]
use anyhow::ensure;
use codex_install_context::CodexPackageLayout;
use codex_install_context::InstallContext;
use codex_install_context::InstallMethod;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::File;
use std::path::Path;
use std::path::PathBuf;
use tempfile::TempDir;

struct PackagePathTestFixture {
    _temp_dir: TempDir,
    arg0_dir: PathBuf,
    existing_dir: PathBuf,
    install_context: InstallContext,
    path_dir: AbsolutePathBuf,
}

fn create_lock(dir: &Path) -> std::io::Result<File> {
    let lock_path = dir.join(LOCK_FILENAME);
    File::options()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(lock_path)
}

fn package_path_test_fixture() -> anyhow::Result<PackagePathTestFixture> {
    let temp_dir = TempDir::new()?;
    let arg0_dir = temp_dir.path().join("arg0");
    let package_dir = temp_dir.path().join("package");
    let bin_dir = package_dir.join("bin");
    let path_dir = package_dir.join("codex-path");
    let existing_dir = temp_dir.path().join("existing-bin");
    fs::create_dir_all(&arg0_dir)?;
    fs::create_dir_all(&bin_dir)?;
    fs::create_dir_all(&path_dir)?;
    fs::create_dir_all(&existing_dir)?;
    let path_dir = AbsolutePathBuf::from_absolute_path(path_dir.canonicalize()?)?;
    let install_context = InstallContext {
        method: InstallMethod::Other,
        package_layout: Some(CodexPackageLayout {
            package_dir: AbsolutePathBuf::from_absolute_path(package_dir.canonicalize()?)?,
            bin_dir: AbsolutePathBuf::from_absolute_path(bin_dir.canonicalize()?)?,
            resources_dir: None,
            path_dir: Some(path_dir.clone()),
        }),
    };

    Ok(PackagePathTestFixture {
        _temp_dir: temp_dir,
        arg0_dir,
        existing_dir,
        install_context,
        path_dir,
    })
}

#[cfg(unix)]
#[test]
fn fs_helper_dispatch_runs_without_product_environment() -> anyhow::Result<()> {
    use std::ffi::OsString;
    use std::io::Seek;
    use std::io::Write;

    const CHILD_MODE: &str = "CODEX_ARG0_FS_HELPER_TEST_CHILD";
    if std::env::var_os(CHILD_MODE).is_some() {
        super::dispatch_helper_mode_with_args(
            [
                OsString::from("codex-hepta-agentd"),
                OsString::from(codex_exec_server::CODEX_FS_HELPER_ARG1),
            ]
            .into_iter(),
        );
        anyhow::bail!("filesystem helper returned to the product entry point");
    }

    let mut request = tempfile::tempfile()?;
    writeln!(
        request,
        "{{\"operation\":\"fs/canonicalize\",\"params\":{{\"path\":\"file:///\",\"sandbox\":null}}}}"
    )?;
    request.rewind()?;
    let output = std::process::Command::new(std::env::current_exe()?)
        .args([
            "--exact",
            "tests::fs_helper_dispatch_runs_without_product_environment",
            "--quiet",
            "--nocapture",
        ])
        .env_clear()
        .env(CHILD_MODE, "1")
        .stdin(request)
        .output()?;
    ensure!(
        output.status.success(),
        "filesystem helper failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let stdout = String::from_utf8(output.stdout)?;
    ensure!(
        stdout.lines().any(|line| line == r#"{"status":"ok","payload":{"operation":"fs/canonicalize","response":{"path":"file:///"}}}"#),
        "filesystem helper did not return its canonicalized path: {stdout}"
    );
    Ok(())
}

#[test]
fn linux_sandbox_exe_path_prefers_codex_linux_sandbox_alias() -> std::io::Result<()> {
    let temp_dir = TempDir::new()?;
    let lock_file = create_lock(temp_dir.path())?;
    let alias_path = temp_dir.path().join("codex-linux-sandbox");
    let path_entry = Arg0PathEntryGuard::new(
        temp_dir,
        lock_file,
        Arg0DispatchPaths {
            codex_self_exe: Some(PathBuf::from("/usr/bin/codex")),
            codex_linux_sandbox_exe: Some(alias_path.clone()),
            main_execve_wrapper_exe: None,
        },
    );

    assert_eq!(
        linux_sandbox_exe_path(Some(&path_entry), Some(PathBuf::from("/usr/bin/codex"))),
        Some(alias_path),
    );
    Ok(())
}

#[test]
fn path_env_can_prepend_package_path_before_arg0_alias_dir() -> anyhow::Result<()> {
    let fixture = package_path_test_fixture()?;

    let package_path = super::path_env_with_package_path_dir(
        &fixture.install_context,
        Some(fixture.existing_dir.as_os_str().to_owned()),
    )
    .expect("package path dir should update PATH");
    let updated_path = super::path_env_with_entry(&fixture.arg0_dir, Some(package_path));

    assert_eq!(
        std::env::split_paths(&updated_path).collect::<Vec<_>>(),
        vec![
            fixture.arg0_dir,
            fixture.path_dir.as_path().to_path_buf(),
            fixture.existing_dir
        ],
    );
    Ok(())
}

#[test]
fn package_path_survives_arg0_alias_setup_failure() -> anyhow::Result<()> {
    let fixture = package_path_test_fixture()?;

    let (path_entry_guard, updated_path_env_var) = super::prepare_path_env_var_with_aliases(
        &fixture.install_context,
        Some(fixture.existing_dir.as_os_str().to_owned()),
        |path_for_aliases| {
            assert_eq!(
                std::env::split_paths(
                    &path_for_aliases.expect("package PATH should be passed to alias setup")
                )
                .collect::<Vec<_>>(),
                vec![
                    fixture.path_dir.as_path().to_path_buf(),
                    fixture.existing_dir.clone()
                ],
            );
            Err(std::io::Error::other("alias setup failed"))
        },
    );

    assert!(path_entry_guard.is_none());
    let updated_path_env_var =
        updated_path_env_var.expect("package PATH should survive alias setup failure");
    assert_eq!(
        std::env::split_paths(&updated_path_env_var).collect::<Vec<_>>(),
        vec![
            fixture.path_dir.as_path().to_path_buf(),
            fixture.existing_dir
        ],
    );
    Ok(())
}

#[cfg(unix)]
#[test]
fn run_main_with_arg0_guard_keeps_aliases_alive_until_main_returns() -> anyhow::Result<()> {
    let temp_dir = TempDir::new()?;
    let alias_path = temp_dir.path().join("codex-helper-alias");
    fs::write(&alias_path, b"")?;
    let lock_file = create_lock(temp_dir.path())?;
    let path_entry = Arg0PathEntryGuard::new(
        temp_dir,
        lock_file,
        Arg0DispatchPaths {
            codex_self_exe: Some(PathBuf::from("/usr/bin/codex")),
            codex_linux_sandbox_exe: Some(alias_path.clone()),
            main_execve_wrapper_exe: Some(alias_path),
        },
    );

    super::build_runtime()?.block_on(run_main_with_arg0_guard(
        /*path_entry_guard*/ Some(path_entry),
        Some(PathBuf::from("/usr/bin/codex")),
        |paths| async move {
            let alias_path = paths
                .codex_linux_sandbox_exe
                .or(paths.main_execve_wrapper_exe)
                .expect("unix dispatch should create at least one alias path");
            ensure!(
                alias_path.exists(),
                "alias path disappeared before main future was polled: {}",
                alias_path.display()
            );

            tokio::task::yield_now().await;

            ensure!(
                alias_path.exists(),
                "alias path disappeared while main future was running: {}",
                alias_path.display()
            );
            Ok(())
        },
    ))
}

#[test]
fn janitor_skips_dirs_without_lock_file() -> std::io::Result<()> {
    let root = tempfile::tempdir()?;
    let dir = root.path().join("no-lock");
    fs::create_dir(&dir)?;

    janitor_cleanup(root.path())?;

    assert!(dir.exists());
    Ok(())
}

#[test]
fn janitor_skips_dirs_with_held_lock() -> std::io::Result<()> {
    let root = tempfile::tempdir()?;
    let dir = root.path().join("locked");
    fs::create_dir(&dir)?;
    let lock_file = create_lock(&dir)?;
    lock_file.try_lock()?;

    janitor_cleanup(root.path())?;

    assert!(dir.exists());
    Ok(())
}

#[test]
fn janitor_removes_dirs_with_unlocked_lock() -> std::io::Result<()> {
    let root = tempfile::tempdir()?;
    let dir = root.path().join("stale");
    fs::create_dir(&dir)?;
    create_lock(&dir)?;

    janitor_cleanup(root.path())?;

    assert!(!dir.exists());
    Ok(())
}

#[test]
fn dotenv_preserves_installed_host_configuration() -> anyhow::Result<()> {
    const CHILD_INPUT: &str = "HEPTA_ARG0_TEST_DOTENV_PATH";
    const ORDINARY: &str = "HEPTA_ARG0_DOTENV_ORDINARY";
    let protected = [
        ("HEPTA_SELF_ITERATION_HOST_CONFIG", "/etc/hepta/agent.json"),
        ("HEPTA_SELF_ITERATION_HOST_CONFIG_DIGEST", "installed-pin"),
        ("HEPTA_MODEL_CREDENTIAL_PROFILE_HOME", "/srv/hepta/auth"),
    ];
    if let Some(path) = std::env::var_os(CHILD_INPUT) {
        super::set_filtered(dotenvy::from_path_iter(path)?);
        for (name, expected) in protected {
            assert_eq!(std::env::var(name)?.as_str(), expected);
        }
        assert_eq!(std::env::var(ORDINARY)?.as_str(), "loaded");
        return Ok(());
    }
    let directory = TempDir::new()?;
    let path = directory.path().join(".env");
    fs::write(
        &path,
        "HEPTA_SELF_ITERATION_HOST_CONFIG=/tmp/untrusted.json\n\
         HEPTA_SELF_ITERATION_HOST_CONFIG_DIGEST=replaced-pin\n\
         HEPTA_MODEL_CREDENTIAL_PROFILE_HOME=/tmp/untrusted-auth\n\
         HEPTA_ARG0_DOTENV_ORDINARY=loaded\n",
    )?;
    // Environment mutation happens only in the isolated child process.
    let output = std::process::Command::new(std::env::current_exe()?)
        .args([
            "--exact",
            "tests::dotenv_preserves_installed_host_configuration",
            "--test-threads=1",
        ])
        .env(CHILD_INPUT, path)
        .envs(protected)
        .env_remove(ORDINARY)
        .output()?;
    assert!(
        output.status.success(),
        "dotenv child failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    Ok(())
}
