//! Three new public controls only. No predecessor four-test module is included.
use crate::checked_ratio::quote;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use crate::coupled::certify_coupled;
use crate::coupled::CoupledCertificate;
use crate::coupled::DifferenceRow;
use crate::coupled::Interval;
use crate::coupled::PhysicalSharedActionPremises;
use crate::coupled::Progress;
use crate::guard::Decision;
use crate::guard::RowEnvelope;
use crate::input::PolicyInput;
use crate::input::Premises;
use crate::input::SavedValues;
use crate::input::SharedDag;
use std::cell::Cell;
use std::cmp::Ordering;

fn r(n: i128, d: i128) -> R {
    R::new(n, d).expect("fixed public rational")
}
fn obj(fields: &[(&str, String)]) -> String {
    format!(
        "{{{}}}",
        fields
            .iter()
            .map(|(k, v)| format!("{}:{}", quote(k), v))
            .collect::<Vec<_>>()
            .join(",")
    )
}
fn array(values: &[String]) -> String {
    format!("[{}]", values.join(","))
}
fn maybe(x: Option<R>) -> String {
    x.map(|x| x.json()).unwrap_or_else(|| "null".to_owned())
}
fn iv(x: Interval) -> String {
    obj(&[("lower", x.lower.json()), ("upper", x.upper.json())])
}
fn row(x: &DifferenceRow) -> String {
    obj(&[
        ("index", x.index.to_string()),
        ("same_declared_action", x.same_declared_action.to_string()),
        ("stored_difference", x.stored_difference.json()),
        ("original", iv(x.original)),
        (
            "propagated",
            x.propagated.map(iv).unwrap_or_else(|| "null".to_owned()),
        ),
        ("refined", iv(x.refined)),
    ])
}
fn old_rows(rows: &[RowEnvelope]) -> String {
    array(
        &rows
            .iter()
            .map(|x| {
                obj(&[
                    ("index", x.index.to_string()),
                    ("residual", x.residual.json()),
                    ("local_bound", x.local_bound.json()),
                    ("total_error", x.total_error.json()),
                ])
            })
            .collect::<Vec<_>>(),
    )
}
fn progress_json(p: &Progress) -> String {
    let w = p.work();
    let work = obj(&[
        (
            "original_guard_calls_attempted",
            w.original_guard_calls_attempted.to_string(),
        ),
        (
            "additional_passes_attempted",
            w.additional_passes_attempted.to_string(),
        ),
        (
            "saved_exact_values_read",
            w.saved_exact_values_read.to_string(),
        ),
        (
            "saved_binary64_import_attempts",
            w.saved_binary64_import_attempts.to_string(),
        ),
        ("rows_attempted", w.rows_attempted.to_string()),
        ("differences_attempted", w.differences_attempted.to_string()),
        (
            "original_lowers_attempted",
            w.original_lowers_attempted.to_string(),
        ),
        (
            "original_uppers_attempted",
            w.original_uppers_attempted.to_string(),
        ),
        ("shared_rows_attempted", w.shared_rows_attempted.to_string()),
        (
            "different_action_rows_retained",
            w.different_action_rows_retained.to_string(),
        ),
        (
            "common_transition_entries_attempted",
            w.common_transition_entries_attempted.to_string(),
        ),
        (
            "lower_products_attempted",
            w.lower_products_attempted.to_string(),
        ),
        (
            "upper_products_attempted",
            w.upper_products_attempted.to_string(),
        ),
        (
            "lower_uses_upper_endpoint",
            w.lower_uses_upper_endpoint.to_string(),
        ),
        (
            "upper_uses_lower_endpoint",
            w.upper_uses_lower_endpoint.to_string(),
        ),
        (
            "intersections_attempted",
            w.intersections_attempted.to_string(),
        ),
        ("completed_rows", w.completed_rows.to_string()),
    ]);
    let partial = match p.partial_row() {
        None => "null".to_owned(),
        Some(x) => obj(&[
            ("index", x.index.to_string()),
            ("same_declared_action", x.same_declared_action.to_string()),
            ("stored_difference", maybe(x.stored_difference)),
            ("original_lower", maybe(x.original_lower)),
            ("original_upper", maybe(x.original_upper)),
            (
                "attempted_successor",
                x.attempted_successor
                    .map(|x| x.to_string())
                    .unwrap_or_else(|| "null".to_owned()),
            ),
            ("observed_sums", iv(x.observed_sums)),
        ]),
    };
    obj(&[
        ("stage", quote(p.stage())),
        ("original_completed", p.original_completed().to_string()),
        (
            "original_progress_stage",
            quote(p.original_progress().stage),
        ),
        (
            "old_root_lower",
            p.original_certificate()
                .map(|x| x.lower_bound.json())
                .unwrap_or_else(|| "null".to_owned()),
        ),
        (
            "original_candidate_rows",
            old_rows(&p.original_progress().candidate_rows),
        ),
        (
            "original_KEEP_rows",
            old_rows(&p.original_progress().keep_rows),
        ),
        (
            "current_row_index",
            p.current_row_index()
                .map(|x| x.to_string())
                .unwrap_or_else(|| "null".to_owned()),
        ),
        ("partial_row", partial),
        (
            "completed_rows",
            array(&p.completed_rows().iter().map(row).collect::<Vec<_>>()),
        ),
        ("work", work),
        (
            "returned_coupled_certificate",
            p.returned_coupled_certificate().to_string(),
        ),
    ])
}
fn prefix(label: &str, p: &Progress, error: Option<&str>) {
    eprintln!(
        "HEPTA_COUPLED_PREFIX {}",
        obj(&[
            ("case", quote(label)),
            (
                "error",
                error.map(quote).unwrap_or_else(|| "null".to_owned())
            ),
            ("progress", progress_json(p))
        ])
    );
}
fn pass(name: &str, mut fields: Vec<(&str, String)>) {
    fields.insert(0, ("status", quote("PASS")));
    fields.insert(0, ("name", quote(name)));
    eprintln!("HEPTA_COUPLED_CONTROL {}", obj(&fields));
}
fn dag() -> SharedDag {
    SharedDag {
        state_ids: vec![10, 11],
        initial_index: 0,
        legal_actions: vec![vec![0, 1], vec![0, 1]],
        support: vec![vec![false, true], vec![false, false]],
        model_set_id: "fixed-public-common-physical-model-set".to_owned(),
        premises: Premises {
            nonempty_joint_model_set: true,
            complete_state_and_support_coverage: true,
            joint_bounds_cover_declared_model_set: true,
            reward_covers_probability_fee_joint_variation: true,
            legal_actions_and_tie_rule_fixed_over_set: true,
        },
    }
}
fn physical() -> PhysicalSharedActionPremises {
    PhysicalSharedActionPremises {
        common_state_action_reward_including_fees: true,
        common_state_action_transition_row: true,
        common_physical_successor_coordinates: true,
    }
}
fn policy(
    actions: [u16; 2],
    reward: [R; 2],
    error: [R; 2],
    saved: SavedValues,
    ph: R,
    pe: R,
    pu: R,
) -> PolicyInput {
    let mut hat = vec![vec![R::ZERO; 2]; 2];
    let mut err = hat.clone();
    let mut upper = hat.clone();
    hat[0][1] = ph;
    err[0][1] = pe;
    upper[0][1] = pu;
    PolicyInput {
        model_set_id: "fixed-public-common-physical-model-set".to_owned(),
        actions: actions.to_vec(),
        fixed_over_set_actions: Some(actions.to_vec()),
        reward_hat: reward.to_vec(),
        reward_error: error.to_vec(),
        transition_hat: hat,
        transition_error: err,
        transition_upper: upper,
        saved,
    }
}
fn exact(x: [R; 2]) -> SavedValues {
    SavedValues::ExactRationals(x.to_vec())
}
fn strict_fixture() -> (SharedDag, PolicyInput, PolicyInput) {
    let e = policy(
        [0, 1],
        [R::ZERO, R::ONE],
        [R::ONE, R::ZERO],
        SavedValues::Binary64Words(vec![0x3fe0000000000000, 0x3ff0000000000000]),
        r(1, 2),
        r(1, 10),
        r(3, 5),
    );
    let k = policy(
        [0, 0],
        [R::ZERO, R::ZERO],
        [R::ONE, R::ZERO],
        exact([R::ZERO, R::ZERO]),
        r(1, 2),
        r(1, 10),
        r(3, 5),
    );
    (dag(), e, k)
}
fn open_budget(_: &'static str) -> Check<()> {
    Ok(())
}
fn complete(
    d: &SharedDag,
    e: &PolicyInput,
    k: &PolicyInput,
    label: &str,
) -> (CoupledCertificate, Progress) {
    let mut p = Progress::default();
    let result = certify_coupled(d, e, k, &physical(), &open_budget, &mut p);
    prefix(label, &p, result.as_ref().err().map(String::as_str));
    (result.expect("new public coupled call must return"), p)
}

#[test]
fn strict_shared_reward_cancellation_against_independent_corners() {
    let (d, e, k) = strict_fixture();
    let (c, p) = complete(&d, &e, &k, "strict_cancellation");
    assert_eq!(
        c.original
            .candidate
            .rows
            .iter()
            .map(|x| x.index)
            .collect::<Vec<_>>(),
        vec![0_usize, 1]
    );
    assert_eq!(
        c.original
            .keep
            .rows
            .iter()
            .map(|x| x.index)
            .collect::<Vec<_>>(),
        vec![0_usize, 1]
    );
    assert_eq!(c.original.lower_bound, r(-8, 5));
    assert_eq!(c.lower_bound, r(2, 5));
    assert_eq!(c.upper_bound, r(3, 5));
    assert_eq!(c.decision, Decision::StrictlyPositive);
    assert!(p.original_completed() && p.returned_coupled_certificate());
    assert_eq!(p.work().saved_binary64_import_attempts, 2);
    assert_eq!(p.work().saved_exact_values_read, 2);
    assert!(
        !c.physical_shared_action_semantics_verified
            && !c.external_model_premises_verified
            && !c.production_authorization
    );

    // Independent physical values: r+p*terminal. This loop does not consume
    // saved v, error envelopes, propagated intervals, or the guard recurrence.
    let mut corners = Vec::new();
    let mut minimum: Option<R> = None;
    let mut maximum: Option<R> = None;
    for reward in [R::NEG_ONE, R::ONE] {
        for probability in [r(2, 5), r(3, 5)] {
            let ve = reward.add(probability.mul(R::ONE).unwrap()).unwrap();
            let vk = reward.add(probability.mul(R::ZERO).unwrap()).unwrap();
            let gain = ve.sub(vk).unwrap();
            minimum = Some(match minimum {
                None => gain,
                Some(old) => {
                    if gain.cmp(old).unwrap() == Ordering::Less {
                        gain
                    } else {
                        old
                    }
                }
            });
            maximum = Some(match maximum {
                None => gain,
                Some(old) => {
                    if gain.cmp(old).unwrap() == Ordering::Greater {
                        gain
                    } else {
                        old
                    }
                }
            });
            corners.push(obj(&[
                ("reward", reward.json()),
                ("p", probability.json()),
                ("candidate_value", ve.json()),
                ("KEEP_value", vk.json()),
                ("gain", gain.json()),
            ]));
        }
    }
    assert_eq!(minimum, Some(r(2, 5)));
    assert_eq!(maximum, Some(r(3, 5)));
    pass(
        "strict_shared_reward_cancellation_against_independent_corners",
        vec![
            ("coupled_api_attempts", "1".to_owned()),
            (
                "original_guard_calls",
                p.work().original_guard_calls_attempted.to_string(),
            ),
            (
                "original_envelopes_forward_topology_checked",
                "true".to_owned(),
            ),
            ("old_lower", c.original.lower_bound.json()),
            ("new_lower", c.lower_bound.json()),
            ("new_upper", c.upper_bound.json()),
            ("independent_policy_values", "8".to_owned()),
            ("independent_corner_gains", "4".to_owned()),
            ("corners", array(&corners)),
        ],
    );
}

#[test]
fn negative_cross_zero_and_different_action_boundaries() {
    let d = dag();
    let ne = policy(
        [0, 1],
        [R::ZERO, r(-3, 2)],
        [R::ZERO, r(1, 2)],
        exact([r(-3, 2), r(-3, 2)]),
        R::ONE,
        r(1, 2),
        r(3, 2),
    );
    let nk = policy(
        [0, 0],
        [R::ZERO, R::ZERO],
        [R::ZERO, R::ZERO],
        exact([R::ZERO, R::ZERO]),
        R::ONE,
        r(1, 2),
        r(3, 2),
    );
    let (negative, np) = complete(&d, &ne, &nk, "strictly_negative_child");
    assert_eq!(
        negative.rows[1].refined,
        Interval {
            lower: r(-2, 1),
            upper: R::NEG_ONE
        }
    );
    assert_eq!(negative.lower_bound, r(-3, 1));
    assert_eq!(negative.upper_bound, r(-1, 2));
    assert_eq!(np.work().lower_uses_upper_endpoint, 1);
    assert_eq!(np.work().upper_uses_lower_endpoint, 1);
    assert_eq!(negative.decision, Decision::Inconclusive);

    let ce = policy(
        [0, 1],
        [R::ZERO, R::ZERO],
        [R::ZERO, R::ONE],
        exact([R::ZERO, R::ZERO]),
        R::ONE,
        R::ONE,
        r(2, 1),
    );
    let ck = policy(
        [0, 0],
        [R::ZERO, R::ZERO],
        [R::ZERO, R::ZERO],
        exact([R::ZERO, R::ZERO]),
        R::ONE,
        R::ONE,
        r(2, 1),
    );
    let (cross, cp) = complete(&d, &ce, &ck, "child_crosses_zero");
    assert_eq!(
        cross.rows[1].refined,
        Interval {
            lower: R::NEG_ONE,
            upper: R::ONE
        }
    );
    assert_eq!(cross.lower_bound, r(-2, 1));
    assert_eq!(cross.upper_bound, r(2, 1));
    assert_eq!(cp.work().lower_uses_upper_endpoint, 1);
    assert_eq!(cp.work().upper_uses_lower_endpoint, 0);

    // Different root actions have equal nominal p but can differ in a single
    // common physical model. The true corner pE=0,pK=1 has gain -1.
    let de = policy(
        [1, 0],
        [R::ZERO, R::ONE],
        [R::ZERO, R::ZERO],
        exact([r(1, 2), R::ONE]),
        r(1, 2),
        r(1, 2),
        R::ONE,
    );
    let dk = policy(
        [0, 0],
        [R::ZERO, R::ONE],
        [R::ZERO, R::ZERO],
        exact([r(1, 2), R::ONE]),
        r(1, 2),
        r(1, 2),
        R::ONE,
    );
    let (different, dp) = complete(&d, &de, &dk, "different_action_no_false_cancellation");
    assert_eq!(
        different.rows[1].refined,
        Interval {
            lower: R::ZERO,
            upper: R::ZERO
        }
    );
    assert_eq!(different.lower_bound, R::NEG_ONE);
    assert_eq!(different.upper_bound, R::ONE);
    assert!(different.rows[0].propagated.is_none());
    assert_eq!(different.rows[0].refined, different.rows[0].original);
    assert_eq!(different.decision, Decision::Inconclusive);
    let ve = R::ZERO.add(R::ZERO.mul(R::ONE).unwrap()).unwrap();
    let vk = R::ZERO.add(R::ONE.mul(R::ONE).unwrap()).unwrap();
    let physical_gain = ve.sub(vk).unwrap();
    assert_eq!(physical_gain, R::NEG_ONE);

    let (sd, se, sk) = strict_fixture();
    let mut missing = physical();
    missing.common_state_action_transition_row = false;
    let mut mp = Progress::default();
    let error = certify_coupled(&sd, &se, &sk, &missing, &open_budget, &mut mp)
        .expect_err("matching IDs do not authenticate physical semantics");
    prefix("missing_physical_shared_transition", &mp, Some(&error));
    assert!(error.contains("MISSING_PHYSICAL_SHARED_TRANSITION_DECLARATION"));
    assert!(mp.original_completed());
    assert!(!mp.returned_coupled_certificate());
    assert_eq!(mp.completed_rows().len(), 0);
    assert_eq!(mp.work().additional_passes_attempted, 0);
    pass(
        "negative_cross_zero_and_different_action_boundaries",
        vec![
            ("coupled_api_attempts", "4".to_owned()),
            (
                "original_guard_calls",
                (np.work().original_guard_calls_attempted
                    + cp.work().original_guard_calls_attempted
                    + dp.work().original_guard_calls_attempted
                    + mp.work().original_guard_calls_attempted)
                    .to_string(),
            ),
            (
                "negative_child_root",
                iv(Interval {
                    lower: negative.lower_bound,
                    upper: negative.upper_bound,
                }),
            ),
            (
                "cross_zero_child_root",
                iv(Interval {
                    lower: cross.lower_bound,
                    upper: cross.upper_bound,
                }),
            ),
            (
                "different_action_root",
                iv(Interval {
                    lower: different.lower_bound,
                    upper: different.upper_bound,
                }),
            ),
            ("different_action_actual_corner_gain", physical_gain.json()),
            ("missing_physical_declaration_error", quote(&error)),
            ("Pbar_greater_than_one_preserved", "true".to_owned()),
        ],
    );
}

#[test]
fn new_pass_budget_upper_overflow_and_return_prefixes() {
    let (d, e, k) = strict_fixture();
    let rows = Cell::new(0usize);
    let stop = |stage: &'static str| -> Check<()> {
        if stage == "COUPLED_ROW" {
            rows.set(rows.get() + 1);
            if rows.get() == 2 {
                return Err("CONTROL_NEW_PASS_BUDGET_STOP".to_owned());
            }
        }
        Ok(())
    };
    let mut bp = Progress::default();
    let budget_error =
        certify_coupled(&d, &e, &k, &physical(), &stop, &mut bp).expect_err("new pass budget stop");
    prefix("budget_after_first_new_row", &bp, Some(&budget_error));
    assert_eq!(budget_error, "CONTROL_NEW_PASS_BUDGET_STOP");
    assert!(bp.original_completed() && bp.original_progress().returned_certificate);
    assert_eq!(bp.completed_rows().len(), 1);
    assert_eq!(bp.completed_rows()[0].index, 1);
    assert_eq!(bp.current_row_index(), Some(0));
    assert!(!bp.returned_coupled_certificate());
    let before_work = bp.work().clone();
    let replay_error = certify_coupled(&d, &e, &k, &physical(), &open_budget, &mut bp)
        .expect_err("used progress must not hide the prior failure");
    prefix("used_progress_refusal", &bp, Some(&replay_error));
    assert_eq!(replay_error, "COUPLED_PROGRESS_MUST_BE_FRESH");
    assert_eq!(bp.work(), &before_work);
    assert_eq!(bp.completed_rows().len(), 1);

    // Old guard can return lower=0: eta=-2^126, e=2^126, g=2^126.
    // Reward intervals are exactly zero and cause no old admission overflow.
    // The new root upper g+e overflows only after child state 1 was retained.
    let huge = r(1_i128 << 126, 1);
    let oe = policy(
        [1, 1],
        [R::ZERO, R::ZERO],
        [R::ZERO, R::ZERO],
        exact([huge, R::ZERO]),
        R::ZERO,
        R::ZERO,
        R::ZERO,
    );
    let ok = policy(
        [0, 0],
        [R::ZERO, R::ZERO],
        [R::ZERO, R::ZERO],
        exact([R::ZERO, R::ZERO]),
        R::ZERO,
        R::ZERO,
        R::ZERO,
    );
    let mut op = Progress::default();
    let overflow_error = certify_coupled(&dag(), &oe, &ok, &physical(), &open_budget, &mut op)
        .expect_err("checked new upper must refuse, not wrap");
    prefix(
        "new_upper_overflow_after_first_new_row",
        &op,
        Some(&overflow_error),
    );
    assert!(overflow_error.contains("checked i128 arithmetic overflow"));
    assert!(op.original_completed() && op.original_progress().returned_certificate);
    assert_eq!(op.original_certificate().unwrap().lower_bound, R::ZERO);
    assert_eq!(op.completed_rows().len(), 1);
    assert_eq!(op.completed_rows()[0].index, 1);
    assert_eq!(op.stage(), "BASE_UPPER");
    let partial = op.partial_row().unwrap();
    assert_eq!(partial.stored_difference, Some(huge));
    assert_eq!(partial.original_lower, Some(R::ZERO));
    assert_eq!(partial.original_upper, None);
    assert!(!op.returned_coupled_certificate());

    let late = |stage: &'static str| -> Check<()> {
        if stage == "COUPLED_RETURN" {
            Err("CONTROL_FINAL_RETURN_BUDGET_STOP".to_owned())
        } else {
            Ok(())
        }
    };
    let mut fp = Progress::default();
    let final_error = certify_coupled(&d, &e, &k, &physical(), &late, &mut fp)
        .expect_err("all rows are not a returned certificate");
    prefix("final_return_budget_stop", &fp, Some(&final_error));
    assert!(fp.original_completed());
    assert_eq!(fp.completed_rows().len(), 2);
    assert_eq!(fp.stage(), "COUPLED_RETURN");
    assert!(!fp.returned_coupled_certificate());
    pass(
        "new_pass_budget_upper_overflow_and_return_prefixes",
        vec![
            ("coupled_api_attempts", "4".to_owned()),
            (
                "original_guard_calls",
                (bp.work().original_guard_calls_attempted
                    + op.work().original_guard_calls_attempted
                    + fp.work().original_guard_calls_attempted)
                    .to_string(),
            ),
            ("first_row_budget_error", quote(&budget_error)),
            ("reused_progress_error", quote(&replay_error)),
            ("upper_overflow_error", quote(&overflow_error)),
            (
                "old_overflow_case_lower",
                op.original_certificate().unwrap().lower_bound.json(),
            ),
            ("new_upper_attempt_value_g", huge.json()),
            ("final_budget_error", quote(&final_error)),
            ("all_old_certificates_completed", "true".to_owned()),
            ("new_failed_certificates_returned", "0".to_owned()),
        ],
    );
}
