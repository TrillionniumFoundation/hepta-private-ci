use super::*;
use pretty_assertions::assert_eq;

fn fixture() -> Value {
    serde_json::from_str(include_str!(
        "../../../../research/pft_boundary_solver_20261214/psd_sum_replay/request.json"
    ))
    .unwrap()
}

fn run(request: &Value) -> Result<Value, Box<dyn std::error::Error>> {
    plan(&serde_json::to_vec(request)?)
}

#[test]
fn mixed_declared_sources_compile_and_match_central_rows() {
    let request = fixture();
    let result = run(&request).unwrap();
    assert_eq!(result["sample_count"], 3);
    assert_eq!(result["source_digests"].as_array().unwrap().len(), 3);
    assert_eq!(
        result["central_row_oracle"]["complete_solution_equal"],
        true
    );
    assert_eq!(result["central_row_oracle"]["sample_coverage_equal"], true);
    assert_eq!(
        result["candidate"]["generation"],
        request["contract"]["generation"]
    );
    assert_eq!(
        result["source_head_digest"],
        request["prior"]["head_digest"]
    );
    assert_eq!(
        (
            result["head_installed"].clone(),
            result["action_execution_allowed"].clone()
        ),
        (json!(false), json!(false))
    );
    let q = 1_i64 << 24;
    // Independent rational solution: action 1 is (48/71, 0, 31/71).
    let weight = (48 * q + 35) / 71;
    let bias = (31 * q + 35) / 71;
    assert_eq!(
        result["candidate"]["weights_q24"],
        json!([weight, 0, -weight, 0, q / 4, 0, 0, q / 8])
    );
    assert_eq!(
        result["candidate"]["bias_q24"],
        json!([bias, -bias, q / 8, q / 4])
    );
}

#[test]
fn every_shard_requires_the_same_contract_and_base() {
    for field in ["contract_digest", "source_head_digest"] {
        let mut request = fixture();
        request["shards"][1][field] = json!(Digest32::of_bytes(b"different-pin").to_string());
        assert!(run(&request).is_err());
        request["shards"][1].as_object_mut().unwrap().remove(field);
        assert!(run(&request).is_err());
    }
}

#[test]
fn row_oracle_rejects_a_valid_but_different_rhs_or_coverage() {
    let mut request = fixture();
    request["shards"][0]["rhs_q48_decimal"][0] = json!("0");
    assert!(run(&request).is_err());
    request = fixture();
    request["central_rows"].as_array_mut().unwrap().pop();
    assert!(run(&request).is_err());
    request = fixture();
    request.as_object_mut().unwrap().remove("central_rows");
    assert!(run(&request).is_err());
}

#[test]
fn overlapping_shards_and_duplicate_packet_claims_are_rejected() {
    let mut request = fixture();
    request["shards"][1]["sample_ids"] = request["shards"][0]["sample_ids"].clone();
    assert!(run(&request).is_err());
    request = fixture();
    request["provenance"]["packet_sha256"][1] = request["provenance"]["packet_sha256"][0].clone();
    assert!(run(&request).is_err());
}

#[test]
fn bad_transform_noncanonical_moment_and_prior_tampering_are_rejected() {
    let mut request = fixture();
    request["shards"][0]["transform"] = json!([]);
    assert!(run(&request).is_err());
    request = fixture();
    request["shards"][0]["gram_q48_decimal"][1] = json!("+0");
    assert!(run(&request).is_err());
    request = fixture();
    request["prior"]["weights_q24"][0] = json!(1);
    assert!(run(&request).is_err());
}

#[test]
fn legacy_sdd_profile_remains_available_without_psd_fields() {
    let mut request = fixture();
    request["profile"] = json!("hepta.head-sdd.import.research.v1");
    assert!(run(&request).is_err());
    let mut shard = request["shards"][2].clone();
    shard.as_object_mut().unwrap().remove("contract_digest");
    shard.as_object_mut().unwrap().remove("source_head_digest");
    request["shards"] = json!([shard]);
    request["provenance"]["packet_sha256"] = json!([request["provenance"]["packet_sha256"][2]]);
    request.as_object_mut().unwrap().remove("central_rows");
    let result = run(&request).unwrap();
    assert_eq!(
        result["profile"],
        "hepta.head-sdd.import-result.research.v1"
    );
    assert_eq!(result["sample_count"], 1);
    assert_eq!(result["head_installed"], false);
    request["central_rows"] = Value::Null;
    assert!(run(&request).is_err());
    request.as_object_mut().unwrap().remove("central_rows");
    for field in ["contract_digest", "source_head_digest", "transform"] {
        request["shards"][0][field] = Value::Null;
        assert!(run(&request).is_err());
        request["shards"][0].as_object_mut().unwrap().remove(field);
    }
}

#[test]
fn version_and_authority_fields_cannot_be_silently_ignored() {
    let encoded = serde_json::to_string(&fixture()).unwrap();
    let duplicate = format!(
        "{{\"profile\":\"hepta.head-psd-sum.row-oracle.research.v1\",{}",
        &encoded[1..]
    );
    assert!(plan(duplicate.as_bytes()).is_err());
    let mut request = fixture();
    request["profile"] = json!("hepta.head-psd-sum.row-oracle.research.v2");
    assert!(run(&request).is_err());
    request = fixture();
    request["install_head"] = json!(true);
    assert!(run(&request).is_err());
    request = fixture();
    request["contract"]["generation"] = json!(2);
    assert!(run(&request).is_err());
    request = fixture();
    request["config"]["maximum_delta_squared_q48_decimal"] = json!("0");
    assert!(run(&request).is_err());
}

#[path = "charpoly_tests.rs"]
mod charpoly_tests;
