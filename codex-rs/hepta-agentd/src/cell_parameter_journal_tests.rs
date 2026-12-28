use super::*;
use codex_hepta_learning_artifacts::*;

#[path = "cell_parameter_journal_test_support.rs"]
mod support;
use support::*;

#[test]
fn durable_owner_replays_original_requests_after_real_successor_and_cold_open() {
    // Compare independent deterministic prefixes. The longest run retains the
    // same live owner through retry, conflict and successor as in normal use.
    let published = through_prefix(Prefix::Published);
    assert_eq!(through_prefix(Prefix::Retried), published);
    assert_eq!(through_prefix(Prefix::Conflicted), published);
    assert_ne!(through_prefix(Prefix::Reopened), published);
}

enum Prefix {
    Published,
    Retried,
    Conflicted,
    Reopened,
}

fn through_prefix(step: Prefix) -> [Vec<u8>; 2] {
    let f = Fixture::new();
    let mut owner = f.bootstrap().expect("explicit new owner");
    assert_eq!(owner.current_anchor().expect("new frontier"), None);
    let first = request(owner.owner().expect("original core"), "original-operation");
    let receipt = owner
        .publish(first.clone())
        .expect("first durable publication");
    if matches!(step, Prefix::Published) {
        return f.closed_bytes(owner);
    }
    let replay = CellParameterBundleReceiptV1 {
        disposition: CellParameterBundleAppendDispositionV1::IdempotentReplay,
        ..receipt
    };
    assert_eq!(owner.publish(first.clone()).expect("exact retry"), replay);
    if matches!(step, Prefix::Retried) {
        return f.closed_bytes(owner);
    }
    let mut conflict = first.clone();
    conflict.expected_head_digest = digest("different original predecessor");
    assert!(matches!(
        owner.publish(conflict),
        Err(Error::Owner(CellParameterBundleErrorV1::IdentityConflict(
            _
        )))
    ));
    if matches!(step, Prefix::Conflicted) {
        return f.closed_bytes(owner);
    }
    let second = request(owner.owner().expect("same core"), "actual-successor");
    let successor = owner
        .publish(second.clone())
        .expect("real second publication");
    let anchor = owner
        .current_anchor()
        .expect("witnessed frontier")
        .expect("published");
    let records = vec![first.bundle.clone(), second.bundle];
    assert_eq!(owner.owner().expect("same core").records(), records);
    let retained = f.closed_bytes(owner);
    let mut reopened = f.recover(anchor).expect("same journal and witness");
    assert_eq!(
        reopened.current_anchor().expect("same frontier"),
        Some(anchor)
    );
    assert_eq!(
        reopened.owner().expect("replayed core").head_digest(),
        successor.head_digest
    );
    assert_eq!(reopened.owner().expect("replayed core").records(), records);
    assert_eq!(
        reopened
            .publish(first)
            .expect("old exact retry after successor"),
        replay
    );
    assert_eq!(f.closed_bytes(reopened), retained);
    retained
}

#[test]
fn recovery_removes_only_an_incomplete_suffix_after_the_exact_witness() {
    for tail in [vec![0, 0], vec![0, 0, 0, 100, 9, 8, 7]] {
        let f = Fixture::new();
        let mut owner = f.bootstrap().expect("new owner");
        let original = request(owner.owner().expect("core"), "committed-operation");
        owner.publish(original.clone()).expect("durable publish");
        let anchor = owner.current_anchor().expect("current").expect("published");
        let before = f.closed_bytes(owner);
        f.append(&tail);
        let mut reopened = f.recover(anchor).expect("safe incomplete-tail repair");
        assert_eq!(
            reopened.current_anchor().expect("unchanged frontier"),
            Some(anchor)
        );
        assert_eq!(
            reopened.owner().expect("same history").records(),
            &[original.bundle]
        );
        assert_eq!(f.closed_bytes(reopened), before);
    }
}

#[test]
fn recovery_rejects_scope_substitution_and_bootstrap_on_existing_history() {
    let f = Fixture::new();
    let mut owner = f.bootstrap().expect("new owner");
    let original = request(owner.owner().expect("core"), "scope-bound-operation");
    owner.publish(original).expect("durable publish");
    let anchor = owner.current_anchor().expect("current").expect("published");
    drop(owner);
    let before = f.bytes();
    let mut changed = f.config.clone();
    changed.scope.run_id = id("another-origin-run");
    assert!(matches!(
        Journal::recover(f.file("journal"), f.witness(), changed, anchor),
        Err(Error::ScopeMismatch)
    ));
    assert!(matches!(f.bootstrap(), Err(Error::BootstrapRequiresEmpty)));
    assert_eq!(f.bytes(), before);
}

#[test]
fn an_exact_retry_remains_readable_at_the_durable_record_limit() {
    assert_eq!(at_limit(LimitStep::Full), at_limit(LimitStep::Retried));
}

enum LimitStep {
    Full,
    Retried,
}

fn at_limit(step: LimitStep) -> [Vec<u8>; 2] {
    let mut f = Fixture::new();
    f.config.maximum_records = 2;
    let mut owner = f.bootstrap().expect("new bounded owner");
    let first = request(owner.owner().expect("core"), "first-operation");
    let receipt = owner.publish(first.clone()).expect("first");
    let second = request(owner.owner().expect("core"), "second-operation");
    owner.publish(second).expect("second");
    if matches!(step, LimitStep::Full) {
        return f.closed_bytes(owner);
    }
    let third = request(owner.owner().expect("core"), "beyond-bound");
    assert!(matches!(owner.publish(third), Err(Error::Capacity)));
    assert_eq!(
        owner.publish(first).expect("old exact retry"),
        CellParameterBundleReceiptV1 {
            disposition: CellParameterBundleAppendDispositionV1::IdempotentReplay,
            ..receipt
        }
    );
    f.closed_bytes(owner)
}

#[path = "cell_parameter_journal_fault_tests.rs"]
mod faults;
