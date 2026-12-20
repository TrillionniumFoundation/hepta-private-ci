use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::sync::Mutex;

#[derive(Clone)]
struct ObservedAnchor(Arc<Mutex<Option<JournalAnchor>>>);

impl AnchorWitnessStore for ObservedAnchor {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        Ok(*checked(self.0.lock()))
    }

    fn compare_and_swap(
        &mut self,
        _expected: Option<JournalAnchor>,
        _next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        panic!("readback must never advance the anchor");
    }
}

fn open_readback<W: AnchorWitnessStore>(
    fixture: &Fixture,
    witness: W,
) -> Result<CellOwnerJournalReadbackV1<W>, CellExecutionError> {
    CellOwnerJournalReadbackV1::open(
        checked(File::open(fixture.0.join("journal"))),
        witness,
        specs(),
        /*max_records*/ 64,
    )
}

#[test]
fn read_only_handles_reopen_acknowledged_state_and_recheck_the_witness() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let proposed = proposal(&mut journal, input("run1"));
    let receipt = checked(commit_cell_step(
        &mut journal,
        proposed,
        /*now_micros*/ 13,
    ));
    let expected = checked(journal.snapshot(&receipt.scope));
    let acknowledged = checked(journal.witness.current());
    drop(journal);
    let path = fixture.0.join("journal");
    let before = checked(fs::read(&path));

    let anchor = Arc::new(Mutex::new(acknowledged));
    let witness = ObservedAnchor(Arc::clone(&anchor));
    let readback = checked(open_readback(&fixture, witness.clone()));
    let second_reader = checked(open_readback(&fixture, witness.clone()));
    assert!(matches!(
        CellOwnerJournalV1::open(
            fixture.file("journal"),
            witness,
            specs(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::OwnerUnavailable)
    ));
    assert_eq!(checked(readback.snapshot(&receipt.scope)), expected);
    assert_eq!(
        checked(second_reader.lookup(
            &receipt.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest
        )),
        Some(receipt.clone())
    );
    assert_eq!(checked(readback.pending_inference(&receipt.scope)), None);

    *checked(anchor.lock()) = None;
    assert_eq!(
        readback.snapshot(&receipt.scope),
        Err(CellExecutionError::CommitUncertain)
    );
    drop((readback, second_reader));
    assert_eq!(checked(fs::read(path)), before);
    assert_eq!(checked(fixture.witness().current()), acknowledged);
}

#[test]
fn readback_neither_acknowledges_a_complete_suffix_nor_repairs_a_torn_one() {
    let fixture = Fixture::new();
    let fail = Arc::new(AtomicBool::new(false));
    let mut writer = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        FailOnce {
            inner: fixture.witness(),
            fail: Arc::clone(&fail),
        },
        specs(),
        /*max_records*/ 64,
    ));
    let proposed = proposal(&mut writer, input("run1"));
    let acknowledged = checked(writer.witness.current());
    assert!(acknowledged.is_some());
    let acknowledged_bytes = journal_bytes(&mut writer);
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        commit_cell_step(&mut writer, proposed, /*now_micros*/ 13),
        Err(CellExecutionError::CommitUncertain)
    );
    drop(writer);
    let path = fixture.0.join("journal");
    let complete_suffix = checked(fs::read(&path));
    assert!(complete_suffix.len() > acknowledged_bytes.len());
    let witness = ObservedAnchor(Arc::new(Mutex::new(acknowledged)));
    assert!(matches!(
        open_readback(&fixture, witness.clone()),
        Err(CellExecutionError::CommitUncertain)
    ));
    assert_eq!(checked(fs::read(&path)), complete_suffix);

    let mut writer = checked(File::create(&path));
    checked(writer.write_all(&acknowledged_bytes));
    checked(writer.write_all(&[0, 0]));
    checked(writer.sync_all());
    drop(writer);
    let incomplete = checked(fs::read(&path));
    assert!(matches!(
        open_readback(&fixture, witness),
        Err(CellExecutionError::CommitUncertain)
    ));
    assert_eq!(checked(fs::read(path)), incomplete);
    assert_eq!(checked(fixture.witness().current()), acknowledged);
}

#[test]
fn readback_refuses_a_file_without_acknowledged_history() {
    let fixture = Fixture::new();
    let file = fixture.file("journal");
    drop(file);
    let witness = ObservedAnchor(Arc::new(Mutex::new(None)));
    assert!(matches!(
        open_readback(&fixture, witness),
        Err(CellExecutionError::AcknowledgedHistoryMissing)
    ));
    assert!(checked(fs::read(fixture.0.join("journal"))).is_empty());
}
