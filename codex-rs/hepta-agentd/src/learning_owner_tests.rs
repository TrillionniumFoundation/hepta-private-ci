//! In-process interruption tests using the learning-artifacts iteration fixture
//! adapted here so its private constructors stay out of the production API.
use super::AgentdLearningActionV1 as Action;
use super::AgentdLearningBindingV1 as Binding;
use super::AgentdLearningErrorV1 as Error;
use super::AgentdLearningOwnerV1 as Owner;
use super::codec;
use codex_hepta_learning_artifacts::*;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::read;
use std::fs::write;
use std::path::Path;
#[path = "learning_owner_fixture.rs"]
mod fixture;
use fixture::digest;
use fixture::id;
use fixture::owners;
use fixture::request;

const DATA: &str = "receipts";
const LOG: &str = "commits";

fn receipt(coordinator: &LearningIterationCoordinatorV1) -> LearningIterationReceiptV1 {
    fixture::receipt(coordinator)
        .unwrap_or_else(|err| panic!("journal fixture receipt failed: {err}"))
}

fn binding() -> Binding {
    let request = request();
    let owners = owners();
    let scope = FrozenLearningScopeV2::freeze(
        &request,
        &owners,
        LearningUpdateScopeV2::Cell,
        digest("rule"),
    )
    .expect("scope");
    Binding {
        request,
        owners,
        scope,
    }
}

fn rw(dir: &Path, name: &str) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(dir.join(name))
        .expect("rw")
}

fn recover(dir: &Path) -> Owner {
    Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).expect("anchored")
}

fn start(dir: &Path) -> Owner {
    for name in [DATA, LOG] {
        File::create_new(dir.join(name)).expect("create");
    }
    Owner::initialize(rw(dir, DATA), rw(dir, LOG), binding()).expect("origin")
}

#[test]
fn learning_owner_restarts_both_sides_of_every_stage() {
    for stop in [
        None,
        Some(LearningIterationStageV1::Evaluation),
        Some(LearningIterationStageV1::Proposal),
    ] {
        let tmp = tempfile::tempdir().expect("storage");
        let dir = tmp.path();
        let mut expected = LearningIterationCoordinatorV1::new(request(), owners())
            .expect("reference")
            .with_frozen_scope(binding().scope)
            .expect("scope");
        let mut owner = start(dir);
        while let Some(stage) = expected.next_stage() {
            let mut item = receipt(&expected);
            if Some(stage) == stop {
                match &mut item.observation {
                    LearningIterationObservationV1::Evaluation { disposition, .. } => {
                        *disposition = LearningEvaluationDispositionV1::NoUpdate;
                    }
                    LearningIterationObservationV1::Proposal { disposition, .. } => {
                        *disposition = LearningProposalDispositionV1::NoAdmissibleUpdate;
                    }
                    _ => panic!("unexpected stop"),
                }
            }
            assert_eq!(owner.snapshot(), Ok(expected.snapshot()));
            let selected = if stage == LearningIterationStageV1::NextUse {
                expected.next_task_bundle()
            } else {
                None
            };
            assert_eq!(owner.selected(), Ok(selected));
            let now = item.observed_unix_seconds;
            assert_eq!(owner.acknowledge(item.clone(), now), Err(Error::Unreserved));
            assert_eq!(owner.reserve(now), Ok(Action::Start(stage)));
            let pending = read(dir.join(LOG)).expect("witness");
            assert_eq!(owner.reserve(now), Ok(Action::ReadBack(stage)));
            drop(owner);
            let mut restored = recover(dir);
            assert_eq!(restored.reserve(now), Ok(Action::ReadBack(stage)));
            if let Some(last) = expected.snapshot().receipts.last() {
                assert_eq!(restored.acknowledge(last.clone(), now), Ok(false));
                assert_eq!(restored.reserve(now), Ok(Action::ReadBack(stage)));
            }
            assert_eq!(read(dir.join(LOG)).expect("readback"), pending);
            let mut bad = item.clone();
            bad.actor_id = id("wrong:owner");
            assert_eq!(
                restored.acknowledge(bad, now),
                Err(Error::Rejected(LearningIterationError::WrongOwner))
            );
            expected.record(item.clone(), now).expect("step");
            assert_eq!(restored.acknowledge(item.clone(), now), Ok(true));
            drop(restored);
            owner = recover(dir);
            assert_eq!(owner.acknowledge(item, now), Ok(false));
            assert_eq!(owner.snapshot(), Ok(expected.snapshot()));
        }
        assert_eq!(owner.reserve(u64::MAX), Ok(Action::Complete));
        assert_eq!(owner.selected(), Ok(expected.next_task_bundle()));
        assert_eq!(
            owner.selected().expect("state") == Some(&request().selected_bundle),
            stop.is_some()
        );
    }
}

#[test]
fn learning_owner_reconciles_only_the_same_partial_delivery() {
    let tmp = tempfile::tempdir().expect("dir");
    let dir = tmp.path();
    let mut owner = start(dir);
    let stage = LearningIterationStageV1::Experience;
    let first = receipt(&owner.state);
    let bytes = codec::encode(&first).expect("record");
    assert_eq!(owner.reserve(9), Ok(Action::Start(stage)));
    drop(owner);
    write(dir.join(DATA), &bytes[..97]).expect("unacknowledged prefix");
    let mut resumed = recover(dir);
    let mut different = first.clone();
    different.evidence_digest = digest("replacement");
    assert_eq!(resumed.reserve(10), Ok(Action::ReadBack(stage)));
    assert_eq!(
        resumed.acknowledge(different, 10),
        Err(Error::ConflictingTail)
    );
    assert_eq!(resumed.acknowledge(first, 10), Ok(true));
    drop(resumed);
    assert_eq!(read(dir.join(DATA)).expect("finished"), bytes);
    let mut again = recover(dir);
    assert_eq!(
        again.reserve(10),
        Ok(Action::Start(LearningIterationStageV1::Dataset))
    );
    let second = receipt(&again.state);
    drop(again);
    let mut full = bytes.to_vec();
    full.extend_from_slice(&codec::encode(&second).expect("second"));
    write(dir.join(DATA), &full).expect("lost ack");
    let mut recovered = recover(dir);
    assert_eq!(recovered.snapshot().expect("pending").receipts.len(), 1);
    assert_eq!(recovered.acknowledge(second, 11), Ok(true));
    assert_eq!(read(dir.join(DATA)).expect("same bytes"), full);
}

#[test]
fn learning_owner_keeps_expired_pending_and_checks_frozen_scope() {
    let tmp = tempfile::tempdir().expect("dir");
    let dir = tmp.path();
    let mut owner = start(dir);
    let stage = LearningIterationStageV1::Experience;
    let first = receipt(&owner.state);
    let expired = Error::Rejected(LearningIterationError::DeadlineExceeded);
    assert_eq!(owner.reserve(100), Err(expired.clone()));
    assert_eq!(owner.reserve(9), Ok(Action::Start(stage)));
    drop(owner);
    let mut b = binding();
    b.scope = FrozenLearningScopeV2::freeze(
        &b.request,
        &b.owners,
        LearningUpdateScopeV2::Organ,
        digest("rule"),
    )
    .expect("organ");
    assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), b).is_err());
    let mut resumed = recover(dir);
    assert_eq!(resumed.reserve(100), Ok(Action::ReadBack(stage)));
    assert_eq!(resumed.acknowledge(first, 100), Err(expired));
    assert_eq!(resumed.reserve(111), Ok(Action::ReadBack(stage)));
    assert!(read(dir.join(DATA)).expect("no commit").is_empty());
}

#[test]
fn learning_owner_requires_complete_acknowledged_prefix_and_single_writer() {
    let tmp = tempfile::tempdir().expect("dir");
    let dir = tmp.path();
    let mut owner = start(dir);
    assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    owner.reserve(9).expect("start");
    owner
        .acknowledge(receipt(&owner.state), 10)
        .expect("receipt");
    drop(owner);
    assert!(Owner::initialize(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    let original = read(dir.join(DATA)).expect("read");
    for n in [0, 1, codec::SIZE - 1] {
        write(dir.join(DATA), &original[..n]).expect("truncation");
        assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    }
    let mut padded = original.clone();
    padded[codec::SIZE - 1] = 1;
    write(dir.join(DATA), padded).expect("padding");
    assert!(Owner::recover(rw(dir, DATA), rw(dir, LOG), binding()).is_err());
    write(dir.join(DATA), original).expect("restore");
    assert_eq!(recover(dir).snapshot().expect("stage").receipts.len(), 1);
}

/// Exercise the real file locks and pending witness across OS processes. The
/// receipts are controlled coordinator fixtures, not model training evidence.
#[test]
fn learning_owner_process_handoff() {
    const CHILD: &str = "HEPTA_TEST_LEARNING_OWNER_RECONCILE";
    if let Some(mode) = std::env::var_os(CHILD) {
        let mut owner = recover(Path::new("."));
        let stage = owner.state.next_stage().expect("pending stage");
        let mut item = receipt(&owner.state);
        if mode == "retain"
            && let LearningIterationObservationV1::Evaluation { disposition, .. } =
                &mut item.observation
        {
            *disposition = LearningEvaluationDispositionV1::NoUpdate;
        }
        let now = item.observed_unix_seconds;
        assert_eq!(owner.reserve(now), Ok(Action::ReadBack(stage)));
        assert_eq!(owner.acknowledge(item.clone(), now), Ok(true));
        assert_eq!(owner.acknowledge(item, now), Ok(false));
        return;
    }

    for mode in ["adopt", "retain"] {
        let tmp = tempfile::tempdir().expect("handoff directory");
        let dir = tmp.path();
        let mut owner = start(dir);
        let mut count = 0;
        while let Some(stage) = owner.state.next_stage() {
            let mut expected = owner.state.clone();
            let mut item = receipt(&expected);
            if mode == "retain"
                && let LearningIterationObservationV1::Evaluation { disposition, .. } =
                    &mut item.observation
            {
                *disposition = LearningEvaluationDispositionV1::NoUpdate;
            }
            let now = item.observed_unix_seconds;
            assert_eq!(owner.reserve(now), Ok(Action::Start(stage)));
            drop(owner);
            let child = std::process::Command::new(std::env::current_exe().expect("test harness"))
                .current_dir(dir)
                .env(CHILD, mode)
                .args([
                    "--exact",
                    "learning_owner::tests::learning_owner_process_handoff",
                ])
                .output()
                .expect("spawn receipt consumer");
            assert!(child.status.success(), "{child:?}");
            expected.record(item.clone(), now).expect("reference");
            owner = recover(dir);
            assert_eq!(owner.snapshot(), Ok(expected.snapshot()));
            assert_eq!(owner.acknowledge(item, now), Ok(false));
            count += 1;
        }
        assert_eq!(count, if mode == "retain" { 6 } else { 7 });
        assert_eq!(owner.reserve(u64::MAX), Ok(Action::Complete));
        let bundle = owner.selected().expect("read selection").expect("selected");
        assert_eq!(bundle == &request().selected_bundle, mode == "retain");
    }
}
