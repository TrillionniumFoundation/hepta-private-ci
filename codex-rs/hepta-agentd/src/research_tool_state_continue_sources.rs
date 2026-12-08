//! Data preparation and actual source extension for a batch-born parent only.
//! Neither the prepared value nor cloned original owner receipts grant use.
use super::*;
use crate::policy_tool_state_codec as codec;
use crate::policy_tool_state_dataset::{PolicyToolArtifactOwnerV1,PolicyToolStateDatasetEntryV1};
use crate::policy_tool_state_dataset::memory_content::{PolicyToolMemoryContentV1,check_original_citations};
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use std::collections::BTreeSet;

#[path="research_tool_state_continue_append.rs"]
mod append;

pub(super) struct PreparedToolStateContinueSourcesV1 {
    pub(super) inputs:ResearchToolStateInputsV1,
    prior:Vec<u8>,lineage:Vec<u8>,old_rows:BTreeSet<Vec<u8>>,old_windows:BTreeSet<Vec<String>>,
    before:Value,after:Value,batches:Vec<PolicyToolMemoryContentV1>,
}
fn rows(values:&[Value]) -> Result<BTreeSet<Vec<u8>>> {
    let result=values.iter().map(serde_json::to_vec).collect::<std::result::Result<BTreeSet<_>,_>>()?;
    if result.len()!=values.len() {return Err("duplicate original grant rows cannot extend a source set".into());}Ok(result)
}
fn projection(bodies:&[crate::PolicyEligibleToolExposureV2],windows:&BTreeSet<Vec<String>>) -> Result<Value> {
    let mut ordered=bodies.iter().collect::<Vec<_>>();ordered.sort_by_key(|body|body.digest().to_string());
    Ok(json!({"schema":"hepta.conditional-tool-state-public-inputs.v1",
        "sources":ordered.iter().map(|body|Ok(json!({"body_sha256":body.digest().to_string(),
            "body_utf8":std::str::from_utf8(body.original_bytes())?}))).collect::<Result<Vec<Value>>>()?,
        "stage_windows":windows.iter().map(|pins|json!({"schema":"hepta.public-stage-read-window.v1","public_body_sha256":pins})).collect::<Vec<_>>() }))
}
fn delta_layout(prior:&Value,bodies:&[crate::PolicyEligibleToolExposureV2],windows:&BTreeSet<Vec<String>>,
    inherited:usize,sizes:&[usize],old_grants:usize) -> Result<(BTreeSet<Vec<String>>,Vec<PolicyToolMemoryContentV1>)> {
    let old=codec::array(&prior["checkpoint"]["sources"],256)?;
    if old.is_empty() || inherited!=old.len() || bodies.len()<=inherited || bodies.len()>256
        || !(1..=16).contains(&old_grants) || old_grants.checked_add(sizes.len()).is_none_or(|count|count>16) {
        return Err("nonempty exact inherited prefix, genuinely new suffix and total native grant bound required".into());
    }
    if bodies[..inherited].iter().zip(old).any(|(body,raw)|raw.as_str().map(str::as_bytes)!=Some(body.original_bytes()))
        || bodies.iter().map(|body|body.digest()).collect::<BTreeSet<_>>().len()!=bodies.len() {
        return Err("original ordered full prior bodies must be retained once; new batches cannot rewrap an old body".into());
    }
    let old_bodies=codec::source_map(&prior["checkpoint"]["sources"])?;
    let old_windows=codec::windows(&prior["checkpoint"]["stage_windows"],&old_bodies)?;
    if !old_windows.is_subset(windows) {return Err("all original windows need complete re-read private intents and public bodies".into());}
    Ok((old_windows,batch_reception::prepare_batches(&bodies[inherited..],sizes)?))
}

impl PreparedToolStateContinueSourcesV1 {
    pub(super) fn prepare(task:&ResearchToolStateContinueTaskV1,inputs:ResearchToolStateInputsV1,history:&ResearchToolStateHistoryV1) -> Result<Self> {
        if !(2..64).contains(&history.leaf().manifest.generation.get())
            || history.leaf().manifest_digest!=task.expected_parent_manifest_sha256.parse()?
            || Digest32::of_bytes(history.payload())!=task.expected_parent_payload_sha256.parse()?
            || history.lineage().parameter_scope()!=inputs.identity.parameter_scope() {
            return Err("exact complete derived parent pins and remaining generation capacity required".into());
        }
        let (original_rows,batched)=history.lineage().original_grant_rows()?;
        if !batched {return Err("ContinueToolState only supports batch-born ancestry; old single grants cannot be converted".into());}
        let prior=codec::artifact(history.payload(),inputs.identity.value(),codec::STATE)?;
        let mut windows=BTreeSet::new();
        for window in &inputs.windows {
            if !windows.insert(window.fact().public_body_sha256().map(|pin|pin.to_string()).to_vec()) {
                return Err("duplicate original window cannot create another observation".into());
            }
        }
        let (old_windows,batches)=delta_layout(&prior,&inputs.bodies,&windows,task.inherited_body_count,&task.new_batch_sizes,original_rows.len())?;
        let mut original_bodies=BTreeSet::new();
        for row in &original_rows {
            let raw=codec::text(&row["memory"]["content"])?.as_bytes();
            let batch=PolicyToolMemoryContentV1::decode(raw,codec::text(&row["memory"]["content_sha256"])?.parse()?,true)?;
            if !batch.is_batch() {return Err("mixed or legacy ancestor grants cannot enter the closed continuation profile".into());}
            check_original_citations(row,&batch)?;
            original_bodies.extend(batch.bodies().iter().map(|body|body.original_bytes().to_vec()));
        }
        let expected=codec::array(&prior["checkpoint"]["sources"],256)?.iter()
            .map(|raw|Ok(codec::text(raw)?.as_bytes().to_vec())).collect::<Result<BTreeSet<_>>>()?;
        if original_bodies!=expected {return Err("complete ancestor grants differ from the complete original state sources".into());}
        let before=projection(&inputs.bodies[..task.inherited_body_count],&old_windows)?;
        let after=projection(&inputs.bodies,&windows)?;
        Ok(Self {inputs,prior:history.payload().to_vec(),lineage:history.lineage().descriptor_bytes().to_vec(),
            old_rows:rows(&original_rows)?,old_windows,before,after,batches})
    }
    fn window_refs(&self,expanded:bool) -> Vec<&crate::PolicyToolStageReadEvidenceV2> {
        self.inputs.windows.iter().filter(|window|expanded || self.old_windows.contains(
            &window.fact().public_body_sha256().map(|pin|pin.to_string()).to_vec())).collect()
    }
    fn require_current(&self,entry:&PolicyToolStateDatasetEntryV1<'_>,expanded:bool) -> Result<()> {
        entry.require_artifact_lineage()?;
        if entry.prior_payload()!=self.prior || entry.parameter_scope()!=self.inputs.identity.parameter_scope() {
            return Err("actual prior payload or parameter scope changed after preparation".into());
        }
        let proposal:Value=serde_json::from_slice(entry.signing_payload())?;
        if proposal["schema"]!="hepta.conditional-tool-state-dataset-proposal.v3"
            || codec::text(&proposal["complete_artifact_lineage_utf8"])?.as_bytes()!=self.lineage {
            return Err("actual source does not admit the complete original batch-born parent".into());
        }
        let actual=rows(codec::array(&proposal["sources"],16)?)?;
        if (!expanded && actual!=self.old_rows) || !self.old_rows.is_subset(&actual) {
            return Err("actual current exact original grants were omitted or replaced".into());
        }
        if expanded {
            let extras=actual.difference(&self.old_rows).map(|raw| {
                let row:Value=serde_json::from_slice(raw)?;Ok(codec::text(&row["memory"]["content"])?.as_bytes().to_vec())
            }).collect::<Result<Vec<_>>>()?;
            let mut expected=self.batches.iter().map(|batch|batch.original_bytes().to_vec()).collect::<Vec<_>>();
            let mut extras=extras;extras.sort();expected.sort();
            if extras!=expected {return Err("actual new grants differ from exactly the declared ordered batches".into());}
        }
        let public:Value=serde_json::from_slice(entry.public_inputs())?;
        if &public!=if expanded {&self.after} else {&self.before} {
            return Err("actual current public bodies or complete windows differ from the prepared union".into());
        }
        entry.check_current()
    }
}

#[cfg(test)]
#[path="research_tool_state_continue_sources_tests.rs"]
mod tests;
