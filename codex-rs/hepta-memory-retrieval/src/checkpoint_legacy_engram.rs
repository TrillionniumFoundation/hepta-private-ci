//! Original V1 archive validation for the unchanged engram receipt field layout.
//!
//! This is used only by the distinct legacy Recall archive value. It does not
//! replace the current runtime validator or confer current-use authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

use crate::ActiveEngramNodeV1;
use crate::EngramActivationPathV1;
use crate::EngramErrorV1;
use crate::EngramPopulationV1;
use crate::EngramRecallReceiptV1;

const MAX_ENGRAM_SETTLING_STEPS: u8 = 4;
const MAX_ACTIVE_PER_POPULATION: usize = 64;
const MAX_ACTIVE_NODES: usize = 7 * MAX_ACTIVE_PER_POPULATION;
const MAX_ACTIVATION_PATHS: usize = 64;

pub(super) fn validate_legacy_receipt(value: &EngramRecallReceiptV1) -> Result<(), EngramErrorV1> {
    if value.generation_vector_digest.is_zero() {
        return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
    }
    if value.engram_snapshot_digest.is_zero() {
        return Err(EngramErrorV1::EmptyDigest("engram_snapshot"));
    }
    if value.dynamics_policy_digest.is_zero() {
        return Err(EngramErrorV1::EmptyDigest("engram_policy"));
    }
    if value.settling_steps == 0 || value.settling_steps > MAX_ENGRAM_SETTLING_STEPS {
        return Err(EngramErrorV1::SettlingStepLimitExceeded);
    }
    if value.active_nodes.len() > MAX_ACTIVE_NODES {
        return Err(EngramErrorV1::ActiveNodeLimitExceeded);
    }
    if value.activation_paths.len() > MAX_ACTIVATION_PATHS {
        return Err(EngramErrorV1::ActivationPathLimitExceeded);
    }
    let mut active_ids = BTreeSet::new();
    let mut active_support = BTreeSet::new();
    let mut population_counts = BTreeMap::<EngramPopulationV1, usize>::new();
    let mut previous_active: Option<&ActiveEngramNodeV1> = None;
    for node in &value.active_nodes {
        if node.activation < FixedQ32::ZERO || node.activation > FixedQ32::ONE {
            return Err(EngramErrorV1::ScoreOutOfRange("active_node_activation"));
        }
        if node.support.is_empty() {
            return Err(EngramErrorV1::EmptySupport(node.node_id.to_string()));
        }
        if !strictly_sorted_unique(&node.support) {
            return Err(EngramErrorV1::NonCanonical("active_node_support"));
        }
        if !active_ids.insert(node.node_id.clone()) {
            return Err(EngramErrorV1::DuplicateNode(node.node_id.to_string()));
        }
        let population_count = population_counts.entry(node.population).or_insert(0);
        *population_count = population_count
            .checked_add(1)
            .ok_or(EngramErrorV1::Arithmetic)?;
        if *population_count > MAX_ACTIVE_PER_POPULATION {
            return Err(EngramErrorV1::ActivePopulationLimitExceeded);
        }
        active_support.extend(node.support.iter().cloned());
        if let Some(left) = previous_active {
            let ordered = left.activation > node.activation
                || (left.activation == node.activation && left.node_id < node.node_id);
            if !ordered {
                return Err(EngramErrorV1::NonCanonical("active_nodes"));
            }
        }
        previous_active = Some(node);
    }

    let mut path_keys = BTreeSet::new();
    let mut previous_path: Option<&EngramActivationPathV1> = None;
    for path in &value.activation_paths {
        if path.source_node_id == path.target_node_id
            || !active_ids.contains(&path.source_node_id)
            || !active_ids.contains(&path.target_node_id)
        {
            return Err(EngramErrorV1::MissingSynapseEndpoint);
        }
        if path.contribution == FixedQ32::ZERO || abs_fixed(path.contribution)? > FixedQ32::ONE
        {
            return Err(EngramErrorV1::ScoreOutOfRange(
                "activation_path_contribution",
            ));
        }
        if !path_keys.insert((
            path.source_node_id.clone(),
            path.target_node_id.clone(),
            path.relation,
        )) {
            return Err(EngramErrorV1::DuplicateSynapse);
        }
        if let Some(left) = previous_path
            && !activation_path_before(left, path)
        {
            return Err(EngramErrorV1::NonCanonical("activation_paths"));
        }
        previous_path = Some(path);
    }

    if !strictly_sorted_unique(&value.selected_support) {
        return Err(EngramErrorV1::NonCanonical("selected_support"));
    }
    if value
        .selected_support
        .iter()
        .any(|support| !active_support.contains(support))
    {
        return Err(EngramErrorV1::NonCanonical("selected_support"));
    }
    if !strictly_sorted_unique(&value.contradictions) {
        return Err(EngramErrorV1::NonCanonical("contradictions"));
    }
    if value.contradictions.iter().any(|contradiction| {
        contradiction.left_node_id == contradiction.right_node_id
            || !active_ids.contains(&contradiction.left_node_id)
            || !active_ids.contains(&contradiction.right_node_id)
    }) {
        return Err(EngramErrorV1::NonCanonical("contradictions"));
    }
    if value.authority.grants_any() {
        return Err(EngramErrorV1::AuthorityGranted);
    }
    value.resources.validate()?;
    if value.resources.settling_steps != value.settling_steps
        || usize::try_from(value.resources.active_nodes).unwrap_or(usize::MAX)
            != value.active_nodes.len()
        || usize::try_from(value.resources.expanded_nodes).unwrap_or(0) < value.active_nodes.len()
        || usize::try_from(value.resources.candidate_records).unwrap_or(0)
            < value.selected_support.len()
    {
        return Err(EngramErrorV1::NonCanonical("engram_resources"));
    }
    let expected_coverage = ratio_probability(
        value.selected_support.len(),
        usize::try_from(value.resources.candidate_records)
            .map_err(|_| EngramErrorV1::Arithmetic)?,
    )?;
    if value.coverage != expected_coverage {
        return Err(EngramErrorV1::NonCanonical("engram_coverage"));
    }
    if value.confidence != active_confidence(&value.active_nodes)? {
        return Err(EngramErrorV1::NonCanonical("engram_confidence"));
    }
    if value.receipt_digest != value.compute_receipt_digest() {
        return Err(EngramErrorV1::DigestMismatch("engram_recall"));
    }
    Ok(())
}

fn active_confidence(active_nodes: &[ActiveEngramNodeV1]) -> Result<ProbabilityQ32, EngramErrorV1> {
    if active_nodes.is_empty() {
        return Ok(ProbabilityQ32::ZERO);
    }
    let total = active_nodes.iter().try_fold(0_u128, |sum, node| {
        sum.checked_add(u128::from(node.confidence.raw()))
            .ok_or(EngramErrorV1::Arithmetic)
    })?;
    let average =
        total / u128::try_from(active_nodes.len()).map_err(|_| EngramErrorV1::Arithmetic)?;
    ProbabilityQ32::from_raw(u64::try_from(average).map_err(|_| EngramErrorV1::Arithmetic)?)
        .map_err(|_| EngramErrorV1::Arithmetic)
}

fn ratio_probability(
    numerator: usize,
    denominator: usize,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    if denominator == 0 {
        return Ok(ProbabilityQ32::ZERO);
    }
    let numerator = u128::try_from(numerator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let denominator = u128::try_from(denominator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let raw = numerator
        .checked_mul(u128::from(ProbabilityQ32::ONE.raw()))
        .ok_or(EngramErrorV1::Arithmetic)?
        / denominator;
    ProbabilityQ32::from_raw(u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?)
        .map_err(|_| EngramErrorV1::Arithmetic)
}

fn activation_path_before(left: &EngramActivationPathV1, right: &EngramActivationPathV1) -> bool {
    let left_magnitude = abs_raw(left.contribution.raw());
    let right_magnitude = abs_raw(right.contribution.raw());
    left_magnitude > right_magnitude
        || (left_magnitude == right_magnitude
            && (left.source_node_id < right.source_node_id
                || (left.source_node_id == right.source_node_id
                    && (left.target_node_id < right.target_node_id
                        || (left.target_node_id == right.target_node_id
                            && left.relation < right.relation)))))
}

fn abs_fixed(value: FixedQ32) -> Result<FixedQ32, EngramErrorV1> {
    if value.raw() == i64::MIN {
        return Err(EngramErrorV1::Arithmetic);
    }
    Ok(FixedQ32::from_raw(value.raw().abs()))
}

fn abs_raw(value: i64) -> u64 {
    value.unsigned_abs()
}

fn strictly_sorted_unique<T: Ord>(values: &[T]) -> bool {
    values.windows(2).all(|pair| pair[0] < pair[1])
}
