use crate::checked_ratio::require;
use crate::checked_ratio::vector_json;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use crate::guard::certify;
use crate::guard::Certificate;
use crate::guard::Decision;
use crate::guard::Progress;
use crate::input::from_binary64_bits;
use crate::input::PolicyInput;
use crate::input::Premises;
use crate::input::SavedValues;
use crate::input::SharedDag;
use std::cell::Cell;
use std::cmp::Ordering;

fn r(n: i128, d: i128) -> R {
    R::new(n, d).expect("small public literal")
}
fn budget() -> Check<()> {
    Ok(())
}
fn absolute(x: R) -> Check<R> {
    if x.nonnegative() {
        Ok(x)
    } else {
        x.neg()
    }
}
fn premises() -> Premises {
    Premises {
        nonempty_joint_model_set: true,
        complete_state_and_support_coverage: true,
        joint_bounds_cover_declared_model_set: true,
        reward_covers_probability_fee_joint_variation: true,
        legal_actions_and_tie_rule_fixed_over_set: true,
    }
}
fn two_node_fixture() -> (SharedDag, PolicyInput, PolicyInput) {
    let id = "PUBLIC_PRODUCT_BOX_WITH_WEIGHTED_FEE_V1".to_owned();
    let dag = SharedDag {
        state_ids: vec![100, 101],
        initial_index: 0,
        legal_actions: vec![vec![10, 11], vec![20, 21]],
        support: vec![vec![false, true], vec![false, false]],
        model_set_id: id.clone(),
        premises: premises(),
    };
    let keep = PolicyInput {
        model_set_id: id,
        actions: vec![10, 20],
        fixed_over_set_actions: Some(vec![10, 20]),
        reward_hat: vec![r(1, 5), R::ONE],
        transition_hat: vec![vec![R::ZERO, r(1, 2)], vec![R::ZERO, R::ZERO]],
        reward_error: vec![r(1, 20), r(1, 10)],
        transition_error: vec![vec![R::ZERO, r(1, 10)], vec![R::ZERO, R::ZERO]],
        transition_upper: vec![vec![R::ZERO, r(3, 5)], vec![R::ZERO, R::ZERO]],
        saved: SavedValues::ExactRationals(vec![r(3, 5), R::ONE]),
    };
    let mut candidate = keep.clone();
    candidate.actions = vec![11, 21];
    candidate.fixed_over_set_actions = Some(vec![11, 21]);
    candidate.reward_hat[0] = R::ONE;
    candidate.saved = SavedValues::ExactRationals(vec![r(7, 5), R::ONE]);
    (dag, candidate, keep)
}
fn one_node_fixture() -> (SharedDag, PolicyInput, PolicyInput) {
    let id = "PUBLIC_ONE_NODE_TWO_ACTIONS_V1".to_owned();
    let dag = SharedDag {
        state_ids: vec![7],
        initial_index: 0,
        legal_actions: vec![vec![0, 1]],
        support: vec![vec![false]],
        model_set_id: id.clone(),
        premises: premises(),
    };
    let keep = PolicyInput {
        model_set_id: id,
        actions: vec![0],
        fixed_over_set_actions: Some(vec![0]),
        reward_hat: vec![R::ZERO],
        transition_hat: vec![vec![R::ZERO]],
        reward_error: vec![R::ZERO],
        transition_error: vec![vec![R::ZERO]],
        transition_upper: vec![vec![R::ZERO]],
        saved: SavedValues::Binary64Words(vec![0]),
    };
    let mut candidate = keep.clone();
    candidate.actions = vec![1];
    candidate.fixed_over_set_actions = Some(vec![1]);
    (dag, candidate, keep)
}
fn evaluate(d: &SharedDag, c: &PolicyInput, k: &PolicyInput) -> Check<(Certificate, Progress)> {
    let mut progress = Progress::default();
    let result = certify(d, c, k, &budget, &mut progress)?;
    Ok((result, progress))
}

#[test]
fn nonzero_errors_residual_and_weighted_fee_corner_oracle() -> Check<()> {
    let (dag, candidate, keep) = two_node_fixture();
    let (cert, progress) = evaluate(&dag, &candidate, &keep)?;
    for bound in [&cert.candidate, &cert.keep] {
        assert_eq!(bound.rows[0].residual, r(1, 10));
        assert_eq!(bound.rows[1].residual, R::ZERO);
        assert_eq!(bound.rows[0].local_bound, r(1, 4));
        assert_eq!(bound.rows[1].total_error, r(1, 10));
        assert_eq!(bound.rows[0].total_error, r(31, 100));
    }
    assert_eq!(cert.stored_difference, r(4, 5));
    assert_eq!(cert.lower_bound, r(9, 50));
    assert_eq!(cert.decision, Decision::StrictlyPositive);
    assert!(!cert.external_model_premises_verified && !cert.production_authorization);
    assert_eq!(progress.work.completed_rows, 4);
    assert!(progress.returned_certificate);

    // Independent direct physical-action oracle:
    // V = base_reward + noise + p*(terminal_reward - fee).
    // This does not call the guard recurrence or use its saved values.
    // p=1/2 +/-1/10, noise=+/-3/100, terminal=1+/-1/10,
    // fee=1/5. Thus rhat=base_reward-(1/2)*fee and
    // |r-rhat| <= 3/100+(1/10)*(1/5)=1/20, including coupling.
    let mut truth = [Vec::<R>::new(), Vec::<R>::new()];
    for (arm, base_reward) in [r(3, 10), r(11, 10)].iter().copied().enumerate() {
        for p in [r(2, 5), r(3, 5)] {
            for noise in [r(-3, 100), r(3, 100)] {
                for terminal in [r(9, 10), r(11, 10)] {
                    let actual_reward = base_reward.add(noise)?.sub(p.mul(r(1, 5))?)?;
                    let nominal_reward = if arm == 0 { r(1, 5) } else { R::ONE };
                    require(
                        absolute(actual_reward.sub(nominal_reward)?)?.cmp(r(1, 20))?
                            != Ordering::Greater,
                        "independent fee-coupled reward interval",
                    )?;
                    let value = base_reward
                        .add(noise)?
                        .add(p.mul(terminal.sub(r(1, 5))?)?)?;
                    let stored = if arm == 0 { r(3, 5) } else { r(7, 5) };
                    require(
                        absolute(value.sub(stored)?)?.cmp(r(31, 100))? != Ordering::Greater,
                        "independent exact policy value outside envelope",
                    )?;
                    truth[arm].push(value);
                }
            }
        }
    }
    assert_eq!(truth[0].len(), 8);
    assert_eq!(truth[1].len(), 8);
    let min0 = *truth[0]
        .iter()
        .min_by(|a, b| (**a).cmp(**b).expect("small oracle comparison"))
        .unwrap();
    let max0 = *truth[0]
        .iter()
        .max_by(|a, b| (**a).cmp(**b).expect("small oracle comparison"))
        .unwrap();
    let min1 = *truth[1]
        .iter()
        .min_by(|a, b| (**a).cmp(**b).expect("small oracle comparison"))
        .unwrap();
    let max1 = *truth[1]
        .iter()
        .max_by(|a, b| (**a).cmp(**b).expect("small oracle comparison"))
        .unwrap();
    assert_eq!(
        (min0, max0, min1, max1),
        (r(11, 20), r(87, 100), r(27, 20), r(167, 100))
    );
    let mut pairs = 0;
    for &ve in &truth[1] {
        for &vk in &truth[0] {
            require(
                ve.sub(vk)?.cmp(cert.lower_bound)? != Ordering::Less,
                "independent paired model corner violates root lower bound",
            )?;
            pairs += 1;
        }
    }
    assert_eq!(pairs, 64);
    // A deliberately loose bound with row sum >1 remains a finite DAG.
    // It must not trigger an invented stochasticity/contraction prerequisite.
    let mut loose_candidate = candidate.clone();
    let mut loose_keep = keep.clone();
    loose_candidate.transition_upper[0][1] = r(3, 2);
    loose_keep.transition_upper[0][1] = r(3, 2);
    let (loose, _) = evaluate(&dag, &loose_candidate, &loose_keep)?;
    assert_eq!(loose.candidate.rows[0].total_error, r(2, 5));
    assert_eq!(loose.keep.rows[0].total_error, r(2, 5));
    assert_eq!(loose.lower_bound, R::ZERO);
    assert_eq!(loose.decision, Decision::NonInferior);
    eprintln!("HEPTA_ROBUST_CONTROL {{\"name\":\"nonzero_errors_residual_and_weighted_fee_corner_oracle\",\"status\":\"PASS\",\"states\":2,\"Pbar01\":{},\"eta0\":{},\"error_root\":{},\"root_lower_bound\":{},\"KEEP_corner_values\":{},\"EDIT_corner_values\":{},\"paired_corners\":64,\"loose_Pbar01\":\"3/2\",\"loose_lower_bound\":\"0\",\"row_stochastic_assumption\":false}}",
        r(3,5).json(),r(1,10).json(),r(31,100).json(),cert.lower_bound.json(),
        vector_json(&truth[0]),vector_json(&truth[1]));
    Ok(())
}

#[test]
fn omitting_saved_value_residual_would_falsely_accept() -> Check<()> {
    let (dag, mut candidate, mut keep) = one_node_fixture();
    keep.reward_error[0] = r(1, 64);
    candidate.reward_hat[0] = r(-1, 8);
    candidate.reward_error[0] = r(1, 64);
    // Exact binary64 +1/8, while the nominal candidate reward is -1/8.
    candidate.saved = SavedValues::Binary64Words(vec![0x3fc0000000000000]);
    let (cert, progress) = evaluate(&dag, &candidate, &keep)?;
    assert_eq!(cert.candidate.rows[0].residual, r(-1, 4));
    assert_eq!(cert.candidate.rows[0].total_error, r(17, 64));
    assert_eq!(cert.keep.rows[0].total_error, r(1, 64));
    assert_eq!(cert.stored_difference, r(1, 8));
    assert_eq!(cert.lower_bound, r(-5, 32));
    assert_eq!(cert.decision, Decision::Inconclusive);
    assert_eq!(progress.work.binary64_import_attempts, 2);
    // This is deliberately the incorrect certificate with eta omitted.
    let unsafe_lower = cert
        .stored_difference
        .sub(candidate.reward_error[0])?
        .sub(keep.reward_error[0])?;
    assert_eq!(unsafe_lower, r(3, 32));
    assert!(unsafe_lower.positive());
    // Direct exact true terminal-action values at all four interval corners.
    let mut deltas = Vec::new();
    for re in [r(-9, 64), r(-7, 64)] {
        for rk in [r(-1, 64), r(1, 64)] {
            let gain = re.sub(rk)?;
            require(
                gain.cmp(R::ZERO)? == Ordering::Less,
                "counterexample must truly regress",
            )?;
            require(
                gain.cmp(cert.lower_bound)? != Ordering::Less,
                "correct envelope corner",
            )?;
            deltas.push(gain);
        }
    }
    eprintln!("HEPTA_ROBUST_CONTROL {{\"name\":\"omitting_saved_value_residual_would_falsely_accept\",\"status\":\"PASS\",\"unsafe_eta_omitted_lower\":{},\"correct_lower\":{},\"true_center_difference\":{},\"all_four_true_differences\":{},\"unsafe_guard_would_accept\":true,\"correct_guard_accepts\":false}}",
        unsafe_lower.json(),cert.lower_bound.json(),r(-1,8).json(),vector_json(&deltas));
    Ok(())
}

fn refused(dag: &SharedDag, candidate: &PolicyInput, keep: &PolicyInput, reason: &str) {
    let mut p = Progress::default();
    let error = certify(dag, candidate, keep, &budget, &mut p).expect_err("required input refusal");
    assert!(
        error.contains(reason),
        "expected {} but got {}",
        reason,
        error
    );
    assert!(!p.returned_certificate);
}
#[test]
fn action_support_scope_and_failure_prefix_refusals() -> Check<()> {
    let (dag, candidate, keep) = two_node_fixture();
    let mut c = candidate.clone();
    c.actions[0] = 99;
    c.fixed_over_set_actions = Some(c.actions.clone());
    refused(&dag, &c, &keep, "ILLEGAL_POLICY_ACTION");
    let mut c = candidate.clone();
    c.fixed_over_set_actions = None;
    refused(&dag, &c, &keep, "POLICY_STABILITY_UNPROVED");
    let mut c = candidate.clone();
    c.fixed_over_set_actions = Some(keep.actions.clone());
    refused(&dag, &c, &keep, "STABLE_ACTION_MISMATCH");
    let mut c = candidate.clone();
    c.model_set_id = "DIFFERENT_SET".to_owned();
    refused(&dag, &c, &keep, "DIFFERENT_MODEL_SET");
    let mut d = dag.clone();
    d.support[1][0] = true;
    refused(&d, &candidate, &keep, "NON_DAG_DECLARED_SUPPORT");
    let mut c = candidate.clone();
    c.transition_upper[0][0] = r(1, 10);
    refused(&dag, &c, &keep, "UNCOVERED_TRANSITION_ENTRY");
    let mut c = candidate.clone();
    c.transition_upper[0][1] = r(1, 4);
    refused(&dag, &c, &keep, "EMPTY_TRANSITION_INTERVAL");
    let mut d = dag.clone();
    d.premises.reward_covers_probability_fee_joint_variation = false;
    refused(&d, &candidate, &keep, "MISSING_JOINT_FEE_DECLARATION");
    let mut d = dag.clone();
    d.premises.complete_state_and_support_coverage = false;
    refused(
        &d,
        &candidate,
        &keep,
        "MISSING_COMPLETE_SUPPORT_DECLARATION",
    );
    let mut d = dag.clone();
    d.premises.nonempty_joint_model_set = false;
    refused(&d, &candidate, &keep, "MISSING_NONEMPTY_SET_DECLARATION");
    let mut c = candidate.clone();
    c.reward_error[0] = r(-1, 10);
    refused(&dag, &c, &keep, "NEGATIVE_REWARD_ERROR");
    let mut c = candidate.clone();
    c.transition_error[0][1] = r(-1, 10);
    refused(&dag, &c, &keep, "NEGATIVE_TRANSITION_OR_BOUND");
    let mut d = dag.clone();
    d.state_ids[1] = d.state_ids[0];
    refused(&d, &candidate, &keep, "DUPLICATE_STATE_ID");

    // One same-action fixture, with separately isolated reward and transition
    // contradictions. Each arm alone passes its entrywise interval checks.
    let mut joint = candidate.clone();
    joint.actions[0] = keep.actions[0];
    joint.fixed_over_set_actions = Some(joint.actions.clone());
    refused(&dag, &joint, &keep, "DISJOINT_SAME_ACTION_REWARD_INTERVAL");
    joint.reward_hat[0] = keep.reward_hat[0];
    joint.transition_hat[0][1] = r(9, 10);
    joint.transition_error[0][1] = r(1, 20);
    joint.transition_upper[0][1] = r(19, 20);
    refused(
        &dag,
        &joint,
        &keep,
        "DISJOINT_SAME_ACTION_TRANSITION_INTERVAL",
    );

    // Stop during the real first envelope, after its terminal row was retained.
    // The callback is an explicit deterministic token budget for this control.
    let calls = Cell::new(0usize);
    let stop = || -> Check<()> {
        let n = calls.get() + 1;
        calls.set(n);
        if n >= 13 {
            Err("CONTROL_BUDGET_STOP".to_owned())
        } else {
            Ok(())
        }
    };
    let mut prefix = Progress::default();
    let error = certify(&dag, &candidate, &keep, &stop, &mut prefix).expect_err("budget must stop");
    assert_eq!(error, "CONTROL_BUDGET_STOP");
    assert!(!prefix.candidate_rows.is_empty());
    assert!(!prefix.returned_certificate);
    assert_eq!(prefix.stage, "CANDIDATE_ENVELOPE");
    let previous = prefix.candidate_rows.len();
    let again =
        certify(&dag, &candidate, &keep, &budget, &mut prefix).expect_err("used progress refused");
    assert_eq!(again, "PROGRESS_MUST_BE_FRESH");
    assert_eq!(prefix.candidate_rows.len(), previous);
    eprintln!("HEPTA_ROBUST_CONTROL {{\"name\":\"action_support_scope_and_failure_prefix_refusals\",\"status\":\"PASS\",\"input_refusals\":15,\"same_action_joint_fixture_cases\":2,\"retained_prefix_rows\":{},\"returned_certificate_after_budget_error\":false,\"reused_progress_refused\":true}}",previous);
    Ok(())
}

#[test]
fn binary64_domain_nan_overflow_and_exact_boundary() -> Check<()> {
    assert_eq!(from_binary64_bits(0x3ff8000000000000)?, r(3, 2));
    assert_eq!(from_binary64_bits(0x8000000000000000)?, R::ZERO);
    assert_eq!(from_binary64_bits(0)?, R::ZERO);
    for word in [0x7ff8000000000000, 0x7ff0000000000000, 0xfff0000000000000] {
        assert!(from_binary64_bits(word)
            .unwrap_err()
            .contains("NONFINITE_BINARY64"));
    }
    // Finite, but outside the declared checked-rational import domain.
    for word in [1u64, ((1023u64 + 127) << 52), ((1023u64 - 127) << 52)] {
        assert!(from_binary64_bits(word)
            .unwrap_err()
            .contains("BINARY64_OUTSIDE_RATIONAL_DOMAIN"));
    }
    assert!(R::new(1, 0).is_err());
    assert!(R::new(i128::MIN, 1).is_err());
    assert!(R::new(i128::MAX, 1)?.mul(r(2, 1)).is_err());
    assert!(R::new(i128::MAX, 1)?.cmp(R::new(1, i128::MAX)?).is_err());
    let (dag, mut candidate, mut keep) = one_node_fixture();
    keep.reward_hat[0] = R::ONE;
    keep.saved = SavedValues::Binary64Words(vec![0x3ff0000000000000]);
    candidate.reward_hat[0] = from_binary64_bits(0x3ff0000000000001)?;
    candidate.saved = SavedValues::Binary64Words(vec![0x3ff0000000000001]);
    let (positive, _) = evaluate(&dag, &candidate, &keep)?;
    assert_eq!(positive.lower_bound, R::new(1, 1i128 << 52)?);
    assert_eq!(positive.decision, Decision::StrictlyPositive);
    candidate.reward_hat[0] = R::ONE;
    candidate.saved = SavedValues::Binary64Words(vec![0x3ff0000000000000]);
    let (equal, _) = evaluate(&dag, &candidate, &keep)?;
    assert_eq!(equal.lower_bound, R::ZERO);
    assert_eq!(equal.decision, Decision::NonInferior);
    candidate.saved = SavedValues::Binary64Words(vec![0x7ff8000000000000]);
    refused(&dag, &candidate, &keep, "NONFINITE_BINARY64");
    candidate.saved = SavedValues::ExactRationals(vec![R::new(-i128::MAX, 1)?]);
    candidate.reward_hat[0] = R::new(i128::MAX, 1)?;
    refused(&dag, &candidate, &keep, "checked i128 arithmetic overflow");
    eprintln!("HEPTA_ROBUST_CONTROL {{\"name\":\"binary64_domain_nan_overflow_and_exact_boundary\",\"status\":\"PASS\",\"imported_positive_one_ulp_difference\":{},\"zero_lower_bound_noninferior\":true,\"NaN_infinity_out_of_domain_overflow_refused\":true,\"host_floating_arithmetic\":false}}",
        positive.lower_bound.json());
    Ok(())
}
