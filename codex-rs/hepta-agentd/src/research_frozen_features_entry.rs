//! Ordinary explicitly enrolled research entry for an actual frozen feature
//! source. Readout initialization and exposure are recorded separately from
//! training, source-use authority, evaluation and adoption.
use crate::{AuthoredGoalErrorRootV1, FrozenSoftwareFeatureProcessV1, ResearchLearningNamespaceV1, SemanticPredictionResultV1 as Result, SoftwareInferenceRequestV1};
use crate::cell_semantic_process::{read_bounded, write_new};
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_types::Digest32;
use serde::{Deserialize, Serialize};
use std::fs::File;
use std::path::Path;

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ResearchFeatureCaptureModeV1 { Execute, Recover }

pub struct ResearchFrozenFeatureCaptureV1 {
    receipt: serde_json::Value,
    postcheck: std::result::Result<(), String>,
}
impl ResearchFrozenFeatureCaptureV1 {
    pub fn receipt(&self) -> &serde_json::Value { &self.receipt }
    pub fn current_postcheck(&self) -> std::result::Result<(), &str> { self.postcheck.as_ref().map(|()|()).map_err(String::as_str) }
}

pub fn capture_research_frozen_features_v1(namespace: &ResearchLearningNamespaceV1,
    process: &FrozenSoftwareFeatureProcessV1, request: SoftwareInferenceRequestV1,
    attempt: &Path, mode: ResearchFeatureCaptureModeV1) -> Result<ResearchFrozenFeatureCaptureV1> {
    namespace.learning()?;
    let now = namespace.clock().now_unix_ms()?;
    let observation = match mode {
        ResearchFeatureCaptureModeV1::Execute => process.execute_once(request, attempt)?,
        ResearchFeatureCaptureModeV1::Recover => process.recover_completed(request, attempt)?,
    };
    let root = AuthoredGoalErrorRootV1::initialize(observation.basis().clone())?;
    let original = serde_json::json!({"schema":"hepta.research-frozen-feature-original.v1","namespace_pin":namespace.pin(),
        "request_id":observation.request().request_id,"request_sha256":Digest32::of_bytes(&observation.request().canonical_bytes()?).to_string(),
        "basis_sha256":observation.basis().digest().to_string(),"source_sha256":observation.source_digest().to_string(),
        "source_bytes":observation.source_bytes().len(),"authored_readout_root_sha256":root.digest().to_string(),
        "root_bytes":root.payload().len(),"original_forward_passes":observation.cost().forward_passes,
        "original_prompt_tokens":observation.cost().input_tokens,"original_process_elapsed_nanos":observation.process_elapsed_nanos(),
        "original_measured_service_elapsed_nanos":observation.measured_service_elapsed_nanos(),
        "program_executions":0,"training_updates":0,"native_training_dataset":null,"independent_science_n":0,"adoption_status":"NO_ADOPTION"});
    match mode {
        ResearchFeatureCaptureModeV1::Execute => {
            write_new(&attempt.join("COMPLETE-FEATURE-SOURCE.bin"), observation.source_bytes())?;
            write_new(&attempt.join("AUTHORED-READOUT-ROOT.bin"), root.payload())?;
            write_new(&attempt.join("RESEARCH-ORIGINAL.json"), &serde_json::to_vec(&original)?)?;
            File::open(attempt)?.sync_all()?;
        }
        ResearchFeatureCaptureModeV1::Recover => {
            let retained: serde_json::Value = serde_json::from_slice(&read_bounded(&attempt.join("RESEARCH-ORIGINAL.json"),64*1024)?)?;
            if retained != original || read_bounded(&attempt.join("COMPLETE-FEATURE-SOURCE.bin"),1024*1024)? != observation.source_bytes()
                || read_bounded(&attempt.join("AUTHORED-READOUT-ROOT.bin"),128*1024)? != root.payload() {
                return Err("original research feature/constant root capture changed or is incomplete; no repair execution".into());
            }
        }
    }
    // Retain the actual completed result even if the current authority expired
    // during inference. A postcheck refusal never erases or repeats the child.
    let postcheck = namespace.learning().map(|_|()).map_err(|error|error.to_string());
    let receipt = serde_json::json!({"schema":"hepta.research-frozen-feature-capture.v1","mode":mode,
        "protected_before_unix_ms":now,"original":original,"current_postcheck":postcheck,
        "new_forwards_this_command":match mode { ResearchFeatureCaptureModeV1::Execute=>2,ResearchFeatureCaptureModeV1::Recover=>0 }});
    Ok(ResearchFrozenFeatureCaptureV1 { receipt,postcheck })
}
