use super::transport::Mode;
use super::transport::RECORD;
use super::transport::REPLY;
use super::transport::WORKSPACE;
use super::transport::put_word;
use super::*;

fn d(value: u8) -> Digest32 {
    Digest32::from_array([value; 32])
}

fn state() -> PlannerJournalV1 {
    let mut state = PlannerJournalV1::new();
    state
        .append(PlannerJournalKindV1::Decision, d(1), d(1))
        .unwrap();
    state
        .append(PlannerJournalKindV1::Decision, d(2), d(2))
        .unwrap();
    state
        .append(PlannerJournalKindV1::SelectedPlan, d(3), d(1))
        .unwrap();
    state
}

fn capture(request: &Request) -> (Vec<u8>, [u8; WORKSPACE], u32) {
    let mut bytes = zeroed(request.capacity);
    let mut workspace = [0; WORKSPACE];
    let written =
        codex_utils_hia_native::control_planner_journal(&request.bytes, &mut bytes, &mut workspace)
            .expect("real admitted Journal symbol");
    assert!(admission::admit(request, &bytes, &workspace, written).is_ok());
    (bytes, workspace, written)
}

fn reject_changed_bytes(request: &Request, offsets: impl Iterator<Item = usize>) {
    let (bytes, workspace, written) = capture(request);
    for offset in offsets {
        let mut changed = bytes.clone();
        changed[offset] ^= 1;
        assert!(
            admission::admit(request, &changed, &workspace, written).is_err(),
            "offset {offset}"
        );
    }
}

fn reject_changed_workspace(request: &Request, offsets: impl Iterator<Item = usize>) {
    let (bytes, workspace, written) = capture(request);
    for offset in offsets {
        let mut changed = workspace;
        changed[offset] ^= 1;
        assert!(
            admission::admit(request, &bytes, &changed, written).is_err(),
            "workspace {offset}"
        );
    }
}

#[test]
fn full_owned_state_round_trips_after_revocation() {
    let mut journal = state();
    assert_eq!(journal.selected_plan_digest(), Some(d(1)));
    journal.revoke(d(4), d(1)).unwrap();
    assert_eq!(journal.selected_plan_digest(), None);
    let reopened = PlannerJournalV1::reopen(&journal.export_bytes()).unwrap();
    assert_eq!(reopened, journal);
    assert_eq!(reopened.head(), journal.head());
    assert!(reopened.contains_head(journal.head()));
    assert!(reopened.contains_head(PlannerJournalHeadV1::empty()));
    assert!(!reopened.contains_head(PlannerJournalHeadV1 {
        sequence: 0,
        entry_digest: d(9)
    }));
}

#[test]
fn idempotent_selection_replay_survives_revocation_without_mutation() {
    let mut journal = state();
    let selected = journal.entries()[2].clone();
    journal.revoke(d(4), d(1)).unwrap();
    let before = journal.clone();
    assert_eq!(
        journal
            .append(PlannerJournalKindV1::SelectedPlan, d(3), d(1))
            .unwrap(),
        selected
    );
    assert_eq!(journal, before);
    assert_eq!(
        journal.append(PlannerJournalKindV1::SelectedPlan, d(5), d(1)),
        Err(PlannerJournalError::RevokedPlan)
    );
    assert_eq!(journal, before);
}

#[test]
fn append_errors_keep_complete_owned_state_and_original_priority() {
    let mut journal = state();
    let before = journal.clone();
    for (kind, identity, payload, expected) in [
        (
            PlannerJournalKindV1::Decision,
            d(1),
            Digest32::ZERO,
            PlannerJournalError::EmptyDigest,
        ),
        (
            PlannerJournalKindV1::Snapshot,
            d(1),
            d(1),
            PlannerJournalError::IdentityConflict,
        ),
        (
            PlannerJournalKindV1::Snapshot,
            d(4),
            d(1),
            PlannerJournalError::InvalidSnapshotRecord,
        ),
        (
            PlannerJournalKindV1::Decision,
            d(4),
            d(1),
            PlannerJournalError::InvalidDecisionRecord,
        ),
        (
            PlannerJournalKindV1::SelectedPlan,
            d(4),
            d(9),
            PlannerJournalError::DecisionNotRecorded,
        ),
        (
            PlannerJournalKindV1::Revocation,
            d(4),
            d(9),
            PlannerJournalError::RevocationTargetNotRecorded,
        ),
    ] {
        assert_eq!(journal.append(kind, identity, payload), Err(expected));
        assert_eq!(journal, before);
    }
}

#[test]
fn revoked_latest_selection_does_not_fall_back_to_an_earlier_plan() {
    let mut journal = state();
    journal
        .append(PlannerJournalKindV1::SelectedPlan, d(4), d(2))
        .unwrap();
    journal.revoke(d(5), d(2)).unwrap();
    assert_eq!(journal.selected_plan_digest(), None);
    assert_eq!(
        PlannerJournalV1::reopen(&journal.export_bytes()).unwrap(),
        journal
    );
}

#[test]
fn appended_entry_metadata_and_entire_request_echo_are_checked() {
    let request = Request::append(
        &state().entries,
        PlannerJournalKindV1::Revocation,
        d(4),
        d(1),
    );
    reject_changed_bytes(
        &request,
        (160..REPLY + RECORD)
            .chain(48..80)
            .chain([0, 8, 16, 24, 32, 40, 80, 120, 128, 136, 144, 152]),
    );
}

#[test]
fn workspace_reserved_bytes_digest_and_extents_are_checked() {
    let request = Request::append(&state().entries, PlannerJournalKindV1::Decision, d(9), d(9));
    reject_changed_workspace(&request, 192..352);
    let (bytes, workspace, written) = capture(&request);
    assert_eq!(written, 464);
    for written in [0, 1, 319, 320, 463, 465, u32::MAX] {
        assert!(admission::admit(&request, &bytes, &workspace, written).is_err());
    }
    assert!(admission::admit(&request, &bytes[..319], &workspace, 319).is_err());
    assert!(admission::admit(&request, &bytes, &workspace[..607], 464).is_err());
}

#[test]
fn replay_requires_exact_original_entry_and_an_unchanged_workspace() {
    let request = Request::append(
        &state().entries,
        PlannerJournalKindV1::SelectedPlan,
        d(3),
        d(1),
    );
    reject_changed_bytes(&request, REPLY..REPLY + RECORD);
    reject_changed_workspace(&request, 0..WORKSPACE);
}

#[test]
fn original_error_frames_cannot_carry_state_or_hidden_tail_data() {
    let request = Request::append(&state().entries, PlannerJournalKindV1::Decision, d(1), d(9));
    let (_, _, written) = capture(&request);
    assert_eq!(written, REPLY as u32);
    reject_changed_bytes(&request, (32..144).chain(160..request.capacity));
}

#[test]
fn exported_wire_and_reopened_records_bind_every_field() {
    let journal = state();
    let export = Request::export(&journal.entries);
    reject_changed_bytes(&export, REPLY..export.capacity);
    let (bytes, _, _) = capture(&export);
    let reopen = Request::reopen(&bytes[REPLY..]);
    reject_changed_bytes(&reopen, REPLY..reopen.capacity);
}

#[test]
fn query_flags_and_non_hashing_workspace_are_checked() {
    let journal = state();
    let request = Request::query(&journal.entries, journal.head());
    assert_eq!(request.mode, Mode::Query);
    let (bytes, workspace, written) = capture(&request);
    for offset in [80, 120, 128] {
        let mut changed = bytes.clone();
        put_word(&mut changed, offset, 2);
        assert!(admission::admit(&request, &changed, &workspace, written).is_err());
    }
    reject_changed_workspace(&request, 0..WORKSPACE);
}
