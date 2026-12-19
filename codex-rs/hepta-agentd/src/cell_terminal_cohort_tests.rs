//! Synthetic bounded numerical fixtures, actual owner and deployment codecs.
use codex_hepta_learning_ledger::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, FixedQ32, Generation, ProbabilityQ32};
use crate::*;
use super::*;

#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod source_support;
#[path = "cell_terminal_head_test_support.rs"]
mod head_support;
#[path = "cell_terminal_cohort_test_support.rs"]
mod support;
use head_support::{CommitTiming, GrantScope, Q, batch};
use source_support::{d, definition, id};
use support::{Case, SecondRow, commit};

const CONFIG: MaskedHeadRidgeConfigV1 = MaskedHeadRidgeConfigV1 {
    lambda_q24: 1 << 24, maximum_parameter_error_q24: 16,
};

#[tokio::test]
async fn two_real_sources_full_dataset_fit_n2_payload_and_preserved_auxiliary_rows() {
    for actions in [vec![id("read"), id("abstain")], vec![id("abstain"), id("read")]] {
        let mut case = Case::new(CommitTiming::Timely, actions.clone(), SecondRow::Terminal(FixedQ32::from_raw(2 << 32)), GrantScope::ExactProfile).await;
        let (dataset, bindings) = case.dataset("two-source-dataset");
        assert_eq!((dataset.snapshot.source_record_digests.len(), bindings.len(), case.sources.len()), (4, 2, 2));
        let frozen = case.freeze(&dataset, &bindings).await.expect("all original owners");
        assert_eq!(frozen.observed().dataset(), &dataset);
        assert_eq!(frozen.rows().iter().map(|r| (r.action_id.clone(), r.features_q24.clone(), r.target_q24)).collect::<Vec<_>>(),
            vec![(id("read"), vec![Q, Q / 2], Q), (id("read"), vec![-Q, Q / 2], 2 * Q)]);
        for entry in frozen.observed().entries() {
            let LedgerEvent::AuthenticatedDecisionV2(decision) = &entry.decision.event else { panic!("actual Decision") };
            assert_eq!(decision.selected_propensity, ProbabilityQ32::from_raw(1 << 31).expect("original half"));
            assert_eq!(entry.cell.admission_at_commit.model_request.generation, Generation::new(1).expect("behavior generation"));
        }
        let before = case.bound.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot");
        let attempt = case.bound.host.fit_cell_terminal_cohort_v1(&frozen, &mut case.bound.cell, &definition(),
            &case.bound.fixture.learning, &case.bound.base, CONFIG).await.expect("bounded attempt");
        let fit = attempt.result().expect("numeric and post-source checks");
        assert_eq!(fit.authority, AuthorityPosture::DENY_ALL);
        let selected = actions.iter().position(|id| id.as_str() == "read").expect("contract row");
        assert_eq!(fit.actions.iter().map(|a| a.sample_count).collect::<Vec<_>>(),
            (0..2).map(|i| if i == selected { 2 } else { 0 }).collect::<Vec<_>>());
        assert_eq!(fit.actions[selected].parameter_error_method, Some(MaskedHeadParameterErrorMethodV1::ResidualL1));
        // For X=[(1,1/2,1),(-1,1/2,1)], y=(1,2), lambda=1 and prior=0,
        // the exact real coefficients are (-1/4,1/3,2/3), then nearest Q24.
        let mut weights = case.bound.base.weights_q24().to_vec();
        let mut bias = case.bound.base.bias_q24().to_vec();
        weights[2 * selected..2 * selected + 2].copy_from_slice(&[-Q / 4, 5_592_405]);
        bias[selected] = 11_184_811;
        let generation = Generation::new(8).expect("independent critic next generation");
        let digest = canonical_cell_head_digest_v1(case.bound.base.cell_id(), generation, case.bound.base.encoder_digest(),
            2, 2, &weights, &bias, case.bound.base.abstain_threshold_q24());
        let expected = CellHeadV1::new(case.bound.base.cell_id().clone(), generation, case.bound.base.encoder_digest(),
            digest, 2, 2, weights, bias, case.bound.base.abstain_threshold_q24()).expect("whole expected critic");
        assert_eq!(fit.candidate, expected);
        let payload = encode_cell_head_payload_v1(&fit.candidate).expect("original codec");
        let pin = CellHeadPayloadPinV1 { payload_digest: Digest32::of_bytes(&payload), cell_id: expected.cell_id().clone(),
            generation, encoder_digest: expected.encoder_digest(), head_digest: expected.head_digest(), input_width: 2, action_width: 2 };
        let loaded = load_pinned_cell_head_payload_v1(&payload, &pin).expect("full payload pin");
        assert_eq!(loaded, expected);
        let output = loaded.evaluate(&batch(&loaded, &frozen.rows()[0], generation)).expect("original evaluation");
        assert!(output.action_logits_q24[selected] > 0);
        assert_eq!(output.action_logits_q24[1 - selected], 0);
        assert_eq!((output.value_q24, output.uncertainty_q24), (Q / 16, Q / 8));
        assert_eq!(loaded.evaluate(&batch(&loaded, &frozen.rows()[0], definition().runtime.generation)), Err(CellHeadError::GenerationMismatch));
        assert_eq!(case.bound.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot"), before);
        assert_eq!(case.bound.control.calls, 2);
    }
}

#[tokio::test]
async fn any_ineligible_second_row_rejects_the_whole_uncropped_cohort() {
    for second in [SecondRow::Pending, SecondRow::Censored, SecondRow::Missing,
        SecondRow::WrongUnits, SecondRow::WrongDelay, SecondRow::WrongPolicy,
        SecondRow::Terminal(FixedQ32::from_raw(8 * (1 << 32) + 1))] {
        let mut case = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")], second, GrantScope::ExactProfile).await;
        let (dataset, bindings) = case.dataset("ineligible-whole-dataset");
        assert_eq!(bindings.len(), 2);
        assert!(case.freeze(&dataset, &bindings).await.is_err());
        assert_eq!(case.bound.control.calls, 2);
    }
}

#[tokio::test]
async fn exact_common_scope_prior_and_action_order_are_required_for_every_row() {
    let mut unrelated = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")], SecondRow::Terminal(FixedQ32::ONE), GrantScope::Unrelated).await;
    let (dataset, bindings) = unrelated.dataset("unrelated-scope");
    assert!(matches!(unrelated.freeze(&dataset, &bindings).await,
        Err(Error::Binding("terminal cohort parameter scope"))));
    let mut case = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")], SecondRow::Terminal(FixedQ32::ONE), GrantScope::ExactProfile).await;
    let (dataset, bindings) = case.dataset("exact-common-scope");
    let original = case.bound.profile.clone();
    case.bound.profile.contract.prior_digest = d("different-critic-prior");
    assert!(matches!(case.freeze(&dataset, &bindings).await,
        Err(Error::Binding("terminal cohort parameter scope"))));
    case.bound.profile = original.clone();
    case.bound.profile.contract.action_ids.reverse();
    assert!(matches!(case.freeze(&dataset, &bindings).await,
        Err(Error::Binding("terminal cohort parameter scope"))));
    case.bound.profile = original;
    assert!(case.freeze(&dataset, &bindings[..1]).await.is_err());
    assert!(case.freeze(&dataset, &[bindings[0].clone(), bindings[0].clone()]).await.is_err());
    case.freeze(&dataset, &bindings).await.expect("same complete current source set still qualifies");
    assert_eq!(case.bound.control.calls, 2);
}

#[tokio::test]
async fn numeric_failure_is_retained_with_the_postfit_source_result() {
    let mut case = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")], SecondRow::Terminal(FixedQ32::ONE), GrantScope::ExactProfile).await;
    let (dataset, bindings) = case.dataset("numeric-failure");
    let frozen = case.freeze(&dataset, &bindings).await.expect("complete current cohort");
    let attempt = case.bound.host.fit_cell_terminal_cohort_v1(&frozen, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning, &case.bound.base, MaskedHeadRidgeConfigV1 { lambda_q24: 0, ..CONFIG })
        .await.expect("failed numerical attempt retained");
    assert!(matches!(attempt.numerical_result(), Err(Error::Numerical(MaskedHeadLearningErrorV1::InvalidConfig))));
    assert!(attempt.source_check().is_ok());
    assert!(matches!(attempt.result(), Err(Error::Numerical(MaskedHeadLearningErrorV1::InvalidConfig))));
    assert_eq!(attempt.frozen().rows(), frozen.rows());
    assert_eq!(case.bound.control.calls, 2);
}

#[tokio::test]
async fn stable_decision_samples_allow_unrelated_cell_progress_but_require_current_corrections_and_sources() {
    let mut case = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")], SecondRow::Terminal(FixedQ32::from_raw(2 << 32)), GrantScope::ExactProfile).await;
    let (dataset, bindings) = case.dataset("original-terminal-cohort");
    let first = case.freeze(&dataset, &bindings).await.expect("original full cohort");
    let (again_dataset, again_bindings) = case.dataset("new-freeze-same-decisions");
    let again = case.freeze(&again_dataset, &again_bindings).await.expect("new Dataset identity");
    assert_eq!(first.rows(), again.rows());
    let old = MaskedHeadStatisticsV1::from_rows(case.bound.profile.contract.clone(), first.rows()).expect("original moments");
    let duplicated = MaskedHeadStatisticsV1::from_rows(case.bound.profile.contract.clone(), again.rows()).expect("same moments");
    assert_eq!(old.merge_exact(&duplicated), Err(MaskedHeadLearningErrorV1::DuplicateSample));
    commit(&mut case.bound, "unrelated-cell-tail", vec![Q / 2, -Q], /*now*/ 400);
    case.bound.host.revalidate_cell_terminal_cohort_v1(&first, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning).await.expect("current Cell head can legitimately advance");
    let mut corrected = case.second_outcome.clone();
    corrected.record_id = id("correction.record"); corrected.outcome_id = id("correction.outcome");
    corrected.value = Some(FixedQ32::from_raw(3 << 32));
    corrected.watermark.correction_predecessor = Some(case.second_outcome.outcome_id.clone());
    case.bound.append_outcome(corrected).expect("original Observer and owner correction chain");
    assert!(case.bound.host.revalidate_cell_terminal_cohort_v1(&first, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning).await.is_err());
    assert!(case.bound.host.fit_cell_terminal_cohort_v1(&first, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning, &case.bound.base, CONFIG).await.is_err());
    let (current_dataset, current_bindings) = case.dataset("corrected-complete-cohort");
    let current = case.freeze(&current_dataset, &current_bindings).await.expect("only current terminal observations");
    assert_eq!(current.rows().iter().map(|r| r.sample_id).collect::<Vec<_>>(), first.rows().iter().map(|r| r.sample_id).collect::<Vec<_>>());
    assert_eq!(current.rows().iter().map(|r| r.target_q24).collect::<Vec<_>>(), vec![Q, 3 * Q]);
    assert_ne!(current.outcomes().collect::<Vec<_>>(), first.outcomes().collect::<Vec<_>>());
    let replaced = MaskedHeadStatisticsV1::from_rows(case.bound.profile.contract.clone(), current.rows()).expect("replacement moments");
    assert_eq!(old.merge_exact(&replaced), Err(MaskedHeadLearningErrorV1::DuplicateSample));
    let clone = current.clone();
    case.bound.fixture.source.revoke_shared_experience(&case.bound.access, &case.sources[&id("second.decision")])
        .await.expect("actual second Memory owner revocation");
    assert!(case.bound.host.revalidate_cell_terminal_cohort_v1(&clone, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning).await.is_err());
    assert!(case.bound.host.fit_cell_terminal_cohort_v1(&clone, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning, &case.bound.base, CONFIG).await.is_err());
    assert_eq!(case.bound.control.calls, 3);
}

#[tokio::test]
async fn final_clock_checks_the_original_whole_dataset_generator_and_memory_windows() {
    let mut case = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")], SecondRow::Terminal(FixedQ32::ONE), GrantScope::ExactProfile).await;
    let (dataset, bindings) = case.dataset("cohort-original-windows");
    let frozen = case.freeze(&dataset, &bindings).await.expect("actual complete sources");
    case.bound.fixture.learning.with_writer(|writer| {
        let now = crate::authbus_ingress::now_ms().expect("actual clock");
        let records = writer.read_dataset_records(&dataset, now).expect("unchanged original records");
        assert!(validate_final_sources(frozen.observed(), &records, writer.verifier(), now).is_ok());
        let expiry = bindings[0].evidence.expires_at;
        assert!(validate_final_sources(frozen.observed(), &records, writer.verifier(), expiry).is_ok());
        assert!(matches!(validate_final_sources(frozen.observed(), &records, writer.verifier(), expiry + 1),
            Err(Error::Source(CellDecisionSourceErrorV1::Source(SharedTerminalCellError::SourceRelation(
                DecisionReplayBindingErrorV1::Evidence(SignedEvidenceError::ValidityWindow)))))));
        assert!(matches!(validate_final_sources(frozen.observed(), &records, writer.verifier(), dataset.producer.expires_at + 1),
            Err(Error::Source(CellDecisionSourceErrorV1::Source(SharedTerminalCellError::SourceRelation(
                DecisionReplayBindingErrorV1::Dataset(_)))))));
        for source in case.sources.values() {
            let end = source.expires_at_unix_seconds() as u64 * 1000;
            assert!(matches!(validate_final_sources(frozen.observed(), &records, writer.verifier(), end),
                Err(Error::Source(CellDecisionSourceErrorV1::Source(SharedTerminalCellError::Source(_))))));
        }
    }).expect("same owner and original signed credentials; no sleep or re-signing");
}

#[tokio::test]
async fn mixed_late_abstain_and_timely_read_keep_actual_selected_actions_and_declared_propensities() {
    let mut case = Case::new(CommitTiming::Late, vec![id("read"), id("abstain")],
        SecondRow::Terminal(FixedQ32::ONE), GrantScope::ExactProfile).await;
    let (dataset, bindings) = case.dataset("late-and-timely-cohort");
    let frozen = case.freeze(&dataset, &bindings).await.expect("both original committed choices");
    assert_eq!(frozen.rows().iter().map(|row| row.action_id.clone()).collect::<Vec<_>>(), vec![id("abstain"), id("read")]);
    let first = frozen.observed().entries().next().expect("original late Cell entry");
    assert!(first.cell.checkpoint.receipt.deadline_exceeded);
    assert_eq!(first.cell.checkpoint.receipt.cost.model_latency_micros, 20);
    let LedgerEvent::AuthenticatedDecisionV2(decision) = &first.decision.event else { panic!("actual original Decision") };
    assert_eq!(decision.selected_propensity, ProbabilityQ32::from_raw(1 << 31).expect("original declared half"));
    let attempt = case.bound.host.fit_cell_terminal_cohort_v1(&frozen, &mut case.bound.cell, &definition(),
        &case.bound.fixture.learning, &case.bound.base, CONFIG).await.expect("current independent critic fit");
    let fit = attempt.result().expect("both selected-action rows qualify");
    assert_eq!(fit.actions.iter().map(|row| row.sample_count).collect::<Vec<_>>(), vec![1, 1]);
    assert_eq!(&fit.candidate.weights_q24()[4..], &case.bound.base.weights_q24()[4..]);
    assert_eq!(&fit.candidate.bias_q24()[2..], &case.bound.base.bias_q24()[2..]);
    assert_eq!(case.bound.control.calls, 2);
}
