//! Synthetic labels/features, actual Cell/Memory/Ledger and numerical APIs.
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_neuron::{CellHeadError, CellHeadPayloadPinV1, MaskedHeadLearningErrorV1,
    encode_cell_head_payload_v1, load_pinned_cell_head_payload_v1};
use codex_hepta_types::{AuthorityPosture, Generation, ProbabilityQ32};
use super::*;

#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod source_support;
#[path = "cell_terminal_head_test_support.rs"]
mod support;
use source_support::{d, definition, id};
use support::{Bound, CommitTiming, GrantScope, Q, Target, batch};

const CONFIG: MaskedHeadRidgeConfigV1 = MaskedHeadRidgeConfigV1 {
    lambda_q24: 1 << 24, maximum_parameter_error_q24: 16,
};

#[tokio::test]
async fn real_owners_to_selected_row_fit_payload_and_generation_bound_evaluation() {
    // Each action order has its own prospectively declared and owner-approved scope.
    for action_ids in [vec![id("read"), id("abstain")], vec![id("abstain"), id("read")]] {
        let mut bound = Bound::new(CommitTiming::Timely, action_ids.clone(), GrantScope::ExactProfile).await;
        let outcome = bound.outcome("first", Target::Terminal(FixedQ32::from_raw((1 << 32) + 384)), None);
        bound.append_outcome(outcome).expect("actual Observer append");
        let (dataset, bindings) = bound.dataset("dataset");
        let ledger_before = bound.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot");
        let row = bound.freeze(&dataset, &bindings).await.expect("real three-owner row");
        assert_eq!((row.row().action_id.clone(), row.row().features_q24.clone(), row.row().target_q24),
            (id("read"), vec![Q, Q / 2], Q + 2));
        assert_eq!(row.decision().selected_propensity, ProbabilityQ32::from_raw(1 << 31).expect("half"));
        let LedgerEvent::AuthenticatedOutcomeV2(original) = &row.outcome().event else { panic!("authenticated value") };
        assert_eq!(original.value, Some(FixedQ32::from_raw((1 << 32) + 384)));
        let attempt = bound.host.fit_cell_terminal_head_v1(&row, &mut bound.cell, &definition(),
            &bound.fixture.learning, &bound.base, CONFIG).await.expect("recorded numerical attempt");
        assert!(attempt.source_check().is_ok());
        assert_eq!(attempt.frozen(), &row);
        let fit = attempt.result().expect("current source and verified numeric candidate");
        assert_eq!(fit.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(fit.candidate.generation(), Generation::new(8).expect("next critic generation"));
        let selected = action_ids.iter().position(|action| action == &id("read")).expect("selected contract row");
        for (index, action) in fit.actions.iter().enumerate() {
            assert_eq!((action.action_id.clone(), action.sample_count), (action_ids[index].clone(), u32::from(index == selected)));
            if index != selected {
                assert_eq!(&fit.candidate.weights_q24()[2 * index..2 * index + 2], &bound.base.weights_q24()[2 * index..2 * index + 2]);
                assert_eq!(fit.candidate.bias_q24()[index], bound.base.bias_q24()[index]);
            }
        }
        assert_eq!(&fit.candidate.weights_q24()[4..], &bound.base.weights_q24()[4..]);
        assert_eq!(&fit.candidate.bias_q24()[2..], &bound.base.bias_q24()[2..]);
        let payload = encode_cell_head_payload_v1(&fit.candidate).expect("canonical real payload codec");
        let pin = CellHeadPayloadPinV1 { payload_digest: Digest32::of_bytes(&payload),
            cell_id: fit.candidate.cell_id().clone(), generation: fit.candidate.generation(),
            encoder_digest: fit.candidate.encoder_digest(), head_digest: fit.candidate.head_digest(),
            input_width: 2, action_width: 2 };
        let loaded = load_pinned_cell_head_payload_v1(&payload, &pin).expect("exact pinned readback");
        assert_eq!(loaded, fit.candidate);
        let output = loaded.evaluate(&batch(&loaded, row.row(), loaded.generation())).expect("actual head evaluation");
        assert!(output.action_logits_q24[selected] > 0);
        assert_eq!(output.action_logits_q24[1 - selected], 0);
        assert_eq!((output.value_q24, output.uncertainty_q24), (Q / 16, Q / 8));
        assert_eq!(loaded.evaluate(&batch(&loaded, row.row(), definition().runtime.generation)),
            Err(CellHeadError::GenerationMismatch));
        assert_eq!(bound.control.calls, 1);
        assert_eq!(bound.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot"), ledger_before);
    }
}

#[tokio::test]
async fn refreeze_and_corrected_outcome_keep_decision_identity_and_require_current_owners() {
    let mut bound = Bound::new(CommitTiming::Timely, vec![id("read"), id("abstain")], GrantScope::ExactProfile).await;
    bound.append_outcome(bound.outcome("first", Target::Terminal(FixedQ32::ONE), None)).expect("first observed value");
    let (first_dataset, first_bindings) = bound.dataset("first-dataset");
    let first = bound.freeze(&first_dataset, &first_bindings).await.expect("original row");
    let (second_dataset, second_bindings) = bound.dataset("new-freeze-same-decision");
    let second = bound.freeze(&second_dataset, &second_bindings).await.expect("same active observation");
    assert_eq!(first.row(), second.row());
    assert_eq!(MaskedHeadStatisticsV1::from_rows(bound.profile.contract.clone(), &[first.row().clone(), second.row().clone()]),
        Err(MaskedHeadLearningErrorV1::DuplicateSample));
    let corrected = bound.outcome("correction", Target::Terminal(FixedQ32::from_raw(2 << 32)), Some(id("first.outcome")));
    bound.append_outcome(corrected).expect("real owner validates correction lineage");
    assert!(bound.host.revalidate_cell_terminal_row_v1(&first, &mut bound.cell, &definition(), &bound.fixture.learning).await.is_err());
    assert!(bound.host.fit_cell_terminal_head_v1(&first, &mut bound.cell, &definition(), &bound.fixture.learning,
        &bound.base, CONFIG).await.is_err());
    let (current_dataset, current_bindings) = bound.dataset("corrected-dataset");
    let current = bound.freeze(&current_dataset, &current_bindings).await.expect("only active corrected Outcome");
    assert_eq!(current.row().sample_id, first.row().sample_id);
    assert_eq!(current.row().target_q24, 2 * Q);
    assert_ne!(current.outcome(), first.outcome());
    let old_statistics = MaskedHeadStatisticsV1::from_rows(bound.profile.contract.clone(), std::slice::from_ref(first.row())).expect("old moments");
    let new_statistics = MaskedHeadStatisticsV1::from_rows(bound.profile.contract.clone(), std::slice::from_ref(current.row())).expect("replacement moments");
    assert_eq!(old_statistics.merge_exact(&new_statistics), Err(MaskedHeadLearningErrorV1::DuplicateSample));
    bound.fixture.source.revoke_shared_experience(&bound.access, &bound.source).await.expect("real Memory revocation");
    assert!(bound.host.revalidate_cell_terminal_row_v1(&current, &mut bound.cell, &definition(), &bound.fixture.learning).await.is_err());
    assert_eq!(bound.control.calls, 1);
}

#[tokio::test]
async fn late_abstain_retains_actual_cost_propensity_and_updates_only_its_critic_row() {
    let mut bound = Bound::new(CommitTiming::Late, vec![id("read"), id("abstain")], GrantScope::ExactProfile).await;
    bound.append_outcome(bound.outcome("late", Target::Terminal(FixedQ32::ONE), None)).expect("observed late value");
    let (dataset, bindings) = bound.dataset("late-dataset");
    let row = bound.freeze(&dataset, &bindings).await.expect("committed late-abstain observation");
    assert_eq!(row.row().action_id, id("abstain"));
    assert!(row.cell_receipt().deadline_exceeded);
    assert_eq!(row.cell_receipt().cost.model_latency_micros, 20);
    assert_eq!(row.decision().selected_propensity, bound.decision.selected_propensity);
    let attempt = bound.host.fit_cell_terminal_head_v1(&row, &mut bound.cell, &definition(), &bound.fixture.learning,
        &bound.base, CONFIG).await.expect("attempt");
    let fit = attempt.result().expect("current owners");
    assert_eq!(fit.actions.iter().map(|action| action.sample_count).collect::<Vec<_>>(), vec![0, 1]);
    assert_eq!(&fit.candidate.weights_q24()[..2], &bound.base.weights_q24()[..2]);
    assert_eq!(fit.candidate.bias_q24()[0], bound.base.bias_q24()[0]);
    assert_eq!(bound.control.calls, 1);
}

#[tokio::test]
async fn unrelated_scope_or_changed_prior_action_order_cannot_authorize_a_fit() {
    for grant in [GrantScope::Unrelated, GrantScope::ExactProfile] {
        let mut bound = Bound::new(CommitTiming::Timely, vec![id("read"), id("abstain")], grant).await;
        bound.append_outcome(bound.outcome("first", Target::Terminal(FixedQ32::ONE), None)).expect("value");
        let (dataset, bindings) = bound.dataset("dataset");
        let original = bound.profile.clone();
        if matches!(bound.source.purpose(), codex_hepta_memory::SharedExperiencePurposeV1::Replay { parameter_scope, .. }
            if parameter_scope == "unrelated.parameter-target") {
            assert!(matches!(bound.freeze(&dataset, &bindings).await,
                Err(CellTerminalHeadErrorV1::Binding("terminal critic parameter scope"))));
        } else {
            bound.freeze(&dataset, &bindings).await.expect("exact explicit grant");
            bound.profile.contract.action_ids.reverse();
            assert!(matches!(bound.freeze(&dataset, &bindings).await,
                Err(CellTerminalHeadErrorV1::Binding("terminal critic parameter scope"))));
            bound.profile = original;
            bound.profile.contract.prior_digest = d("different-critic-prior");
            assert!(matches!(bound.freeze(&dataset, &bindings).await,
                Err(CellTerminalHeadErrorV1::Binding("terminal critic parameter scope"))));
        }
        assert_eq!(bound.control.calls, 1);
    }
}

#[tokio::test]
async fn missing_censored_pending_or_out_of_domain_targets_are_never_zero_labels() {
    for target in [Target::Pending, Target::Censored,
        Target::Terminal(FixedQ32::from_raw(8 * (1 << 32) + 1)),
        Target::Terminal(FixedQ32::from_raw(-8 * (1 << 32) - 1))] {
        let mut bound = Bound::new(CommitTiming::Timely, vec![id("read"), id("abstain")], GrantScope::ExactProfile).await;
        let mut missing = bound.outcome("missing", Target::Terminal(FixedQ32::ONE), None);
        missing.value = None;
        assert!(bound.append_outcome(missing).is_err());
        bound.append_outcome(bound.outcome("not-trainable", target, None)).expect("actual allowed ledger record");
        let (dataset, bindings) = bound.dataset("dataset");
        assert!(bound.freeze(&dataset, &bindings).await.is_err());
    }
    for incompatible_units in [true, false] {
        let mut bound = Bound::new(CommitTiming::Timely, vec![id("read"), id("abstain")], GrantScope::ExactProfile).await;
        let mut outcome = bound.outcome("wrong-units-or-delay", Target::Terminal(FixedQ32::ONE), None);
        if incompatible_units { outcome.unit_profile_digest = d("different-units"); }
        else { outcome.watermark.expected_delay_profile_digest = d("different-delay"); }
        bound.append_outcome(outcome).expect("signed observation in its declared units");
        let (dataset, bindings) = bound.dataset("dataset");
        assert!(matches!(bound.freeze(&dataset, &bindings).await, Err(CellTerminalHeadErrorV1::Binding("nonterminal/unit/time target"))));
    }
}

#[tokio::test]
async fn numerical_failure_retains_attempt_and_successful_post_source_check() {
    let mut bound = Bound::new(CommitTiming::Timely, vec![id("read"), id("abstain")], GrantScope::ExactProfile).await;
    bound.append_outcome(bound.outcome("first", Target::Terminal(FixedQ32::ONE), None)).expect("value");
    let (dataset, bindings) = bound.dataset("dataset");
    let row = bound.freeze(&dataset, &bindings).await.expect("current row");
    let attempt = bound.host.fit_cell_terminal_head_v1(&row, &mut bound.cell, &definition(), &bound.fixture.learning,
        &bound.base, MaskedHeadRidgeConfigV1 { lambda_q24: 0, ..CONFIG }).await.expect("retained failed attempt");
    assert!(matches!(attempt.numerical_result(), Err(CellTerminalHeadErrorV1::Numerical(MaskedHeadLearningErrorV1::InvalidConfig))));
    assert!(attempt.source_check().is_ok());
    assert!(attempt.result().is_err());
    assert_eq!(attempt.frozen(), &row);
    assert_eq!(bound.control.calls, 1);
}

#[test]
fn signed_half_steps_round_to_even_and_raw_domain_is_checked_before_rounding() {
    for (raw, expected) in [(-385, -2), (-384, -2), (-383, -1), (-129, -1), (-128, 0), (-127, 0),
        (127, 0), (128, 0), (129, 1), (383, 1), (384, 2), (385, 2),
        (-8 * (1 << 32), -8 * Q), (8 * (1 << 32), 8 * Q)] {
        assert_eq!(terminal_q24(FixedQ32::from_raw(raw)).expect("bounded quantization"), expected);
    }
    for raw in [-8 * (1 << 32) - 1, 8 * (1 << 32) + 1, i64::MIN, i64::MAX] {
        assert!(terminal_q24(FixedQ32::from_raw(raw)).is_err());
    }
}
