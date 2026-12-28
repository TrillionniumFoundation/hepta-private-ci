//! Active-relative bound and an actual same-corner function-change witness.
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use crate::binding::Loaded;
use crate::binding::Role;
use crate::gain;
use crate::journal::Journal;
use crate::wire::witness_query;
use crate::wire::Compare;
use crate::wire::COEFFICIENTS;
use crate::wire::MAX_EDIT_NUMERATOR;
use crate::wire::Q24;
use crate::wire::SUPPORTS;
use crate::wire::WITNESS;

pub fn valid_identity(value: &str) -> bool {
    value
        .parse::<Digest32>()
        .is_ok_and(|digest| !digest.is_zero() && digest.to_string() == value)
}

fn refusal(
    arguments: &Compare,
    active_gain: Value,
    candidate_gain: Option<Value>,
    phase: &str,
    reason: String,
) -> Value {
    json!({
        "status": "candidate_refused", "reason": reason, "phase": phase,
        "source_model_identity": arguments.source_model_identity,
        "candidate_model_identity": arguments.candidate_model_identity,
        "expected_frontier": arguments.expected_frontier, "anchor_q24": arguments.anchor_q24,
        "active_gain": active_gain, "candidate_gain": candidate_gain,
        "owned_head_bound": null, "numerator": null,
        "witness_origins": [], "witness_cell": null, "owner_adoption_authorized": false,
    })
}

fn witness(left: [i64; 4], right: [i64; 4]) -> Result<Option<usize>, String> {
    for cell in 0..4 {
        if left[cell] == right[cell] {
            continue;
        }
        let [first, second] = SUPPORTS[cell];
        let delta0 = i128::from(WITNESS[2 * first] - WITNESS[2 * second]);
        let delta1 = i128::from(WITNESS[2 * first + 1] - WITNESS[2 * second + 1]);
        let [db, g, _, da, _] = COEFFICIENTS[cell].map(i128::from);
        let first_part = db.checked_mul(delta0).ok_or("witness_product_overflow")?;
        let second_part = g.checked_mul(delta1).ok_or("witness_product_overflow")?;
        let output0 = first_part
            .checked_add(second_part)
            .ok_or("witness_sum_overflow")?;
        let output1 = da.checked_mul(delta1).ok_or("witness_product_overflow")?;
        if output0 != 0 || output1 != 0 {
            return Ok(Some(cell));
        }
    }
    Ok(None)
}

pub fn run(arguments: &Compare, execution: &str, journal: &mut Journal) -> Result<Value, String> {
    if !valid_identity(&arguments.expected_frontier)
        || !valid_identity(&arguments.source_model_identity)
        || !valid_identity(&arguments.candidate_model_identity)
        || arguments
            .anchor_q24
            .iter()
            .any(|x| i64::from(*x).abs() > Q24)
        || arguments.source.query_bytes != witness_query()
        || arguments.candidate.query_bytes != witness_query()
    {
        return Err("invalid_complete_comparison_scope".to_owned());
    }
    let source = Loaded::load(&arguments.source, Role::Active, journal)?;
    let active_gain = gain::derive(&source, arguments.anchor_q24, journal)?;
    let candidate = Loaded::load(&arguments.candidate, Role::Candidate, journal)?;
    let candidate_gain = match gain::derive(&candidate, arguments.anchor_q24, journal) {
        Ok(value) => value,
        Err(error) if error.starts_with("public_api:FeedbackGain:") => {
            return Ok(refusal(
                arguments,
                active_gain,
                None,
                "candidate_gain",
                error,
            ));
        }
        Err(error) => return Err(error),
    };
    let bound = match source.head_bound(&candidate, journal) {
        Ok(value) => value,
        Err(error) if error.starts_with("public_api:HeadEditBound:") => {
            return Ok(refusal(
                arguments,
                active_gain,
                Some(candidate_gain),
                "head_bound",
                error,
            ));
        }
        Err(error) => return Err(error),
    };
    let numerator = u64::try_from(bound.selected_limit_q24)
        .map_err(|_| "negative_selected_bound")?
        .checked_mul(3)
        .ok_or("drift_numerator_overflow")?;
    let mut origins = Vec::new();
    let (status, reason, witness_cell) = if numerator == 0 {
        ("alias", "proved_zero_selected_head_bound", None)
    } else if numerator > MAX_EDIT_NUMERATOR {
        ("refused", "uniform_active_bound_over_budget", None)
    } else {
        let left = source.readout(execution, journal)?;
        let right = candidate.readout(execution, journal)?;
        for cell in 0..4 {
            let difference = (left.drive_q24[cell] - right.drive_q24[cell]).abs();
            if difference > bound.selected_raw_bounds[cell].min(2 * Q24) {
                return Err("actual_same_corner_exceeds_native_head_bound".to_owned());
            }
        }
        let separated = witness(left.drive_q24, right.drive_q24)?;
        origins.push(left.origin);
        origins.push(right.origin);
        if separated.is_some() {
            ("ready", "uniform_bound_and_separating_witness", separated)
        } else {
            (
                "refused",
                "no_proved_function_change_at_registered_corner",
                None,
            )
        }
    };
    Ok(json!({
        "status": status, "reason": reason,
        "source_model_identity": arguments.source_model_identity,
        "candidate_model_identity": arguments.candidate_model_identity,
        "expected_frontier": arguments.expected_frontier, "anchor_q24": arguments.anchor_q24,
        "active_gain": active_gain, "candidate_gain": candidate_gain,
        "owned_head_bound": bound.evidence, "numerator": numerator,
        "witness_origins": origins, "witness_cell": witness_cell,
        "owner_adoption_authorized": false,
    }))
}
