use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;

#[cfg(feature = "qualification-owned-file-read")]
#[test]
fn qualification_observes_physical_same_length_changes_and_retains_the_lock_and_cursor() {
    let path = path("physical-observation");
    // This negative-control fixture needs in-place write access. Production
    // append-only descriptors intentionally cannot perform that mutation on Windows.
    let mut options = OpenOptions::new();
    options.create_new(true).read(true).write(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let file = options.open(&path).expect("read/write fixture");
    let mut control = DurableInferenceControl::replay_file(
        file,
        path.clone(),
        /*capacity*/ 32,
        /*owns_path*/ false,
    )
    .expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    let cached = control.get("request.1").cloned();
    let original = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .expect("bytes");
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    let mut changed = original.clone();
    changed[0] ^= 1;
    // Mutate the same locked descriptor without reopening or changing its length.
    // Cached state or file length cannot stand in for the byte observation.
    control.file.rewind().expect("rewind fixture");
    control
        .file
        .write_all(&changed)
        .expect("replace fixture bytes");
    control
        .file
        .seek(std::io::SeekFrom::Start(3))
        .expect("cursor");
    assert_eq!(
        control
            .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
            .expect("changed bytes"),
        changed
    );
    assert_eq!(control.file.stream_position().expect("restored cursor"), 3);
    assert_ne!(changed, original);
    assert_eq!(control.get("request.1"), cached.as_ref());
    assert!(matches!(
        DurableInferenceControl::open(&path, /*capacity*/ 32),
        Err(Error::WriterUnavailable)
    ));
    drop(control);
    fs::remove_file(path).expect("cleanup");
}

#[cfg(feature = "qualification-owned-file-read")]
#[test]
fn qualification_bound_failure_preserves_the_cursor_and_fences_further_writes() {
    let path = path("bounded-observation");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 32).expect("owner");
    control.submit(/*now_ms*/ 100, request()).expect("submit");
    let bytes = control
        .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
        .expect("bytes");
    control
        .file
        .seek(std::io::SeekFrom::Start(3))
        .expect("cursor");
    assert_eq!(
        control.qualification_file_bytes(/*max_bytes*/ 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(control.file.stream_position().expect("restored cursor"), 3);
    assert!(control.poisoned);
    assert_eq!(
        control
            .qualification_file_bytes(/*max_bytes*/ 1024 * 1024)
            .expect("physical bytes"),
        bytes
    );
    assert!(control.poisoned);
    assert_eq!(
        control.cancel("request.1", /*expected_revision*/ 1),
        Err(Error::WriterUnavailable)
    );
    drop(control);
    fs::remove_file(path).expect("cleanup");
}
