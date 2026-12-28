//! Socket fixtures need short paths on Darwin and an override on quota-limited hosts.
use std::ffi::OsString;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;

pub(crate) fn create(prefix: &str) -> anyhow::Result<tempfile::TempDir> {
    create_in(prefix, std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR"))
}

fn create_in(prefix: &str, override_root: Option<OsString>) -> anyhow::Result<tempfile::TempDir> {
    let root = match override_root {
        Some(value) => {
            let base = PathBuf::from(value);
            anyhow::ensure!(base.is_absolute(), "expected an absolute socket test root");
            let base = base.canonicalize()?;
            anyhow::ensure!(base.is_dir(), "expected a socket test directory");
            base
        }
        // Leave /tmp unexpanded for Darwin's short sockaddr_un.sun_path.
        None => PathBuf::from("/tmp"),
    };
    Ok(tempfile::Builder::new()
        .prefix(prefix)
        .permissions(fs::Permissions::from_mode(/*mode*/ 0o700))
        .tempdir_in(root)?)
}

#[test]
fn control_directory_is_private_and_rejects_invalid_overrides() -> anyhow::Result<()> {
    let private = tempfile::tempdir()?;
    let root = private.path().canonicalize()?;
    let short = create_in("ad", Some(root.clone().into_os_string()))?;
    assert_eq!(short.path().parent(), Some(root.as_path()));
    assert_eq!(short.path().metadata()?.permissions().mode() & 0o777, 0o700);
    assert!(create_in("ad", Some("relative".into())).is_err());
    let path = root.join("missing");
    assert!(create_in("ad", Some(path.clone().into_os_string())).is_err());
    fs::write(&path, b"file")?;
    assert!(create_in("ad", Some(path.into_os_string())).is_err());
    Ok(())
}
