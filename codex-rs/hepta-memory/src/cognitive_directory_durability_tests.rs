//! Exercise the actual generation publisher and its directory durability barrier.

use std::fs;
use std::io::Write;

use pretty_assertions::assert_eq;

use super::COGNITIVE_ACTIVE_DB_POINTER;
use super::COGNITIVE_RECOVERED_DB_PREFIX;
use super::publish_active_database;

#[test]
fn cognitive_generation_directory_sync_is_real_and_rejects_regular_files() {
    let temporary = tempfile::tempdir().expect("private cognitive durability fixture");
    let root = temporary.path().join("private-memory");

    #[cfg(windows)]
    let directory = codex_utils_path::create_private_state_directory(&root)
        .expect("create a private retained Windows directory");
    #[cfg(not(windows))]
    fs::create_dir(&root).expect("create the actual publication directory");

    let root = root.canonicalize().expect("canonical publication root");
    let name = format!(
        "{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3",
        "a".repeat(/*count*/ 64)
    );
    let database = root.join(&name);
    #[cfg(windows)]
    let mut file = codex_utils_path::create_private_state_child(&directory, &name)
        .expect("create the private generation file");
    #[cfg(not(windows))]
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&database)
        .expect("create the generation file");
    file.write_all(b"original generation bytes")
        .expect("write the generation fixture");
    file.sync_all().expect("sync the generation fixture");
    drop(file);

    // Success is returned by the production publisher only after it writes and
    // syncs the pointer, replaces its name, and syncs the actual parent handle.
    publish_active_database(&root, &database)
        .expect("publish through the actual directory durability barrier");
    assert_eq!(
        fs::read_to_string(root.join(COGNITIVE_ACTIVE_DB_POINTER))
            .expect("read the published pointer"),
        format!("{name}\n")
    );
    assert_eq!(
        fs::read(&database).expect("read the unchanged generation"),
        b"original generation bytes"
    );

    let file_root = temporary.path().join("not-a-directory");
    fs::write(&file_root, b"original regular file").expect("create regular-file root");
    assert!(
        publish_active_database(&file_root, &file_root.join(&name)).is_err(),
        "a regular file must not masquerade as a directory durability barrier"
    );
    assert_eq!(
        fs::read(&file_root).expect("read the refused regular-file root"),
        b"original regular file"
    );

    let missing_root = temporary.path().join("missing");
    assert!(
        publish_active_database(&missing_root, &missing_root.join(&name)).is_err(),
        "missing directory must not be reported synced"
    );
    assert!(
        !missing_root.exists(),
        "publication must not create missing state"
    );
}
