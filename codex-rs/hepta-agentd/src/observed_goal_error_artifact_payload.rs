//! A separate signed-feature ABI. FP64LE is authoritative; JSON is descriptive.

use super::ObservedGoalErrorModelV1;
use crate::SemanticPredictionResultV1;
use codex_hepta_types::Digest32;

pub const OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1: &str =
    "hepta.observed-goal-error.research-artifact.signed-f32-f64.v1";

pub fn observed_goal_error_artifact_bytes_v1(
    model: &ObservedGoalErrorModelV1,
) -> SemanticPredictionResultV1<Vec<u8>> {
    model.validate()?;
    let description = serde_json::to_vec(model)?;
    let mut bytes = OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1.as_bytes().to_vec();
    bytes.extend_from_slice(&(description.len() as u64).to_le_bytes());
    bytes.extend_from_slice(&description);
    bytes.extend_from_slice(&model.parameter_bytes());
    Ok(bytes)
}

pub(super) fn decode(bytes: &[u8]) -> SemanticPredictionResultV1<ObservedGoalErrorModelV1> {
    if bytes.len() > 1024 * 1024 {
        return Err("bounded research head required".into());
    }
    let data = bytes
        .strip_prefix(OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1.as_bytes())
        .ok_or("research head ABI differs")?;
    let size = usize::try_from(u64::from_le_bytes(
        data.get(..8)
            .ok_or("research head length missing")?
            .try_into()?,
    ))?;
    let end = 8_usize
        .checked_add(size)
        .ok_or("research head length overflow")?;
    let mut model: ObservedGoalErrorModelV1 = serde_json::from_slice(
        data.get(8..end)
            .ok_or("research head description incomplete")?,
    )?;
    model.restore_parameters(data.get(end..).ok_or("research head parameters missing")?)?;
    if observed_goal_error_artifact_bytes_v1(&model)? != bytes {
        return Err("research head encoding is not canonical".into());
    }
    Ok(model)
}

pub(super) fn compatibility(
    model: &ObservedGoalErrorModelV1,
) -> SemanticPredictionResultV1<Digest32> {
    Ok(Digest32::of_bytes(&serde_json::to_vec(&(
        OBSERVED_GOAL_ERROR_ARTIFACT_PROFILE_V1,
        super::model::RECIPE,
        model.encoder(),
        model.original_checkpoint()?.to_string(),
        model.original_readout()?.to_string(),
    ))?))
}

pub(super) fn normalization(model: &ObservedGoalErrorModelV1) -> Digest32 {
    let numbers = model
        .mean
        .iter()
        .chain(&model.scale)
        .flat_map(|value| value.to_le_bytes())
        .collect::<Vec<_>>();
    Digest32::of_parts(&[
        b"hepta.observed-goal-error.frozen-normalization.v1",
        &numbers,
    ])
}
