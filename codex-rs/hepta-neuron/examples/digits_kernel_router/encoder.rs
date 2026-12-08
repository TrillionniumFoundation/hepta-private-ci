//! Frozen research-only Cauchy encoder. No labels, training authority or adoption.
//! Decoding verifies canonical numeric parameters; fit must also reconstruct the
//! unique artifact from its exact 160 training inputs to verify source selection.
use std::collections::BTreeSet;
use std::error::Error;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

pub(super) const Q: i64 = 1 << 24;
pub(super) const D: usize = 64;
pub(super) const CENTERS: usize = 64;
pub(super) const TRAINING_ROWS: usize = 160;
pub(super) const MAX_ENCODER_BYTES: usize = 128 * 1024;
pub(super) const CENTER_WORD_BYTES: usize = CENTERS * D * size_of::<i64>();
const PROFILE: &str = "hepta.digits-router.cauchy-fps64.q24.v1";
const NORMALIZATION: &str = "hepta.public-digits.pixel-over-16.identity.v1";
const SELECTION: &str = "input-sha256-index-order.farthest64.lower-median2016.v1";
const ROUNDING: &str = "positive-integer-floor.v1";
type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct Center {
    index: u64,
    input_digest: [u8; 32],
    features_q24: Vec<i64>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct Artifact {
    profile: String,
    normalization: String,
    selection: String,
    rounding: String,
    input_width: usize,
    feature_width: usize,
    training_rows: usize,
    training_input_digest: [u8; 32],
    scale_squared_q48: u64,
    centers: Vec<Center>,
}

/// Counts successful arithmetic work in this implementation, not total CPU/RSS.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, Serialize)]
pub(super) struct Cost {
    pub distance_terms: u64,
    pub integer_divisions: u64,
    pub forward_calls: u64,
    pub elapsed_nanos: u128,
}

#[derive(Clone, Debug)]
pub(super) struct Encoder {
    artifact: Arc<Artifact>,
    bytes: Arc<[u8]>,
    digest: Digest32,
}

fn normalized(pixels: &[i64]) -> Result<Vec<i64>> {
    if pixels.len() != D || pixels.iter().any(|pixel| !(0..=16).contains(pixel)) {
        return Err("kernel pixel domain".into());
    }
    Ok(pixels.iter().map(|pixel| pixel * (Q / 16)).collect())
}

fn valid_features(values: &[i64]) -> bool {
    values.len() == D
        && values
            .iter()
            .all(|value| (0..=Q).contains(value) && value % (Q / 16) == 0)
}

fn distance(left: &[i64], right: &[i64], cost: &mut Cost) -> Result<u64> {
    if left.len() != D || right.len() != D {
        return Err("kernel distance width".into());
    }
    let mut sum = 0_i128;
    for (left, right) in left.iter().zip(right) {
        let delta = i128::from(*left)
            .checked_sub(i128::from(*right))
            .ok_or("kernel difference")?;
        let square = delta.checked_mul(delta).ok_or("kernel square")?;
        sum = sum.checked_add(square).ok_or("kernel distance sum")?;
        cost.distance_terms = cost
            .distance_terms
            .checked_add(/*rhs*/ 1)
            .ok_or("kernel work count")?;
    }
    Ok(u64::try_from(sum)?)
}

fn lower_median(centers: &[Center], cost: &mut Cost) -> Result<u64> {
    let mut distances = Vec::with_capacity(CENTERS * (CENTERS - 1) / 2);
    for right in 1..centers.len() {
        for left in 0..right {
            let value = distance(
                &centers[left].features_q24,
                &centers[right].features_q24,
                cost,
            )?;
            if value == 0 {
                return Err("duplicate kernel center".into());
            }
            distances.push(value);
        }
    }
    if distances.len() != 2016 {
        return Err("kernel pair count".into());
    }
    distances.sort_unstable();
    Ok(distances[1007])
}

fn kernel_value(scale: u64, squared_distance: u64) -> Result<i64> {
    if scale == 0 || scale > (64_u64 << 48) || squared_distance > (64_u64 << 48) {
        return Err("kernel scale/distance range".into());
    }
    let numerator = i128::from(Q)
        .checked_mul(i128::from(scale))
        .ok_or("kernel numerator")?;
    let denominator = i128::from(scale)
        .checked_add(i128::from(squared_distance))
        .ok_or("kernel denominator")?;
    let result = numerator
        .checked_div(denominator)
        .ok_or("kernel division")?;
    let result = i64::try_from(result)?;
    if !(0..=Q).contains(&result) {
        return Err("kernel output range".into());
    }
    Ok(result)
}

/// Row order is bound in the training-input digest; center tie order uses the
/// input digest and then index. Labels are absent from this function's inputs.
pub(super) fn prepare(rows: &[(u64, &[i64])]) -> Result<(Encoder, Cost)> {
    let started = Instant::now();
    if rows.len() != TRAINING_ROWS {
        return Err("kernel requires exactly 160 training rows".into());
    }
    let mut cost = Cost::default();
    let mut ids = BTreeSet::new();
    let mut inputs = BTreeSet::new();
    let mut candidates = Vec::with_capacity(TRAINING_ROWS);
    let mut identity = b"hepta.digits-router.cauchy-training-input.v1".to_vec();
    identity.extend_from_slice(&(TRAINING_ROWS as u64).to_be_bytes());
    for (index, pixels) in rows {
        let features_q24 = normalized(pixels)?;
        let input_digest = canonical_shared_encoder_input_digest_v1(&features_q24);
        if !ids.insert(*index) || !inputs.insert(*input_digest.as_array()) {
            return Err("duplicate kernel training input".into());
        }
        identity.extend_from_slice(&index.to_be_bytes());
        identity.extend_from_slice(input_digest.as_array());
        candidates.push(Center {
            index: *index,
            input_digest: input_digest.into_array(),
            features_q24,
        });
    }
    candidates.sort_by(|left, right| {
        left.input_digest
            .cmp(&right.input_digest)
            .then(left.index.cmp(&right.index))
    });
    let mut selected = vec![0_usize];
    let mut present = [false; TRAINING_ROWS];
    present[0] = true;
    let mut minimum = vec![u64::MAX; TRAINING_ROWS];
    for _ in 1..CENTERS {
        let last = *selected.last().ok_or("kernel center selection")?;
        let mut best: Option<usize> = None;
        for index in 0..TRAINING_ROWS {
            if present[index] {
                continue;
            }
            let current = distance(
                &candidates[index].features_q24,
                &candidates[last].features_q24,
                &mut cost,
            )?;
            minimum[index] = minimum[index].min(current);
            if best.is_none_or(|previous| minimum[index] > minimum[previous]) {
                best = Some(index);
            }
        }
        let next = best.ok_or("kernel exhausted centers")?;
        present[next] = true;
        selected.push(next);
    }
    let centers: Vec<Center> = selected
        .into_iter()
        .map(|index| candidates[index].clone())
        .collect();
    let scale_squared_q48 = lower_median(&centers, &mut cost)?;
    let artifact = Artifact {
        profile: PROFILE.into(),
        normalization: NORMALIZATION.into(),
        selection: SELECTION.into(),
        rounding: ROUNDING.into(),
        input_width: D,
        feature_width: CENTERS,
        training_rows: TRAINING_ROWS,
        training_input_digest: Digest32::of_bytes(&identity).into_array(),
        scale_squared_q48,
        centers,
    };
    let bytes = serde_json::to_vec(&artifact)?;
    if bytes.len() > MAX_ENCODER_BYTES {
        return Err("kernel artifact byte bound".into());
    }
    let encoder = Encoder {
        digest: Digest32::of_bytes(&bytes),
        bytes: bytes.into(),
        artifact: Arc::new(artifact),
    };
    cost.elapsed_nanos = started.elapsed().as_nanos();
    Ok((encoder, cost))
}

impl Encoder {
    pub(super) fn from_bytes(raw: &[u8]) -> Result<(Self, Cost)> {
        let started = Instant::now();
        if raw.is_empty() || raw.len() > MAX_ENCODER_BYTES {
            return Err("kernel artifact byte bound".into());
        }
        let artifact: Artifact = serde_json::from_slice(raw)?;
        if serde_json::to_vec(&artifact)? != raw
            || artifact.profile != PROFILE
            || artifact.normalization != NORMALIZATION
            || artifact.selection != SELECTION
            || artifact.rounding != ROUNDING
            || artifact.input_width != D
            || artifact.feature_width != CENTERS
            || artifact.training_rows != TRAINING_ROWS
            || artifact.training_input_digest == [0; 32]
            || artifact.centers.len() != CENTERS
        {
            return Err("kernel canonical profile".into());
        }
        let mut ids = BTreeSet::new();
        let mut inputs = BTreeSet::new();
        for center in &artifact.centers {
            if !valid_features(&center.features_q24)
                || !ids.insert(center.index)
                || !inputs.insert(center.input_digest)
                || center.input_digest
                    != canonical_shared_encoder_input_digest_v1(&center.features_q24).into_array()
            {
                return Err("kernel center binding".into());
            }
        }
        let mut cost = Cost::default();
        if artifact.scale_squared_q48 != lower_median(&artifact.centers, &mut cost)? {
            return Err("kernel median binding".into());
        }
        let encoder = Self {
            artifact: Arc::new(artifact),
            bytes: Arc::from(raw),
            digest: Digest32::of_bytes(raw),
        };
        cost.elapsed_nanos = started.elapsed().as_nanos();
        Ok((encoder, cost))
    }

    pub(super) fn bytes(&self) -> &[u8] {
        &self.bytes
    }
    pub(super) fn digest(&self) -> Digest32 {
        self.digest
    }
    pub(super) fn training_input_digest(&self) -> Digest32 {
        Digest32::from_array(self.artifact.training_input_digest)
    }
    pub(super) fn scale_squared_q48(&self) -> u64 {
        self.artifact.scale_squared_q48
    }
}

pub(super) struct Driver {
    encoder: Encoder,
    cost: Cost,
}

impl Driver {
    pub(super) fn new(encoder: Encoder) -> Self {
        Self {
            encoder,
            cost: Cost::default(),
        }
    }
    pub(super) fn cost(&self) -> Cost {
        self.cost
    }
}

impl SharedEncoderDriver for Driver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let started = Instant::now();
        if request.encoder_digest != self.encoder.digest
            || !valid_features(&request.input_features_q24)
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let rejected = |_| SharedEncoderDriverError::Rejected;
        self.cost.forward_calls = self
            .cost
            .forward_calls
            .checked_add(/*rhs*/ 1)
            .ok_or(SharedEncoderDriverError::Rejected)?;
        let mut values = Vec::with_capacity(CENTERS);
        for center in &self.encoder.artifact.centers {
            let squared = distance(
                &request.input_features_q24,
                &center.features_q24,
                &mut self.cost,
            )
            .map_err(rejected)?;
            values.push(
                kernel_value(self.encoder.artifact.scale_squared_q48, squared).map_err(rejected)?,
            );
            self.cost.integer_divisions = self
                .cost
                .integer_divisions
                .checked_add(/*rhs*/ 1)
                .ok_or(SharedEncoderDriverError::Rejected)?;
        }
        self.cost.elapsed_nanos = self
            .cost
            .elapsed_nanos
            .checked_add(started.elapsed().as_nanos())
            .ok_or(SharedEncoderDriverError::Rejected)?;
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: self.encoder.digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

#[cfg(test)]
#[path = "encoder_tests.rs"]
mod tests;
