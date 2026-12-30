use std::fs;
use std::io;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::FsProjectionPersistenceV1;
use super::JOURNAL_FILE;
use super::MAX_BACKUP_BYTES;
use super::NduProjectionStoreError;
use super::NduProjectionStoreV1;
use super::ProjectionPersistenceV1;
use super::read_journal_image;
use crate::NduProjectionJournalError;
use crate::NduProjectionJournalV1;
use crate::NduProjectionKindV1;

struct RecoveryPersistence {
    root: PathBuf,
    fail_parent: AtomicBool,
    parent_attempts: AtomicUsize,
}

impl RecoveryPersistence {
    fn new(root: &Path) -> Self {
        Self {
            root: root.to_path_buf(),
            fail_parent: AtomicBool::default(),
            parent_attempts: AtomicUsize::default(),
        }
    }
}

impl ProjectionPersistenceV1 for RecoveryPersistence {
    fn write_temp(&self, path: &Path, bytes: &[u8]) -> io::Result<()> {
        FsProjectionPersistenceV1.write_temp(path, bytes)
    }

    fn sync_temp(&self, path: &Path) -> io::Result<()> {
        FsProjectionPersistenceV1.sync_temp(path)
    }

    fn rename(&self, from: &Path, to: &Path) -> io::Result<()> {
        FsProjectionPersistenceV1.rename(from, to)
    }

    fn sync_parent(&self, root: &Path) -> io::Result<()> {
        assert_eq!(root, self.root.as_path());
        self.parent_attempts.fetch_add(/*val*/ 1, Ordering::Relaxed);
        if self.fail_parent.load(Ordering::Relaxed) {
            return Err(io::Error::other("injected recovery directory-sync failure"));
        }
        FsProjectionPersistenceV1.sync_parent(root)
    }
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

#[test]
fn failed_recovery_barrier_cannot_publish_healthy_or_lose_revocation()
-> Result<(), Box<dyn std::error::Error>> {
    let root = tempfile::tempdir()?;
    let persistence = Arc::new(RecoveryPersistence::new(root.path()));
    let objective = digest("objective");
    let subject = digest("subject");
    let projection = digest("projection");
    let mut store = NduProjectionStoreV1::open_with_persistence(root.path(), persistence.clone())?;
    store.append_projection(
        NduProjectionKindV1::Preference,
        digest("projection-id"),
        objective,
        subject,
        projection,
    )?;
    store.select_projection(digest("selection-id"), objective, subject, projection)?;
    let parent_before = persistence.parent_attempts.load(Ordering::Relaxed);
    persistence
        .fail_parent
        .store(/*val*/ true, Ordering::Relaxed);
    assert_eq!(
        store.revoke_projection(digest("revocation-id"), objective, subject, projection),
        Err(NduProjectionStoreError::Indeterminate)
    );
    assert!(store.is_indeterminate());
    assert_eq!(
        store.backup_bytes(),
        Err(NduProjectionStoreError::Indeterminate)
    );
    drop(store);
    let visible = fs::read(root.path().join(JOURNAL_FILE))?;

    let error = NduProjectionStoreV1::open_with_persistence(root.path(), persistence.clone())
        .err()
        .expect("recovery must not acknowledge an unsynchronized replacement");
    assert_eq!(error, NduProjectionStoreError::Indeterminate);
    assert_eq!(
        (
            persistence.parent_attempts.load(Ordering::Relaxed),
            fs::read(root.path().join(JOURNAL_FILE))?,
        ),
        (parent_before + 2, visible.clone())
    );

    persistence
        .fail_parent
        .store(/*val*/ false, Ordering::Relaxed);
    let reopened = NduProjectionStoreV1::open_with_persistence(root.path(), persistence.clone())?;
    assert!(!reopened.is_indeterminate());
    assert_eq!(
        (
            persistence.parent_attempts.load(Ordering::Relaxed),
            reopened.selected_projection_digest(objective, subject)?,
            reopened.entries()?.len(),
            reopened.backup_bytes()?,
        ),
        (parent_before + 3, None, 3, visible)
    );
    Ok(())
}

#[test]
fn corrupt_and_partial_images_reject_before_recovery_barrier()
-> Result<(), Box<dyn std::error::Error>> {
    let root = tempfile::tempdir()?;
    let persistence = Arc::new(RecoveryPersistence::new(root.path()));
    let mut journal = NduProjectionJournalV1::new();
    journal.append_projection(
        NduProjectionKindV1::Utility,
        digest("projection-id"),
        digest("objective"),
        digest("subject"),
        digest("projection"),
    )?;
    let valid = journal.export_bytes();
    let mut corrupt = valid.clone();
    *corrupt.last_mut().expect("nonempty complete image") ^= 1;
    let partial = valid[..valid.len() - 1].to_vec();

    for (image, expected) in [
        (corrupt, NduProjectionJournalError::CorruptEntryDigest),
        (partial, NduProjectionJournalError::Truncated),
    ] {
        fs::write(root.path().join(JOURNAL_FILE), &image)?;
        let error = NduProjectionStoreV1::open_with_persistence(root.path(), persistence.clone())
            .err()
            .expect("invalid image must not be admitted");
        assert_eq!(
            (
                error,
                persistence.parent_attempts.load(Ordering::Relaxed),
                fs::read(root.path().join(JOURNAL_FILE))?,
            ),
            (NduProjectionStoreError::Journal(expected), 0, image)
        );
    }
    Ok(())
}

struct CountingReader {
    remaining: usize,
    returned_bytes: usize,
    read_calls: usize,
}

impl Read for CountingReader {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        self.read_calls += 1;
        let count = buffer.len().min(self.remaining);
        buffer[..count].fill(/*value*/ 0);
        self.remaining -= count;
        self.returned_bytes += count;
        Ok(count)
    }
}

#[test]
fn oversized_metadata_rejects_before_first_journal_read() {
    let mut reader = CountingReader {
        remaining: 2 * (MAX_BACKUP_BYTES + 1),
        returned_bytes: 0,
        read_calls: 0,
    };
    assert_eq!(
        read_journal_image(&mut reader, MAX_BACKUP_BYTES as u64 + 1),
        Err(NduProjectionStoreError::BackupTooLarge)
    );
    assert_eq!((reader.returned_bytes, reader.read_calls), (0, 0));
}

#[test]
fn bounded_journal_read_stops_at_sentinel_and_accepts_exact_limit()
-> Result<(), Box<dyn std::error::Error>> {
    let mut growing = CountingReader {
        remaining: 2 * (MAX_BACKUP_BYTES + 1),
        returned_bytes: 0,
        read_calls: 0,
    };
    assert_eq!(
        read_journal_image(&mut growing, /*reported_len*/ 0),
        Err(NduProjectionStoreError::BackupTooLarge)
    );
    assert_eq!(
        (growing.returned_bytes, growing.remaining),
        (MAX_BACKUP_BYTES + 1, MAX_BACKUP_BYTES + 1)
    );

    let mut exact = CountingReader {
        remaining: MAX_BACKUP_BYTES,
        returned_bytes: 0,
        read_calls: 0,
    };
    let bytes = read_journal_image(&mut exact, MAX_BACKUP_BYTES as u64)?;
    assert_eq!(
        (bytes.len(), exact.returned_bytes, exact.remaining),
        (MAX_BACKUP_BYTES, MAX_BACKUP_BYTES, 0)
    );
    Ok(())
}
