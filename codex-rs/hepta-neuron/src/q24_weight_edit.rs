//! Exact Q24 candidate checks for frozen CellHead features and finite output rows.
//! These APIs do not adopt a candidate, authenticate task semantics, load a model,
//! or solve the general integer weight-editing problem.

use crate::CellHeadError;
use crate::CellHeadOutputV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_INPUT_WIDTH_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedFeatureBatchV1;
use crate::canonical_cell_head_digest_v1;

const SCALE: i64 = 1 << 24;
const LIMIT: i64 = MAX_CELL_HEAD_Q24_V1;

/// Refusals concern candidate arithmetic or evaluation, not owner authorization.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Q24WeightEditErrorV1 {
    Shape,
    NonFinite,
    Range,
    InfeasibleBias,
    WordBudget,
    Protection,
    Margin,
    Runtime(CellHeadError),
}

impl std::fmt::Display for Q24WeightEditErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for Q24WeightEditErrorV1 {}

/// Round the represented binary64 value, without an intermediate float multiply.
/// Finite values outside [-8, 8] are refused before rounding; no clipping occurs.
pub fn f64_word_to_q24_v1(bits: u64) -> Result<i64, Q24WeightEditErrorV1> {
    let magnitude = bits & 0x7fff_ffff_ffff_ffff;
    let exponent = (magnitude >> 52) & 0x7ff;
    if exponent == 0x7ff {
        return Err(Q24WeightEditErrorV1::NonFinite);
    }
    if magnitude > 8.0_f64.to_bits() {
        return Err(Q24WeightEditErrorV1::Range);
    }
    if exponent == 0 {
        return Ok(0);
    }
    let mantissa = (1_u64 << 52) | (magnitude & ((1_u64 << 52) - 1));
    let shift = 1051 - exponent;
    if shift >= 54 {
        return Ok(0);
    }
    let floor = mantissa >> shift;
    let remainder = mantissa & ((1_u64 << shift) - 1);
    let half = 1_u64 << (shift - 1);
    let round_up = remainder > half || (remainder == half && floor & 1 != 0);
    let rounded = (floor + u64::from(round_up)) as i64;
    Ok(if bits >> 63 == 0 { rounded } else { -rounded })
}

/// Inclusive accumulator bounds for Rust's signed truncation toward zero.
pub fn q24_output_bin_v1(word: i64) -> Result<(i128, i128), Q24WeightEditErrorV1> {
    if !(-LIMIT..=LIMIT).contains(&word) {
        return Err(Q24WeightEditErrorV1::Range);
    }
    let q = i128::from(word);
    let scale = i128::from(SCALE);
    Ok(match word.cmp(&0) {
        std::cmp::Ordering::Greater => (q * scale, (q + 1) * scale - 1),
        std::cmp::Ordering::Equal => (1 - scale, scale - 1),
        std::cmp::Ordering::Less => ((q - 1) * scale + 1, q * scale),
    })
}

/// One finite, frozen feature row and its inclusive permitted native output words.
pub struct Q24OutputIntervalV1<'a> {
    pub features_q24: &'a [i64],
    pub minimum_q24: i64,
    pub maximum_q24: i64,
}

/// The feasible bias interval already includes the exact parameter-word budget.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Q24BiasRepairV1 {
    pub bias_q24: i64,
    pub feasible_bias_minimum_q24: i64,
    pub feasible_bias_maximum_q24: i64,
    pub word_delta_squared: i128,
}

/// Complete feasibility only for these fixed rounded weights and finite rows.
/// The nearest feasible integer bias minimizes distance to proposed_bias_q24.
pub fn repair_fixed_q24_bias_v1(
    source_weights_q24: &[i64],
    source_bias_q24: i64,
    rounded_weights_q24: &[i64],
    proposed_bias_q24: i64,
    rows: &[Q24OutputIntervalV1<'_>],
    maximum_word_delta_squared: i128,
) -> Result<Q24BiasRepairV1, Q24WeightEditErrorV1> {
    let width = source_weights_q24.len();
    if width == 0
        || width > MAX_CELL_HEAD_INPUT_WIDTH_V1
        || rounded_weights_q24.len() != width
        || rows.is_empty()
        || rows.len() > 512
    {
        return Err(Q24WeightEditErrorV1::Shape);
    }
    for value in source_weights_q24
        .iter()
        .chain(rounded_weights_q24)
        .chain([&source_bias_q24, &proposed_bias_q24])
    {
        if !(-LIMIT..=LIMIT).contains(value) {
            return Err(Q24WeightEditErrorV1::Range);
        }
    }
    let weight_cost = squared_word_delta(source_weights_q24, rounded_weights_q24);
    if maximum_word_delta_squared < weight_cost {
        return Err(Q24WeightEditErrorV1::WordBudget);
    }
    let remaining = maximum_word_delta_squared - weight_cost;
    let (mut root, mut upper) = (0_i128, i128::from(2 * LIMIT) + 1);
    while root + 1 < upper {
        let middle = (root + upper) / 2;
        if middle * middle <= remaining {
            root = middle;
        } else {
            upper = middle;
        }
    }
    let scale = i128::from(SCALE);
    let mut low = i128::from(-LIMIT).max(i128::from(source_bias_q24) - root);
    let mut high = i128::from(LIMIT).min(i128::from(source_bias_q24) + root);
    for row in rows {
        if row.features_q24.len() != width || row.minimum_q24 > row.maximum_q24 {
            return Err(Q24WeightEditErrorV1::Shape);
        }
        let (lower_bin, _) = q24_output_bin_v1(row.minimum_q24)?;
        let (_, upper_bin) = q24_output_bin_v1(row.maximum_q24)?;
        let mut products = 0_i128;
        for (&feature, &weight) in row.features_q24.iter().zip(rounded_weights_q24) {
            if !(-LIMIT..=LIMIT).contains(&feature) {
                return Err(Q24WeightEditErrorV1::Range);
            }
            products += i128::from(feature) * i128::from(weight);
        }
        let left = lower_bin - products;
        low = low.max(left.div_euclid(scale) + i128::from(left.rem_euclid(scale) != 0));
        high = high.min((upper_bin - products).div_euclid(scale));
    }
    if low > high {
        return Err(Q24WeightEditErrorV1::InfeasibleBias);
    }
    let bias = i128::from(proposed_bias_q24).clamp(low, high);
    let delta = bias - i128::from(source_bias_q24);
    Ok(Q24BiasRepairV1 {
        bias_q24: bias as i64,
        feasible_bias_minimum_q24: low as i64,
        feasible_bias_maximum_q24: high as i64,
        word_delta_squared: weight_cost + delta * delta,
    })
}

// Both callers validate equal lengths, native width and parameter bounds first.
fn squared_word_delta(source: &[i64], candidate: &[i64]) -> i128 {
    source
        .iter()
        .zip(candidate)
        .map(|(&before, &after)| {
            let delta = i128::from(after) - i128::from(before);
            delta * delta
        })
        .sum()
}

/// Construct a candidate for one action row; all other rows/metadata stay exact.
/// Reusing the generation is solely for evaluation on the frozen source batch.
/// Recheck the word budget against the actual source row even after bias repair.
/// Target and protected-row checks remain explicit calls on the actual batches.
pub fn q24_action_candidate_v1(
    source: &CellHeadV1,
    action_row: usize,
    row_weights_q24: &[i64],
    row_bias_q24: i64,
    maximum_word_delta_squared: i128,
) -> Result<CellHeadV1, Q24WeightEditErrorV1> {
    let width = source.input_width();
    if action_row >= source.action_width() || row_weights_q24.len() != width {
        return Err(Q24WeightEditErrorV1::Shape);
    }
    if !(-LIMIT..=LIMIT).contains(&row_bias_q24)
        || row_weights_q24
            .iter()
            .any(|word| !(-LIMIT..=LIMIT).contains(word))
    {
        return Err(Q24WeightEditErrorV1::Range);
    }
    let source_row = &source.weights_q24()[action_row * width..(action_row + 1) * width];
    let bias_delta = i128::from(row_bias_q24) - i128::from(source.bias_q24()[action_row]);
    let actual_cost = squared_word_delta(source_row, row_weights_q24) + bias_delta * bias_delta;
    if actual_cost > maximum_word_delta_squared {
        return Err(Q24WeightEditErrorV1::WordBudget);
    }
    let mut weights = source.weights_q24().to_vec();
    weights[action_row * width..(action_row + 1) * width].copy_from_slice(row_weights_q24);
    let mut biases = source.bias_q24().to_vec();
    biases[action_row] = row_bias_q24;
    let digest = canonical_cell_head_digest_v1(
        source.cell_id(),
        source.generation(),
        source.encoder_digest(),
        width,
        source.action_width(),
        &weights,
        &biases,
        source.abstain_threshold_q24(),
    );
    CellHeadV1::new(
        source.cell_id().clone(),
        source.generation(),
        source.encoder_digest(),
        digest,
        width,
        source.action_width(),
        weights,
        biases,
        source.abstain_threshold_q24(),
    )
    .map_err(Q24WeightEditErrorV1::Runtime)
}

/// Compare numeric outputs, not action/head digests which bind changed parameters.
pub fn protect_q24_head_outputs_v1(
    source: &CellHeadV1,
    candidate: &CellHeadV1,
    batch: &SharedFeatureBatchV1,
) -> Result<(), Q24WeightEditErrorV1> {
    if source.cell_id() != candidate.cell_id()
        || source.encoder_digest() != candidate.encoder_digest()
        || source.generation() != candidate.generation()
        || source.input_width() != candidate.input_width()
        || source.action_width() != candidate.action_width()
    {
        return Err(Q24WeightEditErrorV1::Shape);
    }
    let before = source
        .evaluate(batch)
        .map_err(Q24WeightEditErrorV1::Runtime)?;
    let after = candidate
        .evaluate(batch)
        .map_err(Q24WeightEditErrorV1::Runtime)?;
    if before.action_logits_q24 != after.action_logits_q24
        || before.value_q24 != after.value_q24
        || before.uncertainty_q24 != after.uncertainty_q24
        || before.abstain != after.abstain
    {
        return Err(Q24WeightEditErrorV1::Protection);
    }
    Ok(())
}

/// Evaluate the actual native head and require a positive, non-abstaining margin.
/// CellHead emits logits and supplies no tie policy; a tie is refused here.
pub fn evaluate_q24_action_margin_v1(
    head: &CellHeadV1,
    batch: &SharedFeatureBatchV1,
    action: usize,
    minimum_margin_q24: i64,
) -> Result<CellHeadOutputV1, Q24WeightEditErrorV1> {
    let output = head
        .evaluate(batch)
        .map_err(Q24WeightEditErrorV1::Runtime)?;
    let Some(&chosen) = output.action_logits_q24.get(action) else {
        return Err(Q24WeightEditErrorV1::Shape);
    };
    if minimum_margin_q24 <= 0 || output.abstain {
        return Err(Q24WeightEditErrorV1::Margin);
    }
    for (other, &score) in output.action_logits_q24.iter().enumerate() {
        if other != action
            && i128::from(chosen) - i128::from(score) < i128::from(minimum_margin_q24)
        {
            return Err(Q24WeightEditErrorV1::Margin);
        }
    }
    Ok(output)
}
