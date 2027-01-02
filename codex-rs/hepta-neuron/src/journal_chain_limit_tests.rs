use super::*;

use pretty_assertions::assert_eq;

#[test]
fn empty_and_over_limit_chains_reject_without_repair_or_lock_retention() {
    let (fixture, acknowledged, _) = complete_chain();
    append_partial(&fixture, "root");
    let before = chain_bytes(&fixture);
    assert_eq!(
        SparseJournal::recover_chain_anchored(Vec::new(), config(), scope(), acknowledged).err(),
        Some(JournalError::InvalidAnchor)
    );
    let oversized = (0..=SparseJournal::MAX_CHAIN_SEGMENTS)
        .map(|_| (fixture.file("root"), 1))
        .collect();
    assert_eq!(
        SparseJournal::recover_chain_anchored(oversized, config(), scope(), acknowledged).err(),
        Some(JournalError::InvalidLimit)
    );
    assert_eq!(chain_bytes(&fixture), before);
    drop(checked(LockedFile::acquire(fixture.file("root"))));
}

#[test]
fn maximum_length_chain_validates_all_segments_before_repair() {
    let fixture = Fixture::new();
    let names: Vec<String> = (0..SparseJournal::MAX_CHAIN_SEGMENTS)
        .map(|index| match index {
            0 => "root".to_owned(),
            value if value + 1 == SparseJournal::MAX_CHAIN_SEGMENTS => "successor".to_owned(),
            value => format!("bounded-{value}"),
        })
        .collect();
    for name in &names[1..names.len() - 1] {
        checked(
            OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(fixture.root.join(name)),
        );
    }
    let mut owner = checked(SparseJournal::open(
        fixture.file(&names[0]),
        config(),
        scope(),
        /*max_records*/ 1,
    ));
    let mut previous = checked(owner.commit(Digest32::ZERO, &tick(/*sequence*/ 1)));
    for (index, name) in names.iter().enumerate().skip(1) {
        let mut successor = checked(owner.start_successor(fixture.file(name), /*max_records*/ 1));
        previous = checked(successor.commit(previous.checkpoint_after, &tick(index as u64 + 1)));
        owner = successor;
    }
    let acknowledged = JournalAnchor {
        sequence: names.len() as u64,
        checkpoint_digest: previous.checkpoint_after,
    };
    drop(owner);
    let complete: Vec<Vec<u8>> = names.iter().map(|name| fixture.bytes(name)).collect();
    for name in &names {
        append_partial(&fixture, name);
    }
    let segments = names.iter().map(|name| (fixture.file(name), 1)).collect();
    let recovered = checked(SparseJournal::recover_chain_anchored(
        segments,
        config(),
        scope(),
        acknowledged,
    ));
    assert_eq!(checked(recovered.current_anchor()), Some(acknowledged));
    assert_eq!(checked(recovered.remaining_capacity()), 0);
    drop(recovered);
    for (name, expected) in names.iter().zip(complete) {
        assert_eq!(fixture.bytes(name), expected);
    }
}
