use super::*;

#[test]
fn shared_input_pin_and_unaliased_existing_path_are_required_before_owner_open() {
    let root = tempfile::tempdir().expect("root");
    let path = root
        .path()
        .canonicalize()
        .expect("canonical")
        .join("config.json");
    let bytes = br#"{"schema":"fixture"}"#;
    std::fs::write(&path, bytes).expect("file");
    let pin = Digest32::of_bytes(bytes);
    assert_eq!(read_pinned(&path, pin).expect("exact original"), bytes);
    assert!(read_pinned(&path, Digest32::ZERO).is_err());
    std::fs::write(&path, b"changed").expect("changed file");
    assert!(read_pinned(&path, pin).is_err());
    std::fs::write(&path, bytes).expect("restore");
    let alias = root.path().join("alias");
    std::os::unix::fs::symlink(&path, &alias).expect("symlink");
    assert!(read_pinned(&alias, pin).is_err());
    std::fs::remove_file(&alias).expect("remove owned symlink");
    std::fs::hard_link(&path, &alias).expect("hardlink");
    assert!(read_pinned(&path, pin).is_err());
    assert!(read_pinned(&root.path().join("missing"), pin).is_err());
    assert!(!root.path().join("missing").exists());
}
