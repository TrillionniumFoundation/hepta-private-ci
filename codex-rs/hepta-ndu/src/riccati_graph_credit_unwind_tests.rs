use super::RiccatiGraphCreditErrorV1 as Error;
use super::RiccatiGraphCreditProgressV1 as Progress;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkFailureV1;
use pretty_assertions::assert_eq;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

#[path = "riccati_credit_unwind_fixture.rs"]
mod fixture;
pub(super) fn after_checkpoint() {
    fixture::after_checkpoint();
}

#[test]
fn caught_graph_credit_checkpoint_unwinds_keep_actual_prefix_and_fence_account() {
    let (_, mut baseline) = fixture::complete();
    let mut expected = Progress::default();
    fixture::must(baseline.continuous_value_pullback(&mut expected));
    assert!(expected.completed());
    assert_eq!(expected.first_error(), None);
    assert_eq!((expected.nodes().len(), expected.rows().len()), (3, 1));
    // Checkpoints before node 0, before node 1, and after all three nodes.
    // The last one retains complete numeric arrays without completion admission.
    for (panic_at, nodes, rows, charged) in [
        (1, 0, 0, 1 + 1024 + 256 * 3 + 128),
        (2, 1, 1, 1 + 1024 + 256 * 3 + 128 + 1024 + 512 * 2),
        (4, 3, 1, 1 + 1024 + 256 * 3 + 128 + 1024 + 512 * 2),
    ] {
        let (account, mut owner) = fixture::complete();
        let primal = owner.solution().cloned();
        let before = account.snapshot().spent_units;
        let mut output = Progress::default();
        let armed = fixture::arm(panic_at);
        let caught = catch_unwind(AssertUnwindSafe(|| {
            owner.continuous_value_pullback(&mut output)
        }));
        let payload = match caught {
            Err(payload) => payload,
            Ok(value) => panic!("checkpoint did not unwind: {value:?}"),
        };
        assert_eq!(
            payload.downcast_ref::<&str>(),
            Some(&fixture::PANIC_MESSAGE)
        );
        assert_eq!(fixture::calls(), panic_at);
        drop(armed);
        assert!(output.started && output.in_flight && !output.completed());
        assert_eq!(output.first_error(), Some(&Error::Unwound));
        assert_eq!(output.charged_work_units(), charged);
        assert_eq!(account.snapshot().spent_units - before, charged);
        assert_eq!(output.nodes(), &expected.nodes()[..nodes]);
        assert_eq!(output.rows(), &expected.rows()[..rows]);
        assert_eq!(output.graph_digest(), expected.graph_digest());
        assert_eq!(owner.solution().cloned(), primal);
        assert_eq!(
            account.snapshot().first_failure,
            Some(EpisodeWorkFailureV1::Consumer("unwound graph credit"))
        );
        let spent = account.snapshot().spent_units;
        assert_eq!(
            owner.continuous_value_pullback(&mut output),
            Err(Error::ReusedAttempt)
        );
        assert_eq!(output.first_error(), Some(&Error::Unwound));
        assert_eq!(account.snapshot().spent_units, spent);
        let mut another = Progress::default();
        assert_eq!(
            owner.continuous_value_pullback(&mut another),
            Err(Error::Work(EpisodeWorkFailureV1::Consumer(
                "unwound graph credit"
            )))
        );
        assert_eq!(another.charged_work_units(), 0);
        assert!(!another.in_flight && !another.completed());
        assert!(EpisodeRiccatiGraphV1::new(&account).is_err());
        assert_eq!(account.snapshot().spent_units, spent);
    }
}

#[test]
fn graph_credit_normal_error_is_recorded_without_an_unwind_marker() {
    let (account, mut owner) = fixture::fresh();
    let before = account.snapshot().spent_units;
    let mut output = Progress::default();
    assert_eq!(output.first_error(), None);
    assert_eq!(
        owner.continuous_value_pullback(&mut output),
        Err(Error::IncompleteGraph)
    );
    assert_eq!(output.first_error(), Some(&Error::IncompleteGraph));
    assert!(output.started && !output.in_flight && !output.completed());
    assert_eq!(output.charged_work_units(), 1);
    assert_eq!(account.snapshot().spent_units - before, 1);
    assert!(output.nodes().is_empty() && output.rows().is_empty());
    assert_eq!(
        owner.continuous_value_pullback(&mut output),
        Err(Error::ReusedAttempt)
    );
    assert_eq!(output.first_error(), Some(&Error::IncompleteGraph));
    assert_eq!(account.snapshot().spent_units - before, 1);
}
