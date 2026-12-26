// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Finite new-contract qualification. No fault injection or model inference.
use super::*;
use crate::mcp::{weight_norm, weight_tensor};
use crate::mcp::weight_artifact::edit_plan_v1;

fn member(name: &str, count: usize, shape: Vec<u64>) -> Member {
    Member { tensor_name:name.into(), expected_shape:shape,
        edits:(0..count).map(|i| ExactElementEdit { index:i as u64,
            expected_hex:"00000000".into(), replacement_hex:"0000803f".into() }).collect(),
        maximum_stored_update_l2_norm:64.0 }
}
fn request(members: Vec<Member>) -> PatchParams {
    let entries:Vec<_> = members.iter().map(|m| TensorMapEntry {
        tensor_name:m.tensor_name.clone(), dtype:"F32", shape:m.expected_shape.clone() }).collect();
    let hash="a".repeat(64);
    let plan=serde_json::from_value(json!({
        "schema":"hepta.weight-edit-plan.v1", "execution_scope":"isolated_immutable_artifact",
        "numeric_profile":"f32-storage-cohort-3072-v1", "training_policy":"inference_only",
        "identity":{"code_sha256":hash,"tensor_map_sha256":edit_plan_v1::tensor_map_sha256(&entries).unwrap(),
            "data_manifest_sha256":hash,"objective_sha256":hash,"dependency_manifest_sha256":hash},
        "origin":{"kind":"caller_proposal","proposal_sha256":hash},
        "effective_weight_control":{"policy":"not_evaluated"},
        "scientific_quality":{"policy":"not_evaluated"}
    })).unwrap();
    PatchParams { request_id:hash.clone(), path:"/isolated/fixture.safetensors".into(),
        expected_sha256:hash, plan, members, maximum_stored_update_l2_norm:64.0 }
}
fn report(shape: &[u64]) -> Value {
    let bytes=shape.iter().product::<u64>()*4;
    json!({"format":"safetensors", "source":{"size_bytes":bytes+128,"header_bytes":128},
        "result":{"tensor":{"name":"A","dtype":"F32","shape":shape.iter().map(u64::to_string).collect::<Vec<_>>(),
        "storage_length_verified":true,"file_offset":128,"byte_length":bytes}}})
}
fn prepare(m: &Member, r: &Value) -> Result<TensorPatch> {
    weight_tensor::cohort3072_v1::prepare(&"a".repeat(64), &m.tensor_name,
        &m.expected_shape, &m.edits, r)
}

#[test]
fn cohort3072_exact_radius_boundary() {
    let pairs:Vec<_>=(0..3072).map(|i| (0.0_f32, if i<1024 {1.0} else {0.0})).collect();
    let yes=weight_norm::cohort3072_v1::check_pairs(pairs.clone(),32.0).unwrap();
    assert!(yes.within_budget);assert_eq!(yes.elements_checked,3072);
    let below=f64::from_bits(32.0_f64.to_bits()-1);
    assert!(!weight_norm::cohort3072_v1::check_pairs(pairs,below).unwrap().within_budget);
}
#[test]
fn cohort3072_integer_width_and_zero() {
    let extreme=weight_norm::cohort3072_v1::check_pairs(vec![(-f32::MAX,f32::MAX);3072],f64::MAX).unwrap();
    assert!(extreme.within_budget);assert_eq!(extreme.elements_checked,3072);
    assert_eq!(extreme.squared_update_unit_exponent,-298);
    assert!(extreme.squared_update_units_hex.len()<=142); // < 2^568
    let zero=weight_norm::cohort3072_v1::check_pairs(vec![(0.0,-0.0);3072],0.0).unwrap();
    assert!(zero.within_budget);assert_eq!(zero.squared_update_units_hex,"0");
}
#[test]
fn cohort3072_count_and_old_cap() {
    assert!(weight_norm::cohort3072_v1::check_pairs(vec![(0.0,0.0);3073],1.0).is_err());
    assert!(weight_norm::check_pairs(vec![(0.0,0.0);1025],1.0).is_err());
    let m=member("A",1025,vec![4,768]);
    let old=PatchTensorParams { path:"/isolated/fixture.safetensors".into(), expected_sha256:"a".repeat(64),
        tensor_name:m.tensor_name, edits:m.edits };
    assert!(weight_tensor::prepare(&old,&report(&[4,768])).is_err());
}
#[test]
fn cohort3072_nonfinite_and_invalid_radius() {
    assert!(weight_norm::cohort3072_v1::check_pairs([(f32::NAN,0.0)],1.0).is_err());
    assert!(weight_norm::cohort3072_v1::check_pairs([(0.0,f32::INFINITY)],1.0).is_err());
    assert!(weight_norm::cohort3072_v1::check_pairs([(0.0,0.0)],-1.0).is_err());
    assert!(weight_norm::cohort3072_v1::check_pairs([(0.0,0.0)],f64::NAN).is_err());
}
#[test]
fn cohort3072_one_complete_member() {
    let m=member("A",3072,vec![4,768]);let patch=prepare(&m,&report(&[4,768])).unwrap();
    assert_eq!(patch.changes.len(),3072);assert_eq!(patch.changes[3071].file_offset,128+3071*4);
    let mut p=request(vec![m]);let gate=validate(&mut p).unwrap();
    assert_eq!(gate["production_eligible"],false);assert_eq!(gate["scientific_quality_qualified"],false);
}
#[test]
fn cohort3072_total_not_per_member() {
    let mut p=request(vec![member("A",2048,vec![2048]),member("B",1025,vec![1025])]);
    assert!(validate(&mut p).unwrap_err().to_string().contains("cumulative"));
    let mut p=request(vec![member("A",1536,vec![3072]),member("A",1536,vec![3072])]);
    assert!(validate(&mut p).unwrap_err().to_string().contains("sharding"));
}
#[test]
fn cohort3072_duplicate_index_and_shape() {
    let mut m=member("A",3072,vec![4,768]);m.edits[3071].index=0;
    assert!(prepare(&m,&report(&[4,768])).is_err());
    let mut p=request(vec![m]);assert!(validate(&mut p).is_err());
    let m=member("A",3072,vec![4,768]);assert!(prepare(&m,&report(&[3,1024])).is_err());
    let mut bad=report(&[4,768]);bad["result"]["tensor"]["dtype"]=json!("F16");
    assert!(prepare(&m,&bad).is_err());
    let mut bad=report(&[4,768]);bad["result"]["tensor"]["byte_length"]=json!(12284);
    assert!(prepare(&m,&bad).is_err());
}
#[test]
fn cohort3072_bad_word_and_range() {
    let mut m=member("A",3072,vec![4,768]);m.edits[0].replacement_hex="0000807f".into();
    assert!(prepare(&m,&report(&[4,768])).is_err());
    m.edits[0].replacement_hex="0000803F".into();assert!(prepare(&m,&report(&[4,768])).is_err());
    m.edits[0].replacement_hex="0000803f".into();m.edits[0].index=3072;
    assert!(prepare(&m,&report(&[4,768])).is_err());
}
#[test]
fn cohort3072_tensor_map_binding() {
    let mut p=request(vec![member("A",3072,vec![4,768])]);
    p.plan.identity.tensor_map_sha256="b".repeat(64);
    assert!(validate(&mut p).unwrap_err().to_string().contains("tensor-map"));
}
#[test]
fn cohort3072_effective_and_quality_gates_fail_closed() {
    let p=request(vec![member("A",3072,vec![4,768])]);let mut raw=serde_json::to_value(&p).unwrap();
    raw["plan"]["effective_weight_control"]=json!({"policy":"require_verified",
        "mapping_sha256":"a".repeat(64),"maximum_effective_update_l2_norm":0.1});
    let mut bad:PatchParams=serde_json::from_value(raw).unwrap();
    assert!(validate(&mut bad).unwrap_err().to_string().contains("EFFECTIVE_WEIGHT_GATE_UNAVAILABLE"));
    let mut raw=serde_json::to_value(&p).unwrap();raw["plan"]["scientific_quality"]=json!({
        "policy":"require_verified","evidence_sha256":"a".repeat(64)});
    let mut bad:PatchParams=serde_json::from_value(raw).unwrap();
    assert!(validate(&mut bad).unwrap_err().to_string().contains("SCIENTIFIC_OWNER_GATE_UNAVAILABLE"));
}
#[test]
fn cohort3072_hia_references_never_self_authenticate() {
    let p=request(vec![member("A",3072,vec![4,768])]);let mut raw=serde_json::to_value(&p).unwrap();
    raw["plan"]["origin"]=json!({"kind":"unverified_hia_reference","original_request_sha256":"a".repeat(64),
        "evaluation_receipt_sha256":"b".repeat(64),"measurements_sha256":"c".repeat(64),"full_cost_ledger_sha256":"d".repeat(64)});
    let mut p:PatchParams=serde_json::from_value(raw.clone()).unwrap();let gate=validate(&mut p).unwrap();
    assert_eq!(gate["hia_owner_verified"],false);assert_eq!(gate["effective_weight_budget_verified"],false);
    raw["plan"]["training_policy"]=json!("resume_stateful");assert!(serde_json::from_value::<PatchParams>(raw).is_err());
}
#[tokio::test]
async fn cohort3072_absence_status_has_no_writes() {
    let unique=format!("hepta-cohort3072-observer-test-{}-{}",std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos());
    let path=std::env::temp_dir().join(unique);
    assert!(!path.exists());
    let result=status_with_state(StatusParams{request_id:"a".repeat(64)},&[],&path).await.unwrap();
    assert_eq!(result["completed"],false);assert_eq!(result["historical_execution"],"unknown");
    assert_eq!(result["new_dispatch_authorized"],false);assert!(!path.exists());
}


// Real descriptor-to-admission integration. Under cfg(test), the unchanged
// inspect_tensor_descriptor runs the actual parser and its header/extent/probe
// checks in-process. Production worker-process dispatch is a later lifecycle
// qualification; no trained checkpoint or native parameter handler is used.
struct DescriptorFixture {
    path: std::path::PathBuf,
    bytes: Vec<u8>,
    source_sha256: String,
}
impl DescriptorFixture {
    fn assert_unchanged(&self) {
        assert_eq!(std::fs::read(&self.path).unwrap(), self.bytes);
    }
}
impl Drop for DescriptorFixture {
    fn drop(&mut self) { let _ = std::fs::remove_file(&self.path); }
}

async fn real_f32_descriptor() -> (DescriptorFixture, Value) {
    use std::io::{Seek, Write};
    let mut header = serde_json::to_vec(&json!({
        "A":{"dtype":"F32","shape":[4,768],"data_offsets":[0,12288]}
    })).unwrap();
    while header.len() % 8 != 0 { header.push(b' '); }
    let mut bytes = (header.len() as u64).to_le_bytes().to_vec();
    bytes.extend_from_slice(&header);
    bytes.resize(bytes.len() + 12288, 0);
    let source_sha256 = hex(&Sha256::digest(&bytes));
    let unique = format!("hepta-cohort3072-descriptor-{}-{}.safetensors",
        std::process::id(), std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos());
    let path = std::env::temp_dir().join(unique);
    let mut options = std::fs::OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)] {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(&path).unwrap();
    file.write_all(&bytes).unwrap();
    file.sync_all().unwrap();
    file.rewind().unwrap();
    let fixture = DescriptorFixture { path, bytes, source_sha256 };
    let mut admitted = tokio::fs::File::from_std(file);
    let report = crate::mcp::rea_model::inspect_tensor_descriptor(&mut admitted, "A")
        .await.unwrap();
    drop(admitted);
    fixture.assert_unchanged();
    (fixture, report)
}

#[tokio::test]
async fn cohort3072_descriptor_real_full_3072() {
    let (fixture, report) = real_f32_descriptor().await;
    assert_eq!(report["result"]["tensor"]["shape"], json!(["4", "768"]));
    assert_eq!(report["result"]["tensor"]["storage_length_verified"], true);
    let m = member("A", 3072, vec![4, 768]);
    let patch = weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
        &m.tensor_name, &m.expected_shape, &m.edits, &report).unwrap();
    assert_eq!(patch.changes.len(), 3072);
    assert_eq!(patch.tensor_byte_length, 12288);
    let start = report["result"]["tensor"]["file_offset"].as_u64().unwrap();
    assert_eq!(patch.changes[0].file_offset, start);
    assert_eq!(patch.changes[3071].file_offset, start + 3071 * 4);
    assert_eq!(patch.source_size_bytes, fixture.bytes.len() as u64);
    fixture.assert_unchanged();
}

#[tokio::test]
async fn cohort3072_descriptor_dimension_order_and_rank() {
    let (fixture, report) = real_f32_descriptor().await;
    // Equal element counts cannot substitute for the exact declared shape.
    for shape in [vec![3, 1024], vec![768, 4], vec![3072], vec![4, 768, 1]] {
        let m = member("A", 3072, shape);
        assert!(weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
            &m.tensor_name, &m.expected_shape, &m.edits, &report).is_err());
    }
    fixture.assert_unchanged();
}

#[tokio::test]
async fn cohort3072_descriptor_requires_canonical_decimal_strings() {
    let (fixture, report) = real_f32_descriptor().await;
    let m = member("A", 3072, vec![4, 768]);
    for shape in [json!([4,768]), json!([4.0,768]), json!(["4",768]),
        json!(["04","768"]), json!(["+4","768"]), json!(["4 ","768"]),
        json!(["4","0768"]), json!(["4","768.0"]), json!(["4","7.68e2"]),
        json!(["４","768"]), json!(["4","18446744073709551616"]),
        json!([null,"768"]), json!([]), Value::Null, json!({"0":"4","1":"768"})]
    {
        let mut malformed = report.clone();
        malformed["result"]["tensor"]["shape"] = shape;
        assert!(weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
            &m.tensor_name, &m.expected_shape, &m.edits, &malformed).is_err());
    }
    fixture.assert_unchanged();
}

#[tokio::test]
async fn cohort3072_descriptor_preserves_new_and_legacy_caps() {
    let (fixture, report) = real_f32_descriptor().await;
    let legacy = |count| PatchTensorParams {
        path: fixture.path.to_string_lossy().into_owned(),
        expected_sha256: fixture.source_sha256.clone(), tensor_name:"A".into(),
        edits: member("A", count, vec![4,768]).edits,
    };
    assert_eq!(weight_tensor::prepare(&legacy(1024), &report).unwrap().changes.len(), 1024);
    assert!(weight_tensor::prepare(&legacy(1025), &report).is_err());
    let m = member("A", 3073, vec![4,768]);
    assert!(weight_tensor::cohort3072_v1::prepare(&fixture.source_sha256,
        &m.tensor_name, &m.expected_shape, &m.edits, &report).is_err());
    fixture.assert_unchanged();
}
