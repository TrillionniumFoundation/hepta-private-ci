use pretty_assertions::assert_eq;

use super::*;

fn q(raw: i64) -> FixedQ32 {
    FixedQ32::from_raw(raw)
}
fn id(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn context(mask: u64) -> RiccatiContextV1 {
    RiccatiContextV1 {
        objective_digest: id("fixture-objective"),
        units_digest: id("fixture-units"),
        conditional_law_digest: id("fixture-uniform-conditional-law"),
        continuation_digest: id("fixture-full-terminal-cost-continuations"),
        preference_digest: id("fixture-two-preference-axes"),
        world_mask: mask,
        preference_axes_q32: [q(/*raw*/ 0), q(/*raw*/ 0)],
        clock: 0,
        deadline: 11,
        accumulated_cost_q32: q(/*raw*/ 0),
    }
}
fn atom(mask: u64, raw: i64, cost: i64, clock: u8) -> RiccatiContinuationV1 {
    RiccatiContinuationV1 {
        evidence_digest: Digest32::of_parts(&[
            b"fixture-atom",
            &mask.to_be_bytes(),
            &raw.to_be_bytes(),
        ]),
        world_mask: mask,
        value: RiccatiIntervalV1 {
            lower: q(raw),
            upper: q(raw),
        },
        child_clock: clock,
        child_accumulated_cost_q32: q(cost),
    }
}
fn service(duration: u8, children: Vec<RiccatiContinuationV1>) -> RiccatiServiceV1 {
    RiccatiServiceV1 {
        duration,
        terminal_fee_q32: q(/*raw*/ 0),
        children,
    }
}

#[test]
fn coefficient_preserves_original_preference_bits_without_rate_rounding() {
    let mut c = context(/*mask*/ 1);
    c.preference_axes_q32 = [q(Q - 1), q(-Q)];
    let r = evaluate_riccati_common_clock_v1(
        &c,
        &service(
            /*duration*/ 9,
            vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 9)],
        ),
    )
    .expect("bounded original coefficient");
    assert_eq!(r.exponent_numerator_q38, ((4 * Q + 1) * 9) as u64);
    assert_eq!(r.series_terms, 40);
    assert!(r.exp_upper_q48 - r.exp_lower_q48 <= 54);
    assert!(!r.authority.grants_any());
}

#[test]
fn zero_duration_uses_exact_unrounded_conditional_mean() {
    let c = context(/*mask*/ 7);
    let s = service(
        /*duration*/ 0,
        vec![
            atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 0),
            atom(/*mask*/ 2, -Q, /*cost*/ 0, /*clock*/ 0),
            atom(/*mask*/ 4, -2 * Q, /*cost*/ 0, /*clock*/ 0),
        ],
    );
    let r = evaluate_riccati_common_clock_v1(&c, &s).expect("three worlds");
    assert_eq!(
        (
            r.mass,
            r.mean_lower_q32_numerator,
            r.mean_upper_q32_numerator
        ),
        (3, -4 * i128::from(Q), -4 * i128::from(Q))
    );
    assert_eq!(
        (r.exp_lower_q48, r.exp_upper_q48, r.series_terms),
        (S as u64, S as u64, 0)
    );
    assert!(i128::from(r.value.lower.raw()) * 3 <= -4 * i128::from(Q));
    assert!(i128::from(r.value.upper.raw()) * 3 >= -4 * i128::from(Q));
    assert_eq!(r.value.upper.raw() - r.value.lower.raw(), 1);
}

#[test]
fn conditional_mean_precedes_flow_and_is_not_mean_of_flows() {
    let c = context(/*mask*/ 3);
    let r = evaluate_riccati_common_clock_v1(
        &c,
        &service(
            /*duration*/ 1,
            vec![
                atom(/*mask*/ 1, 0, /*cost*/ 0, /*clock*/ 1),
                atom(/*mask*/ 2, -4 * Q, /*cost*/ 0, /*clock*/ 1),
            ],
        ),
    )
    .expect("conditional service");
    // Both terminal endpoints are fixed by every flow: mean of the two flows
    // would be -2. The actual common-clock mean-first value is strictly lower.
    assert!(r.value.upper.raw() < -2 * Q);
    assert_eq!(r.mean_lower_q32_numerator, -4 * i128::from(Q));
}

#[test]
fn full_terminal_fee_is_not_a_cash_translation_after_flow() {
    let mut c = context(/*mask*/ 1);
    c.accumulated_cost_q32 = q(Q / 8);
    let fee = Q / 8;
    let terminal = riccati_terminal_assessment_v1(q(-Q), q(Q / 4)).expect("terminal net");
    let child = RiccatiContinuationV1 {
        value: terminal,
        ..atom(/*mask*/ 1, /*raw*/ 0, Q / 4, /*clock*/ 1)
    };
    let proper = evaluate_riccati_common_clock_v1(
        &c,
        &RiccatiServiceV1 {
            duration: 1,
            terminal_fee_q32: q(fee),
            children: vec![child],
        },
    )
    .expect("fee already in child");
    let wrong = evaluate_riccati_common_clock_v1(
        &context(/*mask*/ 1),
        &service(
            /*duration*/ 1,
            vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 1)],
        ),
    )
    .expect("comparison gross");
    assert!(proper.value.upper.raw() < wrong.value.lower.raw() - Q / 4);
    assert_eq!(proper.projected_child_cost_q32, q(Q / 4));
    let mut wrong_tag = service(
        /*duration*/ 1,
        vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 1)],
    );
    wrong_tag.terminal_fee_q32 = q(fee);
    assert_eq!(
        evaluate_riccati_common_clock_v1(&c, &wrong_tag),
        Err(RiccatiErrorV1::Cost)
    );
}

#[test]
fn endpoint_box_is_exact_at_the_maximum_original_exponent() {
    let mut c = context(u64::MAX);
    c.preference_axes_q32 = [q(-Q); 2];
    for raw in [0, -4 * Q] {
        let r = evaluate_riccati_common_clock_v1(
            &c,
            &service(
                /*duration*/ 9,
                vec![atom(u64::MAX, raw, /*cost*/ 0, /*clock*/ 9)],
            ),
        )
        .expect("largest coefficient and mass");
        assert_eq!(r.mass, 64);
        assert_eq!(r.exponent_numerator_q38, (54 * Q) as u64);
        assert_eq!((r.value.lower.raw(), r.value.upper.raw()), (raw, raw));
        assert!(u128::from(r.exp_upper_q48) < 5 * S / 2);
    }
}

#[test]
fn rational_mobius_uses_signed_outward_endpoints_without_float_rounding() {
    let lo =
        flow_endpoint(2 * S, 2 * Q as u128, /*mass*/ 1, MagnitudeRounding::Up).expect("F2 lower");
    let hi = flow_endpoint(
        2 * S,
        2 * Q as u128,
        /*mass*/ 1,
        MagnitudeRounding::Down,
    )
    .expect("F2 upper");
    assert!(i128::from(lo.raw()) * 3 <= -8 * i128::from(Q));
    assert!(i128::from(hi.raw()) * 3 >= -8 * i128::from(Q));
    assert_eq!(hi.raw() - lo.raw(), 1);
}

#[test]
fn child_intervals_transport_both_endpoints_and_remain_uncertain() {
    let c = context(/*mask*/ 1);
    let mut child = atom(/*mask*/ 1, -3 * Q, /*cost*/ 0, /*clock*/ 3);
    child.value.upper = q(-Q);
    let r = evaluate_riccati_common_clock_v1(&c, &service(/*duration*/ 3, vec![child]))
        .expect("interval");
    let lo = evaluate_riccati_common_clock_v1(
        &c,
        &service(
            /*duration*/ 3,
            vec![atom(
                /*mask*/ 1,
                -3 * Q,
                /*cost*/ 0,
                /*clock*/ 3,
            )],
        ),
    )
    .expect("lower point");
    let hi = evaluate_riccati_common_clock_v1(
        &c,
        &service(
            /*duration*/ 3,
            vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 3)],
        ),
    )
    .expect("upper point");
    assert_eq!(r.value.lower, lo.value.lower);
    assert_eq!(r.value.upper, hi.value.upper);
    assert!(r.value.lower < r.value.upper);
}

#[test]
fn invalid_partitions_evidence_and_domains_reject() {
    let c = context(/*mask*/ 3);
    assert_eq!(
        evaluate_riccati_common_clock_v1(
            &c,
            &service(
                /*duration*/ 0,
                vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 0)]
            )
        ),
        Err(RiccatiErrorV1::Partition)
    );
    assert_eq!(
        evaluate_riccati_common_clock_v1(
            &c,
            &service(
                /*duration*/ 0,
                vec![
                    atom(/*mask*/ 3, -Q, /*cost*/ 0, /*clock*/ 0),
                    atom(/*mask*/ 1, -2 * Q, /*cost*/ 0, /*clock*/ 0)
                ]
            )
        ),
        Err(RiccatiErrorV1::Partition)
    );
    let mut duplicated = atom(/*mask*/ 2, -2 * Q, /*cost*/ 0, /*clock*/ 0);
    duplicated.evidence_digest = atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 0).evidence_digest;
    assert_eq!(
        evaluate_riccati_common_clock_v1(
            &c,
            &service(
                /*duration*/ 0,
                vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 0), duplicated]
            )
        ),
        Err(RiccatiErrorV1::DuplicateEvidence)
    );
    let s = service(
        /*duration*/ 0,
        vec![atom(/*mask*/ 3, -Q, /*cost*/ 0, /*clock*/ 0)],
    );
    let mut invalid = c.clone();
    invalid.preference_axes_q32[0] = q(Q + 1);
    assert_eq!(
        evaluate_riccati_common_clock_v1(&invalid, &s),
        Err(RiccatiErrorV1::PreferenceDomain)
    );
    invalid = c.clone();
    invalid.accumulated_cost_q32 = q(/*raw*/ -1);
    assert_eq!(
        evaluate_riccati_common_clock_v1(&invalid, &s),
        Err(RiccatiErrorV1::Cost)
    );
    assert_eq!(
        evaluate_riccati_common_clock_v1(
            &c,
            &service(
                /*duration*/ 10,
                vec![atom(
                    /*mask*/ 3, -Q, /*cost*/ 0, /*clock*/ 10
                )]
            )
        ),
        Err(RiccatiErrorV1::Clock)
    );
    assert_eq!(
        riccati_terminal_assessment_v1(q(-4 * Q), q(/*raw*/ 1)),
        Err(RiccatiErrorV1::ValueDomain)
    );
}

#[test]
fn each_context_and_fee_location_is_bound_in_the_receipt_digest() {
    let c = context(/*mask*/ 1);
    let s = service(
        /*duration*/ 0,
        vec![atom(/*mask*/ 1, -Q, /*cost*/ 0, /*clock*/ 0)],
    );
    let baseline = evaluate_riccati_common_clock_v1(&c, &s).expect("base");
    let mut changed = c;
    changed.units_digest = id("different units");
    let other = evaluate_riccati_common_clock_v1(&changed, &s).expect("different declared units");
    assert_eq!(baseline.value, other.value);
    assert_ne!(baseline.evidence_digest, other.evidence_digest);
    assert_eq!(
        baseline.profile_digest,
        riccati_common_clock_profile_digest_v1()
    );
}

// Expected integers are copied from the independent retained qualification:
// blob 898abbfd779af5b4d34a38006689528d0cb3c239,
// FIXED_EXPECTED_VECTORS SHA256 cad2f771f0ff33dbe941ede2379b4bc660ce3535a331e1ff06ece214872ad2ca.
// This Rust test does not execute the original JS or its Q96 reference.
const RETAINED_EXP: [([i64; 2], u8, u64, [u64; 2]); 8] = [
    ([0, 0], 0, 0, [281474976710656, 281474976710656]), // zero_duration
    (
        [-4294967296, -4294967296],
        1,
        25769803776,
        [309139784289802, 309139784289839],
    ), // max_a_one_unit
    (
        [-4294967296, -4294967296],
        9,
        231928233984,
        [654448928477150, 654448928477187],
    ), // max_argument
    (
        [4294967296, 4294967296],
        9,
        77309411328,
        [372893759109837, 372893759109874],
    ), // min_a_nine_units
    (
        [4294967296, -4294967296],
        1,
        17179869184,
        [299628553032524, 299628553032563],
    ), // cancelled_P_one_unit
    ([0, 0], 9, 154618822656, [494003968693824, 494003968693861]), // zero_P_nine_units
    (
        [4294967296, 4294967295],
        9,
        77309411337,
        [372893759122045, 372893759122086],
    ), // one_tick_from_min_a
    (
        [-4294967296, -4294967295],
        9,
        231928233975,
        [654448928455721, 654448928455763],
    ), // one_tick_from_max_a
];
const RETAINED_CHILDREN: [&[(u32, i64, i64)]; 6] = [
    &[(1, -17179869184, -17179869184)], // minus_four_endpoint
    &[(1, /*cost*/ 0, /*clock*/ 0)],    // zero_endpoint
    &[(1, -8589934592, -8589934592)],   // minus_two_midpoint
    &[(63, -1, -1), (1, -2, -2)],       // mass64_subtick_near_zero
    &[
        (63, -17179869184, -17179869184),
        (1, -17179869183, -17179869183),
    ], // mass64_subtick_near_minus_four
    &[
        (32, -12884901888, -12884901887),
        (32, -4294967297, -4294967296),
    ], // mass64_interval_one_mean_tick
];
const RETAINED_FLOW: [[[i64; 2]; 6]; 8] = [
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-8589934592, -8589934592],
        [-2, -1],
        [-17179869184, -17179869183],
        [-8589934593, -8589934591],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-8992293123, -8992293122],
        [-2, -1],
        [-17179869184, -17179869183],
        [-8992293124, -8992293122],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-12013099481, -12013099480],
        [-3, -2],
        [-17179869184, -17179869183],
        [-12013099481, -12013099479],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-9789994006, -9789994005],
        [-2, -1],
        [-17179869184, -17179869183],
        [-9789994006, -9789994004],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-8858282701, -8858282700],
        [-2, -1],
        [-17179869184, -17179869183],
        [-8858282702, -8858282700],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-10944105716, -10944105715],
        [-2, -1],
        [-17179869184, -17179869183],
        [-10944105716, -10944105714],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-9789994006, -9789994005],
        [-2, -1],
        [-17179869184, -17179869183],
        [-9789994007, -9789994005],
    ],
    [
        [-17179869184, -17179869184],
        [0, 0],
        [-12013099481, -12013099480],
        [-3, -2],
        [-17179869184, -17179869183],
        [-12013099481, -12013099479],
    ],
];

#[test]
fn independent_retained_eight_exponentials_and_forty_eight_laws_match_exactly() {
    for (profile, (preferences, duration, expected_u, expected_e)) in
        RETAINED_EXP.iter().enumerate()
    {
        for (case, rows) in RETAINED_CHILDREN.iter().enumerate() {
            let mut offset = 0_u32;
            let children = rows
                .iter()
                .map(|(count, lo, hi)| {
                    let mask = if *count == 64 {
                        u64::MAX
                    } else {
                        ((1_u64 << *count) - 1) << offset
                    };
                    offset += *count;
                    let mut child = atom(mask, *lo, /*cost*/ 0, *duration);
                    child.value.upper = q(*hi);
                    child
                })
                .collect();
            let mask = if offset == 64 {
                u64::MAX
            } else {
                (1_u64 << offset) - 1
            };
            let mut input = context(mask);
            input.preference_axes_q32 = preferences.map(q);
            let returned = evaluate_riccati_common_clock_v1(&input, &service(*duration, children))
                .expect("independent fixed vector");
            assert_eq!(returned.mass, offset, "profile {profile}, case {case}");
            assert_eq!(returned.exponent_numerator_q38, *expected_u);
            assert_eq!(
                [returned.exp_lower_q48, returned.exp_upper_q48],
                *expected_e
            );
            assert_eq!(
                [returned.value.lower.raw(), returned.value.upper.raw()],
                RETAINED_FLOW[profile][case],
                "profile {profile}, case {case}"
            );
            assert_eq!(
                returned.mean_lower_q32_numerator,
                rows.iter()
                    .map(|(count, lo, _)| i128::from(*count) * i128::from(*lo))
                    .sum::<i128>()
            );
            assert_eq!(
                returned.mean_upper_q32_numerator,
                rows.iter()
                    .map(|(count, _, hi)| i128::from(*count) * i128::from(*hi))
                    .sum::<i128>()
            );
        }
    }
}
