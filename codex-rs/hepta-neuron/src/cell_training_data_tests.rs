//! Ordinary two-frame storage and lost-ack readback with real file witnesses.

use super::*;
use crate::FileAnchorWitnessStore;
use crate::JournalAnchor;
use crate::JournalScope;
use crate::WitnessStoreError;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::fs::{self};
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

type TestResult = Result<(), Box<dyn std::error::Error>>;
static NEXT: AtomicU64 = AtomicU64::new(1);

struct QualificationProfile<const VERSION: u32>;
impl<const VERSION: u32> CellTrainingDataProfileV1 for QualificationProfile<VERSION> {
    type Owners = Vec<u8>;
    type Status = u8;
    const PROFILE_ID: &'static str = "hepta.cell-head-training.extension.data-qualification";
    const SCHEMA_VERSION: u32 = VERSION;
    const MAXIMUM_PAYLOAD_BYTES: u32 = 256;
    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E> {
        Ok(owners.clone())
    }
    fn empty() -> Self::Status {
        0
    }
    fn transition(status: &u8, payload: &[u8], _: &Vec<u8>) -> Result<u8, E> {
        match (*status, payload) {
            (0, b"admitted") => Ok(1),
            (1, b"completed") => Ok(2),
            (2, _) => Err(E::AttemptAlreadyAdmitted),
            _ => Err(E::InvalidInput),
        }
    }
}
type Journal<W = FileAnchorWitnessStore> = CellTrainingDataJournalV1<QualificationProfile<1>, W>;

struct Temp(PathBuf);
impl Temp {
    fn new() -> Result<Self, Box<dyn std::error::Error>> {
        let path = std::env::temp_dir().join(format!(
            "hepta-data-profile-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path)?;
        Ok(Self(path))
    }
    fn file(&self, name: &str) -> Result<File, std::io::Error> {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.0.join(name))?;
        #[cfg(unix)]
        File::open(&self.0)?.sync_all()?;
        Ok(file)
    }
    fn witness(&self) -> Result<FileAnchorWitnessStore, Box<dyn std::error::Error>> {
        Ok(FileAnchorWitnessStore::open(
            self.file("witness")?,
            JournalScope {
                scope_digest: Journal::<FileAnchorWitnessStore>::binding_digest(&owners())?,
                objective_digest: Digest32::of_bytes(b"controlled-data-readback"),
            },
            Generation::new(1)?,
            /*max_records*/ 2,
        )?)
    }
    fn open(&self) -> Result<Journal, Box<dyn std::error::Error>> {
        Ok(Journal::open(
            self.file("journal")?,
            self.witness()?,
            owners(),
        )?)
    }
}
impl Drop for Temp {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn owners() -> Vec<u8> {
    b"controlled-original-data-owner/attempt-1".to_vec()
}

#[test]
fn validated_two_frames_cold_read_exact_original_bytes() -> TestResult {
    let temp = Temp::new()?;
    let mut journal = temp.open()?;
    assert_eq!(journal.readback()?, &0);
    let empty = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    assert_eq!(journal.append(b"completed"), Err(E::InvalidInput));
    assert_eq!(journal.append(&vec![0; 257]), Err(E::CapacityExceeded));
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        empty
    );
    journal.append(b"admitted")?;
    assert_eq!(journal.readback()?, &1);
    journal.append(b"completed")?;
    assert_eq!(journal.readback()?, &2);
    assert_eq!(journal.append(b"completed"), Err(E::AttemptAlreadyAdmitted));
    let original = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    let witness = journal.store.witness.snapshot_bytes()?;
    drop(journal);
    let mut cold = temp.open()?;
    assert_eq!(cold.readback()?, &2);
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut cold.store.file)?,
        original
    );
    assert_eq!(cold.store.witness.snapshot_bytes()?, witness);
    println!(
        "DATA_COLD_READ journal={} witness={}",
        Digest32::of_bytes(&original),
        Digest32::of_bytes(&witness)
    );
    Ok(())
}

#[test]
fn original_admission_is_data_and_new_schema_cannot_reinterpret_it() -> TestResult {
    let temp = Temp::new()?;
    let mut journal = temp.open()?;
    journal.append(b"admitted")?;
    drop(journal);
    let original = fs::read(temp.0.join("journal"))?;
    let changed = CellTrainingDataJournalV1::<QualificationProfile<2>, _>::open(
        temp.file("journal")?,
        temp.witness()?,
        owners(),
    );
    assert!(matches!(changed, Err(E::ContextMismatch)));
    let mut cold = temp.open()?;
    assert_eq!(cold.readback()?, &1);
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut cold.store.file)?,
        original
    );
    Ok(())
}

struct LostCompletionAck {
    inner: FileAnchorWitnessStore,
    pending: bool,
}
impl AnchorWitnessStore for LostCompletionAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)?;
        if next.sequence == 2 && std::mem::take(&mut self.pending) {
            return Err(WitnessStoreError::Indeterminate);
        }
        Ok(())
    }
}

#[test]
fn lost_completion_ack_stays_uncertain_until_original_recovery() -> TestResult {
    let temp = Temp::new()?;
    let mut journal = Journal::open(
        temp.file("journal")?,
        LostCompletionAck {
            inner: temp.witness()?,
            pending: true,
        },
        owners(),
    )?;
    journal.append(b"admitted")?;
    assert_eq!(journal.append(b"completed"), Err(E::CommitUncertain));
    assert_eq!(journal.readback(), Err(E::CommitUncertain));
    let original = crate::journal_lock::snapshot_bytes(&mut journal.store.file)?;
    journal.recover()?;
    assert_eq!(journal.readback()?, &2);
    assert_eq!(
        crate::journal_lock::snapshot_bytes(&mut journal.store.file)?,
        original
    );
    drop(journal);
    let mut cold = temp.open()?;
    assert_eq!(cold.readback()?, &2);
    Ok(())
}
