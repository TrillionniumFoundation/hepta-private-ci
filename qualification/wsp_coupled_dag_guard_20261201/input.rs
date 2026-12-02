use crate::checked_ratio::require;
use crate::checked_ratio::Check;
use crate::checked_ratio::R;
use std::cmp::Ordering;

pub type Matrix = Vec<Vec<R>>;
pub const MAX_STATES: usize = 32;
pub const MAX_ACTIONS_PER_STATE: usize = 16;

#[derive(Clone, Debug)]
pub enum SavedValues {
    ExactRationals(Vec<R>),
    Binary64Words(Vec<u64>),
}
impl SavedValues {
    fn len(&self) -> usize {
        match self {
            Self::ExactRationals(x) => x.len(),
            Self::Binary64Words(x) => x.len(),
        }
    }
}

#[derive(Clone, Debug)]
pub struct Premises {
    pub nonempty_joint_model_set: bool,
    pub complete_state_and_support_coverage: bool,
    pub joint_bounds_cover_declared_model_set: bool,
    pub reward_covers_probability_fee_joint_variation: bool,
    pub legal_actions_and_tie_rule_fixed_over_set: bool,
}

#[derive(Clone, Debug)]
pub struct SharedDag {
    /// Matrix indices refer to this explicit common topological order.
    pub state_ids: Vec<u32>,
    pub initial_index: usize,
    pub legal_actions: Vec<Vec<u16>>,
    /// A complete declared union of possible edges for both fixed policies.
    pub support: Vec<Vec<bool>>,
    pub model_set_id: String,
    pub premises: Premises,
}

#[derive(Clone, Debug)]
pub struct PolicyInput {
    pub model_set_id: String,
    pub actions: Vec<u16>,
    /// A caller declaration of the same actions throughout the whole model set.
    /// Equality is checked, but the truth of the declaration is not inferred.
    pub fixed_over_set_actions: Option<Vec<u16>>,
    pub reward_hat: Vec<R>,
    pub transition_hat: Matrix,
    pub reward_error: Vec<R>,
    pub transition_error: Matrix,
    pub transition_upper: Matrix,
    pub saved: SavedValues,
}

/// Import a finite IEEE binary64 word as an exact rational if its reduced
/// numerator magnitude and positive denominator each fit 1..=i128::MAX.
/// +/-0 both mean exact zero. No host floating-point operation is used.
/// Finite values outside this explicit arithmetic domain are refused.
pub fn from_binary64_bits(bits: u64) -> Check<R> {
    let negative = bits >> 63 != 0;
    let exponent = ((bits >> 52) & 0x7ff) as i32;
    let fraction = bits & ((1u64 << 52) - 1);
    require(exponent != 0x7ff, "NONFINITE_BINARY64: NaN or infinity")?;
    if exponent == 0 && fraction == 0 {
        return Ok(R::ZERO);
    }
    let significand = if exponent == 0 {
        fraction
    } else {
        (1u64 << 52) | fraction
    };
    let trailing = significand.trailing_zeros();
    let odd = (significand >> trailing) as u128;
    let power = (if exponent == 0 {
        -1074
    } else {
        exponent - 1023 - 52
    }) + trailing as i32;
    let maximum = i128::MAX as u128;
    let (magnitude, denominator) = if power >= 0 {
        require(
            power <= 126,
            "BINARY64_OUTSIDE_RATIONAL_DOMAIN: numerator exponent",
        )?;
        require(
            odd <= (maximum >> power as u32),
            "BINARY64_OUTSIDE_RATIONAL_DOMAIN: numerator magnitude",
        )?;
        (odd << power as u32, 1u128)
    } else {
        let shift = (-power) as u32;
        require(
            shift <= 126,
            "BINARY64_OUTSIDE_RATIONAL_DOMAIN: denominator",
        )?;
        (odd, 1u128 << shift)
    };
    let n = magnitude as i128;
    R::new(
        if negative {
            n.checked_neg()
                .ok_or_else(|| "checked sign overflow".to_owned())?
        } else {
            n
        },
        denominator as i128,
    )
}

fn check_matrix(m: &Matrix, n: usize) -> Check<()> {
    require(
        m.len() == n && m.iter().all(|r| r.len() == n),
        "MATRIX_SHAPE",
    )
}

pub(crate) fn validate_shared(dag: &SharedDag, budget: &dyn Fn() -> Check<()>) -> Check<usize> {
    budget()?;
    let n = dag.state_ids.len();
    require(n > 0 && n <= MAX_STATES, "STATE_COUNT")?;
    require(dag.initial_index < n, "INITIAL_STATE")?;
    require(
        !dag.model_set_id.is_empty()
            && dag.model_set_id.len() <= 128
            && dag.model_set_id.is_ascii(),
        "MODEL_SET_ID",
    )?;
    require(
        dag.legal_actions.len() == n
            && dag.support.len() == n
            && dag.support.iter().all(|r| r.len() == n),
        "SHARED_DAG_SHAPE",
    )?;
    require(
        dag.premises.nonempty_joint_model_set,
        "MISSING_NONEMPTY_SET_DECLARATION",
    )?;
    require(
        dag.premises.complete_state_and_support_coverage,
        "MISSING_COMPLETE_SUPPORT_DECLARATION",
    )?;
    require(
        dag.premises.joint_bounds_cover_declared_model_set,
        "MISSING_JOINT_BOUND_DECLARATION",
    )?;
    require(
        dag.premises.reward_covers_probability_fee_joint_variation,
        "MISSING_JOINT_FEE_DECLARATION",
    )?;
    require(
        dag.premises.legal_actions_and_tie_rule_fixed_over_set,
        "MISSING_FIXED_LEGAL_TIE_DECLARATION",
    )?;
    for i in 0..n {
        budget()?;
        require(
            !dag.state_ids[..i].contains(&dag.state_ids[i]),
            "DUPLICATE_STATE_ID",
        )?;
        let legal = &dag.legal_actions[i];
        require(
            !legal.is_empty()
                && legal.len() <= MAX_ACTIONS_PER_STATE
                && legal.windows(2).all(|x| x[0] < x[1]),
            "LEGAL_ACTION_SCHEMA",
        )?;
        for j in 0..n {
            require(!dag.support[i][j] || j > i, "NON_DAG_DECLARED_SUPPORT")?;
        }
    }
    Ok(n)
}

pub(crate) fn validate_policy(
    dag: &SharedDag,
    p: &PolicyInput,
    n: usize,
    budget: &dyn Fn() -> Check<()>,
    imported_words: &mut usize,
) -> Check<Vec<R>> {
    budget()?;
    require(p.model_set_id == dag.model_set_id, "DIFFERENT_MODEL_SET")?;
    require(
        p.actions.len() == n
            && p.reward_hat.len() == n
            && p.reward_error.len() == n
            && p.saved.len() == n,
        "POLICY_VECTOR_SHAPE",
    )?;
    let fixed = p
        .fixed_over_set_actions
        .as_ref()
        .ok_or_else(|| "POLICY_STABILITY_UNPROVED".to_owned())?;
    require(fixed == &p.actions, "STABLE_ACTION_MISMATCH")?;
    check_matrix(&p.transition_hat, n)?;
    check_matrix(&p.transition_error, n)?;
    check_matrix(&p.transition_upper, n)?;
    for i in 0..n {
        budget()?;
        require(
            dag.legal_actions[i].contains(&p.actions[i]),
            "ILLEGAL_POLICY_ACTION",
        )?;
        require(p.reward_error[i].nonnegative(), "NEGATIVE_REWARD_ERROR")?;
        // Explicit representability of the declared reward interval.
        p.reward_hat[i].sub(p.reward_error[i])?;
        p.reward_hat[i].add(p.reward_error[i])?;
        for j in 0..n {
            let ph = p.transition_hat[i][j];
            let er = p.transition_error[i][j];
            let upper = p.transition_upper[i][j];
            require(
                ph.nonnegative() && er.nonnegative() && upper.nonnegative(),
                "NEGATIVE_TRANSITION_OR_BOUND",
            )?;
            if !dag.support[i][j] {
                require(
                    ph == R::ZERO && er == R::ZERO && upper == R::ZERO,
                    "UNCOVERED_TRANSITION_ENTRY",
                )?;
            }
            // Avoid an empty per-entry uncertainty interval (vacuous acceptance).
            let lo = ph.sub(er)?;
            let lo = if lo.nonnegative() { lo } else { R::ZERO };
            let hi = ph.add(er)?;
            let hi = if hi.cmp(upper)? == Ordering::Greater {
                upper
            } else {
                hi
            };
            require(
                lo.cmp(hi)? != Ordering::Greater,
                "EMPTY_TRANSITION_INTERVAL",
            )?;
        }
    }
    match &p.saved {
        SavedValues::ExactRationals(v) => Ok(v.clone()),
        SavedValues::Binary64Words(words) => {
            let mut v = Vec::with_capacity(n);
            for &word in words {
                budget()?;
                *imported_words += 1; // attempts include an import that refuses
                v.push(from_binary64_bits(word)?);
            }
            Ok(v)
        }
    }
}

/// Necessary cross-policy consistency for the same physical state and action.
/// Intersections are entrywise only: this does not establish joint feasibility,
/// correlations, policy stability, or the truth of the external model bounds.
pub(crate) fn validate_shared_action_intersections(
    candidate: &PolicyInput,
    keep: &PolicyInput,
    n: usize,
    budget: &dyn Fn() -> Check<()>,
) -> Check<()> {
    fn maximum(a: R, b: R) -> Check<R> {
        Ok(if a.cmp(b)? == Ordering::Less { b } else { a })
    }
    fn minimum(a: R, b: R) -> Check<R> {
        Ok(if a.cmp(b)? == Ordering::Greater { b } else { a })
    }
    for i in 0..n {
        budget()?;
        if candidate.actions[i] != keep.actions[i] {
            continue;
        }
        let reward_lo = maximum(
            candidate.reward_hat[i].sub(candidate.reward_error[i])?,
            keep.reward_hat[i].sub(keep.reward_error[i])?,
        )?;
        let reward_hi = minimum(
            candidate.reward_hat[i].add(candidate.reward_error[i])?,
            keep.reward_hat[i].add(keep.reward_error[i])?,
        )?;
        require(
            reward_lo.cmp(reward_hi)? != Ordering::Greater,
            "DISJOINT_SAME_ACTION_REWARD_INTERVAL",
        )?;
        for j in 0..n {
            budget()?;
            let lower = maximum(
                R::ZERO,
                maximum(
                    candidate.transition_hat[i][j].sub(candidate.transition_error[i][j])?,
                    keep.transition_hat[i][j].sub(keep.transition_error[i][j])?,
                )?,
            )?;
            let upper = minimum(
                minimum(
                    candidate.transition_upper[i][j],
                    candidate.transition_hat[i][j].add(candidate.transition_error[i][j])?,
                )?,
                minimum(
                    keep.transition_upper[i][j],
                    keep.transition_hat[i][j].add(keep.transition_error[i][j])?,
                )?,
            )?;
            require(
                lower.cmp(upper)? != Ordering::Greater,
                "DISJOINT_SAME_ACTION_TRANSITION_INTERVAL",
            )?;
        }
    }
    Ok(())
}
