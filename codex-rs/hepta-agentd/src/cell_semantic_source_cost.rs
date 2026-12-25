//! Recompute this request's real forward/token charges from the ordered source
//! operations, including monotonic cumulative counters across earlier work.

use super::SemanticInferenceCostV1;
use super::SemanticPredictionResultV1;

pub(super) fn require_actual_cost(
    operations: &[serde_json::Value],
    request_id: &str,
    reported: &SemanticInferenceCostV1,
) -> SemanticPredictionResultV1<()> {
    let mut previous = SemanticInferenceCostV1 {
        assessments: 0,
        forward_passes: 0,
        input_tokens: 0,
    };
    let mut actual = previous.clone();
    let mut features = 0;
    let mut readouts = 0;
    for operation in operations {
        let counters: SemanticInferenceCostV1 =
            serde_json::from_value(operation["counters"].clone())?;
        let delta = SemanticInferenceCostV1 {
            assessments: counters
                .assessments
                .checked_sub(previous.assessments)
                .ok_or("assessment counter rollback")?,
            forward_passes: counters
                .forward_passes
                .checked_sub(previous.forward_passes)
                .ok_or("forward counter rollback")?,
            input_tokens: counters
                .input_tokens
                .checked_sub(previous.input_tokens)
                .ok_or("token counter rollback")?,
        };
        if counters.assessments > 128
            || counters.forward_passes > 128
            || counters.input_tokens > 65536
        {
            return Err("source operations exceeded their frozen service budget".into());
        }
        if operation["context"]["request_id"] == request_id {
            match operation["kind"].as_str() {
                Some("model_features") => {
                    let tokens = operation["prompt_token_ids"]
                        .as_array()
                        .ok_or("original token IDs absent")?;
                    if !(1..=512).contains(&tokens.len())
                        || tokens.iter().any(|id| id.as_u64().is_none())
                        || operation["prompt_tokens"].as_u64() != Some(tokens.len() as u64)
                        || delta
                            != (SemanticInferenceCostV1 {
                                assessments: 1,
                                forward_passes: 1,
                                input_tokens: tokens.len() as u64,
                            })
                    {
                        return Err("actual feature operation does not charge one measured forward and its exact prompt".into());
                    }
                    features += 1;
                }
                Some("trained_pred_readout") => {
                    if delta
                        != (SemanticInferenceCostV1 {
                            assessments: 0,
                            forward_passes: 0,
                            input_tokens: 0,
                        })
                    {
                        return Err("readout unexpectedly changed model forward counters".into());
                    }
                    readouts += 1;
                }
                _ => return Err("unreported inference operation for this request".into()),
            }
            actual.assessments += delta.assessments;
            actual.forward_passes += delta.forward_passes;
            actual.input_tokens += delta.input_tokens;
        }
        previous = counters;
    }
    if actual != *reported || features != 2 || readouts != 2 {
        return Err(
            "response cost does not equal the original two feature forwards and two readouts"
                .into(),
        );
    }
    Ok(())
}
