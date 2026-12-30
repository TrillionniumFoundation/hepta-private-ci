//! White-box test confined to temporary files of this test process.
use super::*;
use std::fs::OpenOptions;
use std::sync::atomic::{AtomicU64, Ordering};
static NEXT: AtomicU64 = AtomicU64::new(0);
struct Private(std::path::PathBuf);
impl Drop for Private {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
    }
}

fn fixture() -> (Private, FileAnchorWitnessStore, JournalScope, Generation) {
    let path = std::env::temp_dir().join(format!(
        "lease-audit-local-{}-{}",
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    ));
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)
        .unwrap();
    let home = Private(path);
    let scope = JournalScope {
        scope_digest: Digest32::of_bytes(b"lease audit unit test"),
        objective_digest: Digest32::of_bytes(b"temporary fixture only"),
    };
    let generation = Generation::new(7).unwrap();
    let mut store = FileAnchorWitnessStore::open(file, scope.clone(), generation, 8).unwrap();
    let first = JournalAnchor {
        sequence: 1,
        checkpoint_digest: Digest32::of_bytes(b"first test frame"),
    };
    let second = JournalAnchor {
        sequence: 2,
        checkpoint_digest: Digest32::of_bytes(b"second test frame"),
    };
    store.compare_and_swap(None, first).unwrap();
    store.compare_and_swap(Some(first), second).unwrap();
    (home, store, scope, generation)
}

#[test]
fn lease_locked_clean_is_read_only() {
    let (_home, mut w, scope, g) = fixture();
    let bytes = w.snapshot_bytes().unwrap();
    assert_eq!(
        w.audit_locked_v2(scope.clone(), g).unwrap(),
        w.current().unwrap()
    );
    assert!(matches!(
        w.audit_locked_v2(scope, Generation::new(8).unwrap()),
        Err(WitnessStoreError::ContextMismatch)
    ));
    assert_eq!(w.snapshot_bytes().unwrap(), bytes);
}

#[test]
fn lease_locked_finds_bad_early_record_despite_cached_tip() {
    let (_home, mut w, scope, g) = fixture();
    let tip = w.current().unwrap();
    let mut data = w.snapshot_bytes().unwrap();
    data[HEADER + RECORD - 1] ^= 1;
    w.file.rewind().unwrap();
    w.file.write_all(&data).unwrap();
    w.file.sync_data().unwrap();
    assert_eq!(w.current().unwrap(), tip);
    assert!(matches!(
        w.audit_locked_v2(scope, g),
        Err(WitnessStoreError::Corrupt)
    ));
    assert_eq!(w.snapshot_bytes().unwrap(), data);
}

#[test]
fn lease_locked_finds_lost_bytes_despite_cached_tip() {
    let (_home, mut w, scope, g) = fixture();
    let tip = w.current().unwrap();
    w.file.set_len((HEADER + RECORD) as u64).unwrap();
    w.file.sync_all().unwrap();
    assert_eq!(w.current().unwrap(), tip);
    assert!(matches!(
        w.audit_locked_v2(scope, g),
        Err(WitnessStoreError::Corrupt)
    ));
    assert_eq!(w.file.metadata().unwrap().len(), (HEADER + RECORD) as u64);
}
