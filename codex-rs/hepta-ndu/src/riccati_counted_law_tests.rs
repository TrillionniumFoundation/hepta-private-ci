use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use super::CountedRiccatiAtomV1;
use super::CountedRiccatiContextV1;
use super::CountedRiccatiReceiptV1;
use super::CountedRiccatiServiceV1;
use super::Q;
use super::RiccatiErrorV1;
use super::RiccatiIntervalV1;
use super::counted_riccati_profile_digest_v1;
use super::evaluate_counted_riccati_v1;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("counted-law fixture failed: {error:?}"),
    }
}

fn fixture(
    preference: [i64; 2],
    duration: u8,
    clock: u8,
    rows: Vec<(u32, i64, i64)>,
) -> (CountedRiccatiContextV1, CountedRiccatiServiceV1) {
    let cost = Q / 8;
    let fee = if duration == 0 { 0 } else { Q / 16 };
    let context = CountedRiccatiContextV1 {
        objective_digest: Digest32::of_bytes(b"synthetic-objective"),
        units_digest: Digest32::of_bytes(b"synthetic-units"),
        conditional_law_digest: Digest32::of_bytes(b"synthetic-counted-law"),
        source_counts_digest: Digest32::of_bytes(b"synthetic-source-counts"),
        continuation_digest: Digest32::of_bytes(b"synthetic-continuation"),
        preference_digest: Digest32::of_bytes(b"synthetic-preference"),
        preference_axes_q32: preference.map(FixedQ32::from_raw),
        clock,
        deadline: 11,
        accumulated_cost_q32: FixedQ32::from_raw(cost),
    };
    let sample_count = rows.iter().map(|row| row.0).sum();
    let children = rows
        .into_iter()
        .enumerate()
        .map(|(index, (count, lo, hi))| CountedRiccatiAtomV1 {
            atom_digest: Digest32::of_bytes(format!("synthetic-atom-{index}").as_bytes()),
            evidence_digest: Digest32::of_bytes(format!("synthetic-evidence-{index}").as_bytes()),
            count,
            value: RiccatiIntervalV1 {
                lower: FixedQ32::from_raw(lo),
                upper: FixedQ32::from_raw(hi),
            },
            child_clock: clock + duration,
            child_accumulated_cost_q32: FixedQ32::from_raw(cost + fee),
        })
        .collect();
    (
        context,
        CountedRiccatiServiceV1 {
            duration,
            terminal_fee_q32: FixedQ32::from_raw(fee),
            sample_count,
            children,
        },
    )
}

fn raw_value(receipt: &CountedRiccatiReceiptV1) -> [i64; 2] {
    [receipt.value.lower.raw(), receipt.value.upper.raw()]
}

#[test]
fn retains_sixty_five_original_atoms_without_probability_compression() {
    let rows = (0..65)
        .map(|i| {
            let value = [-4, -3, -1, 0][i % 4] * Q;
            (1, value, value)
        })
        .collect();
    let (context, service) = fixture([0, 0], /*duration*/ 1, /*clock*/ 0, rows);
    let receipt = checked(evaluate_counted_riccati_v1(&context, &service));
    assert_eq!(
        (
            receipt.sample_count,
            receipt.atoms,
            raw_value(&receipt),
            receipt.authority
        ),
        (
            65,
            65,
            [-8_990_243_148, -8_990_243_146],
            AuthorityPosture::DENY_ALL
        )
    );
    assert_eq!(receipt.profile_digest, counted_riccati_profile_digest_v1());
    assert_ne!(
        receipt.profile_digest,
        super::super::riccati_common_clock_profile_digest_v1()
    );
}

#[test]
fn accepts_full_empirical_support_and_sample_caps_with_small_numeric_interval() {
    let rows = (0..1024)
        .map(|i| {
            let value = [-4, -3, -1, 0][i % 4] * Q;
            (16, value, value)
        })
        .collect();
    let (context, service) = fixture([-Q, -Q], /*duration*/ 9, /*clock*/ 0, rows);
    let receipt = checked(evaluate_counted_riccati_v1(&context, &service));
    assert_eq!(
        (
            receipt.sample_count,
            receipt.atoms,
            raw_value(&receipt),
            receipt.mean_rounding_extra_raw_numerator,
        ),
        (16_384, 1024, [-12_013_099_481, -12_013_099_480], 0)
    );
}

#[test]
fn fractional_raw_mean_near_zero_is_enclosed_instead_of_truncated() {
    let (context, service) = fixture(
        [-Q, -Q],
        /*duration*/ 9,
        /*clock*/ 0,
        vec![(1, -1, -1), (16_383, 0, 0)],
    );
    let receipt = checked(evaluate_counted_riccati_v1(&context, &service));
    assert_eq!(
        (
            raw_value(&receipt),
            [
                receipt.mean_interval.lower.raw(),
                receipt.mean_interval.upper.raw()
            ],
            receipt.mean_lower_q32_numerator,
            receipt.mean_upper_q32_numerator,
            receipt.mean_rounding_extra_raw_numerator,
        ),
        ([-3, 0], [-1, 0], -1, -1, 16_384)
    );
}

#[test]
fn preserves_zero_duration_rounding_and_true_fixed_points() {
    let (context, service) = fixture(
        [0, 0],
        /*duration*/ 0,
        /*clock*/ 0,
        vec![(1, -Q, -Q), (2, 0, 0)],
    );
    let receipt = checked(evaluate_counted_riccati_v1(&context, &service));
    assert_eq!(
        (
            raw_value(&receipt),
            receipt.series_terms,
            receipt.projected_child_clock
        ),
        ([-1_431_655_766, -1_431_655_765], 0, 0)
    );
    for value in [-4 * Q, 0] {
        let (context, service) = fixture(
            [-Q, -Q],
            /*duration*/ 9,
            /*clock*/ 0,
            vec![(16_384, value, value)],
        );
        assert_eq!(
            raw_value(&checked(evaluate_counted_riccati_v1(&context, &service))),
            [value, value]
        );
    }
}

#[test]
fn preserves_nonpoint_uncertainty_and_the_exact_mean_rounding_remainder() {
    let (context, service) = fixture(
        [Q / 2, -Q / 4],
        /*duration*/ 3,
        /*clock*/ 2,
        vec![
            (3, -3 * Q, -2 * Q + 1),
            (7, -Q - 3, -Q + 3),
            (13, -Q / 2 - 10, -Q / 2 + 10),
        ],
    );
    let receipt = checked(evaluate_counted_riccati_v1(&context, &service));
    assert_eq!(
        (
            receipt.sample_count,
            receipt.mean_lower_q32_numerator,
            receipt.mean_upper_q32_numerator,
            [
                receipt.mean_interval.lower.raw(),
                receipt.mean_interval.upper.raw()
            ],
            receipt.mean_rounding_extra_raw_numerator,
            raw_value(&receipt),
            receipt.projected_child_clock,
            receipt.projected_child_cost_q32.raw(),
        ),
        (
            23,
            -96_636_764_311,
            -83_751_862_118,
            [-4_201_598_449, -3_641_385_309],
            27,
            [-4_784_193_578, -4_171_267_536],
            5,
            3 * Q / 16,
        )
    );
}

#[test]
fn rejects_incomplete_count_mass_duplicate_identities_and_inconsistent_children() {
    let (context, service) = fixture(
        [0, 0],
        /*duration*/ 1,
        /*clock*/ 0,
        vec![(1, -Q, -Q), (2, 0, 0)],
    );
    let mut invalid = service.clone();
    invalid.sample_count += 1;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::Partition)
    );
    let mut invalid = service.clone();
    invalid.children[1].atom_digest = invalid.children[0].atom_digest;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::DuplicateEvidence)
    );
    let mut invalid = service.clone();
    invalid.children[1].evidence_digest = invalid.children[0].evidence_digest;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::DuplicateEvidence)
    );
    let mut invalid = service.clone();
    invalid.children[0].evidence_digest = Digest32::ZERO;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::MissingDigest)
    );
    let mut invalid = service.clone();
    invalid.children[0].child_clock += 1;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::Clock)
    );
    let mut invalid = service.clone();
    invalid.children[0].child_accumulated_cost_q32 = FixedQ32::ZERO;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::Cost)
    );
    let mut invalid = service;
    invalid.children[0].value.lower = FixedQ32::from_raw(/*raw*/ 1);
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &invalid),
        Err(RiccatiErrorV1::ValueDomain)
    );
}

#[test]
fn refuses_atom_and_mass_caps_and_zero_counts() {
    let (context, mut service) = fixture(
        [0, 0],
        /*duration*/ 1,
        /*clock*/ 0,
        vec![(1, -Q, -Q); 1025],
    );
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &service),
        Err(RiccatiErrorV1::Shape)
    );
    service.children.truncate(/*len*/ 1);
    service.sample_count = 16_385;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &service),
        Err(RiccatiErrorV1::Shape)
    );
    service.sample_count = 1;
    service.children[0].count = 0;
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &service),
        Err(RiccatiErrorV1::Shape)
    );
    service.children.clear();
    assert_eq!(
        evaluate_counted_riccati_v1(&context, &service),
        Err(RiccatiErrorV1::Shape)
    );
}

#[test]
fn binds_counts_source_law_and_preference_identity_without_changing_the_value() {
    let (context, service) = fixture(
        [0, 0],
        /*duration*/ 1,
        /*clock*/ 0,
        vec![(1, -4 * Q, -4 * Q), (2, -3 * Q, -3 * Q), (61, 0, 0)],
    );
    let original = checked(evaluate_counted_riccati_v1(&context, &service));
    assert_eq!(raw_value(&original), [-712_574_939, -712_574_938]);
    let digest = Digest32::of_bytes(b"new-declared-source-identity");
    for changed in [
        CountedRiccatiContextV1 {
            source_counts_digest: digest,
            ..context.clone()
        },
        CountedRiccatiContextV1 {
            conditional_law_digest: digest,
            ..context.clone()
        },
        CountedRiccatiContextV1 {
            preference_digest: digest,
            ..context
        },
    ] {
        let next = checked(evaluate_counted_riccati_v1(&changed, &service));
        assert_eq!(next.value, original.value);
        assert_ne!(next.evidence_digest, original.evidence_digest);
    }
}
