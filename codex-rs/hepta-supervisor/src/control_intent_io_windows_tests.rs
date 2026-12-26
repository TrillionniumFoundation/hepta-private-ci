use std::fs::OpenOptions;
use std::io::Write;
use std::os::windows::fs::OpenOptionsExt;

use pretty_assertions::assert_eq;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;

use super::DurableControlIntentError;
use super::read;
use super::same_file;
use super::same_named_file;

#[test]
fn same_size_and_timestamp_replacement_is_rejected_by_open_handle_identity() {
    let temp = tempfile::tempdir().expect("temporary control-intent directory");
    let path = temp.path().join("control-intent");
    let retained_path = temp.path().join("retained-control-intent");
    let contents = b"original intent bytes";
    std::fs::write(&path, contents).expect("write original intent");
    let mut options = OpenOptions::new();
    options
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    let opened = options.open(&path).expect("retain original file handle");
    let before = opened.metadata().expect("original metadata");

    same_named_file(&options, &path, &opened, &before, contents.len())
        .expect("the unchanged path names the retained file");
    assert_eq!(
        read(&path, contents.len()).expect("bounded regular-file read"),
        Some(contents.to_vec()),
    );

    std::fs::rename(&path, &retained_path).expect("move original while retaining its handle");
    let mut replacement = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .expect("create a different file at the original name");
    replacement
        .write_all(contents)
        .expect("write equal-length replacement");
    replacement
        .set_modified(before.modified().expect("original modified time"))
        .expect("preserve the original timestamp");
    drop(replacement);
    let after = std::fs::symlink_metadata(&path).expect("replacement metadata");
    same_file(&before, &after).expect("the old size/time-only comparison cannot distinguish files");
    let error = same_named_file(&options, &path, &opened, &before, contents.len())
        .expect_err("the changed file identity must be rejected");
    assert!(matches!(
        error,
        DurableControlIntentError::Invalid(message)
            if message == "control intent file identity changed during open/read"
    ));
}
