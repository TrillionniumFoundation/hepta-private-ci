use super::*;

use pretty_assertions::assert_eq;
use std::fs::File;

#[test]
fn typed_readback_rejects_split_genesis_without_modifying_retained_state() {
    let source = Source::new();
    let children = children();
    let targets: Vec<_> = children.iter().map(|child| child.partition.clone()).collect();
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
