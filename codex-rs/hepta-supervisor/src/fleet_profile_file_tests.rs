use super::*;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;

thread_local! {
    static AFTER_OPEN: std::cell::RefCell<Option<Box<dyn FnOnce()>>> = const { std::cell::RefCell::new(None) };
}
pub(super) fn after_open() {
    let action = AFTER_OPEN.with(|requested| requested.borrow_mut().take());
    if let Some(action) = action {
        action();
    }
}
fn file(path: &Path, bytes: &[u8]) {
    std::fs::write(path, bytes).expect("fixture input");
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600)).expect("private input");
}

#[test]
fn profile_reader_rejects_relative_paths_links_and_nonprivate_files() {
    let root = tempfile::tempdir().expect("fixture directory");
    let root_path = root.path().canonicalize().expect("physical fixture parent");
    let profile = root_path.join("profile.json");
    file(&profile, b"{}");
    assert_eq!(read(&profile).expect("valid physical private file"), b"{}");
    assert!(read(Path::new("profile.json")).is_err());
    let link = root_path.join("link.json");
    symlink(&profile, &link).expect("leaf link");
    assert!(read(&link).is_err());
    let alias = root_path.join("alias");
    symlink(&root_path, &alias).expect("intermediate link");
    assert!(read(&alias.join("profile.json")).is_err());
    let hardlink = root_path.join("hardlink.json");
    std::fs::hard_link(&profile, &hardlink).expect("untrusted extra link");
    assert!(read(&profile).is_err());
    std::fs::remove_file(hardlink).expect("remove fixture extra link");
    std::fs::set_permissions(&profile, std::fs::Permissions::from_mode(0o640))
        .expect("nonprivate mode");
    assert!(read(&profile).is_err());
}

#[test]
fn profile_replacement_and_growth_after_open_are_detected() {
    for change in ["replacement", "growth"] {
        let root = tempfile::tempdir().expect("fixture directory");
        let profile = root
            .path()
            .canonicalize()
            .expect("physical parent")
            .join("profile.json");
        file(&profile, b"{}");
        let target = profile.clone();
        AFTER_OPEN.with(|requested| {
            *requested.borrow_mut() = Some(Box::new(move || {
                if change == "replacement" {
                    let replacement = target.with_file_name("replacement.json");
                    file(&replacement, b"[]");
                    std::fs::rename(replacement, target).expect("replace named inode");
                } else {
                    std::fs::OpenOptions::new()
                        .write(true)
                        .open(target)
                        .expect("owned growth writer")
                        .set_len(MAX_PROFILE_BYTES + 1)
                        .expect("oversize growth");
                }
            }))
        });
        assert!(read(&profile).is_err(), "{change}");
    }
}

#[test]
fn profile_parent_replacement_does_not_redirect_the_open_descriptor() {
    let root = tempfile::tempdir().expect("fixture root");
    let base = root.path().canonicalize().expect("physical root");
    let parent = base.join("parent");
    std::fs::create_dir(&parent).expect("parent");
    let profile = parent.join("profile.json");
    file(&profile, b"{}");
    AFTER_OPEN.with(|requested| {
        *requested.borrow_mut() = Some(Box::new(move || {
            std::fs::rename(&parent, base.join("old-parent")).expect("replace parent");
            std::fs::create_dir(&parent).expect("new parent");
            file(&parent.join("profile.json"), b"[]");
        }))
    });
    assert!(read(&profile).is_err());
}
