use super::*;

use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

static NEXT: AtomicU64 = AtomicU64::new(0);

// Opaque authored local fixtures, not actual qualification or human authorization.
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct Temporary(PathBuf);

impl Temporary {
    fn new() -> Self {
        Self(std::env::temp_dir().join(format!(
            "hepta-publication-journal-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        )))
    }

    fn create(&self) -> File {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&self.0)
            .expect("create fixture")
    }

    fn open(&self) -> File {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.0)
            .expect("open fixture")
    }

    fn bytes(&self) -> Vec<u8> {
        fs::read(&self.0).expect("read fixture")
    }

    fn replace(&self, bytes: &[u8]) {
        fs::write(&self.0, bytes).expect("write isolated fixture");
    }
}

impl Drop for Temporary {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.0);
    }
}

fn create(file: &Temporary, limit: usize) -> FileQualificationPublicationJournalV1 {
    FileQualificationPublicationJournalV1::create(
        file.create(),
        digest("job"),
        digest("contract"),
        limit,
    )
    .unwrap()
}

fn recover(
    file: &Temporary,
    limit: usize,
    anchor: ProductInputJournalAnchorV1,
) -> JournalResult<FileQualificationPublicationJournalV1> {
    FileQualificationPublicationJournalV1::recover(
        file.open(),
        digest("job"),
        digest("contract"),
        limit,
        anchor,
    )
}

#[test]
fn retains_owned_publication_and_cold_recovers_all_bytes() {
    let file = Temporary::new();
    let journal = create(&file, /*limit*/ 64);
    let prepared = journal.anchor();
    assert_eq!(journal.publication_bytes(), None);
    assert!(!journal.is_indeterminate());
    assert_eq!(file.bytes().len() as u64, HEADER_BYTES);
    drop(journal);

    let mut journal = recover(&file, /*limit*/ 64, prepared).unwrap();
    let payload = vec![0, 255, 1, 0, 127, 128, 42, 13];
    let expected = payload.clone();
    let pointer = payload.as_ptr();
    journal.publish(payload).unwrap();
    assert_eq!(journal.publication_bytes(), Some(expected.as_slice()));
    assert_eq!(journal.publication_bytes().unwrap().as_ptr(), pointer);
    let published = journal.anchor();
    let raw = file.bytes();
    assert_eq!(
        raw.len() as u64,
        HEADER_BYTES + FRAME_OVERHEAD + expected.len() as u64
    );
    drop(journal);

    let journal = recover(&file, /*limit*/ 64, published).unwrap();
    assert_eq!(journal.anchor(), published);
    assert_eq!(journal.publication_bytes(), Some(expected.as_slice()));
    assert!(!journal.is_indeterminate());
    assert_eq!(file.bytes(), raw);
}

#[test]
fn invalid_payloads_and_duplicate_publication_never_append() {
    let file = Temporary::new();
    let mut journal = create(&file, /*limit*/ 4);
    let prepared = journal.anchor();
    let initial = file.bytes();
    assert!(matches!(
        journal.publish(Vec::new()),
        Err(JournalError::InvalidRecord)
    ));
    assert!(matches!(
        journal.publish(vec![1; 5]),
        Err(JournalError::Capacity)
    ));
    assert_eq!(journal.anchor(), prepared);
    assert_eq!(journal.publication_bytes(), None);
    assert!(!journal.is_indeterminate());
    assert_eq!(file.bytes(), initial);

    journal.publish(vec![1; 4]).unwrap();
    let published = journal.anchor();
    let bytes = file.bytes();
    assert!(matches!(
        journal.publish(vec![1; 4]),
        Err(JournalError::InvalidTransition)
    ));
    assert!(matches!(
        journal.publish(vec![2; 4]),
        Err(JournalError::InvalidTransition)
    ));
    assert_eq!(journal.anchor(), published);
    assert_eq!(journal.publication_bytes(), Some([1_u8; 4].as_slice()));
    assert!(!journal.is_indeterminate());
    assert_eq!(file.bytes(), bytes);
}

#[test]
fn header_binds_all_inputs_and_create_refuses_existing_bytes() {
    let file = Temporary::new();
    let journal = create(&file, /*limit*/ 64);
    let anchor = journal.anchor();
    let bytes = file.bytes();
    drop(journal);
    for (job, contract, limit) in [
        (digest("other job"), digest("contract"), 64),
        (digest("job"), digest("other contract"), 64),
        (digest("job"), digest("contract"), 63),
    ] {
        assert!(matches!(
            FileQualificationPublicationJournalV1::recover(
                file.open(),
                job,
                contract,
                limit,
                anchor,
            ),
            Err(JournalError::InvalidBinding)
        ));
        assert_eq!(file.bytes(), bytes);
    }
    assert!(matches!(
        FileQualificationPublicationJournalV1::create(
            file.open(),
            digest("job"),
            digest("contract"),
            /*max_payload_bytes*/ 64,
        ),
        Err(JournalError::Conflict)
    ));
    assert_eq!(file.bytes(), bytes);
    assert_eq!(
        recover(&file, /*limit*/ 64, anchor).unwrap().anchor(),
        anchor
    );
}

#[test]
fn limits_reject_before_writing_and_maximum_payload_fits_exactly() {
    for limit in [0, MAX_PAYLOAD_BYTES + 1] {
        let file = Temporary::new();
        assert!(matches!(
            FileQualificationPublicationJournalV1::create(
                file.create(),
                digest("job"),
                digest("contract"),
                limit,
            ),
            Err(JournalError::InvalidLimits)
        ));
        assert_eq!(file.bytes(), Vec::<u8>::new());
    }
    for (job, contract) in [
        (Digest32::ZERO, digest("contract")),
        (digest("job"), Digest32::ZERO),
    ] {
        let file = Temporary::new();
        assert!(matches!(
            FileQualificationPublicationJournalV1::create(
                file.create(),
                job,
                contract,
                /*max_payload_bytes*/ 64,
            ),
            Err(JournalError::InvalidBinding)
        ));
        assert_eq!(file.bytes(), Vec::<u8>::new());
    }
    let file = Temporary::new();
    let mut journal = create(&file, MAX_PAYLOAD_BYTES);
    assert_eq!(file.bytes().len() as u64, HEADER_BYTES);
    journal.publish(vec![167; MAX_PAYLOAD_BYTES]).unwrap();
    let anchor = journal.anchor();
    assert_eq!(file.bytes().len() as u64, journal.capacity);
    drop(journal);
    let journal = recover(&file, MAX_PAYLOAD_BYTES, anchor).unwrap();
    assert_eq!(
        journal.publication_bytes(),
        Some(vec![167; MAX_PAYLOAD_BYTES].as_slice())
    );
}

#[test]
fn exact_anchor_refuses_unacknowledged_tail_and_missing_publication() {
    let file = Temporary::new();
    let mut journal = create(&file, /*limit*/ 64);
    let prepared = journal.anchor();
    let header = file.bytes();
    journal.publish(vec![9; 8]).unwrap();
    let published = journal.anchor();
    let complete = file.bytes();
    drop(journal);
    for anchor in [
        prepared,
        ProductInputJournalAnchorV1 {
            sequence: 0,
            head: published.head,
        },
        ProductInputJournalAnchorV1 {
            sequence: 2,
            head: published.head,
        },
        ProductInputJournalAnchorV1 {
            sequence: 1,
            head: digest("wrong head"),
        },
        ProductInputJournalAnchorV1 {
            sequence: 1,
            head: Digest32::ZERO,
        },
    ] {
        assert!(matches!(
            recover(&file, /*limit*/ 64, anchor),
            Err(JournalError::AnchorNotFound)
        ));
        assert_eq!(file.bytes(), complete);
    }
    let missing = Temporary::new();
    missing.replace(&header);
    assert!(matches!(
        recover(&missing, /*limit*/ 64, published),
        Err(JournalError::AnchorNotFound)
    ));
    assert_eq!(missing.bytes(), header);
}

#[test]
fn lock_is_exclusive_for_create_and_recovery_and_released_on_drop() {
    let file = Temporary::new();
    let journal = create(&file, /*limit*/ 64);
    let anchor = journal.anchor();
    assert!(matches!(
        recover(&file, /*limit*/ 64, anchor),
        Err(JournalError::LockUnavailable)
    ));
    assert!(matches!(
        FileQualificationPublicationJournalV1::create(
            file.open(),
            digest("job"),
            digest("contract"),
            /*max_payload_bytes*/ 64,
        ),
        Err(JournalError::LockUnavailable)
    ));
    drop(journal);
    let journal = recover(&file, /*limit*/ 64, anchor).unwrap();
    assert_eq!(journal.anchor(), anchor);
}

#[test]
fn strict_reader_rejects_short_unknown_corrupt_and_trailing_bytes_without_repair() {
    let source = Temporary::new();
    let mut journal = create(&source, /*limit*/ 64);
    journal.publish(vec![3; 8]).unwrap();
    let anchor = journal.anchor();
    let complete = source.bytes();
    drop(journal);
    let mut invalid = Vec::new();
    for end in [0, 8, 40, 80, 111, 113, 155, 156, 157, complete.len() - 1] {
        invalid.push(complete[..end].to_vec());
    }
    for offset in [0, 80, 116, 124, 156, 157, complete.len() - 1] {
        let mut bytes = complete.clone();
        bytes[offset] ^= 0x80;
        invalid.push(bytes);
    }
    for size in [0_u32, 1, u32::MAX] {
        let mut bytes = complete.clone();
        bytes[112..116].copy_from_slice(&size.to_le_bytes());
        invalid.push(bytes);
    }
    let mut trailing = complete.clone();
    trailing.push(0);
    invalid.push(trailing);
    let mut doubled = complete.clone();
    doubled.extend_from_slice(&complete[112..]);
    invalid.push(doubled);
    for bytes in invalid {
        let file = Temporary::new();
        file.replace(&bytes);
        assert!(recover(&file, /*limit*/ 64, anchor).is_err());
        assert_eq!(file.bytes(), bytes);
    }
    assert_eq!(source.bytes(), complete);
}

#[test]
fn changed_file_length_poison_closes_publication_without_overwriting() {
    let file = Temporary::new();
    let mut journal = create(&file, /*limit*/ 64);
    let anchor = journal.anchor();
    file.open().set_len(HEADER_BYTES + 1).unwrap();
    let external = file.bytes();
    assert!(matches!(
        journal.publish(vec![5]),
        Err(JournalError::Conflict)
    ));
    assert!(journal.is_indeterminate());
    assert_eq!(journal.anchor(), anchor);
    assert_eq!(journal.publication_bytes(), None);
    assert!(matches!(
        journal.publish(vec![5]),
        Err(JournalError::Poisoned)
    ));
    assert_eq!(file.bytes(), external);
}

#[cfg(unix)]
#[test]
fn real_read_only_file_write_error_is_indeterminate_and_never_publishes() {
    let file = Temporary::new();
    let journal = create(&file, /*limit*/ 64);
    let anchor = journal.anchor();
    let bytes = file.bytes();
    drop(journal);
    let mut journal = FileQualificationPublicationJournalV1::recover(
        File::open(&file.0).unwrap(),
        digest("job"),
        digest("contract"),
        /*max_payload_bytes*/ 64,
        anchor,
    )
    .unwrap();
    assert!(matches!(
        journal.publish(vec![1]),
        Err(JournalError::Indeterminate(_))
    ));
    assert!(journal.is_indeterminate());
    assert_eq!(journal.anchor(), anchor);
    assert_eq!(journal.publication_bytes(), None);
    assert!(matches!(
        journal.publish(vec![1]),
        Err(JournalError::Poisoned)
    ));
    assert_eq!(file.bytes(), bytes);
}
