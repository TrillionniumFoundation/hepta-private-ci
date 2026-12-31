use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::calibrated::AbstentionReasonV1;
use crate::calibrated::AssignmentModeV1;
use crate::calibrated::CalibratedActionCandidateV1;
use crate::calibrated::CalibratedCandidatePropensityV1;
use crate::calibrated::CalibratedDecisionRequestV1;
use crate::calibrated::CalibratedDispositionV1;
use crate::calibrated::CalibratedError;
use crate::calibrated::CalibratedIntuitionReceiptV1;
use crate::calibrated::CalibrationArtifactV1;
use crate::calibrated::CandidateSetCompletenessBindingV1;
use crate::calibrated::OodArtifactV1;
use crate::calibrated::RiskClass;
use crate::calibrated::SlowPathReasonV1;
use crate::production::ProductionDispositionV1;
use crate::production::ProductionPolicyError;
use crate::production::ProductionSlowPathReasonV1;
use crate::qualified::CanonicalRiskRuleV1;

mod original {
    use super::AbstentionReasonV1;
    use super::AssignmentModeV1;
    use super::CalibratedActionCandidateV1;
    use super::CalibratedCandidatePropensityV1;
    use super::CalibratedDecisionRequestV1;
    use super::CalibratedDispositionV1;
    use super::CalibratedError;
    use super::Digest32;
    use super::ProbabilityQ32;
    use super::RiskClass;
    use super::SlowPathReasonV1;
    use super::StableId;
    use crate::MAX_CANDIDATES;

    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/canonical_candidate_set_digest_v1.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/canonical_candidate_order_digest_v1.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/canonical_request_digest_with_risk.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/digest_receipt_with_risk.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/validate_candidate_count.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/push_id.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/push_len.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/risk_code.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/slow_path_code.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/abstention_code.rs.txt"
    ));
}

fn id(length: usize, suffix: usize) -> StableId {
    let text = if length == 1 {
        char::from(b'a' + u8::try_from(suffix % 26).unwrap_or_else(|_| panic!("letter")))
            .to_string()
    } else {
        let suffix = format!("{suffix:x}");
        let prefix = "a".repeat(length.saturating_sub(suffix.len()));
        format!("{prefix}{suffix}")
    };
    StableId::new(text).unwrap_or_else(|error| panic!("valid fixture id: {error}"))
}

fn probability(value: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(value).unwrap_or_else(|error| panic!("fixture probability: {error}"))
}

fn candidate(index: usize, length: usize) -> CalibratedActionCandidateV1 {
    let signed = [i64::MIN, -1, 0, 1, i64::MAX];
    let probabilities = [0, 1, (1_u64 << 32) - 1, 1_u64 << 32];
    CalibratedActionCandidateV1 {
        candidate_id: id(length, index),
        legal: index.is_multiple_of(2),
        hard_veto: index.is_multiple_of(3),
        utility: FixedQ32::from_raw(signed[index % signed.len()]),
        calibrated_confidence: probability(probabilities[index % probabilities.len()]),
        ood_score: probability(probabilities[(index + 1) % probabilities.len()]),
        assignment_probability: probability(probabilities[(index + 2) % probabilities.len()]),
        support_digest: Digest32::from_array(
            [u8::try_from(index % 256).unwrap_or_else(|_| panic!("byte")); 32],
        ),
    }
}

fn request(count: usize, length: usize) -> CalibratedDecisionRequestV1 {
    let digest = |value| Digest32::from_array([value; 32]);
    CalibratedDecisionRequestV1 {
        decision_id: id(length, 1),
        objective_digest: digest(0),
        objective_class_digest: digest(1),
        state_digest: digest(2),
        policy_digest: digest(3),
        policy_generation: u64::MAX,
        sequence: 0,
        minimum_confidence: ProbabilityQ32::ONE,
        maximum_ece_ppm: u32::MAX,
        maximum_ood_false_acceptance_ppm: u32::MAX - 1,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest(4),
            generator_digest: digest(5),
            grammar_digest: digest(6),
            hard_filter_digest: digest(7),
            truncation_digest: digest(8),
            candidate_set_digest: digest(9),
            canonical_order_digest: digest(10),
            candidate_count: u32::MAX,
            omitted_count_bound: u32::MAX,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest(11),
            policy_digest: digest(12),
            objective_class_digest: digest(13),
            generation: 0,
            valid_from_sequence: u64::MAX,
            expires_after_sequence: 0,
            measured_ece_ppm: u32::MAX,
            subgroup_audit_digest: digest(14),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest(15),
            policy_digest: digest(16),
            detector_digest: digest(17),
            support_digest: digest(18),
            generation: u64::MAX,
            valid_from_sequence: u64::MAX,
            expires_after_sequence: 0,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: u32::MAX,
        },
        assignment: AssignmentModeV1::CounterBased {
            random_stream_digest: digest(19),
            draw: ProbabilityQ32::ONE,
            abstain_probability: ProbabilityQ32::ONE,
        },
        candidates: (0..count).map(|index| candidate(index, length)).collect(),
    }
}

#[test]
fn canonical_candidate_encodings_match_frozen_original_full_typed_domain() {
    for count in [1, 2, 3, 127, 128] {
        for length in [1, 2, 127, 128] {
            let mut values = request(count, length).candidates;
            for _ in 0..2 {
                assert_eq!(
                    super::candidates(&values, true),
                    original::canonical_candidate_set_digest_v1(&values)
                );
                assert_eq!(
                    super::candidates(&values, false),
                    original::canonical_candidate_order_digest_v1(&values)
                );
                values.reverse();
            }
        }
    }
    let duplicates = vec![candidate(0, 128); 128];
    assert_eq!(
        super::candidates(&duplicates, true),
        original::canonical_candidate_set_digest_v1(&duplicates)
    );
    assert_eq!(
        super::candidates(&duplicates, false),
        original::canonical_candidate_order_digest_v1(&duplicates)
    );
    for count in [0, 129] {
        let values = request(count, 2).candidates;
        assert_eq!(
            super::candidates(&values, true),
            Err(CalibratedError::CandidateCountOutOfRange)
        );
        assert_eq!(
            super::candidates(&values, false),
            original::canonical_candidate_order_digest_v1(&values)
        );
    }
}

#[test]
fn request_encoding_preserves_legacy_wide_values_and_historical_risk_view() {
    for count in [1, 128] {
        for length in [1, 128] {
            let mut value = request(count, length);
            for deterministic in [false, true] {
                if deterministic {
                    value.assignment = AssignmentModeV1::Deterministic;
                }
                for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
                    let before = value.clone();
                    assert_eq!(
                        super::request(&value, risk),
                        original::canonical_request_digest_with_risk(&value, risk)
                    );
                    assert_eq!(value, before);
                }
            }
        }
    }
    for count in [0, 129] {
        let value = request(count, 2);
        assert_eq!(
            super::request(&value, RiskClass::High),
            original::canonical_request_digest_with_risk(&value, RiskClass::High)
        );
    }
}

#[test]
fn receipt_stream_preserves_empty_duplicate_and_multi_chunk_lists() {
    let value = request(0, 128);
    let disposition = CalibratedDispositionV1::Selected(id(128, 99));
    let item = CalibratedCandidatePropensityV1 {
        candidate_id: id(128, 2),
        probability: ProbabilityQ32::ONE,
    };
    for count in [0, 1, 128, 129, 1023, 1024, 1025, 2049, 65_536] {
        let items = vec![item.clone(); count];
        assert_eq!(
            super::receipt(
                &value,
                &disposition,
                &items,
                ProbabilityQ32::ONE,
                ProbabilityQ32::ONE,
                RiskClass::High
            ),
            original::digest_receipt_with_risk(
                &value,
                &disposition,
                &items,
                ProbabilityQ32::ONE,
                ProbabilityQ32::ONE,
                RiskClass::High
            ),
        );
    }
}

#[test]
fn receipt_encoding_covers_each_original_disposition_and_risk_variant() {
    let value = request(129, 1);
    let dispositions = [
        CalibratedDispositionV1::Selected(id(1, 0)),
        CalibratedDispositionV1::Selected(id(128, 0)),
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::HighRisk),
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::OutOfDistribution),
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence),
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::Unsupported),
        CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        CalibratedDispositionV1::Abstained(AbstentionReasonV1::RandomizedAbstain),
    ];
    for disposition in &dispositions {
        for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
            assert_eq!(
                super::receipt(
                    &value,
                    disposition,
                    &[],
                    ProbabilityQ32::ZERO,
                    ProbabilityQ32::ONE,
                    risk
                ),
                original::digest_receipt_with_risk(
                    &value,
                    disposition,
                    &[],
                    ProbabilityQ32::ZERO,
                    ProbabilityQ32::ONE,
                    risk
                ),
            );
        }
    }
}

#[test]
fn nested_receipt_wrappers_preserve_original_domains_and_terminal_nul() {
    let request = Digest32::from_array([1; 32]);
    let profile = Digest32::from_array([2; 32]);
    let historical = Digest32::from_array([3; 32]);
    assert_eq!(
        super::receipt_v2(request, historical),
        Digest32::of_parts(&[
            b"hepta.intuition.calibrated-decision.v2",
            request.as_array(),
            historical.as_array()
        ]),
    );
    for forced in [false, true] {
        assert_eq!(
            super::receipt_v3(request, profile, historical, forced),
            Digest32::of_parts(&[
                b"hepta.intuition.calibrated-decision.v3\0",
                request.as_array(),
                profile.as_array(),
                historical.as_array(),
                &[u8::from(forced)]
            ]),
        );
    }
}

mod original_production {
    use super::AbstentionReasonV1;
    use super::CalibratedIntuitionReceiptV1;
    use super::CanonicalRiskRuleV1;
    use super::Digest32;
    use super::ProductionDispositionV1;
    use super::ProductionPolicyError;
    use super::ProductionSlowPathReasonV1;
    use super::RiskClass;
    use super::StableId;

    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/production_push_production_disposition.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/production_push_id.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/production_risk_code.rs.txt"
    ));
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/production_risk_rule_code.rs.txt"
    ));

    pub(super) fn encode(
        request_digest: Digest32,
        profile_digest: Digest32,
        legacy: &CalibratedIntuitionReceiptV1,
        original_risk_class: RiskClass,
        matched_risk_rule: CanonicalRiskRuleV1,
        disposition: ProductionDispositionV1,
    ) -> Result<Digest32, ProductionPolicyError> {
        Ok(include!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../hia/tests/fixtures/intuition_encoding/original_production_expression.rs.txt"
        )))
    }
}

fn legacy_receipt(count: usize, length: usize) -> CalibratedIntuitionReceiptV1 {
    CalibratedIntuitionReceiptV1 {
        decision_id: id(length, 1),
        disposition: CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        propensities: (0..count)
            .map(|index| CalibratedCandidatePropensityV1 {
                candidate_id: id(length, index),
                probability: probability([0, 1, 1_u64 << 32][index % 3]),
            })
            .collect(),
        abstain_probability: ProbabilityQ32::ONE,
        slow_path_probability: ProbabilityQ32::ONE,
        completeness_receipt_digest: Digest32::ZERO,
        calibration_artifact_digest: Digest32::ZERO,
        ood_artifact_digest: Digest32::ZERO,
        receipt_digest: Digest32::from_array([3; 32]),
        authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn production_receipt_encoding_matches_exact_frozen_statement_block() {
    let request_digest = Digest32::from_array([1; 32]);
    let profile_digest = Digest32::from_array([2; 32]);
    let dispositions = [
        ProductionDispositionV1::Selected(id(1, 0)),
        ProductionDispositionV1::Selected(id(128, 1)),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::RequestHighRisk),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::ProfileRiskRule),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::OutOfDistribution),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::LowConfidence),
        ProductionDispositionV1::SlowPath(ProductionSlowPathReasonV1::Unsupported),
        ProductionDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
        ProductionDispositionV1::Abstained(AbstentionReasonV1::RandomizedAbstain),
    ];
    for length in [1, 128] {
        let legacy = legacy_receipt(128, length);
        for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
            for rule in [
                CanonicalRiskRuleV1::HighOnlySlowPath,
                CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
                CanonicalRiskRuleV1::AlwaysSlowPath,
            ] {
                for disposition in &dispositions {
                    assert_eq!(
                        super::production_receipt(
                            request_digest,
                            profile_digest,
                            &legacy,
                            risk,
                            rule,
                            disposition
                        ),
                        original_production::encode(
                            request_digest,
                            profile_digest,
                            &legacy,
                            risk,
                            rule,
                            disposition.clone()
                        ),
                    );
                }
            }
        }
    }
}

#[test]
fn v2_v3_wrappers_match_exact_frozen_statement_blocks() {
    let request_digest = Digest32::from_array([1; 32]);
    let original_request_digest = request_digest;
    let profile_digest = Digest32::from_array([2; 32]);
    let legacy = legacy_receipt(0, 1);
    let mut receipt = legacy.clone();
    let expected = include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../hia/tests/fixtures/intuition_encoding/original_v2_expression.rs.txt"
    ));
    assert_eq!(
        super::receipt_v2(request_digest, legacy.receipt_digest),
        expected
    );
    for force_slow_path in [false, true] {
        let mut receipt = legacy.clone();
        let expected = include!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../hia/tests/fixtures/intuition_encoding/original_v3_expression.rs.txt"
        ));
        assert_eq!(
            super::receipt_v3(
                original_request_digest,
                profile_digest,
                legacy.receipt_digest,
                force_slow_path
            ),
            expected
        );
    }
}
