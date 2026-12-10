//! Complete, cut, counterfactual, and flat comparisons use the same receiver.
use std::path::Path;

use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use super::contract::Meter;
use super::contract::Q;
use super::contract::Result;
use super::contract::Times;
use super::contract::timed;
use super::contract::write_json;
use super::fit::cold;
use super::fit::fit;
use super::fit::fixed_head;
use super::fit::sample;
use super::fixture::InputPair;
use super::fixture::Split;
use super::fixture::receiver_inputs;
use super::fixture::target;
use super::message::Encoder;
use super::message::Encoding;
use super::message::emit;
use super::message::evaluate;

#[derive(Clone, Copy, Debug)]
pub enum Arm {
    Intact,
    Cut,
    Mismatched,
    Flat,
}
impl Arm {
    pub fn name(self) -> &'static str {
        match self {
            Self::Intact => "intact",
            Self::Cut => "cut",
            Self::Mismatched => "mismatched",
            Self::Flat => "flat",
        }
    }
}
pub enum Sender<'a> {
    Trained(&'a CellHeadV1),
    Unavailable,
}

fn features(
    arm: Arm,
    sender: &Sender<'_>,
    receiver: &CellHeadV1,
    inputs: &[InputPair],
    meter: &Meter,
) -> Result<(Vec<SharedFeatureBatchV1>, Vec<Value>)> {
    let messages = match arm {
        Arm::Flat => vec![],
        Arm::Intact | Arm::Cut | Arm::Mismatched => match sender {
            Sender::Trained(head) => emit(head, inputs, meter)?,
            Sender::Unavailable => return Err("sender fit failed; no substituted model".into()),
        },
    };
    let mut encoder = Encoder::new(Encoding::SparsePair, receiver.generation(), meter)?;
    let mut batches = Vec::with_capacity(inputs.len());
    let mut trace = Vec::with_capacity(inputs.len());
    for (index, input) in inputs.iter().enumerate() {
        let (message, value) = match arm {
            Arm::Intact => (Some(&messages[index]), messages[index].value()),
            Arm::Cut => (Some(&messages[index]), 0),
            Arm::Mismatched => {
                let message = &messages[(37 * index + 17) % inputs.len()];
                (Some(message), message.value())
            }
            Arm::Flat => (None, input.a_q24),
        };
        let matches = message.map(|value| value.matches(input));
        match arm {
            Arm::Intact | Arm::Cut if matches != Some(true) => {
                return Err("same-row message binding".into());
            }
            Arm::Mismatched if matches != Some(false) => {
                return Err("counterfactual permutation binding".into());
            }
            Arm::Intact | Arm::Cut | Arm::Mismatched | Arm::Flat => {}
        }
        let batch = encoder.encode(input.index, vec![value, input.b_q24], receiver.cell_id())?;
        trace.push(json!({
            "recipient_row_digest": input.digest().to_string(), "recipient_index": input.index,
            "original_source_message": message, "source_matches_recipient": matches,
            "intervention": arm.name(), "used_message_q24": value, "local_b_q24": input.b_q24,
            "receiver_input_digest": batch.input_digest().to_string(),
            "receiver_feature_digest": batch.feature_digest().to_string(),
            "receiver_features_q24": batch.feature_vector_q24(), "receiver_generation": batch.generation().get()
        }));
        batches.push(batch);
    }
    Ok((batches, trace))
}

pub fn run(
    arm: Arm,
    sender: &Sender<'_>,
    source: Digest32,
    heldout_source: Digest32,
    directory: &Path,
    meter: &Meter,
    times: &mut Times,
) -> Result<Value> {
    let parent = fixed_head(
        "cell-b",
        Encoding::SparsePair,
        &[0, 0],
        /*action_bias*/ 0,
    )?;
    let train = receiver_inputs(Split::Training);
    let (batches, train_trace) = timed(times, "training_message_and_features", || {
        features(arm, sender, &parent, &train, meter)
    })?;
    timed(times, "training_trace_write", || {
        write_json(&directory.join("training-flow.json"), &train_trace)?;
        Ok(())
    })?;
    let samples: Vec<_> = train
        .iter()
        .zip(batches)
        .map(|(input, batch)| sample(input, source, batch, target(input)))
        .collect();
    let fitted = fit(
        parent,
        &samples,
        &directory.join("artifact.json"),
        meter,
        times,
    )?;
    let heldout = receiver_inputs(Split::Heldout);
    let (batches, mut trace) = timed(times, "heldout_message_and_features", || {
        features(arm, sender, &fitted.head, &heldout, meter)
    })?;
    let samples: Vec<_> = heldout
        .iter()
        .zip(batches)
        .map(|(input, batch)| sample(input, heldout_source, batch, target(input)))
        .collect();
    let evaluation = timed(times, "native_heldout_evaluation", || {
        meter.hit("native_evaluate_holdout_calls");
        Ok(fitted.fit.evaluate_holdout(&fitted.head, &samples)?)
    })?;
    let (sse, absolute_sum, changed_features, changed_predictions) = timed(
        times,
        "native_trace_and_zero_intervention",
        || {
            let mut encoder = Encoder::new(Encoding::SparsePair, fitted.head.generation(), meter)?;
            let (mut sse, mut absolute_sum, mut changed_features, mut changed_predictions) =
                (0_u128, 0_u128, 0, 0);
            for ((input, sample), row) in heldout.iter().zip(&samples).zip(&mut trace) {
                let output = evaluate(
                    &fitted.head,
                    &sample.features,
                    meter,
                    "receiver_trace_head_calls",
                )?;
                let zero =
                    encoder.encode(input.index, vec![0, input.b_q24], fitted.head.cell_id())?;
                let intervened = evaluate(
                    &fitted.head,
                    &zero,
                    meter,
                    "receiver_intervention_head_calls",
                )?;
                if output.value_q24 != 0 || output.uncertainty_q24 != 0 {
                    return Err("unexpected value or uncertainty".into());
                }
                let error = (i128::from(output.action_logits_q24[0]) - i128::from(target(input)))
                    .unsigned_abs();
                sse += error * error;
                absolute_sum += error;
                changed_features +=
                    usize::from(sample.features.feature_vector_q24() != zero.feature_vector_q24());
                changed_predictions +=
                    usize::from(output.action_logits_q24 != intervened.action_logits_q24);
                row["native_prediction_q24"] = json!(output.action_logits_q24[0]);
                row["evaluation_target_q24"] = json!(target(input));
                row["zero_message_intervention"] = json!({"input_digest": zero.input_digest().to_string(),
                "feature_digest": zero.feature_digest().to_string(), "features_q24": zero.feature_vector_q24(),
                "native_prediction_q24": intervened.action_logits_q24[0]});
            }
            Ok((sse, absolute_sum, changed_features, changed_predictions))
        },
    )?;
    if sse != evaluation.squared_error_q48 {
        return Err("native heldout and trace SSE disagree".into());
    }
    timed(times, "heldout_trace_write", || {
        write_json(&directory.join("heldout-flow.json"), &trace)?;
        Ok(())
    })?;
    let paired_rows: Vec<_> = trace
        .iter()
        .map(|row| {
            json!({"index": row["recipient_index"],
        "prediction_q24": row["native_prediction_q24"], "target_q24": row["evaluation_target_q24"]})
        })
        .collect();
    Ok(
        json!({"fit": fitted.report, "changed_parameters": fitted.changed, "rows": heldout.len(),
        "squared_error_q48": sse.to_string(), "absolute_error_sum_q24": absolute_sum.to_string(),
        "action_mse": sse as f64 / (heldout.len() as f64 * (Q as f64).powi(2)),
        "action_mae": absolute_sum as f64 / (heldout.len() as f64 * Q as f64), "paired_rows": paired_rows,
        "native_holdout_head_calls": evaluation.rows, "changed_features_under_zero_message": changed_features,
        "changed_predictions_under_zero_message": changed_predictions, "authority": "DENY_ALL"}),
    )
}

pub fn dyadic(directory: &Path, meter: &Meter, times: &mut Times) -> Result<Value> {
    let a = fixed_head("cell-a", Encoding::Scalar, &[Q / 2], /*action_bias*/ 0)?;
    let b = fixed_head(
        "cell-b",
        Encoding::Pair,
        &[2 * Q, Q],
        /*action_bias*/ 0,
    )?;
    let flat = fixed_head("cell-b", Encoding::Pair, &[Q, Q], /*action_bias*/ 0)?;
    let a = cold(
        &CellHeadArtifactV1::from_head(a),
        &directory.join("sender.json"),
        meter,
        times,
    )?;
    let b = cold(
        &CellHeadArtifactV1::from_head(b),
        &directory.join("receiver.json"),
        meter,
        times,
    )?;
    let flat = cold(
        &CellHeadArtifactV1::from_head(flat),
        &directory.join("folded.json"),
        meter,
        times,
    )?;
    let rows = receiver_inputs(Split::Heldout);
    let messages = emit(&a, &rows, meter)?;
    let mut encoder = Encoder::new(Encoding::Pair, b.generation(), meter)?;
    let mut trace = Vec::new();
    let mut exact = true;
    for (input, message) in rows.iter().zip(&messages) {
        let chained_input =
            encoder.encode(input.index, vec![message.value(), input.b_q24], b.cell_id())?;
        let folded_input =
            encoder.encode(input.index, vec![input.a_q24, input.b_q24], flat.cell_id())?;
        let chained = evaluate(&b, &chained_input, meter, "receiver_trace_head_calls")?;
        let folded = evaluate(&flat, &folded_input, meter, "folded_native_head_calls")?;
        exact &= chained.action_logits_q24 == folded.action_logits_q24
            && folded.action_logits_q24[0] == input.a_q24 + input.b_q24;
        trace.push(json!({"input": input, "message": message, "chained_input_digest": chained_input.input_digest().to_string(),
            "chained_feature_digest": chained_input.feature_digest().to_string(), "chained_q24": chained.action_logits_q24[0],
            "chained_features_q24": chained_input.feature_vector_q24(),
            "folded_input_digest": folded_input.input_digest().to_string(), "folded_feature_digest": folded_input.feature_digest().to_string(),
            "folded_features_q24": folded_input.feature_vector_q24(),
            "folded_q24": folded.action_logits_q24[0]}));
    }
    write_json(&directory.join("dyadic-flow.json"), &trace)?;
    Ok(
        json!({"rows": rows.len(), "every_output_exact": exact, "trained": false,
        "meaning": "fixed affine reparameterization control, not additional expressive power", "authority": "DENY_ALL"}),
    )
}

/// Compare aligned actual native predictions, without selecting a model or
/// introducing a quality gate. Positive loss deltas mean worse than intact.
pub fn compare(attempts: &[Value]) -> Result<Value> {
    let reference = attempts.first().ok_or("missing intact attempt")?;
    let reference_rows = reference["result"]["paired_rows"]
        .as_array()
        .ok_or("missing intact rows")?;
    let mut comparisons = Vec::new();
    for attempt in attempts.iter().take(4).skip(1) {
        let rows = attempt["result"]["paired_rows"]
            .as_array()
            .ok_or("missing comparison rows")?;
        if rows.len() != reference_rows.len() {
            return Err("paired row count mismatch".into());
        }
        let (mut squared_delta, mut absolute_delta) = (0_i128, 0_i128);
        let mut differences = Vec::new();
        for (row, baseline) in rows.iter().zip(reference_rows) {
            if row["index"] != baseline["index"] || row["target_q24"] != baseline["target_q24"] {
                return Err("paired row identity/target mismatch".into());
            }
            let observed = i128::from(
                row["prediction_q24"]
                    .as_i64()
                    .ok_or("comparison prediction")?,
            );
            let intact = i128::from(
                baseline["prediction_q24"]
                    .as_i64()
                    .ok_or("intact prediction")?,
            );
            let target = i128::from(row["target_q24"].as_i64().ok_or("comparison target")?);
            let error = observed - target;
            let reference_error = intact - target;
            let square = error * error - reference_error * reference_error;
            let absolute = error.abs() - reference_error.abs();
            squared_delta += square;
            absolute_delta += absolute;
            differences.push(json!({"index": row["index"], "prediction_delta_q24": (observed - intact).to_string(),
                "squared_error_delta_q48": square.to_string(), "absolute_error_delta_q24": absolute.to_string()}));
        }
        let reported = |item: &Value, key: &str| -> Result<i128> {
            Ok(item["result"][key]
                .as_str()
                .ok_or("missing exact aggregate")?
                .parse()?)
        };
        if squared_delta
            != reported(attempt, "squared_error_q48")? - reported(reference, "squared_error_q48")?
            || absolute_delta
                != reported(attempt, "absolute_error_sum_q24")?
                    - reported(reference, "absolute_error_sum_q24")?
        {
            return Err("paired differences disagree with native aggregates".into());
        }
        comparisons.push(json!({"arm": attempt["directory"], "reference": "intact", "rows": differences,
            "squared_error_sum_delta_q48": squared_delta.to_string(), "absolute_error_sum_delta_q24": absolute_delta.to_string()}));
    }
    Ok(
        json!({"status": "complete", "direction": "other arm minus intact", "comparisons": comparisons,
        "selection": "none; descriptive only", "authority": "DENY_ALL"}),
    )
}
