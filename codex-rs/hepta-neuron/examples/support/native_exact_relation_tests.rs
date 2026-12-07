use super::*;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use num_bigint::BigInt;
use pretty_assertions::assert_eq;

fn head(generation: u64, weights: Vec<i64>, bias: Vec<i64>) -> Result<CellHeadV1> {
    let cell = StableId::new("exact-fixture")?;
    let generation = Generation::new(generation)?;
    let encoder = Digest32::of_bytes(b"exact-encoder");
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 1, /*action_width*/ 2, &weights,
        &bias, Q,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 1, /*action_width*/ 2,
        weights, bias, Q,
    )?)
}

fn fixture() -> Result<(Input, CellHeadV1, CellHeadV1, Value)> {
    let source: Input = serde_json::from_value(json!({
        "profile":"native-dual-head-study-v1","encoder_context":"exact-encoder","source_context":"synthetic",
        "input_width":1,"action_width":2,"parent_action_weights_q24":[0,0],"parent_action_bias_q24":[0,0],
        "ridge":2.0,"maximum_solver_payload_bytes":1,"maximum_solver_multiply_adds":1,
        "train":[{"id":"left","features_q24":[-Q],"action":0},{"id":"right","features_q24":[Q],"action":1}],
        "validation":[{"id":"middle","features_q24":[0],"action":1}]
    }))?;
    let parent = head(
        /*generation*/ 1,
        vec![0, 0, 0, 0],
        vec![0, 0, 0, Q / 2],
    )?;
    let candidate = head(
        /*generation*/ 2,
        vec![-Q / 4, Q / 4, 0, 0],
        vec![Q / 4, Q / 4, 0, Q / 2],
    )?;
    let observed = json!({"parent_train":[[0,0],[0,0]],"parent_validation":[[0,0]],
        "candidate_train":[[Q/2,0],[0,Q/2]],"candidate_validation":[[Q/4,Q/4]]});
    Ok((source, parent, candidate, observed))
}

fn exact(value: &Value, name: &str, numerator: i128, denominator: i128) -> Result<()> {
    let n: BigInt = value[name]["numerator"]
        .as_str()
        .ok_or("numerator")?
        .parse()?;
    let d: BigInt = value[name]["denominator"]
        .as_str()
        .ok_or("denominator")?
        .parse()?;
    assert_eq!(n * BigInt::from(denominator), d * BigInt::from(numerator));
    Ok(())
}

#[test]
fn analytic_minimum_and_one_quantum_gap_are_exact() -> Result<()> {
    let (source, parent, candidate, observed) = fixture()?;
    let result = verify(
        &source,
        &parent,
        &candidate,
        &observed,
        &observed,
        "native_successor",
    )?;
    exact(
        &result,
        "objective",
        /*numerator*/ 1,
        /*denominator*/ 1,
    )?;
    exact(
        &result,
        "objective_gap_upper_bound",
        /*numerator*/ 0,
        /*denominator*/ 1,
    )?;
    let changed = head(
        /*generation*/ 2,
        vec![-Q / 4 + 1, Q / 4, 0, 0],
        vec![Q / 4, Q / 4, 0, Q / 2],
    )?;
    let mut scores = observed.clone();
    scores["candidate_train"][0][0] = json!(Q / 2 - 1);
    scores["candidate_train"][1][0] = json!(1);
    let result = verify(
        &source,
        &parent,
        &changed,
        &observed,
        &scores,
        "native_successor",
    )?;
    exact(
        &result,
        "objective",
        i128::from(Q) * i128::from(Q) + 4,
        i128::from(Q) * i128::from(Q),
    )?;
    exact(
        &result,
        "objective_gap_upper_bound",
        /*numerator*/ 8,
        i128::from(Q) * i128::from(Q),
    )?;
    Ok(())
}

#[test]
fn observed_scores_and_generation_modes_cannot_be_silently_relabelled() -> Result<()> {
    let (source, parent, candidate, mut scores) = fixture()?;
    scores["candidate_validation"][0][0] = json!(false);
    assert!(
        verify(
            &source,
            &parent,
            &candidate,
            &scores,
            &scores,
            "native_successor"
        )
        .is_err()
    );
    let (_, _, candidate, scores) = fixture()?;
    assert!(
        verify(
            &source,
            &parent,
            &candidate,
            &scores,
            &scores,
            "standalone_parameter_readback"
        )
        .is_err()
    );
    let same = head(
        /*generation*/ 1,
        candidate.weights_q24().to_vec(),
        candidate.bias_q24().to_vec(),
    )?;
    let mapped = json!({"parent_train":scores["candidate_train"],"parent_validation":scores["candidate_validation"]});
    assert!(
        verify(
            &source,
            &parent,
            &same,
            &scores,
            &mapped,
            "native_successor"
        )
        .is_err()
    );
    let result = verify(
        &source,
        &parent,
        &same,
        &scores,
        &mapped,
        "standalone_parameter_readback",
    )?;
    assert_eq!(result["model_update_lineage_verified"], json!(false));
    Ok(())
}

#[test]
fn legal_parameter_combinations_with_illegal_outputs_are_refused() -> Result<()> {
    let (mut source, _, candidate, scores) = fixture()?;
    source.parent_action_weights_q24[0] = 8 * Q;
    source.train[0].features_q24[0] = 8 * Q;
    let parent = head(
        /*generation*/ 1,
        vec![8 * Q, 0, 0, 0],
        vec![0, 0, 0, Q / 2],
    )?;
    let error = verify(
        &source,
        &parent,
        &candidate,
        &scores,
        &scores,
        "native_successor",
    )
    .expect_err("output bound");
    assert_eq!(error.to_string(), "native output range refusal");
    Ok(())
}

#[test]
fn binary64_ridge_is_exact_including_smallest_subnormal() -> Result<()> {
    let (a, b) = math::ridge_fraction(/*value*/ 0.01)?;
    assert_eq!(
        a * BigInt::from(/*n*/ 576460752303423488_u64),
        b * BigInt::from(/*n*/ 5764607523034235_u64)
    );
    let (a, b) = math::ridge_fraction(f64::from_bits(/*v*/ 1))?;
    assert_eq!(a, BigInt::from(/*n*/ 1));
    assert_eq!(b, BigInt::from(/*n*/ 1) << 1074_usize);
    assert!(math::ridge_fraction(f64::NAN).is_err());
    assert!(math::ridge_fraction(/*value*/ 0.0).is_err());
    Ok(())
}
