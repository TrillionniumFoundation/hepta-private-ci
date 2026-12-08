//! Bounded complete historical inputs for the ordinary Tool state entry.
//! Private attempts stay in the owner journal; only typed public bodies enter
//! Memory. Receiving them today does not attest their historical execution.
use super::*;
use crate::cell_semantic_process::read_pinned;
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::{EventMemoryProcessConfigV1,PolicyEligibleToolExposureV2,PolicyToolStageReadEvidenceV2,PolicyToolStageReadInputsV2};
use std::collections::BTreeMap;
use std::time::Duration;

#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchToolOriginalReferenceV1 { pub path:PathBuf,pub sha256:String }
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchToolWindowReferenceV1 {
    pub sources:[usize;3],pub attempts:[ResearchToolOriginalReferenceV1;3],pub plan_sha256:String,
}
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchToolStateTaskV1 {
    pub operation_id:String,pub host_config:ResearchToolOriginalReferenceV1,
    pub sources:Vec<ResearchToolOriginalReferenceV1>,pub windows:Vec<ResearchToolWindowReferenceV1>,
}
/// An explicit new reception layout, never an implicit conversion of old grants.
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchToolStateBatchTaskV1 {
    pub task:ResearchToolStateTaskV1,pub batch_sizes:Vec<usize>,
}
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchToolStateContinueTaskV1 {
    pub task:ResearchToolStateTaskV1,pub expected_parent_manifest_sha256:String,pub expected_parent_payload_sha256:String,
    pub inherited_body_count:usize,pub new_batch_sizes:Vec<usize>,
}
pub(crate) struct ResearchToolStateInputsV1 {
    pub(crate) config:PolicyToolStateProcessConfigV1,pub(crate) identity:PolicyToolStateIdentityV1,
    pub(crate) bodies:Vec<PolicyEligibleToolExposureV2>,pub(crate) windows:Vec<PolicyToolStageReadEvidenceV2>,
}

fn original(reference:&ResearchToolOriginalReferenceV1,limit:u64,journal:&File,name:&str) -> Result<Vec<u8>> {
    if !reference.path.is_absolute() {return Err("absolute original Tool input required".into());}
    let raw=read_pinned(&reference.path,reference.sha256.parse()?,limit)?;
    files::write_new(journal,name,&raw)?;Ok(raw)
}

pub(crate) fn tool_host_profile(raw:&[u8]) -> Result<(PolicyToolStateProcessConfigV1,PolicyToolStateIdentityV1)> {
    let value=crate::source_memory_raw::RawObject::parse(raw)?;
    value.fields("schema python python_sha256 project_root source_pins runtime_sha256 maximum_elapsed_seconds identity")?;
    if value.text("schema")?!="hepta.tool-state-native-host-config.v1" {return Err("explicit registered ten-file Tool producer profile required".into());}
    let pins:BTreeMap<PathBuf,String>=serde_json::from_str(value.raw("source_pins")?)?;
    let config=PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:value.text("python")?.into(),python_sha256:value.digest("python_sha256")?,project_root:value.text("project_root")?.into(),
        source_pins:pins.into_iter().map(|(path,hash)|Ok((path,hash.parse()?))).collect::<Result<_>>()?,
        runtime_sha256:value.digest("runtime_sha256")?,maximum_elapsed:Duration::from_secs(value.count("maximum_elapsed_seconds")?),
    })?;
    let identity=PolicyToolStateIdentityV1::from_process(&config,serde_json::from_str(value.raw("identity")?)?)?;
    Ok((config,identity))
}

impl ResearchToolStateInputsV1 {
    pub(crate) fn read(task:&ResearchToolStateTaskV1,journal:&File) -> Result<Self> {
        Self::read_bounded(task,journal,16)
    }
    pub(super) fn read_batched(task:&ResearchToolStateTaskV1,journal:&File) -> Result<Self> {
        Self::read_bounded(task,journal,256)
    }
    fn read_bounded(task:&ResearchToolStateTaskV1,journal:&File,maximum:usize) -> Result<Self> {
        if !(1..=maximum).contains(&task.sources.len()) || task.windows.len()>32 {
            return Err("one complete bounded actual Replay source set required".into());
        }
        let raw=original(&task.host_config,128*1024,journal,"HOST-CONFIG.json")?;
        let (config,identity)=tool_host_profile(&raw)?;
        let mut bodies=Vec::new();
        for (index,reference) in task.sources.iter().enumerate() {
            let raw=original(reference,64*1024,journal,&format!("PUBLIC-{index:02}.json"))?;
            bodies.push(PolicyEligibleToolExposureV2::from_original_bytes(&raw,reference.sha256.parse()?)?);
        }
        let mut windows=Vec::new();
        for (index,reference) in task.windows.iter().enumerate() {
            let mut attempts=Vec::new();
            for (part,input) in reference.attempts.iter().enumerate() {
                attempts.push(original(input,64*1024,journal,&format!("PRIVATE-WINDOW-{index:02}-ATTEMPT-{part}.json"))?);
            }
            let sources=reference.sources.map(|i|bodies.get(i).ok_or("window references an absent complete public source"));
            let [first,second,third]=sources;
            let attempts:[&[u8];3]=std::array::from_fn(|i|attempts[i].as_slice());
            windows.push(PolicyToolStageReadEvidenceV2::from_historical_originals(PolicyToolStageReadInputsV2 {
                sources:[first?,second?,third?],attempts,attempt_sha256:attempts.map(Digest32::of_bytes),
                expected_plan_sha256:reference.plan_sha256.parse()?,
            })?);
        }
        // This is descriptive identity, never a native Dataset or a label.
        files::write_new(journal,"INPUTS-READ.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.complete-historical-tool-input-read.v1","complete_identity":identity.value(),
            "public_body_sha256":bodies.iter().map(|body|body.digest().to_string()).collect::<Vec<_>>(),
            "window_public_body_sha256":windows.iter().map(|window|window.fact().public_body_sha256().map(|v|v.to_string())).collect::<Vec<_>>(),
            "parameter_scope":identity.parameter_scope(),"historical_execution_custody":false,
            "independent_goal_error_labels":0,"independent_science_n":0,"adoption":"NO_ADOPTION"}))?)?;
        Ok(Self {config,identity,bodies,windows})
    }
}
