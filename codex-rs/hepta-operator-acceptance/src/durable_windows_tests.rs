use super::FileSnapshot;
use super::open_without_following;
use super::verify_unchanged;
use crate::durable::secure_hash;
use crate::durable::secure_read;
use crate::durable::write_private_atomic_replace;
use crate::durable::write_private_new;
use crate::test_support::private_tempdir;

#[test]
fn durable_publication_distinguishes_create_from_replace() {
    let directory = private_tempdir("temporary artifact directory");
    let artifact = directory.path().join("artifact");
    let staging = directory.path().join("staging");

    let entry_paths = || {
        std::fs::read_dir(directory.path())
            .unwrap()
            .map(|entry| entry.unwrap().path())
            .collect::<std::collections::BTreeSet<_>>()
    };
    write_private_new(&artifact, b"first").expect("publish the new artifact");
    assert_eq!(
        entry_paths(),
        std::collections::BTreeSet::from([artifact.clone()])
    );
    assert!(write_private_new(&artifact, b"second").is_err());
    assert_eq!(secure_read(&artifact, 16).unwrap(), b"first");

    // A native publication attempt may have changed the namespace before
    // returning an error. Retain its one private staging object unchanged.
    let after_collision = entry_paths();
    assert_eq!(after_collision.len(), 2);
    assert!(after_collision.contains(&artifact));
    let retained_staging = after_collision
        .iter()
        .find(|path| *path != &artifact)
        .expect("one retained collision staging object");
    let staging_nonce = retained_staging
        .file_name()
        .unwrap()
        .to_str()
        .unwrap()
        .strip_prefix(".operator-write-")
        .and_then(|name| name.strip_suffix(".tmp"))
        .expect("generated collision staging name");
    assert_eq!(staging_nonce.len(), 32);
    assert!(staging_nonce.bytes().all(|byte| byte.is_ascii_hexdigit()));
    assert_eq!(secure_read(retained_staging, 16).unwrap(), b"second");
    let retained_file = open_without_following(retained_staging).unwrap();
    let retained_before = FileSnapshot::capture(&retained_file, "collision staging").unwrap();

    write_private_atomic_replace(&artifact, &staging, b"second")
        .expect("durably replace the old artifact");
    assert_eq!(secure_read(&artifact, 16).unwrap(), b"second");
    assert_eq!(
        std::fs::symlink_metadata(&staging).unwrap_err().kind(),
        std::io::ErrorKind::NotFound
    );
    assert_eq!(entry_paths(), after_collision);
    assert_eq!(secure_read(retained_staging, 16).unwrap(), b"second");
    verify_unchanged(
        &retained_file,
        retained_staging,
        &retained_before,
        "retained collision staging",
    )
    .unwrap();
}

#[test]
fn hardlinked_artifacts_are_rejected_before_reading_or_hashing() {
    let temporary = private_tempdir("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").expect("write artifact");
    std::fs::hard_link(&artifact, temporary.path().join("alias")).expect("create hardlink");

    assert!(secure_read(&artifact, /*max_bytes*/ 64).is_err());
    assert!(secure_hash(&artifact).is_err());
}

#[test]
fn hardlinks_added_after_open_are_rejected() {
    let temporary = private_tempdir("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").expect("write artifact");
    let file = open_without_following(&artifact).expect("open artifact");
    let before = FileSnapshot::capture(&file, "artifact").expect("capture original handle");
    std::fs::hard_link(&artifact, temporary.path().join("alias")).expect("create hardlink");

    assert!(verify_unchanged(&file, &artifact, &before, "artifact").is_err());
}

#[test]
fn path_replacement_after_open_is_rejected() {
    let temporary = private_tempdir("temporary artifact directory");
    let artifact = temporary.path().join("artifact");
    write_private_new(&artifact, b"sealed").expect("write artifact");
    let file = open_without_following(&artifact).expect("open artifact");
    let before = FileSnapshot::capture(&file, "artifact").expect("capture original handle");
    std::fs::rename(&artifact, temporary.path().join("original")).expect("move original artifact");
    write_private_new(&artifact, b"sealed").expect("replace artifact with the same bytes");

    assert!(verify_unchanged(&file, &artifact, &before, "artifact").is_err());
}
