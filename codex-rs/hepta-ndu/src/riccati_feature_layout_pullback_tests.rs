use super::*;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_neuron::TaskHeadPullbackIntervalV1 as Interval;
use codex_hepta_neuron::feature_layout::TaskFeatureLayoutSplitV1;
use pretty_assertions::assert_eq;
use std::cell::Cell;

#[path = "riccati_feature_layout_test_support.rs"]
mod support;
use support::must;
use support::prepare;
use support::prepare_with;

type Progress = RiccatiFeatureLayoutPullbackProgressV1;
type Failure = RiccatiFeatureLayoutPullbackErrorV1;

std::thread_local! {
    static INJECTION: Cell<Option<(&'static str, usize)>> = const { Cell::new(/*value*/ None) };
    static SEEN: Cell<usize> = const { Cell::new(/*value*/ 0) };
}

/// Called only after the real same-meter checkpoint returned successfully.
/// The entire module and every production call site disappear without cfg(test).
pub(super) fn after_checkpoint(phase: &'static str) {
    INJECTION.with(|wanted| {
        if let Some((name, ordinal)) = wanted.get() {
            if name == phase {
                SEEN.with(|seen| {
                    let next = seen.get() + 1;
                    seen.set(next);
                    assert_ne!(next, ordinal, "test-only post-checkpoint unwind");
                });
            }
        }
    });
}
struct ResetInjection;
impl Drop for ResetInjection {
    fn drop(&mut self) {
        INJECTION.with(|value| value.set(/*val*/ None));
        SEEN.with(|value| value.set(/*val*/ 0));
    }
}
fn inject(phase: &'static str, ordinal: usize) -> ResetInjection {
    INJECTION.with(|value| value.set(Some((phase, ordinal))));
    SEEN.with(|value| value.set(/*val*/ 0));
    ResetInjection
}

#[test]
fn completed_head_flows_to_two_embeddings_on_the_exact_same_counter() {
    let (account, mut owner, mut head, request) = prepare(/*zero*/ false);
    let before = account.snapshot();
    let solution = owner.solution().cloned();
    let input_bits: Vec<_> = head
        .numeric_progress()
        .input_words()
        .iter()
        .map(|x| x.to_bits())
        .collect();
    let mut output = Progress::default();
    must(owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output));
    assert!(output.completed() && output.numeric_progress().completed());
    assert_eq!(output.graph_digest(), head.graph_digest());
    assert_eq!(account.snapshot().issued_counters, before.issued_counters);
    assert_eq!(
        output.charged_work_units(),
        1 + TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1
    );
    assert_eq!(
        account.snapshot().spent_units - before.spent_units,
        output.charged_work_units()
    );
    assert_eq!(owner.solution().cloned(), solution);
    let numeric = output.numeric_progress();
    let text = numeric.text_cotangents()[0];
    let image = numeric.image_cotangents()[0];
    assert!(text.lower <= 9.0 && 9.0 <= text.upper);
    assert!(image.lower <= 6.0 && 6.0 <= image.upper);
    assert_eq!(numeric.binding().unwrap().request, request);
    assert_eq!(
        head.numeric_progress()
            .input_words()
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>(),
        input_bits
    );
    let spent = account.snapshot().spent_units;
    assert_eq!(
        owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output),
        Err(Failure::ReusedAttempt)
    );
    assert_eq!(account.snapshot().spent_units, spent);
}

#[test]
fn original_zero_task_output_gives_legitimate_zero_input_and_embedding_cotangents() {
    let (_account, mut owner, mut head, request) = prepare(/*zero*/ true);
    assert!(
        head.numeric_progress()
            .input_cotangents()
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert!(
        head.numeric_progress()
            .parameter_cotangents()
            .iter()
            .any(|x| x.lower != 0.0 || x.upper != 0.0)
    );
    let mut output = Progress::default();
    must(owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output));
    assert!(
        output
            .numeric_progress()
            .text_cotangents()
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert!(
        output
            .numeric_progress()
            .image_cotangents()
            .iter()
            .all(|x| *x == Interval::zero())
    );
    assert!(output.completed());
}

#[test]
fn same_parent_cannot_be_consumed_again_under_a_validation_or_new_row_binding() {
    let (account, mut owner, mut head, request) = prepare(/*zero*/ true);
    let mut first = Progress::default();
    must(owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut first));
    let mut changed = request.clone();
    changed.split = TaskFeatureLayoutSplitV1::Validation;
    changed.source_split_digest = Digest32::of_bytes(b"other-split");
    changed.pair_digest = Digest32::of_bytes(b"other-row");
    let before = account.snapshot().spent_units;
    let mut second = Progress::default();
    assert_eq!(
        owner.continuous_native_feature_layout_pullback(&mut head, &changed, &mut second),
        Err(Failure::ReusedAttempt)
    );
    assert_eq!(second.charged_work_units(), 1);
    assert_eq!(account.snapshot().spent_units - before, 1);
    assert!(!second.numeric_progress().started());
    assert_eq!(first.numeric_progress().binding().unwrap().request, request);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn detached_same_digest_progress_from_another_account_is_rejected() {
    let (source, _source_owner, mut head, request) = prepare(/*zero*/ true);
    let (target, mut target_owner, _unused, _request) = prepare(/*zero*/ true);
    assert_eq!(head.graph_digest(), target_owner.progress().graph_digest());
    let source_before = source.snapshot();
    let mut output = Progress::default();
    assert_eq!(
        target_owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output),
        Err(Failure::Binding)
    );
    assert_eq!(output.charged_work_units(), 1);
    assert!(!output.numeric_progress().started());
    assert_eq!(source.snapshot(), source_before);
    assert!(target.snapshot().first_failure.is_some());
}

#[test]
fn a_second_counter_on_the_same_account_cannot_claim_the_original_owner_handoff() {
    let (account, _source_owner, mut head, request) = prepare(/*zero*/ true);
    let (model, graph) = support::graph();
    let mut other_owner = must(EpisodeRiccatiGraphV1::new(&account));
    must(other_owner.solve(&model, &graph));
    assert_eq!(head.graph_digest(), other_owner.progress().graph_digest());
    let issued = account.snapshot().issued_counters;
    let mut output = Progress::default();
    assert_eq!(
        other_owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output),
        Err(Failure::Binding)
    );
    assert_eq!(account.snapshot().issued_counters, issued);
    assert_eq!(output.charged_work_units(), 1);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn vector_precharge_failure_copies_no_features_and_preserves_original_work() {
    let (baseline, _owner, _head, _request) = prepare(/*zero*/ true);
    let prefix = baseline.snapshot().spent_units;
    let limits = must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ prefix + 1,
    ))
    .0;
    let account = EpisodeWorkAccountV1::new(limits);
    let (mut owner, mut head, request) = prepare_with(&account, /*zero*/ true);
    assert_eq!(account.snapshot().spent_units, prefix);
    let mut output = Progress::default();
    assert!(matches!(
        owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output),
        Err(Failure::Work(_))
    ));
    assert_eq!(output.charged_work_units(), 1);
    assert_eq!(
        account.snapshot().first_rejected_units,
        Some(TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1)
    );
    assert!(!output.numeric_progress().started());
    assert!(output.numeric_progress().input_words().is_empty());
    assert!(head.completed());
}

#[test]
fn cancellation_before_entry_never_admits_the_new_reservation() {
    let (control, cancellation) = must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ));
    let account = EpisodeWorkAccountV1::new(control);
    let (mut owner, mut head, request) = prepare_with(&account, /*zero*/ true);
    cancellation.cancel();
    let before = account.snapshot().spent_units;
    let mut output = Progress::default();
    assert!(matches!(
        owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output),
        Err(Failure::Work(_))
    ));
    assert_eq!(output.charged_work_units(), 0);
    assert_eq!(account.snapshot().spent_units, before);
    assert!(!output.numeric_progress().started());
}

#[test]
fn incomplete_head_and_bad_numeric_binding_keep_distinct_failure_prefixes() {
    let (account, mut owner, _head, request) = prepare(/*zero*/ true);
    let mut missing = RiccatiTaskHeadPullbackProgressV1::default();
    let mut first = Progress::default();
    assert_eq!(
        owner.continuous_native_feature_layout_pullback(&mut missing, &request, &mut first),
        Err(Failure::IncompleteHead)
    );
    assert_eq!(first.charged_work_units(), 1);
    assert!(!first.numeric_progress().started());
    assert!(account.snapshot().first_failure.is_some());

    let (account, mut owner, mut head, mut request) = prepare(/*zero*/ true);
    request.head_seed_digest = Digest32::of_bytes(b"not-the-retained-seed");
    let mut second = Progress::default();
    assert_eq!(
        owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut second),
        Err(Failure::Numeric(TaskHeadPullbackErrorV1::Binding))
    );
    assert_eq!(
        second.charged_work_units(),
        1 + TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1
    );
    assert!(second.numeric_progress().started());
    assert!(second.numeric_progress().input_words().is_empty());
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn caught_unwind_after_real_checkpoints_preserves_charge_numeric_prefix_and_shared_poison() {
    for (phase, ordinal, anchors, numeric_complete) in [
        ("precharge", 1, 0, false),
        ("numeric", 70, 2, false),
        ("finished", 1, 512, true),
    ] {
        let (account, mut owner, mut head, request) = prepare(/*zero*/ true);
        let mut output = Progress::default();
        let fault = inject(phase, ordinal);
        let caught = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            let _ =
                owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output);
        }));
        drop(fault);
        assert!(caught.is_err());
        assert_eq!(output.first_error(), Some(Failure::Unwound));
        assert!(!output.completed());
        assert_eq!(
            output.charged_work_units(),
            1 + TASK_FEATURE_LAYOUT_PULLBACK_UNITS_V1
        );
        assert_eq!(output.numeric_progress().anchors().len(), anchors);
        assert_eq!(output.numeric_progress().completed(), numeric_complete);
        if phase != "precharge" {
            assert_eq!(output.numeric_progress().input_words().len(), 2049);
        }
        assert!(account.snapshot().first_failure.is_some());
        let spent = account.snapshot().spent_units;
        assert_eq!(
            owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut output),
            Err(Failure::ReusedAttempt)
        );
        assert_eq!(account.snapshot().spent_units, spent);
        let mut later = Progress::default();
        assert!(matches!(
            owner.continuous_native_feature_layout_pullback(&mut head, &request, &mut later),
            Err(Failure::Work(_))
        ));
        assert_eq!(later.charged_work_units(), 0);
        assert!(!later.numeric_progress().started());
    }
}
