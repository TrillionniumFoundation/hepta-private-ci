//! Actual typed projections and future native/original-closure comparisons.
//! This isolated draft has not been compiled or run. These are not live signed
//! host, durable policy commit or ObjectiveStart qualification tests.

use super::*;
use codex_hepta_intuition::AbstentionReasonV1;
use codex_hepta_intuition::ProductionSlowPathReasonV1;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("real typed ID")
}

fn row(candidate_id: StableId, probability: ProbabilityQ32) -> CalibratedCandidatePropensityV1 {
    CalibratedCandidatePropensityV1 {
        candidate_id,
        probability,
    }
}

#[test]
fn typed_views_borrow_original_id_and_keep_closed_q32_endpoint() {
    let text = "a".repeat(128);
    let canonical = AdvisoryDecisionV1::Selected {
        candidate_id: id(&text),
        propensity: ProbabilityQ32::ONE,
    };
    let ParityCanonicalInput::ReadySelected {
        candidate_id,
        probability_raw,
    } = decision_view(&canonical)
    else {
        panic!("lost selected variant")
    };
    let AdvisoryDecisionV1::Selected {
        candidate_id: owned,
        ..
    } = &canonical
    else {
        unreachable!()
    };
    assert_eq!(candidate_id.as_ptr(), owned.as_str().as_bytes().as_ptr());
    assert_eq!(candidate_id.len(), 128);
    assert_eq!(probability_raw, 4_294_967_296);
    let original = row(id("a"), ProbabilityQ32::ZERO);
    let projected = row_view(&original);
    assert_eq!(
        projected.candidate_id.as_ptr(),
        original.candidate_id.as_str().as_bytes().as_ptr()
    );
    assert_eq!(projected.probability_raw, 0);
}

#[test]
fn typed_projection_retains_all_original_variant_classes() {
    assert!(matches!(
        decision_view(&AdvisoryDecisionV1::Abstained),
        ParityCanonicalInput::ReadyAbstained
    ));
    assert!(matches!(
        decision_view(&AdvisoryDecisionV1::SlowPath),
        ParityCanonicalInput::ReadySlowPath
    ));
    assert!(matches!(
        canonical_view(&AgentdIntelligenceProductOutcomeV1::Abstained),
        ParityCanonicalInput::OuterAbstained
    ));
    assert!(matches!(
        canonical_view(&AgentdIntelligenceProductOutcomeV1::SlowPath),
        ParityCanonicalInput::OuterSlowPath
    ));
    let dispositions = [
        ProductionDispositionV1::Selected(id("a")),
        ProductionDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::ProfileRiskRule),
    ];
    assert!(matches!(
        authenticated_view(&dispositions[0]),
        ParityAuthenticatedInput::Selected { .. }
    ));
    assert!(matches!(
        authenticated_view(&dispositions[1]),
        ParityAuthenticatedInput::Abstained
    ));
    assert!(matches!(
        authenticated_view(&dispositions[2]),
        ParityAuthenticatedInput::SlowPath
    ));
}

#[test]
fn mismatch_keeps_original_protocol_code_and_boundary_errors_never_become_match() {
    assert!(map_result(Ok(ParityOutcome::Match)).is_ok());
    let AgentdError::Protocol(code) = map_result(Ok(ParityOutcome::Mismatch)).unwrap_err() else {
        panic!("changed mismatch type")
    };
    assert_eq!(
        code,
        "agentd.intuition.service.advisory_disposition_mismatch"
    );
    for failure in [
        ParityBoundaryError::InputView,
        ParityBoundaryError::Native(NativeAbiError::InvalidRequest),
        ParityBoundaryError::Native(NativeAbiError::InsufficientBuffer),
        ParityBoundaryError::Reply("test fixture"),
    ] {
        let AgentdError::Protocol(code) = map_result(Err(failure)).unwrap_err() else {
            panic!("changed boundary type")
        };
        assert!(code.starts_with("agentd.intuition.service.native_parity_boundary: "));
    }
}

// These three tests invoke the fixed native entry after ordinary admission.
// They remain unexecuted while the draft has no complete producer/owner input.
#[test]
fn native_selected_slices_match_the_exact_original_rust_closure() {
    let target = id(&"a".repeat(128));
    let selected = ProductionDispositionV1::Selected(target.clone());
    let canonical = AdvisoryDecisionV1::Selected {
        candidate_id: target.clone(),
        propensity: ProbabilityQ32::ONE,
    };
    for count in [0, 1, 63, 64, 65, 128, 129, 130, 257] {
        let no_target: Vec<_> = (0..count)
            .map(|_| row(id("other"), ProbabilityQ32::ZERO))
            .collect();
        let mut one = no_target.clone();
        if let Some(last) = one.last_mut() {
            *last = row(target.clone(), ProbabilityQ32::ONE);
        }
        let mut duplicate = one.clone();
        if duplicate.len() > 1 {
            duplicate[0] = row(target.clone(), ProbabilityQ32::ONE);
        }
        let mut wrong_first = one.clone();
        if let Some(first) = wrong_first.first_mut() {
            *first = row(target.clone(), ProbabilityQ32::ZERO);
        }
        for rows in [no_target, one, duplicate, wrong_first] {
            let expected = super::super::require_decision_parity(&canonical, &selected, &rows);
            let observed = require_wire_parity(decision_view(&canonical), &selected, &rows);
            assert_eq!(observed.is_ok(), expected, "row count {count}");
            if !expected {
                assert!(matches!(observed, Err(AgentdError::Protocol(ref code))
                    if code == "agentd.intuition.service.advisory_disposition_mismatch"));
            }
        }
    }
}

#[test]
fn native_guard_priority_and_terminal_classes_match_original_typed_decisions() {
    let canonical = [
        AdvisoryDecisionV1::Selected {
            candidate_id: id("a"),
            propensity: ProbabilityQ32::ONE,
        },
        AdvisoryDecisionV1::Selected {
            candidate_id: id("a"),
            propensity: ProbabilityQ32::ZERO,
        },
        AdvisoryDecisionV1::Abstained,
        AdvisoryDecisionV1::SlowPath,
    ];
    let authenticated = [
        ProductionDispositionV1::Selected(id("a")),
        ProductionDispositionV1::Selected(id("b")),
        ProductionDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::ProfileRiskRule),
    ];
    let rows = vec![row(id("a"), ProbabilityQ32::ONE); 130];
    for decision in &canonical {
        for disposition in &authenticated {
            let expected = super::super::require_decision_parity(decision, disposition, &rows);
            let observed = require_wire_parity(decision_view(decision), disposition, &rows);
            assert_eq!(observed.is_ok(), expected);
            if !expected {
                assert!(matches!(observed, Err(AgentdError::Protocol(ref code))
                    if code == "agentd.intuition.service.advisory_disposition_mismatch"));
            }
        }
    }
}

#[test]
fn native_outer_outcomes_match_original_owner_closure() {
    let outcomes = [
        AgentdIntelligenceProductOutcomeV1::Abstained,
        AgentdIntelligenceProductOutcomeV1::SlowPath,
    ];
    let authenticated = [
        ProductionDispositionV1::Selected(id("a")),
        ProductionDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::ProfileRiskRule),
    ];
    for canonical in &outcomes {
        for disposition in &authenticated {
            let expected = super::super::require_outcome_parity(canonical, disposition, &[]);
            let observed = require_outcome_parity(canonical, disposition, &[]);
            assert_eq!(observed.is_ok(), expected.is_ok());
            if expected.is_err() {
                assert!(matches!(observed, Err(AgentdError::Protocol(ref code))
                    if code == "agentd.intuition.service.advisory_disposition_mismatch"));
            }
        }
    }
}
