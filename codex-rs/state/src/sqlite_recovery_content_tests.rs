use super::ExistingSqliteRecoveryGuard;
use super::FileSnapshot;
use super::ObjectKind;
use super::RetainedObject;
use super::RetainedOptionalObject;
use super::SqliteConfig;
use super::SqliteRecoveryError;
use super::content::MAX_FILE_BYTES;
use super::sqlite_sidecar_path;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::PathBuf;
use std::sync::Arc;

struct Fixture {
    home: PathBuf,
    config: SqliteConfig,
    paths: [PathBuf; 4],
}

impl Fixture {
    fn new() -> Self {
        let home = unique_temp_dir();
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(&home)
            .expect("new private fixture directory");
        let home = home.canonicalize().expect("physical fixture root");
        let database = home.join("content.sqlite3");
        let paths = [
            database.clone(),
            sqlite_sidecar_path(&database, "-wal"),
            sqlite_sidecar_path(&database, "-shm"),
            sqlite_sidecar_path(&database, "-journal"),
        ];
        for path in &paths {
            std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(path)
                .expect("new private fixture file")
                .write_all(b"original bytes")
                .expect("initial retained bytes");
        }
        Self {
            config: SqliteConfig::new_for_testing(home.as_path().abs()),
            home,
            paths,
        }
    }

    fn bind(&self) -> ExistingSqliteRecoveryGuard {
        self.config
            .bind_existing_recovery_database(&self.paths[0])
            .expect("retained identity guard")
    }

    fn metadata(&self) -> BTreeMap<PathBuf, FileSnapshot> {
        std::iter::once(self.home.clone())
            .chain(
                std::fs::read_dir(&self.home)
                    .expect("fixture inventory")
                    .map(|entry| entry.expect("fixture entry").path()),
            )
            .map(|path| {
                let metadata = std::fs::symlink_metadata(&path).expect("fixture metadata");
                let kind = if path == self.home {
                    ObjectKind::PrivateDirectory
                } else {
                    ObjectKind::PrivateFile
                };
                let snapshot = FileSnapshot::validated(&metadata, kind).expect("private inventory");
                (path, snapshot)
            })
            .collect()
    }

    fn bytes(&self) -> BTreeMap<PathBuf, Vec<u8>> {
        std::fs::read_dir(&self.home)
            .expect("fixture inventory")
            .map(|entry| {
                let path = entry.expect("fixture entry").path();
                let bytes = std::fs::read(&path).expect("fixture bytes");
                (path, bytes)
            })
            .collect()
    }

    fn resize(&self, index: usize, size: u64) {
        std::fs::OpenOptions::new()
            .write(true)
            .open(&self.paths[index])
            .expect("owned sparse fixture writer")
            .set_len(size)
            .expect("sparse bound fixture");
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.home);
    }
}

fn object_mut(guard: &mut ExistingSqliteRecoveryGuard, index: usize) -> &mut RetainedObject {
    let inner = Arc::get_mut(&mut guard.inner).expect("unshared fixture guard");
    if index == 0 {
        &mut inner.database
    } else {
        match &mut inner.sidecars[index - 1] {
            RetainedOptionalObject::Present(object) => object,
            RetainedOptionalObject::Absent(_) => panic!("expected fixture sidecar"),
        }
    }
}

// Deterministically model timestamps that do not distinguish this rewrite.
// Only the fixture's timestamp comparator is updated. Identity, length,
// permissions and the original bound content digest remain unchanged. This is
// not a claim about the actual timestamp resolution of any remote worker.
fn make_timestamps_indistinguishable(object: &mut RetainedObject) {
    let current = FileSnapshot::validated(
        &object.descriptor.metadata().expect("retained descriptor"),
        ObjectKind::PrivateFile,
    )
    .expect("private retained file");
    let mut expected = object.snapshot;
    expected.modified_seconds = current.modified_seconds;
    expected.modified_nanoseconds = current.modified_nanoseconds;
    expected.changed_seconds = current.changed_seconds;
    expected.changed_nanoseconds = current.changed_nanoseconds;
    assert_eq!(expected, current, "only timestamps may have changed");
    object.snapshot = expected;
}

#[test]
fn same_length_drift_with_matching_metadata_rejects_every_retained_file() {
    for index in 0..4 {
        let fixture = Fixture::new();
        let mut guard = fixture.bind();
        let mut changed = std::fs::read(&fixture.paths[index]).expect("original bytes");
        changed[0] ^= 0x20;
        std::fs::write(&fixture.paths[index], changed).expect("same-length byte rewrite");
        make_timestamps_indistinguishable(object_mut(&mut guard, index));
        assert_eq!(
            guard.revalidate_metadata(),
            Ok(()),
            "metadata alone matches"
        );
        let metadata = fixture.metadata();
        let bytes = fixture.bytes();
        assert_eq!(
            guard.verify_inspection_unchanged(),
            Err(SqliteRecoveryError::Indeterminate),
            "database/WAL/SHM/journal index {index}"
        );
        let target = fixture.home.join("candidate.sqlite3");
        assert_eq!(
            fixture
                .config
                .materialize_identity_bound_recovery_copy(&guard, &target),
            Err(SqliteRecoveryError::Indeterminate)
        );
        assert!(!target.exists());
        assert_eq!(fixture.metadata(), metadata);
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn fingerprint_reaches_the_last_chunk_without_changing_shared_offsets() {
    let fixture = Fixture::new();
    let bytes = vec![b'a'; 2 * 64 * 1024 + 7];
    std::fs::write(&fixture.paths[1], &bytes).expect("multiple fingerprint chunks");
    let mut guard = fixture.bind();
    let object = object_mut(&mut guard, 1);
    let mut descriptor = &object.descriptor;
    descriptor
        .seek(SeekFrom::Start(11))
        .expect("fixture shared cursor");
    object.revalidate_content().expect("unchanged full content");
    assert_eq!(descriptor.stream_position().expect("shared cursor"), 11);
    let mut changed = bytes;
    *changed.last_mut().expect("last byte") ^= 1;
    std::fs::write(&fixture.paths[1], changed).expect("rewrite last chunk");
    make_timestamps_indistinguishable(object_mut(&mut guard, 1));
    assert_eq!(guard.revalidate_metadata(), Ok(()));
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Indeterminate)
    );
}

#[test]
fn copied_buffer_must_match_binding_even_when_source_is_unchanged() {
    let fixture = Fixture::new();
    let guard = fixture.bind();
    let source = std::fs::read(&fixture.paths[0]).expect("retained database");
    let metadata = fixture.metadata();
    let mut substituted = source.clone();
    substituted[0] ^= 0x20;
    assert_eq!(guard.verify_inspection_unchanged(), Ok(()));
    assert_eq!(
        guard.inner.database.verify_copied_bytes(&substituted),
        Err(SqliteRecoveryError::Indeterminate),
        "a later successful source reread cannot authenticate different copied bytes"
    );
    assert_eq!(guard.inner.database.verify_copied_bytes(&source), Ok(()));
    let target = fixture.home.join("candidate.sqlite3");
    fixture
        .config
        .materialize_identity_bound_recovery_copy(&guard, &target)
        .expect("unchanged actual recovery copy");
    assert_eq!(std::fs::read(&target).expect("copied database"), source);
    assert!(!sqlite_sidecar_path(&target, "-shm").exists());
    for path in &fixture.paths {
        assert_eq!(
            FileSnapshot::validated(
                &std::fs::symlink_metadata(path).expect("source metadata"),
                ObjectKind::PrivateFile,
            )
            .expect("source still private"),
            metadata[path]
        );
    }
}

#[test]
fn missing_content_qualification_never_verifies_or_materializes() {
    for oversized_index in [0, 2] {
        let fixture = Fixture::new();
        fixture.resize(oversized_index, MAX_FILE_BYTES + 1);
        let guard = fixture.bind();
        assert_eq!(guard.revalidate_metadata(), Ok(()));
        assert!(guard.inner.database.content_digest.is_none());
        let metadata = fixture.metadata();
        assert_eq!(
            guard.verify_inspection_unchanged(),
            Err(SqliteRecoveryError::Unavailable)
        );
        assert_eq!(
            guard.inner.database.verify_copied_bytes(b"original bytes"),
            Err(SqliteRecoveryError::Unavailable)
        );
        let target = fixture.home.join("candidate.sqlite3");
        assert_eq!(
            fixture
                .config
                .materialize_identity_bound_recovery_copy(&guard, &target),
            Err(SqliteRecoveryError::Unavailable)
        );
        assert!(!target.exists());
        assert_eq!(fixture.metadata(), metadata);
    }
}

#[test]
fn shm_counts_toward_fingerprint_budget_without_changing_copy_budget() {
    let fixture = Fixture::new();
    fixture.resize(0, MAX_FILE_BYTES);
    fixture.resize(1, MAX_FILE_BYTES);
    fixture.resize(2, 1);
    fixture.resize(3, 0);
    // The copied database+WAL+journal is exactly the original 256 MiB limit.
    // The full retained fingerprint set is one byte larger due only to SHM.
    let guard = fixture.bind();
    assert_eq!(guard.revalidate_metadata(), Ok(()));
    assert!(!super::content::fingerprint_eligible(
        &guard.inner.database,
        &guard.inner.sidecars
    ));
    let metadata = fixture.metadata();
    assert_eq!(
        guard.verify_inspection_unchanged(),
        Err(SqliteRecoveryError::Unavailable)
    );
    let target = fixture.home.join("candidate.sqlite3");
    assert_eq!(
        fixture
            .config
            .materialize_identity_bound_recovery_copy(&guard, &target),
        Err(SqliteRecoveryError::Unavailable)
    );
    assert!(!target.exists());
    assert_eq!(fixture.metadata(), metadata);
}

#[test]
fn empty_sidecars_receive_real_digests_and_copy_without_shm() {
    let fixture = Fixture::new();
    for index in 1..4 {
        fixture.resize(index, 0);
    }
    let guard = fixture.bind();
    assert_eq!(guard.verify_inspection_unchanged(), Ok(()));
    for sidecar in &guard.inner.sidecars {
        let RetainedOptionalObject::Present(object) = sidecar else {
            panic!("present empty sidecar");
        };
        assert!(object.content_digest.is_some());
        assert_eq!(object.verify_copied_bytes(b""), Ok(()));
    }
    let target = fixture.home.join("candidate.sqlite3");
    fixture
        .config
        .materialize_identity_bound_recovery_copy(&guard, &target)
        .expect("copy with empty WAL and journal");
    assert_eq!(
        std::fs::read(sqlite_sidecar_path(&target, "-wal")).expect("empty WAL"),
        b""
    );
    assert_eq!(
        std::fs::read(sqlite_sidecar_path(&target, "-journal")).expect("empty journal"),
        b""
    );
    assert!(!sqlite_sidecar_path(&target, "-shm").exists());
}
