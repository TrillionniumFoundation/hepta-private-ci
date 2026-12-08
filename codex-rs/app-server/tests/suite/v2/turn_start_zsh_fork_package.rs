use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use std::collections::BTreeSet;
use std::ffi::OsString;
use std::io::ErrorKind;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::symlink;
use std::path::Path;
use std::path::PathBuf;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct FileIdentity {
    device: u64,
    inode: u64,
    size: u64,
    modified: i64,
    modified_nsec: i64,
    mode: u32,
}

impl FileIdentity {
    fn read(path: &Path) -> Result<Self> {
        let metadata = std::fs::symlink_metadata(path)?;
        ensure!(
            metadata.is_file(),
            "{} must be a regular file",
            path.display()
        );
        Ok(Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            size: metadata.len(),
            modified: metadata.mtime(),
            modified_nsec: metadata.mtime_nsec(),
            mode: metadata.mode(),
        })
    }

    fn key(self) -> String {
        format!(
            "{:x}-{:x}-{:x}-{:x}-{:x}-{:x}",
            self.device, self.inode, self.size, self.modified, self.modified_nsec, self.mode,
        )
    }
}

/// Share only the relocated, read-only package; each caller retains its own
/// CODEX_HOME, working directory, ZDOTDIR, and app-server process.
pub(super) fn try_create(
    codex_home: &Path,
    app_server: &Path,
    zsh: &Path,
) -> Result<Option<PathBuf>> {
    let app_server = std::fs::canonicalize(app_server)?;
    let zsh = std::fs::canonicalize(zsh)?;
    let app_identity = FileIdentity::read(&app_server)?;
    let zsh_identity = FileIdentity::read(&zsh)?;
    let owner = std::fs::metadata(codex_home)?.uid();
    let parent = app_server
        .parent()
        .context("app-server executable must have a parent")?;
    let cache = parent.join(".zsh-fork-test-packages-v1");
    match std::fs::DirBuilder::new().mode(0o700).create(&cache) {
        Ok(()) => {}
        Err(error) if error.kind() == ErrorKind::AlreadyExists => {}
        Err(error) if cache_unavailable(&error) => return Ok(None),
        Err(error) => return Err(error).context("create shared test-package cache"),
    }
    let metadata = std::fs::symlink_metadata(&cache)?;
    ensure!(
        metadata.is_dir() && metadata.uid() == owner && metadata.mode() & 0o077 == 0,
        "{} must be a private directory owned by the test user",
        cache.display(),
    );

    let package = cache.join(format!("{}--{}", app_identity.key(), zsh_identity.key()));
    match std::fs::symlink_metadata(&package) {
        Ok(_) => validate_package(&package, app_identity, zsh_identity)?,
        Err(error) if error.kind() == ErrorKind::NotFound => {
            let staging = match tempfile::Builder::new()
                .prefix("package-staging-")
                .tempdir_in(&cache)
            {
                Ok(staging) => staging,
                Err(error) if cache_unavailable(&error) => return Ok(None),
                Err(error) => return Err(error).context("stage shared test package"),
            };
            std::fs::create_dir(staging.path().join("bin"))?;
            std::fs::create_dir_all(staging.path().join("codex-resources/zsh/bin"))?;
            std::fs::write(staging.path().join("codex-package.json"), "{}")?;
            // Retaining both original inodes prevents a later build or cache
            // eviction from reusing an identity already published here. Never
            // chmod or otherwise write these links: they are the source files.
            for (source, destination) in [
                (&app_server, staging.path().join("bin/codex-app-server")),
                (&zsh, staging.path().join("codex-resources/zsh/bin/zsh")),
            ] {
                match std::fs::hard_link(source, destination) {
                    Ok(()) => {}
                    Err(error) if cache_unavailable(&error) => return Ok(None),
                    Err(error) => return Err(error).context("link shared test-package executable"),
                }
            }
            ensure!(
                FileIdentity::read(&app_server)? == app_identity
                    && FileIdentity::read(&zsh)? == zsh_identity,
                "test-package inputs changed during construction",
            );
            validate_package(staging.path(), app_identity, zsh_identity)?;
            // Every published package is nonempty. A competing rename cannot
            // replace it; validate the winner and discard only our own staging.
            if let Err(error) = std::fs::rename(staging.path(), &package) {
                match std::fs::symlink_metadata(&package) {
                    Ok(_) => validate_package(&package, app_identity, zsh_identity)?,
                    Err(missing) if missing.kind() == ErrorKind::NotFound => {
                        if cache_unavailable(&error) {
                            return Ok(None);
                        }
                        return Err(error).context("publish shared test package");
                    }
                    Err(error) => return Err(error).context("inspect shared test-package winner"),
                }
            }
        }
        Err(error) => return Err(error).context("inspect shared test package"),
    }
    validate_package(&package, app_identity, zsh_identity)?;
    ensure!(
        FileIdentity::read(&app_server)? == app_identity
            && FileIdentity::read(&zsh)? == zsh_identity,
        "test-package inputs changed before use",
    );
    let package = std::fs::canonicalize(&package)?;
    let alias = codex_home.join("test-package");
    match symlink(&package, &alias) {
        Ok(()) => {}
        Err(error) if error.kind() == ErrorKind::AlreadyExists => {
            ensure!(
                std::fs::symlink_metadata(&alias)?.file_type().is_symlink()
                    && std::fs::read_link(&alias)? == package,
                "{} must refer to this shared test package",
                alias.display(),
            );
        }
        Err(error) => return Err(error).context("link per-case test-package directory"),
    }
    // Use the same real executable path in every process. Returning a per-case
    // alias here would retain the repeated path-based startup work on macOS.
    eprintln!("using shared zsh test package: {}", package.display());
    Ok(Some(package.join("bin/codex-app-server")))
}

fn cache_unavailable(error: &std::io::Error) -> bool {
    matches!(
        error.kind(),
        ErrorKind::PermissionDenied
            | ErrorKind::ReadOnlyFilesystem
            | ErrorKind::CrossesDevices
            | ErrorKind::Unsupported
    )
}

fn validate_package(
    package: &Path,
    app_identity: FileIdentity,
    zsh_identity: FileIdentity,
) -> Result<()> {
    validate_directory(package, &["bin", "codex-package.json", "codex-resources"])?;
    validate_directory(&package.join("bin"), &["codex-app-server"])?;
    validate_directory(&package.join("codex-resources"), &["zsh"])?;
    validate_directory(&package.join("codex-resources/zsh"), &["bin"])?;
    validate_directory(&package.join("codex-resources/zsh/bin"), &["zsh"])?;
    let manifest = package.join("codex-package.json");
    ensure!(
        std::fs::symlink_metadata(&manifest)?.is_file() && std::fs::read(&manifest)? == b"{}",
        "{} must be the original empty package manifest",
        manifest.display(),
    );
    ensure!(
        FileIdentity::read(&package.join("bin/codex-app-server"))? == app_identity
            && FileIdentity::read(&package.join("codex-resources/zsh/bin/zsh"))? == zsh_identity,
        "{} must retain the exact source executable inodes",
        package.display(),
    );
    Ok(())
}

fn validate_directory(path: &Path, expected: &[&str]) -> Result<()> {
    ensure!(
        std::fs::symlink_metadata(path)?.is_dir(),
        "{} must be a real directory",
        path.display(),
    );
    let entries = std::fs::read_dir(path)?
        .map(|entry| entry.map(|entry| entry.file_name()))
        .collect::<std::io::Result<BTreeSet<_>>>()?;
    let expected = expected.iter().map(OsString::from).collect::<BTreeSet<_>>();
    ensure!(
        entries == expected,
        "{} has an unexpected test-package layout",
        path.display(),
    );
    Ok(())
}
