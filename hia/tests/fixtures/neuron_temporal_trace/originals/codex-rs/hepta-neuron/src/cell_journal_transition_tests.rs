use super::*;
use pretty_assertions::assert_eq;

fn rejects_before_append(change: impl FnOnce(&mut CellStateProposalV1)) {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let mut proposed = proposal(&mut journal, input("run1"));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.snapshot(&scope("run1"))),
    );
    change(&mut proposed);
    let committed = commit_cell_step(&mut journal, proposed, /*now_micros*/ 13);
    let after = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.snapshot(&scope("run1"))),
    );
    drop(journal);
    let reopened = CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        specs(),
        /*max_records*/ 64,
    );
    let cold = reopened.as_ref().map(|owner| {
        checked(owner.snapshot(&scope("run1")))
            .checkpoint
            .map(|checkpoint| checkpoint.digest())
    });
    assert!(
        committed.is_err(),
        "invalid proposal was acknowledged: receipt={:?}, live={:?}, cold={cold:?}, journal_changed={}",
        committed.as_ref().map(|receipt| receipt.checkpoint_after),
        after.2.checkpoint.as_ref().map(SparseCheckpoint::digest),
        after.0 != before.0,
    );
    assert_eq!(after, before);
    let reopened = checked(reopened);
    assert!(checked(reopened.pending_inference(&scope("run1"))).is_some());
    assert_eq!(checked(reopened.snapshot(&scope("run1"))).revision, 0);
}

#[test]
fn incorrect_checkpoint_after_cannot_poison_acknowledged_history() {
    rejects_before_append(|proposal| proposal.receipt.checkpoint_after = d("wrong-after"));
}

#[test]
fn incorrect_checkpoint_before_cannot_poison_acknowledged_history() {
    rejects_before_append(|proposal| proposal.receipt.checkpoint_before = d("wrong-before"));
}

#[test]
fn substituted_checkpoint_cannot_change_after_cold_recovery() {
    rejects_before_append(|proposal| {
        let mut changed_tick = proposal.tick.clone();
        changed_tick.drive_q24[0] += 1;
        let (changed, _) = checked(sparse_tick(
            &definition().native,
            &changed_tick,
            proposal.snapshot.checkpoint.as_ref(),
        ));
        proposal.checkpoint = changed;
    });
}

#[test]
fn incorrect_checkpoint_size_cannot_poison_acknowledged_history() {
    rejects_before_append(|proposal| proposal.receipt.cost.checkpoint_bytes += 1);
}

#[test]
fn changed_tick_scope_cannot_poison_acknowledged_history() {
    rejects_before_append(|proposal| proposal.tick.scope_digest = d("wrong-tick-scope"));
}

#[test]
fn changed_receipt_scope_cannot_change_after_cold_recovery() {
    rejects_before_append(|proposal| proposal.receipt.scope = scope("run2"));
}

#[test]
fn out_of_range_confidence_cannot_poison_acknowledged_history() {
    rejects_before_append(|proposal| proposal.receipt.confidence_ppm = 1_000_001);
}

#[test]
fn out_of_range_ood_cannot_poison_acknowledged_history() {
    rejects_before_append(|proposal| proposal.receipt.ood_ppm = 1_000_001);
}
