//! Four-slot saved-actor readout over the original Sequence Reader kernel.
//! Numeric observation only. No Encoder, Cell dispatch, grant, or owner update.
use std::collections::BTreeSet;
use std::fmt;
use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::{
    FeatureModalityV3, ImmutableFeatureSequenceV3,
};
use codex_hepta_types::{AuthorityPosture, Digest32, StableId};

use crate::LoadedSequenceHeadV1;
use crate::model_worker::{
    SequenceCellHeadV3, SequenceReadErrorV3,
    SequenceReadFenceV3, evaluate_sequence_heads_v3,
};

const Q: i64 = 1 << 24;
const WIDTH: usize = 384;
const CONTROL_L1: i128 = 8_388_480;
const BIAS_ABS: i64 = 2_097_120;
const INTERACTION_ABS: i64 = 962_190_118_400;
const K256_MIXED_ABS: i64 = 962_469_039_616;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ReadoutProfile { Additive, K256 }

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CriticControlQ24V1 {
    pub weights_q24: [[i64; 32]; 4],
    pub bias_q24: [i64; 4],
}

pub struct SequenceCritic4RequestV1<'a> {
    pub left: &'a Arc<ImmutableFeatureSequenceV3>,
    pub right: &'a Arc<ImmutableFeatureSequenceV3>,
    pub left_fence: &'a SequenceReadFenceV3,
    pub right_fence: &'a SequenceReadFenceV3,
    /// Host-selected exact HEAD artifacts, indexed by [slot][left/right].
    pub heads: &'a [[LoadedSequenceHeadV1; 2]; 4],
    pub control: &'a CriticControlQ24V1,
    pub control_words_q24: &'a [i64; 32],
    pub legal: [bool; 4],
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct SequenceCritic4WorkV1 {
    pub kernel_attempts: u64,
    pub kernel_returns: u64,
    pub head_returns: u64,
    pub attention_pairs: u64,
    pub control_multiplies: u64,
    pub control_returns: u64,
    pub interaction_attempts: u64,
    pub interaction_offset_adds: u64,
    pub interaction_multiplies: u64,
    pub interaction_rne_returns: u64,
    pub interaction_slot_adds: u64,
}

/// One original kernel head observation preserved in the caller-owned prefix.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceCritic4HeadProgressV1 {
    pub cell_id: StableId,
    pub head_digest: Digest32,
    pub score_q24: i64,
    pub attention_pairs: u64,
}

/// Lossless local copy of the original numeric batch, not a grant or Cell receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceCritic4SideProgressV1 {
    pub feature_identity_digest: Digest32,
    pub feature_content_digest: Digest32,
    pub cells: Vec<SequenceCritic4HeadProgressV1>,
    pub attention_pairs: u64,
    pub feature_payload_bytes: usize,
    pub observation_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Exact fixed cross-side expression; fields retain the completed arithmetic prefix.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceCritic4InteractionV1 {
    pub offsets_q24: [i64; 2],
    pub numerator: i64,
    pub rounded_product: Option<i64>,
    pub j_q24: Option<i64>,
}

/// Caller-owned prefix, including successful first-side work if the second fails.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceCritic4ProgressV1 {
    pub stage: &'static str,
    pub side_batches: [Option<SequenceCritic4SideProgressV1>; 2],
    /// [rounded control, mixed, clipped, Q32 score], one entry per returned slot.
    pub slots: Vec<[i64; 4]>,
    pub work: SequenceCritic4WorkV1,
    pub interaction: Option<SequenceCritic4InteractionV1>,
    pub complete: bool,
}
impl Default for SequenceCritic4ProgressV1 {
    fn default() -> Self {
        Self {
            stage: "not_started", side_batches: [None, None], slots: Vec::new(),
            work: SequenceCritic4WorkV1::default(), interaction: None, complete: false,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SequenceCritic4ObservationV1 {
    pub projections_q24: [[i64; 2]; 4],
    pub control_q24: [i64; 4],
    pub mixed_q24: [i64; 4],
    pub clipped_q24: [i64; 4],
    pub scores_q32: [i64; 4],
    pub interaction_q24: Option<i64>,
    pub ties: Vec<usize>,
    pub selected: usize,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SequenceCritic4ErrorV1 {
    ProgressNotFresh,
    InvalidInput,
    InvalidHead,
    InvalidControl,
    InvalidMask,
    Arithmetic,
    OriginalKernel(SequenceReadErrorV3),
}
impl fmt::Display for SequenceCritic4ErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for SequenceCritic4ErrorV1 {}

fn side_admission(
    sequence: &Arc<ImmutableFeatureSequenceV3>,
    fence: &SequenceReadFenceV3,
    heads: &[Arc<SequenceCellHeadV3>],
) -> Result<(), SequenceCritic4ErrorV1> {
    if sequence.shape() != (1, WIDTH) || (sequence.mask().len() != 1 || sequence.mask()[0] != 1)
        || sequence.identity().modality != FeatureModalityV3::Text
        || sequence.values_q24().iter().any(|x| !(-Q..=Q).contains(x))
        || sequence.identity() != &fence.expected_identity
        || fence.expected_content_digest.is_zero()
        || sequence.content_digest() != fence.expected_content_digest
        || fence.now_ms >= sequence.expires_at_ms()
        || fence.maximum_attention_pairs != 4
    { return Err(SequenceCritic4ErrorV1::InvalidInput); }
    if heads.len() != 4 || heads.iter().any(|h|
        h.parameter_count() != 4 * WIDTH + 1
        || !h.compatible_with(sequence.identity(), WIDTH))
    { return Err(SequenceCritic4ErrorV1::InvalidHead); }
    Ok(())
}

/// Same signed nearest/ties-even rule as model_worker_sequence_v3::round_div.
/// This private copy has the fixed positive divisor Q and the admitted control bound.
fn control_rne(value: i128) -> Result<i64, SequenceCritic4ErrorV1> {
    let divisor = i128::from(Q);
    let magnitude = value.abs();
    let quotient = magnitude / divisor;
    let remainder = magnitude % divisor;
    let round_up = remainder * 2 > divisor
        || (remainder * 2 == divisor && quotient % 2 != 0);
    let increment = if round_up { 1_i128 } else { 0_i128 };
    let signed = (quotient + increment) * value.signum();
    i64::try_from(signed).map_err(|_| SequenceCritic4ErrorV1::Arithmetic)
}

/// Fixed signed nearest/ties-even division by131072, followed by negation.
/// The original Reader bounds each projection by8Q; |numerator|<2^57.
fn k256_interaction(
    projections: &[[i64; 2]; 4], progress: &mut SequenceCritic4ProgressV1,
) -> Result<i64, SequenceCritic4ErrorV1> {
    progress.stage = "k256_interaction";
    progress.work.interaction_attempts += 1;
    let offsets = [projections[1][0] + 8192, projections[1][1] + 8192];
    progress.work.interaction_offset_adds += 2;
    let product = i128::from(offsets[0]) * i128::from(offsets[1]);
    progress.work.interaction_multiplies += 1;
    let numerator = 7_i128 * product;
    progress.work.interaction_multiplies += 1;
    if numerator.abs() >= 1_i128 << 57 {
        return Err(SequenceCritic4ErrorV1::Arithmetic);
    }
    progress.interaction = Some(SequenceCritic4InteractionV1 {
        offsets_q24: offsets,
        numerator: i64::try_from(numerator).map_err(|_| SequenceCritic4ErrorV1::Arithmetic)?,
        rounded_product: None, j_q24: None,
    });
    let divisor = 131_072_i128;
    let magnitude = numerator.abs();
    let quotient = magnitude / divisor;
    let remainder = magnitude % divisor;
    let round_up = remainder * 2 > divisor
        || (remainder * 2 == divisor && quotient % 2 != 0);
    let rounded = (quotient + if round_up { 1 } else { 0 }) * numerator.signum();
    let rounded = i64::try_from(rounded).map_err(|_| SequenceCritic4ErrorV1::Arithmetic)?;
    progress.work.interaction_rne_returns += 1;
    let saved = progress.interaction.as_mut().ok_or(SequenceCritic4ErrorV1::Arithmetic)?;
    saved.rounded_product = Some(rounded);
    let j = rounded.checked_neg().ok_or(SequenceCritic4ErrorV1::Arithmetic)?;
    saved.j_q24 = Some(j);
    if !(-INTERACTION_ABS..=INTERACTION_ABS).contains(&j) {
        return Err(SequenceCritic4ErrorV1::Arithmetic);
    }
    Ok(j)
}

/// Requires independently admitted critic HEAD identities/profile and C constraints.
/// The fixed native test verifies those original bytes; this function grants no use.
pub fn evaluate_sequence_critic4_v1(
    request: SequenceCritic4RequestV1<'_>,
    progress: &mut SequenceCritic4ProgressV1,
) -> Result<SequenceCritic4ObservationV1, SequenceCritic4ErrorV1> {
    evaluate_profile(request, progress, ReadoutProfile::Additive)
}

/// Explicit K256 model: slot1+=J, slot2-=J before the unchanged clip/scale/tie.
/// This model's additional work is observed; no physical price or clock is granted.
pub fn evaluate_sequence_critic4_k256_v1(
    request: SequenceCritic4RequestV1<'_>,
    progress: &mut SequenceCritic4ProgressV1,
) -> Result<SequenceCritic4ObservationV1, SequenceCritic4ErrorV1> {
    evaluate_profile(request, progress, ReadoutProfile::K256)
}

fn evaluate_profile(
    request: SequenceCritic4RequestV1<'_>,
    progress: &mut SequenceCritic4ProgressV1,
    profile: ReadoutProfile,
) -> Result<SequenceCritic4ObservationV1, SequenceCritic4ErrorV1> {
    if &*progress != &SequenceCritic4ProgressV1::default() {
        return Err(SequenceCritic4ErrorV1::ProgressNotFresh);
    }
    progress.stage = "admission";
    if !request.legal[0] || !request.legal[3] {
        return Err(SequenceCritic4ErrorV1::InvalidMask);
    }
    if request.control_words_q24.iter().any(|x| !(-Q..=Q).contains(x))
        || request.control.bias_q24.iter().any(|x| !(-BIAS_ABS..=BIAS_ABS).contains(x))
        || request.control.weights_q24.iter().any(|row|
            row.iter().map(|x| i128::from(*x).abs()).sum::<i128>() > CONTROL_L1)
    { return Err(SequenceCritic4ErrorV1::InvalidControl); }
    let left: Vec<_> = request.heads.iter().map(|p| Arc::clone(p[0].head())).collect();
    let right: Vec<_> = request.heads.iter().map(|p| Arc::clone(p[1].head())).collect();
    let mut ids = BTreeSet::new();
    for head in left.iter().chain(&right) {
        if !ids.insert(head.cell_id().clone()) {
            return Err(SequenceCritic4ErrorV1::InvalidHead);
        }
    }
    side_admission(request.left, request.left_fence, &left)?;
    side_admission(request.right, request.right_fence, &right)?;
    for (side, sequence, fence, heads) in [
        (0, request.left, request.left_fence, &left),
        (1, request.right, request.right_fence, &right),
    ] {
        progress.stage = if side == 0 { "left_kernel" } else { "right_kernel" };
        progress.work.kernel_attempts += 1;
        let batch = evaluate_sequence_heads_v3(fence, sequence, heads)
            .map_err(SequenceCritic4ErrorV1::OriginalKernel)?;
        progress.work.kernel_returns += 1;
        progress.work.head_returns += batch.cells.len() as u64;
        progress.work.attention_pairs += batch.attention_pairs;
        progress.side_batches[side] = Some(SequenceCritic4SideProgressV1 {
            feature_identity_digest: batch.feature_identity_digest,
            feature_content_digest: batch.feature_content_digest,
            cells: batch.cells.into_iter().map(|cell| SequenceCritic4HeadProgressV1 {
                cell_id: cell.cell_id, head_digest: cell.head_digest,
                score_q24: cell.score_q24, attention_pairs: cell.attention_pairs,
            }).collect(),
            attention_pairs: batch.attention_pairs,
            feature_payload_bytes: batch.feature_payload_bytes,
            observation_digest: batch.observation_digest, authority: batch.authority,
        });
    }
    let mut projections = [[0_i64; 2]; 4];
    let side_bound = if profile == ReadoutProfile::K256 { 8 * Q } else { 3 * Q };
    for (side, heads) in [&left, &right].iter().enumerate() {
        let batch = progress.side_batches[side].as_ref()
            .ok_or(SequenceCritic4ErrorV1::Arithmetic)?;
        if batch.cells.len() != 4 || batch.attention_pairs != 4
            || batch.authority != AuthorityPosture::DENY_ALL
        { return Err(SequenceCritic4ErrorV1::Arithmetic); }
        for (a, cell) in batch.cells.iter().enumerate() {
            if &cell.cell_id != heads[a].cell_id() || cell.head_digest != heads[a].digest()
                || cell.attention_pairs != 1 || !(-side_bound..=side_bound).contains(&cell.score_q24)
            { return Err(SequenceCritic4ErrorV1::InvalidHead); }
            projections[a][side] = cell.score_q24;
        }
    }
    let interaction = if profile == ReadoutProfile::K256 {
        Some(k256_interaction(&projections, progress)?)
    } else { None };
    progress.stage = "control_aggregate";
    let mut rounded = [0_i64; 4];
    let mut mixed = [0_i64; 4];
    let mut clipped = [0_i64; 4];
    let mut scores = [0_i64; 4];
    for a in 0..4 {
        let mut total = i128::from(request.control.bias_q24[a]) * i128::from(Q);
        for j in 0..32 {
            total += i128::from(request.control.weights_q24[a][j])
                * i128::from(request.control_words_q24[j]);
            progress.work.control_multiplies += 1;
        }
        rounded[a] = control_rne(total)?;
        let mut sum = i128::from(projections[a][0]) + i128::from(projections[a][1])
            + i128::from(rounded[a]);
        // Preserve the original additive admission before the new expression.
        if sum.abs() > i128::from(53*Q/8) {
            return Err(SequenceCritic4ErrorV1::Arithmetic);
        }
        if let Some(j) = interaction {
            if a == 1 { sum += i128::from(j); progress.work.interaction_slot_adds += 1; }
            if a == 2 { sum -= i128::from(j); progress.work.interaction_slot_adds += 1; }
        }
        if interaction.is_some() && sum.abs() > i128::from(K256_MIXED_ABS) {
            return Err(SequenceCritic4ErrorV1::Arithmetic);
        }
        mixed[a] = i64::try_from(sum).map_err(|_| SequenceCritic4ErrorV1::Arithmetic)?;
        clipped[a] = mixed[a].clamp(-Q/16, Q/16);
        scores[a] = (clipped[a] << 8) * 64;
        progress.slots.push([rounded[a], mixed[a], clipped[a], scores[a]]);
        progress.work.control_returns += 1;
    }
    let maximum = (0..4).filter(|a| request.legal[*a]).map(|a| scores[a])
        .max().ok_or(SequenceCritic4ErrorV1::InvalidMask)?;
    let ties: Vec<_> = (0..4).filter(|a| request.legal[*a] && scores[*a] == maximum).collect();
    let selected = if ties.len() == 1 { ties[0] } else { 3 };
    progress.stage = "complete";
    progress.complete = true;
    Ok(SequenceCritic4ObservationV1 {
        projections_q24: projections, control_q24: rounded, mixed_q24: mixed,
        clipped_q24: clipped, scores_q32: scores, interaction_q24: interaction, ties, selected,
        authority: AuthorityPosture::DENY_ALL,
    })
}
