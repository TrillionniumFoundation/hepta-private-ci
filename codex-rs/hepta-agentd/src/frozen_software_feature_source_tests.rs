//! Authored transport fixtures only; no model forward or authority is claimed.
use super::*;
use crate::SemanticEncoderIdentityV1;

struct Fixture {
    request: SoftwareInferenceRequestV1, basis: FrozenSoftwareFeatureBasisV1,
    response: Vec<u8>, operations: Vec<u8>, plan: Vec<u8>, manifest: Vec<u8>, assets: Digest32,
}
impl Fixture {
    fn new() -> Result<Self> {
        let d = Digest32::of_bytes(b"explicit artificial feature-protocol fixture").to_string();
        let basis = FrozenSoftwareFeatureBasisV1::new(SemanticEncoderIdentityV1 {
            model_repository: "unit/no-actual-model".into(), model_revision: "b".repeat(40),
            weight_files: BTreeMap::from([("model.safetensors".into(), d.clone())]),
            tokenizer_sha256: d.clone(), prompt_template_sha256: d.clone(), hidden_layer: -1,
            normalization: "none; final prompt token float32; no train/test shared whitening".into(), backend_sha256: d.clone(),
        }, d.parse()?)?;
        let request: SoftwareInferenceRequestV1 = serde_json::from_value(serde_json::json!({
            "schema":"hepta.software-inference-request.v1","request_id":"unit-source",
            "candidates":[{"candidate_id":"program.left","view":{"schema":"hepta.software-view.v1","context":"numeric","specification":"Return x plus 1.","source":"def solve(x): return x + 1"}},
                {"candidate_id":"program.right","view":{"schema":"hepta.software-view.v1","context":"numeric","specification":"Return x plus 1.","source":"def solve(x): return x + 2"}}]}))?;
        let names = ["software_feature_service.py", "software_backend.py", "torch_backend.py", "model_backend.py", "model_protocol.py", "software_tasks.py", "__init__.py"];
        let manifest = serde_json::to_vec(&names.map(|name| (format!("experiments/verification_cell_verify1/{name}"),d.clone())).into_iter().collect::<BTreeMap<_,_>>())?;
        let assets = Digest32::of_bytes(b"unit assets");
        let mut plan = serde_json::to_vec(&serde_json::json!({"schema":"hepta.frozen-software-feature-plan.v1","basis_sha256":basis.digest().to_string(),
            "assets_sha256":assets.to_string(),"limits":{"assessments":2,"forward_passes":2,"input_tokens":1024,"prompt_tokens":512,"elapsed_seconds":600},
            "source_sha256":names.map(|name|(name,d.clone())).into_iter().collect::<BTreeMap<_,_>>() }))?;
        let journal = Digest32::of_bytes(&plan); plan.push(b'\n');
        let zero = serde_json::json!({"assessments":0,"forward_passes":0,"input_tokens":0});
        let mut operations = vec![serde_json::json!({"operation_id":"asset","kind":"asset_verification","status":"completed","wall_ns":1,"cpu_ns":1,"counters":zero})];
        for name in ["qwen","smol"] {
            operations.push(serde_json::json!({"operation_id":format!("load-{name}"),"kind":"model_load","context":{"model":name},"dtype":"float32","status":"completed","wall_ns":1,"cpu_ns":1,"counters":zero}));
        }
        let mut candidates = Vec::new();
        for (index, candidate) in request.candidates.iter().enumerate() {
            let features = vec![if index==0 { 0.25_f64 } else { -0.5_f64 }; WIDTH];
            let tensor = features.iter().flat_map(|value|(*value as f32).to_le_bytes()).collect::<Vec<_>>();
            let evidence = Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(&candidate.view)?)?);
            let op = format!("feature-{index}");
            candidates.push(serde_json::json!({"candidate_id":candidate.candidate_id,"evidence_sha256":evidence.to_string(),"features":features,
                "features_f32le_sha256":Digest32::of_bytes(&tensor).to_string(),"feature_operation_id":op}));
            operations.push(serde_json::json!({"operation_id":op,"kind":"model_features","status":"completed","wall_ns":1,"cpu_ns":1,
                "context":{"request_id":request.request_id,"candidate_id":candidate.candidate_id,"stage":"predecision"},"view":candidate.view,
                "model":"qwen","role":"neutral","inference_kind":"frozen_final_hidden","adapter_sha256":null,"base_sha256":d,
                "evidence_sha256":evidence.to_string(),"feature_dimension":WIDTH,"feature_sha256":Digest32::of_bytes(&serde_json::to_vec(&features)?).to_string(),
                "prompt":"authored unit prompt","prompt_sha256":Digest32::of_bytes(&public_canonical_bytes(&Value::String("authored unit prompt".into()))?).to_string(),
                "prompt_token_ids":[1,2],"prompt_tokens":2,"counters":{"assessments":index+1,"forward_passes":index+1,"input_tokens":2*(index+1)}}));
        }
        let mut lines = Vec::new();
        for value in operations { lines.extend_from_slice(&serde_json::to_vec(&value)?);lines.push(b'\n'); }
        let response = serde_json::to_vec(&serde_json::json!({"schema":"hepta.frozen-software-feature-response.v1","status":"COMPLETED",
            "request_id":request.request_id,"request_sha256":Digest32::of_bytes(&request.canonical_bytes()?).to_string(),"basis_sha256":basis.digest().to_string(),"journal_id":journal.to_string(),
            "encoder_identity":basis.encoder(),"base_sha256":d,"feature_semantics":FEATURE_SEMANTICS,"candidates":candidates,
            "source_journal":{"name":"operations.jsonl","prefix_bytes":lines.len(),"prefix_sha256":Digest32::of_bytes(&lines).to_string()},
            "inference_cost":{"assessments":2,"forward_passes":2,"input_tokens":4},"measured_service_elapsed_nanos":1000}))?;
        Ok(Self { request,basis,response,operations:lines,plan,manifest,assets })
    }
    fn decode(&self) -> Result<FrozenSoftwareFeaturesV1> {
        FrozenSoftwareFeaturesV1::from_completed_process(self.request.clone(),self.basis.clone(),FrozenFeatureProcessSourceV1 {
            response:&self.response,operations:&self.operations,plan:&self.plan,implementation_manifest:&self.manifest,assets_digest:self.assets,process_elapsed_nanos:2000 })
    }
}

#[test]
fn exact_tensor_source_accepts_only_original_features_and_measured_cost() -> Result<()> {
    let mut fixture = Fixture::new()?;
    let observed = fixture.decode()?;
    let recovered=FrozenSoftwareFeaturesV1::from_original_source(observed.source_bytes(),observed.basis())?;
    assert_eq!((recovered.source_bytes(),recovered.cost()),(observed.source_bytes(),observed.cost()));
    let mut trailing=observed.source_bytes().to_vec();trailing.push(0);
    assert!(FrozenSoftwareFeaturesV1::from_original_source(&trailing,observed.basis()).is_err());
    assert_eq!(observed.request(),&fixture.request);
    assert_eq!(observed.basis(),&fixture.basis);
    assert_eq!(observed.activations()[1].values(),vec![-0.5_f32;WIDTH]);
    for field in ["estimated_goal_error","raw_goal_error_score","calibration"] {
        let mut value: Value = serde_json::from_slice(&fixture.response)?;
        value["candidates"][0][field] = serde_json::json!(0.5);
        let original = std::mem::replace(&mut fixture.response,serde_json::to_vec(&value)?);
        assert!(fixture.decode().is_err()); fixture.response=original;
    }
    let mut value: Value = serde_json::from_slice(&fixture.response)?;
    value["inference_cost"]["forward_passes"] = serde_json::json!(1);
    fixture.response=serde_json::to_vec(&value)?;
    assert!(fixture.decode().is_err());
    Ok(())
}

#[test]
fn rehashed_foreign_features_and_extra_readout_operation_are_refused() -> Result<()> {
    let mut fixture=Fixture::new()?;
    let mut value: Value=serde_json::from_slice(&fixture.response)?;
    value["candidates"][0]["features"][0]=serde_json::json!(0.5);
    let mut values=vec![0.25_f32;WIDTH]; values[0]=0.5;
    value["candidates"][0]["features_f32le_sha256"]=serde_json::json!(Digest32::of_bytes(&values.into_iter().flat_map(f32::to_le_bytes).collect::<Vec<_>>()).to_string());
    fixture.response=serde_json::to_vec(&value)?;
    assert!(fixture.decode().is_err());
    let mut fixture=Fixture::new()?;
    fixture.operations.extend_from_slice(b"{\"operation_id\":\"old-head\",\"kind\":\"trained_pred_readout\"}\n");
    let mut value: Value=serde_json::from_slice(&fixture.response)?;
    value["source_journal"]["prefix_bytes"]=serde_json::json!(fixture.operations.len());
    value["source_journal"]["prefix_sha256"]=serde_json::json!(Digest32::of_bytes(&fixture.operations).to_string());
    fixture.response=serde_json::to_vec(&value)?;
    assert!(fixture.decode().is_err());
    Ok(())
}

#[cfg(unix)]
#[path="registered_frozen_feature_plan_tests.rs"]
mod registered_plan;
