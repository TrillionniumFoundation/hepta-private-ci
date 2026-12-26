//! Native numerical successor after the original configuration/input/frontier checks.
//! Decode the complete reply before changing any successor vector.

use codex_utils_hia_native::NativeAbiError;

use super::ELIGIBILITY_L1;
use super::H;
use super::Q;
use super::SparseCheckpoint;
use super::SparseConfig;
use super::SparseError;
use super::SparseTick;

const SOURCE_HEADER: usize = 104;
const OUTPUT_HEADER: usize = 40;
const WORKSPACE_HEADER: usize = 32;

pub(super) struct Metrics {
    pub(super) projections: u32,
    pub(super) active_fraction_ppm: u32,
    pub(super) prediction_error_q24: i64,
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, SparseError> {
    bytes
        .get(offset..offset + 8)
        .and_then(|value| value.try_into().ok())
        .map(u64::from_le_bytes)
        .ok_or(SparseError::NativeBoundary)
}

pub(super) fn compute(
    config: &SparseConfig,
    input: &SparseTick,
    previous: Option<&SparseCheckpoint>,
    next: &mut SparseCheckpoint,
) -> Result<Metrics, SparseError> {
    compute_with(
        config,
        input,
        previous,
        next,
        codex_utils_hia_native::neuron_sparse,
    )
}

fn compute_with(
    config: &SparseConfig,
    input: &SparseTick,
    previous: Option<&SparseCheckpoint>,
    next: &mut SparseCheckpoint,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Metrics, SparseError> {
    let width = config.width;
    if !(5..=256).contains(&width)
        || config.top_k > width / 5
        || config.top_k * 100 < width
        || config.inhibition.len() > 4096
        || input.drive_q24.len() != width
        || input.prediction_q24.len() != width
        || previous.is_some_and(|prior| {
            [
                &prior.temporal,
                &prior.activation,
                &prior.activity,
                &prior.threshold,
                &prior.eligibility,
            ]
            .iter()
            .any(|values| values.len() != width)
        })
    {
        return Err(SparseError::NativeBoundary);
    }
    let mut frame = Vec::with_capacity(SOURCE_HEADER + width * 56 + config.inhibition.len() * 24);
    for value in [
        1,
        width as u64,
        config.top_k as u64,
        config.inhibition.len() as u64,
        u64::from(previous.is_some()),
        config.temporal_decay_q24 as u64,
        config.inhibition_gain_q24 as u64,
        config.activity_decay_q24 as u64,
        config.target_activity_q24 as u64,
        config.threshold_rate_q24 as u64,
        config.eligibility_decay_q24 as u64,
        config.threshold_min_q24 as u64,
        config.threshold_max_q24 as u64,
    ] {
        frame.extend_from_slice(&value.to_le_bytes());
    }
    for values in [&input.drive_q24, &input.prediction_q24] {
        for value in values {
            frame.extend_from_slice(&value.to_le_bytes());
        }
    }
    if let Some(prior) = previous {
        for values in [
            &prior.temporal,
            &prior.activation,
            &prior.activity,
            &prior.threshold,
            &prior.eligibility,
        ] {
            for value in values {
                frame.extend_from_slice(&value.to_le_bytes());
            }
        }
    } else {
        frame.resize(SOURCE_HEADER + width * 56, /*value*/ 0);
    }
    for edge in &config.inhibition {
        for value in [
            edge.source as u64,
            edge.target as u64,
            edge.weight_q24 as u64,
        ] {
            frame.extend_from_slice(&value.to_le_bytes());
        }
    }
    let mut output = vec![0xa5; OUTPUT_HEADER + width * 40];
    let mut workspace = vec![0x5a; WORKSPACE_HEADER + width * 56];
    let written = invoke(&frame, &mut output, &mut workspace)
        .map_err(|_| SparseError::NativeBoundary)? as usize;
    if written != output.len()
        || word(&output, /*offset*/ 0)? != 1
        || word(&output, /*offset*/ 8)? != width as u64
    {
        return Err(SparseError::NativeBoundary);
    }
    let projections = word(&output, /*offset*/ 16)?;
    let active_fraction = word(&output, /*offset*/ 24)?;
    let prediction_error = word(&output, /*offset*/ 32)?;
    if projections > (2 * width + config.top_k + 1) as u64
        || active_fraction > 1_000_000
        || prediction_error > (2 * H) as u64
    {
        return Err(SparseError::NativeBoundary);
    }
    let mut temporal = Vec::with_capacity(width);
    let mut activation = Vec::with_capacity(width);
    let mut activity = Vec::with_capacity(width);
    let mut threshold = Vec::with_capacity(width);
    let mut eligibility = Vec::with_capacity(width);
    for index in 0..width {
        let offset = OUTPUT_HEADER + index * 40;
        let h = word(&output, offset)? as i64;
        let a = word(&output, offset + 8)? as i64;
        let r = word(&output, offset + 16)? as i64;
        let theta = word(&output, offset + 24)? as i64;
        let e = word(&output, offset + 32)? as i64;
        if !(-H..=H).contains(&h)
            || !(0..=H).contains(&a)
            || !(0..=Q).contains(&r)
            || !(config.threshold_min_q24..=config.threshold_max_q24).contains(&theta)
            || !(-ELIGIBILITY_L1..=ELIGIBILITY_L1).contains(&e)
        {
            return Err(SparseError::NativeBoundary);
        }
        temporal.push(h);
        activation.push(a);
        activity.push(r);
        threshold.push(theta);
        eligibility.push(e);
    }
    let active_count = activation.iter().filter(|&&value| value > 0).count();
    if active_count > config.top_k
        || active_fraction != (active_count * 1_000_000 / width) as u64
        || eligibility.iter().map(|value| value.abs()).sum::<i64>() > ELIGIBILITY_L1
    {
        return Err(SparseError::NativeBoundary);
    }
    next.temporal = temporal;
    next.activation = activation;
    next.activity = activity;
    next.threshold = threshold;
    next.eligibility = eligibility;
    Ok(Metrics {
        projections: projections as u32,
        active_fraction_ppm: active_fraction as u32,
        prediction_error_q24: prediction_error as i64,
    })
}

#[cfg(test)]
#[path = "sparse_native_tests.rs"]
mod tests;
