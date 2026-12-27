#[path = "../examples/support/head_ridge.rs"]
mod qualification;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::io::Read;

const Q24: i64 = 1 << 24;

fn head(cell_id: &str, actions: usize) -> Value {
    json!({
        "encoder_digest": Digest32::of_bytes(b"encoder").to_string(),
        "feature_schema_digest": Digest32::of_bytes(b"feature").to_string(),
        "normalization_digest": Digest32::of_bytes(b"normalization").to_string(),
        "target_units_digest": Digest32::of_bytes(b"target units").to_string(),
        "generation": 1, "feature_width": 1,
        "action_ids": (0..actions).map(|i| format!("action:{i}")).collect::<Vec<_>>(),
        "lambda": 1.0, "prior_parameters": vec![0.0; 2 * actions],
        "cell_id": cell_id, "template_weights_q24": vec![0; actions + 2],
        "template_bias_q24": vec![0; actions + 2], "abstain_threshold_q24": 0,
        "shards": [[
            {"sample_id": Digest32::of_bytes(b"sample:left").to_string(),
             "features_q24": [-Q24], "targets_q24": vec![-Q24; actions]},
            {"sample_id": Digest32::of_bytes(b"sample:right").to_string(),
             "features_q24": [Q24], "targets_q24": vec![Q24; actions]}
        ]]
    })
}

fn without_timings(mut value: Value) -> Result<Value, Box<dyn std::error::Error>> {
    let object = value
        .as_object_mut()
        .ok_or("head response must be an object")?;
    for name in [
        "aggregation_elapsed_nanos",
        "fit_elapsed_nanos",
        "query_elapsed_nanos",
        "cell_id",
    ] {
        object.remove(name);
    }
    Ok(value)
}

#[test]
fn shared_batch_matches_single_heads_and_counts_real_encoder_calls()
-> Result<(), Box<dyn std::error::Error>> {
    let queries = json!([[-Q24], [0], [Q24]]);
    let heads = vec![
        head("cell:left", /*actions*/ 1),
        head("cell:right", /*actions*/ 2),
    ];
    let batch = qualification::run_batch(serde_json::from_value(json!({
        "heads": heads, "query_features_q24": queries,
    }))?)?;
    assert_eq!(
        (
            batch["encoder_invocations"].as_u64(),
            batch["head_evaluations"].as_u64()
        ),
        (Some(3), Some(6))
    );
    for (index, mut request) in heads.into_iter().enumerate() {
        request["query_features_q24"] = queries.clone();
        let single = qualification::run_single(serde_json::from_value(request)?)?;
        assert_eq!(
            without_timings(single)?,
            without_timings(batch["heads"][index].clone())?
        );
    }
    Ok(())
}

#[test]
fn incompatible_contracts_and_duplicate_cells_are_rejected()
-> Result<(), Box<dyn std::error::Error>> {
    for field in [
        "encoder_digest",
        "feature_schema_digest",
        "normalization_digest",
        "target_units_digest",
        "generation",
        "feature_width",
    ] {
        let mut other = head("cell:right", /*actions*/ 1);
        other[field] = if field.ends_with("digest") {
            json!(Digest32::of_bytes(b"other").to_string())
        } else {
            json!(2)
        };
        let request =
            serde_json::from_value(json!({"heads": [head("cell:left", /*actions*/ 1), other]}))?;
        assert!(
            qualification::run_batch(request)
                .unwrap_err()
                .to_string()
                .contains("contract mismatch"),
            "{field}"
        );
    }
    let repeated = head("same-cell", /*actions*/ 1);
    let request = serde_json::from_value(json!({"heads": [repeated, repeated]}))?;
    assert!(
        qualification::run_batch(request)
            .unwrap_err()
            .to_string()
            .contains("duplicate batch cell_id")
    );
    Ok(())
}

#[test]
fn query_and_capacity_boundaries_fail_closed() -> Result<(), Box<dyn std::error::Error>> {
    let mut embedded = head("cell:left", /*actions*/ 1);
    embedded["query_features_q24"] = json!([[0]]);
    let invalid = [
        json!({"heads": []}),
        json!({"heads": (0..17).map(|i| head(&format!("cell:{i}"), /*actions*/ 1)).collect::<Vec<_>>()}),
        json!({"heads": [head("cell:left", /*actions*/ 17)]}),
        json!({"heads": [embedded]}),
        json!({"heads": [head("cell:left", /*actions*/ 1)], "query_features_q24": [[0, 1]]}),
        json!({"heads": [head("cell:left", /*actions*/ 1)], "query_features_q24": [[8 * Q24 + 1]]}),
        json!({"heads": [head("cell:left", /*actions*/ 1)], "query_features_q24": vec![vec![0]; 4097]}),
    ];
    for request in invalid {
        assert!(qualification::run_batch(serde_json::from_value(request)?).is_err());
    }
    let empty = qualification::run_batch(serde_json::from_value(
        json!({"heads": [head("cell:left", /*actions*/ 1)]}),
    )?)?;
    assert_eq!(
        (
            empty["encoder_invocations"].as_u64(),
            empty["head_evaluations"].as_u64(),
            empty["heads"][0]["query_action_scores_q24"].clone()
        ),
        (Some(0), Some(0), json!([]))
    );
    Ok(())
}

#[test]
fn strict_input_rejects_unknown_fields_and_oversized_documents()
-> Result<(), Box<dyn std::error::Error>> {
    let mut unknown_head = head("cell:left", /*actions*/ 1);
    unknown_head["unexpected"] = json!(true);
    for request in [
        json!({"heads": [unknown_head]}),
        json!({"heads": [head("cell:left", /*actions*/ 1)], "unexpected": true}),
    ] {
        let bytes = serde_json::to_vec(&request)?;
        assert!(
            qualification::read_request::<qualification::BatchRequest>(bytes.as_slice()).is_err()
        );
    }
    let oversized = std::io::repeat(b' ').take(16_777_217);
    assert!(
        qualification::read_request::<qualification::BatchRequest>(oversized)
            .err()
            .expect("size rejection")
            .to_string()
            .contains("16 MiB")
    );
    Ok(())
}
