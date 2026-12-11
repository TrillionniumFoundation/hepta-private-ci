use super::*;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use std::os::unix::fs::DirBuilderExt;

struct BootstrapRoot(PathBuf);

impl Drop for BootstrapRoot {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn private_home() -> (BootstrapRoot, SqliteConfig, PathBuf) {
    let root = unique_temp_dir();
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&root)
        .expect("private bootstrap test root");
    let root = BootstrapRoot(root);
    let home = root.0.join("home");
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&home)
        .expect("private test home");
    let home = home.canonicalize().expect("canonical test home");
    let config = SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::from_absolute_path(&home).expect("absolute home"),
    );
    (root, config, home)
}

fn identity(path: &Path) -> (u64, u64, u32, u32, u64, u64) {
    let value = std::fs::symlink_metadata(path).expect("fixture metadata");
    (
        value.dev(),
        value.ino(),
        value.mode(),
        value.uid(),
        value.nlink(),
        value.len(),
    )
}

#[test]
fn fresh_bootstrap_is_private_and_existing_bytes_and_identity_are_preserved() {
    let (_root, config, home) = private_home();
    let path = home.join("authority.sqlite");
    config
        .prepare_private_bootstrap_database(&path)
        .expect("new private database");
    assert_eq!(identity(&path).2 & 0o7777, 0o600);
    std::fs::write(&path, b"existing main-file bytes").expect("existing bytes");
    let before = identity(&path);
    let bytes = std::fs::read(&path).expect("before bytes");
    config
        .prepare_private_bootstrap_database(&path)
        .expect("metadata-only existing file");
    assert_eq!(identity(&path), before);
    assert_eq!(std::fs::read(&path).expect("after bytes"), bytes);
}
