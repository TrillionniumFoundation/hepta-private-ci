use super::*;
use pretty_assertions::assert_eq;

fn proofless_fixture() -> Value {
    let mut request = fixture();
    request["profile"] = json!("hepta.head-charpoly-psd.row-oracle.research.v1");
    for shard in request["shards"].as_array_mut().unwrap() {
        shard.as_object_mut().unwrap().remove("transform");
        shard.as_object_mut().unwrap().remove("exact_psd");
    }
    request
}

#[test]
fn charpoly_profile_preserves_complete_candidate_and_original_objective() {
    let old = run(&fixture()).unwrap();
    let proofless = run(&proofless_fixture()).unwrap();
    assert_eq!(
        proofless["profile"],
        "hepta.head-charpoly-psd.row-oracle-result.research.v1"
    );
    for field in [
        "candidate",
        "contract_digest",
        "objective_digest",
        "prior_digest",
        "source_head_digest",
        "sample_count",
        "sample_ids",
        "gram_q48_decimal",
        "rhs_q48_decimal",
        "maximum_normal_residual_q72_decimal",
        "per_action_error_upper_q24_decimal",
        "delta_squared_q48_decimal",
        "central_row_oracle",
        "head_installed",
        "action_execution_allowed",
    ] {
        assert_eq!(proofless[field], old[field], "{field}");
    }
    assert_ne!(proofless["statistics_digest"], old["statistics_digest"]);
    for shard in proofless["shards"].as_array().unwrap() {
        assert_eq!(shard["admission"], "characteristic_polynomial");
        assert!(shard["psd_rank"].as_u64().is_some());
        assert!(shard["verification_primes"].as_u64().is_some());
    }
    for shard in old["shards"].as_array().unwrap() {
        assert!(shard.get("psd_rank").is_none());
        assert!(shard.get("verification_primes").is_none());
    }
}

#[test]
fn charpoly_profile_rejects_witness_field_presence_even_when_null() {
    for field in ["transform", "exact_psd"] {
        let mut request = proofless_fixture();
        request["shards"][0][field] = Value::Null;
        let error = run(&request).unwrap_err().to_string();
        assert!(
            error.contains("charpoly profile does not accept PSD witness fields"),
            "{error}"
        );
    }
    let mut request = proofless_fixture();
    request["shards"][0]["transform"] = json!([1]);
    assert!(run(&request).is_err());
    request = proofless_fixture();
    request["shards"][0]["exact_psd"] = json!({"transform":[], "diagonal":[]});
    assert!(run(&request).is_err());
}

#[test]
fn charpoly_profile_rejects_non_psd_and_stale_or_inconsistent_rows() {
    let mut request = proofless_fixture();
    request["shards"][0]["gram_q48_decimal"][0] = json!("-1");
    let error = run(&request).unwrap_err().to_string();
    assert!(error.contains("NegativeCoefficient"), "{error}");
    for field in ["contract_digest", "source_head_digest"] {
        request = proofless_fixture();
        request["shards"][0][field] = json!(Digest32::of_bytes(b"stale").to_string());
        assert!(run(&request).is_err());
    }
    request = proofless_fixture();
    request["central_rows"][0]["targets_q24"][0] = json!(1);
    assert!(run(&request).is_err());
    request = proofless_fixture();
    request["shards"][0]["gram_q48_decimal"][0] = json!("+0");
    assert!(run(&request).is_err());
}
