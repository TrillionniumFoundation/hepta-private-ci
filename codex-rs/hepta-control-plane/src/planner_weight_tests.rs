use codex_hepta_ndu::AxisValue;
use codex_hepta_ndu::EvaluationDisposition;
use codex_hepta_ndu::ScalarizationProfile;
use pretty_assertions::assert_eq;

use super::*;
use crate::wsp_context::WeightNormalization;
use crate::wsp_context::resolve_weight_utility_context;
use crate::wsp_evidence::encode_weight_evidence;
use crate::wsp_pricing::WeightPriceAuthority;
use crate::wsp_pricing::verify_weight_cost_observations;
use crate::wsp_pricing::weight_accounting_id_digest;
use crate::wsp_test_support::*;

#[test]
fn actual_ndu_selects_conservative_positive_net_candidate_without_effect_authority() {
    let fixture = full_fixture(/*extra_axis*/ false);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    assert_eq!(result.status, WeightNduStatus::ProfileBoundAdvisory);
    let evaluation = result.evaluation.unwrap();
    assert_eq!(
        evaluation.plan.chosen_candidate_id(),
        Some(&id("qualified-candidate"))
    );
    assert_eq!(
        evaluation.ndu_evaluation.base.disposition,
        EvaluationDisposition::UniqueParetoRecommendation
    );
    assert!(!evaluation.plan.authority().grants_any());
    assert!(!result.all_state_net_noninferiority_evaluated);
    assert!(!result.global_weight_space_optimum_established);
    assert!(
        result
            .bounds
            .iter()
            .any(|row| row.class == WeightAxisClass::Resource
                && row.candidate_id.as_str() == "abstain"
                && row.submitted.raw() > 0)
    );
}

#[test]
fn declared_zero_edit_cost_does_not_fill_absent_context_price_or_observation() {
    let fixture = full_fixture(/*extra_axis*/ false);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    assert_eq!(evidence.declared_edit_cost(), 0.0);
    for (ctx, observed, reason) in [
        (None, Some(&costs), WeightUnpricedReason::MissingContext),
        (
            Some(&context),
            None,
            WeightUnpricedReason::MissingCostObservations,
        ),
    ] {
        let result = plan_weight_comparison(
            &evidence, ctx, observed, &snapshot, &prepared, /*now_micros*/ 110,
        )
        .unwrap();
        assert_eq!(result.status, WeightNduStatus::Unpriced);
        assert_eq!(result.unpriced_reason, Some(reason));
        assert!(result.evaluation.is_none());
    }
    let mut missing = full_fixture(/*extra_axis*/ false);
    missing.context.pricing = None;
    refresh_context(&mut missing.context);
    let resolved = resolve_context(&missing);
    let result = plan_weight_comparison(
        &evidence,
        Some(&resolved),
        /*costs*/ None,
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    assert_eq!(
        result.unpriced_reason,
        Some(WeightUnpricedReason::MissingRegisteredPricing)
    );
    assert!(result.evaluation.is_none());
}

#[test]
fn declared_scenario_and_registered_zero_prices_keep_distinct_evidence() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    for price in fixture.context.pricing.as_mut().unwrap() {
        price.authority = WeightPriceAuthority::DeclaredScenario {
            declaration_digest: digest("synthetic-declaration"),
        };
    }
    refresh_context(&mut fixture.context);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    assert!(costs.declared_scenario());
    assert_eq!(
        plan_weight_comparison(
            &evidence,
            Some(&context),
            Some(&costs),
            &snapshot,
            &prepared,
            /*now_micros*/ 110
        )
        .unwrap()
        .status,
        WeightNduStatus::ConditionalScenario
    );
    for price in fixture.context.pricing.as_mut().unwrap() {
        price.price_per_unit = WeightQ32Interval::point(FixedQ32::ZERO);
        price.authority = WeightPriceAuthority::ProvenZeroRegisteredPricing {
            registration_digest: digest("synthetic-registered-zero"),
        };
    }
    refresh_context(&mut fixture.context);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    assert_eq!(result.status, WeightNduStatus::ProfileBoundAdvisory);
    assert_eq!(
        result.evaluation.unwrap().plan.chosen_candidate_id(),
        Some(&id("qualified-candidate"))
    );
    assert!(
        result
            .bounds
            .iter()
            .any(|row| row.class == WeightAxisClass::Resource && row.submitted.raw() > 0)
    );
}

#[test]
fn zero_gross_root_with_strictly_positive_incremental_work_recommends_abstain() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    fixture.evidence.gross_delta = band(/*lower*/ 0.0, /*upper*/ 0.0);
    fixture.evidence.absolute_quality = Some([
        band(/*lower*/ 0.0, /*upper*/ 0.0),
        band(/*lower*/ 0.0, /*upper*/ 0.0),
    ]);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    assert_eq!(
        result.evaluation.unwrap().plan.chosen_candidate_id(),
        Some(&id("abstain"))
    );
}

#[test]
fn all_registry_and_normalization_contents_are_required_even_with_nonzero_hashes() {
    let fixture = full_fixture(/*extra_axis*/ false);
    let expected = context_policy(&fixture.context);
    let mut changed = fixture.context.clone();
    changed.axis_registry[0].source_unit = id("wrong-unit");
    assert_eq!(
        resolve_weight_utility_context(
            &ContextSource(changed),
            &fixture.context.scope,
            expected,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::ContentDigestMismatch
    );
    let mut missing = fixture.context.clone();
    missing.normalizations.pop();
    assert_eq!(
        resolve_weight_utility_context(
            &ContextSource(missing),
            &fixture.context.scope,
            expected,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::ContentDigestMismatch
    );
    let mut nonlinear = fixture.context.clone();
    nonlinear.normalizations[0].rule = WeightNormalization::Unsupported {
        rule_digest: digest("synthetic-clipped-nonlinear-rule"),
    };
    refresh_context(&mut nonlinear);
    let expected = context_policy(&nonlinear);
    assert_eq!(
        resolve_weight_utility_context(
            &ContextSource(nonlinear),
            &fixture.context.scope,
            expected,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::UnsupportedNormalization
    );
}

#[test]
fn affine_relative_quality_cannot_supply_missing_absolute_bands() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    fixture.context.normalizations[0].rule = WeightNormalization::AffineAbsolute {
        scale: FixedQ32::ONE,
        offset: q(/*value*/ 0.5),
    };
    fixture.evidence.absolute_quality = None;
    refresh_context(&mut fixture.context);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    assert_eq!(
        plan_weight_comparison(
            &evidence,
            Some(&context),
            Some(&costs),
            &snapshot,
            &prepared,
            /*now_micros*/ 110
        )
        .unwrap_err(),
        WeightNduError::MissingAbsoluteQuality
    );
}

#[test]
fn economic_double_count_and_missing_required_cost_owner_are_rejected_before_ndu() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    let evidence = admit_evidence(&fixture);
    let context = resolve_context(&fixture);
    let mut missing = fixture.costs.clone();
    missing.pop();
    assert_eq!(
        verify_weight_cost_observations(
            &CostSource(missing),
            &evidence,
            &context,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::Incomplete
    );
    let mut omitted_term = fixture.costs.clone();
    omitted_term[0].priced_work.pop();
    assert_eq!(
        verify_weight_cost_observations(
            &CostSource(omitted_term),
            &evidence,
            &context,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::Incomplete
    );
    fixture.evidence.already_subtracted_accounting_ids =
        vec![weight_accounting_id_digest(&id("inference"))];
    let evidence = admit_evidence(&fixture);
    assert_eq!(
        verify_weight_cost_observations(
            &CostSource(fixture.costs),
            &evidence,
            &context,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::Incomplete
    );
}

#[test]
fn cost_observations_cannot_be_rebound_after_pricing_or_generation_changes() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    fixture.context.pricing.as_mut().unwrap()[1].price_per_unit =
        WeightQ32Interval::point(q(/*value*/ 0.5));
    refresh_context(&mut fixture.context);
    let changed = resolve_context(&fixture);
    assert_eq!(
        plan_weight_comparison(
            &evidence,
            Some(&changed),
            Some(&costs),
            &snapshot,
            &prepared,
            /*now_micros*/ 110
        )
        .unwrap_err(),
        WeightNduError::BindingMismatch
    );
    fixture.costs[0].scope.generation = codex_hepta_types::Generation::new(/*value*/ 2).unwrap();
    assert_eq!(
        verify_weight_cost_observations(
            &CostSource(fixture.costs),
            &evidence,
            &context,
            /*now_micros*/ 101
        )
        .unwrap_err(),
        WeightContextError::InvalidScope
    );
}

#[test]
fn conservative_resource_upper_bound_is_checked_by_the_actual_ndu() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    let candidate = fixture
        .costs
        .iter_mut()
        .find(|row| {
            row.scope.owner_id.as_str() == "cost-owner"
                && row.candidate_id.as_str() == "qualified-candidate"
        })
        .unwrap();
    candidate.resource[0].value = band(/*lower*/ 10.0, /*upper*/ 100.0);
    fixture.context.profile.resource_ceilings[0].maximum = q(/*value*/ 50.0);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    let actual = result.evaluation.unwrap().ndu_evaluation.base;
    assert_eq!(actual.advisory_recommendation, Some(id("abstain")));
    assert!(
        actual
            .rejected_candidates
            .iter()
            .any(|row| row.candidate_id.as_str() == "qualified-candidate")
    );
}

#[test]
fn pareto_incomparability_and_exact_scalarization_tie_stay_slow_path() {
    let fixture = full_fixture(/*extra_axis*/ true);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    assert_eq!(
        result.evaluation.unwrap().ndu_evaluation.base.disposition,
        EvaluationDisposition::ParetoSetRequiresSlowPath
    );
    let mut fixture = full_fixture(/*extra_axis*/ true);
    for price in fixture.context.pricing.as_mut().unwrap() {
        price.price_per_unit = WeightQ32Interval::point(FixedQ32::ZERO);
        price.authority = WeightPriceAuthority::ProvenZeroRegisteredPricing {
            registration_digest: digest("synthetic-zero-price-tie"),
        };
    }
    let candidate = fixture
        .costs
        .iter_mut()
        .find(|row| {
            row.scope.owner_id.as_str() == "cost-owner"
                && row.candidate_id.as_str() == "qualified-candidate"
        })
        .unwrap();
    candidate
        .utility
        .iter_mut()
        .find(|row| row.axis.as_str() == "latency")
        .unwrap()
        .value = band(/*lower*/ 1.25, /*upper*/ 1.25);
    fixture.context.scalarization = Some(ScalarizationProfile {
        profile_id: id("synthetic-equal-weights"),
        weights: vec![
            AxisValue {
                axis: id("latency"),
                value: q(/*value*/ 0.5),
            },
            AxisValue {
                axis: id("quality"),
                value: q(/*value*/ 0.5),
            },
        ],
    });
    refresh_context(&mut fixture.context);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    let evaluated = result.evaluation.unwrap();
    assert_eq!(
        evaluated.ndu_evaluation.base.disposition,
        EvaluationDisposition::ScalarizationTieRequiresSlowPath
    );
    assert!(evaluated.plan.chosen_candidate_id().is_none());
    assert!(!evaluated.plan.authority().grants_any());
}

#[test]
fn expired_scope_or_snapshot_never_becomes_a_live_recommendation() {
    let fixture = full_fixture(/*extra_axis*/ false);
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    assert!(matches!(
        plan_weight_comparison(
            &evidence,
            Some(&context),
            Some(&costs),
            &snapshot,
            &prepared,
            /*now_micros*/ 191
        ),
        Err(WeightNduError::Ndu(_))
    ));
    assert_eq!(
        plan_weight_comparison(
            &evidence,
            Some(&context),
            Some(&costs),
            &snapshot,
            &prepared,
            /*now_micros*/ 200
        )
        .unwrap_err(),
        WeightNduError::Context(WeightContextError::Expired)
    );
}

#[test]
fn evidence_words_and_full_conversion_intervals_remain_in_the_advisory_receipt() {
    let mut fixture = full_fixture(/*extra_axis*/ false);
    fixture.evidence.gross_delta = band(
        /*lower*/ 0.25,
        f64::from_bits(/*v*/ 0.25_f64.to_bits() + 1),
    );
    assert!(encode_weight_evidence(&fixture.evidence).is_ok());
    let (evidence, context, costs, snapshot, prepared) = freeze(&fixture);
    let result = plan_weight_comparison(
        &evidence,
        Some(&context),
        Some(&costs),
        &snapshot,
        &prepared,
        /*now_micros*/ 110,
    )
    .unwrap();
    let bound = result
        .bounds
        .iter()
        .find(|row| {
            row.candidate_id.as_str() == "qualified-candidate"
                && row.owner_id.as_str() == "quality-owner"
                && row.class == WeightAxisClass::Utility
        })
        .unwrap();
    assert!(bound.interval.upper() > bound.interval.lower());
    assert_eq!(bound.submitted, bound.interval.lower());
    assert_eq!(result.conversion_profile, WEIGHT_Q32_CONVERSION_PROFILE);
}
