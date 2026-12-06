use super::*;

use std::fs;
use std::os::unix::fs::symlink;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

static NEXT: AtomicU64 = AtomicU64::new(0);

struct TestRoot(PathBuf);

impl TestRoot {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-storage-directory-classification-{}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&path).expect("exclusive private test directory");
        Self(path)
    }
}

impl Drop for TestRoot {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn ordinary_file_ancestor_remains_not_regular() {
    let root = TestRoot::new();
    let ancestor = root.0.join("ordinary");
    fs::write(&ancestor, b"unchanged ancestor").expect("ordinary ancestor");

    assert_eq!(
        CreateOnlyArtifactFile::create_beneath_trusted_root(&root.0, "ordinary/payload").err(),
        Some(ArtifactStorageError::NotRegular)
    );
    assert_eq!(
        fs::read(&ancestor).expect("retained ancestor"),
        b"unchanged ancestor"
    );
}

#[test]
fn dangling_symlink_ancestor_remains_path_escape() {
    let root = TestRoot::new();
    let absent = root.0.join("absent");
    symlink(&absent, root.0.join("alias")).expect("dangling ancestor");

    assert_eq!(
        CreateOnlyArtifactFile::create_beneath_trusted_root(&root.0, "alias/payload").err(),
        Some(ArtifactStorageError::PathEscape)
    );
    assert!(
        !absent.exists(),
        "a refused ancestor must not create its target"
    );
    assert!(
        fs::symlink_metadata(root.0.join("alias"))
            .expect("retained alias")
            .file_type()
            .is_symlink()
    );
}

#[test]
fn root_alias_symlink_is_rejected_without_creating_payload() {
    let mut unexpected = Vec::new();
    for suffix in ["", "/", "/."] {
        let root = TestRoot::new();
        let target = root.0.join("target");
        fs::create_dir(&target).expect("owned target directory");
        let alias = root.0.join("root-alias");
        symlink(&target, &alias).expect("owned root alias");
        let mut supplied = alias.as_os_str().to_os_string();
        supplied.push(suffix);

        let error =
            CreateOnlyArtifactFile::create_beneath_trusted_root(Path::new(&supplied), "payload")
                .err();
        let payload_exists = target.join("payload").exists();
        let entries = fs::read_dir(&target).expect("unchanged target").count();
        if error != Some(ArtifactStorageError::PathEscape) || payload_exists || entries != 0 {
            unexpected.push(format!(
                "alias suffix={suffix:?}: error={error:?}; payload_exists={payload_exists}; entries={entries}"
            ));
        }
        assert!(
            fs::symlink_metadata(&alias)
                .expect("retained root alias")
                .file_type()
                .is_symlink()
        );
        assert_eq!(fs::read_link(&alias).expect("unchanged root alias"), target);
        let target_metadata = fs::symlink_metadata(&target).expect("retained target directory");
        assert!(target_metadata.is_dir() && !target_metadata.file_type().is_symlink());
    }

    for suffix in ["", "/", "/."] {
        let root = TestRoot::new();
        let target = root.0.join("target");
        fs::create_dir(&target).expect("owned real root directory");
        let mut supplied = target.as_os_str().to_os_string();
        supplied.push(suffix);
        let error =
            CreateOnlyArtifactFile::create_beneath_trusted_root(Path::new(&supplied), "payload")
                .err();
        let payload_is_file = fs::symlink_metadata(target.join("payload"))
            .is_ok_and(|metadata| metadata.is_file() && !metadata.file_type().is_symlink());
        let entries = fs::read_dir(&target)
            .expect("real root after creation")
            .count();
        if error.is_some() || !payload_is_file || entries != 1 {
            unexpected.push(format!(
                "real suffix={suffix:?}: error={error:?}; payload_is_file={payload_is_file}; entries={entries}"
            ));
        }
    }
    assert!(
        unexpected.is_empty(),
        "root spellings violated the creation boundary: {unexpected:?}"
    );
}
