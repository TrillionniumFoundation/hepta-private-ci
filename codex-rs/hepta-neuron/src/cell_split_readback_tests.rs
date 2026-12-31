use super::*;

use pretty_assertions::assert_eq;
use std::fs::File;
use std::sync::Mutex;

#[derive(Clone)]
struct GenesisWitness(Arc<Mutex<Option<JournalAnchor>>>);

impl AnchorWitnessStore for GenesisWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        Ok(*checked(self.0.lock()))
    }

    fn compare_and_swap(
        &mut self,
        _expected: Option<JournalAnchor>,
        _next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        panic!("split readback must not advance its witness");
    }
}

fn read_split<W: AnchorWitnessStore>(
    fixture: &Fixture,
    source: TraceSpec,
    targets: Vec<TraceSpec>,
    identity: Digest32,
    witness: W,
) -> Result<CellOwnerJournalReadbackV1<W, TemporalTraceConfigV2>, CellExecutionError> {
    CellOwnerJournalReadbackV1::reopen_with_split_genesis(
        checked(File::open(fixture.0.join("split-readback"))),
        witness,
        source,
        targets,
        identity,
        /*max_records*/ 64,
    )
}

#[test]
fn typed_readback_rejects_split_genesis_without_modifying_retained_state() {
    let source = Source::new();
    let children = children();
    let targets: Vec<_> = children
        .iter()
        .map(|child| child.partition.clone())
        .collect();
    let genesis = checked(source.prepare(children));
    let identity = genesis.identity();
    let fixture = Fixture::new();
    let writer = checked(TraceRun::open_with_split_genesis(
        fixture.file("split-readback"),
        fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let receipt = checked(writer.split_genesis_receipt());
    drop(writer);
    let path = fixture.0.join("split-readback");
    let bytes = checked(fs::read(&path));
    let witness = checked(fs::read(fixture.0.join("witness")));
    assert!(matches!(
        CellOwnerJournalReadbackV1::open(
            checked(File::open(&path)),
            fixture.witness(),
            targets.clone(),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(&path)), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    let reopened = checked(TraceRun::reopen_with_split_genesis(
        fixture.file("split-readback"),
        fixture.witness(),
        source.spec.clone(),
        targets,
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(checked(reopened.split_genesis_receipt()), receipt);
    assert_eq!(source.model.0, 3);
}

#[test]
fn split_readback_retains_exact_q61_receipts_and_pending_without_dispatch() {
    let source = Source::new();
    let children = children();
    let targets: Vec<_> = children
        .iter()
        .map(|child| child.partition.clone())
        .collect();
    let genesis = checked(source.prepare(children));
    let identity = genesis.identity();
    let fixture = Fixture::new();
    let mut writer = checked(TraceJournal::open_with_split_genesis(
        fixture.file("split-readback"),
        fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let migration = checked(writer.split_genesis_receipt());
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let mut receipts = Vec::new();
    for target in &targets {
        receipts.push(commit(
            &mut writer,
            &target.definition,
            &encoder,
            &mut model,
            raw_input(target, "after-split", /*time*/ 13, &[1, -1]),
        ));
    }
    let snapshots: Vec<_> = targets
        .iter()
        .map(|target| checked(writer.snapshot(&target.scope)))
        .collect();
    for snapshot in &snapshots {
        let state = checked(snapshot.checkpoint.as_ref().ok_or("missing trace"));
        assert!(
            state
                .trace_q61()
                .iter()
                .any(|value| value % (1_i128 << 37) != 0)
        );
    }
    let prepared = checked(prepare_cell_step(
        &targets[0].definition,
        &writer,
        &encoder,
        raw_input(&targets[0], "pending-child", /*time*/ 30, &[3, -3]),
        /*now_micros*/ 30,
    ));
    drop(checked(infer_cell(
        prepared,
        &mut writer,
        &mut model,
        /*now_micros*/ 31,
    )));
    let pending = checked(writer.pending_inference(&targets[0].scope));
    let head = checked(writer.witness.current());
    assert_ne!(head, Some(migration.genesis_frame_anchor));
    drop(writer);
    let bytes = checked(fs::read(fixture.0.join("split-readback")));
    let witness_bytes = checked(fs::read(fixture.0.join("witness")));
    let anchor = Arc::new(Mutex::new(head));
    let witness = GenesisWitness(Arc::clone(&anchor));
    let reader = checked(read_split(
        &fixture,
        source.spec.clone(),
        targets.clone(),
        identity,
        witness.clone(),
    ));
    let second = checked(read_split(
        &fixture,
        source.spec.clone(),
        targets.clone(),
        identity,
        witness.clone(),
    ));
    assert_eq!(checked(reader.split_genesis_receipt()), migration);
    for (snapshot, receipt) in snapshots.iter().zip(&receipts) {
        assert_eq!(checked(reader.snapshot(&snapshot.scope)), *snapshot);
        assert_eq!(
            checked(second.lookup(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )),
            Some(receipt.clone())
        );
    }
    assert_eq!(
        checked(reader.pending_inference(&targets[0].scope)),
        pending
    );
    assert!(matches!(
        CellOwnerJournalV1::reopen_with_split_genesis(
            fixture.file("split-readback"),
            witness,
            source.spec.clone(),
            targets.clone(),
            identity,
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::OwnerUnavailable)
    ));
    *checked(anchor.lock()) = None;
    assert_eq!(
        reader.split_genesis_receipt(),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        reader.snapshot(&targets[0].scope),
        Err(CellExecutionError::CommitUncertain)
    );
    drop((reader, second));
    assert_eq!(checked(fs::read(fixture.0.join("split-readback"))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_bytes);
    assert_eq!(
        (model.0, encoder.0.borrow().len(), source.model.0),
        (3, 3, 3)
    );
}

#[test]
fn split_readback_refuses_unwitnessed_suffix_and_torn_genesis_without_repair() {
    let source = Source::new();
    let children = children();
    let targets: Vec<_> = children
        .iter()
        .map(|child| child.partition.clone())
        .collect();
    let genesis = checked(source.prepare(children));
    let identity = genesis.identity();
    let fixture = Fixture::new();
    let mut writer = checked(TraceJournal::open_with_split_genesis(
        fixture.file("split-readback"),
        fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let acknowledged = checked(writer.witness.current());
    let path = fixture.0.join("split-readback");
    let first_frame = journal_bytes(&mut writer);
    commit(
        &mut writer,
        &targets[0].definition,
        &RawEncoder::default(),
        &mut Echo::default(),
        raw_input(&targets[0], "unwitnessed-child", /*time*/ 13, &[1, -1]),
    );
    drop(writer);
    let bytes = checked(fs::read(&path));
    let witness_bytes = checked(fs::read(fixture.0.join("witness")));
    let witness = GenesisWitness(Arc::new(Mutex::new(acknowledged)));
    assert!(matches!(
        read_split(
            &fixture,
            source.spec.clone(),
            targets.clone(),
            identity,
            witness.clone()
        ),
        Err(CellExecutionError::CommitUncertain)
    ));
    assert_eq!(checked(fs::read(&path)), bytes);
    let torn = &first_frame[..first_frame.len() - 1];
    checked(fs::write(&path, torn));
    assert!(matches!(
        read_split(&fixture, source.spec, targets, identity, witness),
        Err(CellExecutionError::AcknowledgedHistoryMissing)
    ));
    assert_eq!(checked(fs::read(&path)), torn);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_bytes);
}

#[test]
fn split_readback_requires_original_source_targets_identity_and_acknowledged_head() {
    let mut source = Source::new();
    let children = children();
    let targets: Vec<_> = children
        .iter()
        .map(|child| child.partition.clone())
        .collect();
    let genesis = checked(source.prepare(children));
    let identity = genesis.identity();
    let fixture = Fixture::new();
    let writer = checked(TraceJournal::open_with_split_genesis(
        fixture.file("split-readback"),
        fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let snapshots: Vec<_> = targets
        .iter()
        .map(|target| checked(writer.snapshot(&target.scope)))
        .collect();
    let head = checked(writer.witness.current());
    drop(writer);
    let witness = GenesisWitness(Arc::new(Mutex::new(head)));
    let reader = checked(read_split(
        &fixture,
        source.spec.clone(),
        targets.clone(),
        identity,
        witness.clone(),
    ));
    for snapshot in &snapshots {
        assert_eq!(checked(reader.snapshot(&snapshot.scope)), *snapshot);
    }
    drop(reader);
    let bytes = checked(fs::read(fixture.0.join("split-readback")));
    let witness_bytes = checked(fs::read(fixture.0.join("witness")));
    let mut changed_source = source.spec.clone();
    changed_source.definition.bundle_digest = d("changed-source");
    assert!(matches!(
        read_split(
            &fixture,
            changed_source,
            targets.clone(),
            identity,
            witness.clone()
        ),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    let mut reordered = targets.clone();
    reordered.reverse();
    assert!(matches!(
        read_split(
            &fixture,
            source.spec.clone(),
            reordered,
            identity,
            witness.clone()
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert!(matches!(
        read_split(
            &fixture,
            source.spec.clone(),
            targets.clone(),
            d("changed-identity"),
            witness,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert!(matches!(
        read_split(
            &fixture,
            source.spec.clone(),
            targets.clone(),
            identity,
            GenesisWitness(Arc::new(Mutex::new(None))),
        ),
        Err(CellExecutionError::AcknowledgedHistoryMissing)
    ));
    assert_eq!(checked(fs::read(fixture.0.join("split-readback"))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_bytes);
    let source_head = checked(source.journal.witness.current());
    let ordinary_path = source.fixture.0.join("source");
    let ordinary_bytes = journal_bytes(&mut source.journal);
    let source_spec = source.spec.clone();
    drop(source.journal);
    assert!(matches!(
        CellOwnerJournalReadbackV1::reopen_with_split_genesis(
            checked(File::open(&ordinary_path)),
            GenesisWitness(Arc::new(Mutex::new(source_head))),
            source_spec,
            targets,
            identity,
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(ordinary_path)), ordinary_bytes);
}
