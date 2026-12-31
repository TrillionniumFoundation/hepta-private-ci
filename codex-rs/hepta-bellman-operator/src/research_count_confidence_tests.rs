use crate::ResearchCountConfidenceErrorV1;
use crate::ResearchCountConfidenceKindV1;
use crate::ResearchCountConfidenceV1;
use crate::research_count_confidence_v1;
use crate::research_failure_allocation_v1;

#[test]
fn exact_square_and_neighboring_sample_counts() {
    for (samples, expected) in [(1600, 32), (1599, 33), (1601, 32)] {
        let mut counts = [0_u32; 16];
        counts[0] = samples;
        let value: ResearchCountConfidenceV1 =
            research_count_confidence_v1(&counts, /*failure_bits*/ 56, /*radius_bits*/ 8).unwrap();
        assert_eq!(value.numerator, expected);
        assert_eq!(value.denominator, 256);
        assert_eq!(value.kind, ResearchCountConfidenceKindV1::Statistical);
        assert!(value.search_steps <= 8);
    }
}

#[test]
fn singleton_missing_samples_and_saturation_are_distinct() {
    let one = research_count_confidence_v1(&[0], /*failure_bits*/ 63, /*radius_bits*/ 20).unwrap();
    assert_eq!(one.numerator, 0);
    assert_eq!(one.kind, ResearchCountConfidenceKindV1::Singleton);
    let missing = research_count_confidence_v1(&[0, 0], /*failure_bits*/ 63, /*radius_bits*/ 20).unwrap();
    assert_eq!(missing.numerator, missing.denominator);
    assert_eq!(missing.kind, ResearchCountConfidenceKindV1::NoSamples);
    let saturated = research_count_confidence_v1(&[1, 0], /*failure_bits*/ 63, /*radius_bits*/ 20).unwrap();
    assert_eq!(saturated.numerator, saturated.denominator);
    assert_eq!(saturated.kind, ResearchCountConfidenceKindV1::Saturated);
}

#[test]
fn maximum_domain_retains_minimal_outward_dyadic_radius() {
    let value = research_count_confidence_v1(&[500_000_000, 500_000_000], /*failure_bits*/ 1, /*radius_bits*/ 20).unwrap();
    assert_eq!(value.numerator, 34);
    assert_eq!(value.search_steps, 20);
    let mut counts = [0_u32; 16];
    counts[0] = 1_000_000_000;
    let edge = research_count_confidence_v1(&counts, /*failure_bits*/ 63, /*radius_bits*/ 20).unwrap();
    let a = u128::from(edge.numerator);
    let q = u128::from(edge.denominator);
    let numerator = 25_u128 * 79 * q * q;
    let denominator = 72_u128 * 1_000_000_000;
    assert!(a * a * denominator >= numerator);
    assert!((a - 1) * (a - 1) * denominator < numerator);
    assert!(edge.search_steps <= 20);
}

#[test]
fn invalid_inputs_are_not_rescued_by_degenerate_laws() {
    use ResearchCountConfidenceErrorV1 as Error;
    assert_eq!(research_count_confidence_v1(&[], /*failure_bits*/ 1, /*radius_bits*/ 0), Err(Error::OutcomeWidth));
    assert_eq!(research_count_confidence_v1(&[0; 17], /*failure_bits*/ 1, /*radius_bits*/ 0), Err(Error::OutcomeWidth));
    assert_eq!(research_count_confidence_v1(&[0], /*failure_bits*/ 0, /*radius_bits*/ 0), Err(Error::FailureBits));
    assert_eq!(research_count_confidence_v1(&[0], /*failure_bits*/ 64, /*radius_bits*/ 0), Err(Error::FailureBits));
    assert_eq!(research_count_confidence_v1(&[0], /*failure_bits*/ 1, /*radius_bits*/ 21), Err(Error::RadiusBits));
    assert_eq!(research_count_confidence_v1(&[u32::MAX; 16], /*failure_bits*/ 1, /*radius_bits*/ 0), Err(Error::SampleCount));
}

#[test]
fn common_failure_budget_is_exact_at_boundaries() {
    assert_eq!(research_failure_allocation_v1(&[2, 2], /*target_bits*/ 1), Ok(true));
    assert_eq!(research_failure_allocation_v1(&[2, 2, 2], /*target_bits*/ 1), Ok(false));
    assert_eq!(research_failure_allocation_v1(&[63; 4096], /*target_bits*/ 51), Ok(true));
    assert_eq!(research_failure_allocation_v1(&[63; 4096], /*target_bits*/ 52), Ok(false));
}

#[test]
fn all_exponents_are_checked_before_budget_rejection() {
    use ResearchCountConfidenceErrorV1 as Error;
    assert_eq!(research_failure_allocation_v1(&[1, 64], /*target_bits*/ 63), Err(Error::FailureBits));
    assert_eq!(research_failure_allocation_v1(&[63], /*target_bits*/ 0), Err(Error::FailureBits));
    assert_eq!(research_failure_allocation_v1(&[], /*target_bits*/ 1), Err(Error::AllocationWidth));
    assert_eq!(research_failure_allocation_v1(&[63; 4097], /*target_bits*/ 1), Err(Error::AllocationWidth));
}
