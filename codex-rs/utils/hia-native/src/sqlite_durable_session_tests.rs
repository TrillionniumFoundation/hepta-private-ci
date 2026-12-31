//! Regression source for actual-call classification, not a business readback.
//! Root must compile/run this new module before any pass can be recorded.
use super::super::ErrorFacts;
use super::*;

fn before() -> ResultSnapshot {
    ResultSnapshot {
        state: [1, 41, 73, 12, 1, 2, 1, 2, 1, 1, 0, 0, 0, 0, 0, 0],
        physical_slots_known: 1,
        connection_slot_live: 1,
        ..Default::default()
    }
}

fn effect(mut after: ResultSnapshot, ack: u64, rc: i32) -> Effect {
    after.state[3] += 2;
    after.request_event = 17;
    after.acknowledgement_event = ack;
    after.sqlite_rc = rc;
    Effect {
        returned: 0,
        result: Some(after),
        row: None,
        errors: Ok(std::array::from_fn(|_| ErrorFacts {
            capture_status: 0,
            returned: -1,
            extended: 0,
            message: Vec::new(),
        })),
    }
}

fn committed() -> Effect {
    let mut after = before();
    after.state[7] = 0;
    after.state[8] = 0;
    after.state[15] = 1;
    effect(after, /*ack*/ 18, /*rc*/ 0)
}

#[test]
fn original_commit_return_and_same_resource_ack_are_required_together() {
    assert_eq!(
        classify_commit(&before(), &committed()),
        CommitDisposition::Committed
    );
    let mut wrong = committed();
    wrong.result.as_mut().unwrap().sqlite_rc = 5;
    assert_eq!(
        classify_commit(&before(), &wrong),
        CommitDisposition::Unknown
    );
    wrong = committed();
    wrong.result.as_mut().unwrap().acknowledgement_event = 25;
    assert_eq!(
        classify_commit(&before(), &wrong),
        CommitDisposition::Unknown
    );
}

#[test]
fn other_owner_database_or_generation_cannot_supply_a_commit_receipt() {
    for index in [0, 1, 2, 4, 6, 9] {
        let mut wrong = committed();
        wrong.result.as_mut().unwrap().state[index] += 1;
        assert_eq!(
            classify_commit(&before(), &wrong),
            CommitDisposition::Unknown
        );
    }
    let mut wrong = committed();
    wrong.result.as_mut().unwrap().state[3] = before().state[3];
    assert_eq!(
        classify_commit(&before(), &wrong),
        CommitDisposition::Unknown
    );
}

#[test]
fn failed_active_commit_does_not_become_committed_or_rolled_back() {
    assert_eq!(
        classify_commit(&before(), &effect(before(), /*ack*/ 19, /*rc*/ 5)),
        CommitDisposition::FailedStillActive
    );
    for rc in [0, 100, 101, -1] {
        assert_eq!(
            classify_commit(&before(), &effect(before(), /*ack*/ 19, rc)),
            CommitDisposition::Unknown
        );
    }
}

#[test]
fn physical_disposal_cannot_supply_missing_business_commit_facts() {
    let mut disposed = before();
    disposed.state[5] = 0;
    disposed.state[7] = 5;
    disposed.connection_slot_live = 0;
    assert_eq!(
        classify_commit(&before(), &effect(disposed, /*ack*/ 26, /*rc*/ 0)),
        CommitDisposition::Unknown
    );
    let mut uncertain = before();
    uncertain.state[5] = 4;
    uncertain.state[7] = 5;
    assert_eq!(
        classify_commit(&before(), &effect(uncertain, /*ack*/ 25, /*rc*/ 0)),
        CommitDisposition::Unknown
    );
}

#[test]
fn a_prior_cancel_or_live_statement_cannot_be_a_clean_commit_prestate() {
    for index in [10, 13, 14] {
        let mut pre = before();
        pre.state[index] = 1;
        assert_eq!(
            classify_commit(&pre, &committed()),
            CommitDisposition::Unknown
        );
    }
    let mut pre = before();
    pre.physical_slots_known = 0;
    assert_eq!(
        classify_commit(&pre, &committed()),
        CommitDisposition::Unknown
    );
}

#[test]
fn exact_policy_refusal_is_not_entered_but_is_not_prior_attempt_recovery() {
    let mut refused = before();
    refused.bridge_status = 3;
    refused.request_event = 17;
    refused.sqlite_rc = -1;
    refused.semantic_code = 8;
    let mut call = effect(refused, /*ack*/ 0, /*rc*/ -1);
    call.returned = 3;
    assert_eq!(
        classify_commit(&before(), &call),
        CommitDisposition::NotEntered
    );
    call.result.as_mut().unwrap().request_event = 21;
    assert_eq!(
        classify_commit(&before(), &call),
        CommitDisposition::Unknown
    );
}

#[test]
fn detached_frame_allocation_refusal_is_pre_entry_in_the_frozen_parent() {
    let call = Effect {
        returned: 7,
        result: None,
        row: None,
        errors: Err(BoundaryError::Rejected(
            "frame allocation refused before effect".into(),
        )),
    };
    assert_eq!(
        classify_commit(&before(), &call),
        CommitDisposition::NotEntered
    );
}

#[test]
fn post_call_capture_failure_keeps_unknown_instead_of_reopening() {
    let mut call = committed();
    call.errors = Err(BoundaryError::Rejected(
        "post-call detached frame is incomplete".into(),
    ));
    assert_eq!(
        classify_commit(&before(), &call),
        CommitDisposition::Unknown
    );
}
