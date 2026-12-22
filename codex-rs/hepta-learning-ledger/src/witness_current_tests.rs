use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::OpenOptions;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;

static NEXT: AtomicU64 = AtomicU64::new(/*v*/ 0);

struct Fixture(PathBuf);
impl Fixture {
    fn new() -> TestResult<Self> {
        let serial = NEXT.fetch_add(/*val*/ 1, Ordering::Relaxed);
        let path = std::env::temp_dir().join(format!(
            "hepta-witness-current-{}-{serial}",
            std::process::id()
        ));
        fs::create_dir(&path)?;
        Ok(Self(path))
    }

    fn file(&self) -> TestResult<File> {
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.0.join("witness"))?)
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn binding() -> Digest32 {
    Digest32::of_bytes(b"current-witness-original-binding")
}

fn frontier(sequence: u64) -> LedgerWitnessFrontier {
    LedgerWitnessFrontier {
        anchor: LedgerAnchor {
            sequence,
            chain_digest: Digest32::of_bytes(&sequence.to_le_bytes()),
        },
        segment: None,
        sealed: false,
    }
}

fn populated(fixture: &Fixture) -> TestResult<LedgerWitnessStore> {
    let mut store = LedgerWitnessStore::create(fixture.file()?, binding())?;
    store.advance(LedgerWitnessFrontier::empty(), frontier(/*sequence*/ 1))?;
    store.advance(frontier(/*sequence*/ 1), frontier(/*sequence*/ 2))?;
    Ok(store)
}

fn bytes(store: &mut LedgerWitnessStore) -> TestResult<Vec<u8>> {
    Ok(store
        .file
        .qualification_bytes(/*maximum_bytes*/ 8 * 1024 * 1024)?)
}

#[test]
fn current_reread_preserves_original_cursor_bytes_and_append_owner() -> TestResult<()> {
    let fixture = Fixture::new()?;
    let mut store = populated(&fixture)?;
    let original = bytes(&mut store)?;
    store.file.seek(SeekFrom::Start(7)).unwrap();
    assert_eq!(
        store.read_current_frontier().unwrap(),
        frontier(/*sequence*/ 2)
    );
    assert_eq!(store.file.stream_position().unwrap(), 7);
    assert_eq!(bytes(&mut store)?, original);
    store
        .advance(frontier(/*sequence*/ 2), frontier(/*sequence*/ 3))
        .unwrap();
    drop(store);
    let mut recovered = LedgerWitnessStore::recover(fixture.file()?, binding()).unwrap();
    assert_eq!(
        recovered.read_current_frontier().unwrap(),
        frontier(/*sequence*/ 3)
    );
    Ok(())
}

#[test]
fn current_refuses_physical_length_changes_without_repair_or_rearm() -> TestResult<()> {
    for mutation in 0..3 {
        let fixture = Fixture::new()?;
        let mut store = populated(&fixture)?;
        let original = bytes(&mut store)?;
        match mutation {
            0 => store.file.set_len((HEADER + FRAME) as u64).unwrap(),
            1 => store.file.set_len((original.len() - 1) as u64).unwrap(),
            2 => {
                store.file.seek(SeekFrom::End(0)).unwrap();
                store.file.write_all(&[0]).unwrap();
            }
            _ => unreachable!(),
        }
        let changed = bytes(&mut store)?;
        store.file.seek(SeekFrom::Start(9)).unwrap();
        assert!(store.read_current_frontier().is_err());
        assert_eq!(store.file.stream_position().unwrap(), 9);
        assert_eq!(bytes(&mut store)?, changed);
        store.file.seek(SeekFrom::Start(0)).unwrap();
        store.file.write_all(&original).unwrap();
        store.file.set_len(original.len() as u64).unwrap();
        assert_eq!(
            store.read_current_frontier(),
            Err(DurableLedgerError::Poisoned)
        );
    }
    Ok(())
}

#[test]
fn current_detects_rehashed_history_even_with_unchanged_latest_frontier() -> TestResult<()> {
    let fixture = Fixture::new()?;
    let mut store = populated(&fixture)?;
    let mut historical = frontier(/*sequence*/ 1);
    historical.anchor.chain_digest = Digest32::of_bytes(b"other-valid-history");
    let frame = encode_frontier(historical).unwrap();
    store.file.seek(SeekFrom::Start(HEADER as u64)).unwrap();
    store.file.write_all(&frame).unwrap();
    let changed = bytes(&mut store)?;
    // Both frames remain well-formed, monotone and independently checksummed;
    // the latest frontier is still the retained frontier(2).
    assert_eq!(store.frontier().unwrap(), frontier(/*sequence*/ 2));
    assert_eq!(
        store.read_current_frontier(),
        Err(DurableLedgerError::AnchorMismatch)
    );
    assert_eq!(bytes(&mut store)?, changed);
    Ok(())
}

#[test]
fn recovered_current_detects_same_length_corruption_and_valid_frontier_substitution()
-> TestResult<()> {
    for rehash in [false, true] {
        let fixture = Fixture::new()?;
        drop(populated(&fixture)?);
        let mut store = LedgerWitnessStore::recover(fixture.file()?, binding()).unwrap();
        let mut changed = bytes(&mut store)?;
        let offset = HEADER + FRAME;
        changed[offset + 24] ^= 1;
        if rehash {
            let checksum = Digest32::of_bytes(&changed[offset..offset + FRAME - 32]);
            changed[offset + FRAME - 32..].copy_from_slice(checksum.as_array());
        }
        store.file.seek(SeekFrom::Start(0)).unwrap();
        store.file.write_all(&changed).unwrap();
        assert!(store.read_current_frontier().is_err());
        assert_eq!(bytes(&mut store)?, changed);
    }
    Ok(())
}
