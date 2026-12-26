//! Independent FP64 checks of the pinned 1024D readouts and frozen calibration.

use crate::SemanticPredictionResultV1;
use serde_json::Value;

pub(super) fn finite(value: &Value) -> SemanticPredictionResultV1<f64> {
    value
        .as_f64()
        .filter(|v| v.is_finite())
        .ok_or_else(|| "finite observed number required".into())
}
pub(super) fn probability(value: &Value) -> SemanticPredictionResultV1<f64> {
    let n = finite(value)?;
    if !(0.0..=1.0).contains(&n) {
        return Err("observed probability outside [0,1]".into());
    }
    Ok(n)
}
fn sigmoid(x: f64) -> f64 {
    if x >= 0.0 {
        1.0 / (1.0 + (-x).exp())
    } else {
        x.exp() / (1.0 + x.exp())
    }
}

/// The clipping here is the existing frozen calibration's declared logit
/// transform. Original signed features and raw scores are never overwritten.
pub(super) fn calibrated_score(mapping: &Value, raw: f64) -> SemanticPredictionResultV1<f64> {
    let p = raw.clamp(1e-6, 1.0 - 1e-6);
    let logit = finite(&mapping["slope"])? * (p.ln() - (-p).ln_1p()) + finite(&mapping["bias"])?;
    if !logit.is_finite() {
        return Err("calibration produced nonfinite logit".into());
    }
    Ok(sigmoid(logit))
}

pub(super) fn reproduce_readout(
    checkpoint: &Value,
    row: &Value,
) -> SemanticPredictionResultV1<f64> {
    let features = row["features"]
        .as_array()
        .ok_or("full observed features missing")?;
    if features.len() != 1024 {
        return Err("complete original 1024D features required".into());
    }
    let heads = checkpoint["heads"]
        .as_array()
        .ok_or("frozen readouts missing")?;
    if heads.len() != 2 {
        return Err("exact two frozen readouts required".into());
    }
    let mut score = 0.0;
    for head in heads {
        if head["kind"] != "trained_frozen_feature_logistic_readout"
            || head["base_sha256"] != checkpoint["base_sha256"]
            || head["feature_count"] != 1024
        {
            return Err("actual readout feature basis changed".into());
        }
        if ["scale", "mean", "coefficients"]
            .iter()
            .any(|name| head[*name].as_array().map(Vec::len) != Some(1024))
        {
            return Err("complete original readout vectors required".into());
        }
        let mut total = 0.0;
        for (index, feature) in features.iter().enumerate() {
            let x = finite(feature)?;
            if f64::from(x as f32) != x {
                return Err("original FP32 feature value changed".into());
            }
            let scale = finite(&head["scale"][index])?;
            if scale <= 0.0 {
                return Err("invalid readout normalization scale".into());
            }
            total +=
                (x - finite(&head["mean"][index])?) / scale * finite(&head["coefficients"][index])?;
        }
        let logit = finite(&head["bias"])? + total;
        if !logit.is_finite() {
            return Err("actual readout logit is nonfinite".into());
        }
        score += sigmoid(logit) / 2.0;
    }
    Ok(score)
}
