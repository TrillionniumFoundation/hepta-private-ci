use super::*;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::Mutex;

#[derive(Clone)]
struct ReadOnlyAnchor(Arc<Mutex<Option<JournalAnchor>>>);

impl AnchorWitnessStore for ReadOnlyAnchor {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        Ok(*checked(self.0.lock()))
    }

    fn compare_and_swap(
        &mut self,
        _expected: Option<JournalAnchor>,
        _next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        panic!("typed readback must not advance the independent witness");
    }
}

fn acknowledged(root: &Path) -> JournalAnchor {
    let witness = checked(FileAnchorWitnessStore::open(
        file(root, "witness"),
        JournalScope {
            scope_digest: d("hcsn-leased-journal"),
            objective_digest: d("owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ));
    checked(checked(witness.current()).ok_or("missing acknowledged anchor"))
}

fn partitions() -> Vec<CellJournalPartitionV1<HcsnLeasedConfigV1>> {
    vec![CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: leased_definition(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }]
}

fn observe(
    root: &Path,
    witness: ReadOnlyAnchor,
) -> Result<CellOwnerJournalReadbackV1<ReadOnlyAnchor, HcsnLeasedConfigV1>, CellExecutionError> {
    CellOwnerJournalReadbackV1::open(
        checked(File::open(root.join("journal"))),
        witness,
        partitions(),
        /*max_records*/ 64,
    )
}

#[test]
fn hcsn_leased_readback_preserves_all_state_bits_and_never_advances_witness() {
    let fixture = Fixture::new();
    let mut owner = open(&fixture.0);
    let mut control = NumericControl::default();
    commit(
        &mut owner,
        &mut control,
        request(/*event*/ 1, /*monotonic_micros*/ 1000),
    );
    let receipt = commit(
        &mut owner,
        &mut control,
        request(/*event*/ 2, /*monotonic_micros*/ 1_001_000),
    );
    let snapshot = checked(owner.snapshot(&receipt.scope));
    drop(owner);
    let head = acknowledged(&fixture.0);
    let before = checked(fs::read(fixture.0.join("journal")));
    let witness_before = checked(fs::read(fixture.0.join("witness")));
    let anchor = Arc::new(Mutex::new(Some(head)));
    let witness = ReadOnlyAnchor(Arc::clone(&anchor));
    let reader = checked(observe(&fixture.0, witness.clone()));
    let second_reader = checked(observe(&fixture.0, witness.clone()));
    assert_eq!(checked(reader.snapshot(&receipt.scope)), snapshot);
    let checkpoint = checked(
        checked(reader.snapshot(&receipt.scope))
            .checkpoint
            .ok_or("checkpoint"),
    );
    let expected = checked(snapshot.checkpoint.ok_or("checkpoint"));
    assert_eq!(checkpoint.encode(), expected.encode());
    assert_eq!(
        checked(second_reader.lookup(
            &receipt.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest
        )),
        Some(receipt.clone()),
    );
    assert_eq!(checked(reader.pending_inference(&receipt.scope)), None);
    assert!(matches!(
        CellOwnerJournalV1::open(
            file(&fixture.0, "journal"),
            witness,
            partitions(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::OwnerUnavailable),
    ));
    *checked(anchor.lock()) = None;
    assert_eq!(
        reader.snapshot(&receipt.scope),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        reader.pending_inference(&receipt.scope),
        Err(CellExecutionError::CommitUncertain)
    );
    drop((reader, second_reader));
    assert_eq!(control.calls, 2);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_before);
}

#[test]
fn hcsn_leased_readback_retains_the_original_typed_pending_request() {
    let fixture = Fixture::new();
    let mut owner = open(&fixture.0);
    let mut control = NumericControl::default();
    commit(
        &mut owner,
        &mut control,
        request(/*event*/ 1, /*monotonic_micros*/ 1000),
    );
    let input = request(/*event*/ 2, /*monotonic_micros*/ 1_001_000);
    let prepared = checked(prepare_cell_step(
        &leased_definition(),
        &owner,
        &HcsnLeasedNumeric32EncoderV1,
        input,
        /*now_micros*/ 1_001_000,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut owner,
        &mut control,
        /*now_micros*/ 1_001_001,
    ));
    drop(inferred);
    let scope = scope("run1");
    let snapshot = checked(owner.snapshot(&scope));
    let pending = checked(owner.pending_inference(&scope));
    assert!(pending.is_some());
    drop(owner);
    let head = acknowledged(&fixture.0);
    let before = checked(fs::read(fixture.0.join("journal")));
    let witness_before = checked(fs::read(fixture.0.join("witness")));
    let reader = checked(observe(
        &fixture.0,
        ReadOnlyAnchor(Arc::new(Mutex::new(Some(head)))),
    ));
    assert_eq!(checked(reader.snapshot(&scope)), snapshot);
    assert_eq!(checked(reader.pending_inference(&scope)), pending);
    drop(reader);
    assert_eq!(control.calls, 2);
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_before);
}

#[test]
fn hcsn_leased_readback_rejects_a_different_immutable_profile_without_repair() {
    let fixture = Fixture::new();
    let mut owner = open(&fixture.0);
    commit(
        &mut owner,
        &mut NumericControl::default(),
        request(/*event*/ 1, /*monotonic_micros*/ 1000),
    );
    drop(owner);
    let head = acknowledged(&fixture.0);
    let before = checked(fs::read(fixture.0.join("journal")));
    let mut specs = partitions();
    let definition = &mut specs[0].definition;
    let normalization = d("changed-readback-normalizer");
    definition.native = checked(HcsnLeasedConfigV1::new(
        definition.native.model().clone(),
        normalization,
        definition.native.generation(),
    ));
    definition.runtime.native_config_digest = definition.native.digest();
    definition.runtime.normalization_digest = normalization;
    checked(definition.semantic_digest());
    assert!(
        CellOwnerJournalReadbackV1::open(
            checked(File::open(fixture.0.join("journal"))),
            ReadOnlyAnchor(Arc::new(Mutex::new(Some(head)))),
            specs,
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), before);
    assert_eq!(acknowledged(&fixture.0), head);
}
