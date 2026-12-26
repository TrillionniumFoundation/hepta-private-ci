use pretty_assertions::assert_eq;
#[cfg(unix)]
use pretty_assertions::assert_ne;

use super::*;

#[test]
fn owner_drop_releases_lock_with_duplicate_descriptor() {
    let path = path("inherited-writer-lock");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    let expected = control.get("request.1").cloned();
    // A concurrent fork can retain this same open file description until exec.
    let inherited = control.file.try_clone().expect("duplicate descriptor");
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(control);

    let reopened =
        DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner releases its lock");
    assert_eq!(reopened.get("request.1"), expected.as_ref());
    drop(inherited);
    // Closing an old descriptor must not release the new owner's lock.
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(reopened);
    let final_owner = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("next owner");
    assert_eq!(final_owner.get("request.1"), expected.as_ref());
    drop(final_owner);
    fs::remove_file(path).expect("cleanup");
}

#[cfg(unix)]
#[test]
fn path_owner_holds_the_stable_lock_across_a_checkpoint_replacement() {
    use std::os::unix::fs::MetadataExt;

    let path = path("stable-checkpoint-owner");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    let expected = control.get("request.1").cloned();
    let stale_data = OpenOptions::new()
        .read(/*read*/ true)
        .append(/*append*/ true)
        .open(&path)
        .expect("separate descriptor to the old data inode");
    assert!(matches!(
        stale_data.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    let old_identity = stale_data.metadata().expect("old identity");
    let mut lock_name = path.as_os_str().to_os_string();
    lock_name.push(".writer.lock");
    let stable = OpenOptions::new()
        .read(/*read*/ true)
        .append(/*append*/ true)
        .open(PathBuf::from(lock_name))
        .expect("actual stable path lock");
    assert!(matches!(
        stable.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));

    control
        .compact_journal()
        .expect("actual checkpoint replacement");
    let new_identity = control.file.metadata().expect("new identity");
    assert_ne!(
        (old_identity.dev(), old_identity.ino()),
        (new_identity.dev(), new_identity.ino())
    );
    stale_data
        .try_lock()
        .expect("old inode lock is no longer the owner");
    assert!(matches!(
        stable.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    assert_eq!(control.get("request.1"), expected.as_ref());
    drop(control);

    stable
        .try_lock()
        .expect("logical owner releases the stable lock");
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    stable.unlock().expect("release independent lock holder");
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("next owner");
    assert_eq!(reopened.get("request.1"), expected.as_ref());
    drop(reopened);
    drop(stale_data);
    drop(stable);
    fs::remove_file(path).expect("cleanup");
}

#[cfg(unix)]
#[test]
fn owner_drop_releases_both_locks_while_inherited_descriptors_remain() {
    let path = path("inherited-stable-writer");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    let expected = control.get("request.1").cloned();
    let inherited_data = control.file.try_clone().expect("duplicate data descriptor");
    let inherited_lock = control
        ._writer_lock
        .as_ref()
        .expect("ordinary path owns a stable lock")
        .try_clone()
        .expect("duplicate stable lock descriptor");
    drop(control);

    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("next owner");
    assert_eq!(reopened.get("request.1"), expected.as_ref());
    drop(inherited_data);
    drop(inherited_lock);
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(reopened);
    let final_owner = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("final owner");
    assert_eq!(final_owner.get("request.1"), expected.as_ref());
    drop(final_owner);
    fs::remove_file(path).expect("cleanup");
}
