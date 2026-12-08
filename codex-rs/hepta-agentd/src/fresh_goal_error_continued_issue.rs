//! Actual new-source Replay returns after a durable cumulative intent. Old
//! source revisions are only carried forward from their opaque issued session.
//! Partial writes remain recorded and cannot produce an admitted source set.
use super::*;
use super::source_issue::{ReadoutSourceGrantOriginalV2,description};
use crate::cognitive_current_cut_host::HostCurrentCutMemoryV1;
use crate::cell_semantic_process::write_new;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::{CognitiveAccess,SharedExperienceGrantV1,SharedExperienceUseV1};
use std::path::PathBuf;

pub(crate) struct RecordedContinuedReadoutSourcesV2<'a,'parent,'namespace> {
    pub(super) prepared:PreparedContinuedReadoutSourcesV2<'a,'parent,'namespace>,
    pub(super) directory:PathBuf,
    pub(super) session_archive_digest:Digest32,
}
pub(crate) struct IssuedContinuedReadoutSourcesV2<'a,'parent,'namespace> {
    pub(super) recorded:RecordedContinuedReadoutSourcesV2<'a,'parent,'namespace>,
    pub(super) uses:Vec<SharedExperienceUseV1>,
    pub(super) original_return:Vec<u8>,
    pub(super) grant_originals:std::collections::BTreeMap<String,Vec<u8>>,
}
impl IssuedContinuedReadoutSourcesV2<'_, '_, '_> {
    pub(super) fn check_original_files(&self) -> Result<()> {
        use crate::cell_semantic_process::read_pinned;
        for (name,digest,maximum) in [
            ("CONTINUATION-SOURCE-INTENT.json",Digest32::of_bytes(self.recorded.prepared.payload()),1024*1024),
            ("CONTINUATION-SESSION-ORIGINALS.bin",self.recorded.session_archive_digest,17*1024*1024),
            ("CONTINUATION-SOURCE-RETURN.json",Digest32::of_bytes(&self.original_return),1024*1024)] {
            read_pinned(&self.recorded.directory.join(name),digest,maximum)?;
        }
        for (name,bytes) in &self.grant_originals {read_pinned(&self.recorded.directory.join(name),Digest32::of_bytes(bytes),1024*1024)?;}
        Ok(())
    }
}
pub(crate) struct ContinuedReadoutSourceIssueAttemptV2<'a,'parent,'namespace> {
    pub(crate) grants:Vec<ReadoutSourceGrantOriginalV2>,pub(crate) original_return:serde_json::Value,
    pub(crate) archive:Result<()>,pub(crate) admission:Result<IssuedContinuedReadoutSourcesV2<'a,'parent,'namespace>>,
}
impl RecordedContinuedReadoutSourcesV2<'_, '_, '_> {
    pub(crate) fn check_current(&self) -> Result<()> {self.prepared.check_current()}
    pub(crate) fn first_grant_material(&self,owner:&HostCurrentCutMemoryV1,index:usize)
        -> Result<(&CognitiveAccess,&SharedExperienceGrantV1,Sha256Digest)> {self.prepared.first_grant_material(owner,index)}
}

impl<'a,'parent,'namespace> PreparedContinuedReadoutSourcesV2<'a,'parent,'namespace> {
    pub(crate) async fn issue_new_sources(self,directory:PathBuf) -> Result<ContinuedReadoutSourceIssueAttemptV2<'a,'parent,'namespace>> {
        let started=std::time::Instant::now();self.check_current()?;
        if !directory.is_absolute() || !directory.is_dir() {return Err("original create-only continuation attempt directory required".into());}
        let mut original_bytes=b"hepta.continued-readout.original-source-session.v2\0".to_vec();
        original_bytes.extend_from_slice(&(self.originals.len() as u64).to_le_bytes());
        for (name,bytes) in &self.originals {
            for part in [name.as_bytes(),bytes.as_slice()] {original_bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());original_bytes.extend_from_slice(part);}
        }
        if original_bytes.len()>17*1024*1024 {return Err("bounded full original source-session archive required".into());}
        write_new(&directory.join("CONTINUATION-SOURCE-INTENT.json"),self.payload())?;
        write_new(&directory.join("CONTINUATION-SESSION-ORIGINALS.bin"),&original_bytes)?;
        std::fs::File::open(&directory)?.sync_all()?;
        // Only this successful, complete archival path constructs the concrete
        // type accepted by the actual host's new-source mutation entry.
        let recorded=RecordedContinuedReadoutSourcesV2 {prepared:self,directory,session_archive_digest:Digest32::of_bytes(&original_bytes)};
        let mut grants:Vec<ReadoutSourceGrantOriginalV2>=Vec::new();let mut uses=recorded.prepared.inherited.clone();
        let mut grant_originals=std::collections::BTreeMap::new();
        let result:Result<()>=async {
            for index in 0..recorded.prepared.new_source_count() {
                let memory=&recorded.prepared.dataset.owner.memory;
                let returned=memory.grant_continued_readout_first_source_v2(&recorded,index).await?;
                grants.push(ReadoutSourceGrantOriginalV2 {returned,archive:Err("not yet archived".into())});
                let saved=grants.last_mut().ok_or("new source original return absent")?;
                saved.archive=(|| -> Result<()> {
                    let name=format!("CONTINUATION-FIRST-GRANT-{index:02}.json");let bytes=serde_json::to_vec(&description(&saved.returned))?;
                    grant_originals.insert(name.clone(),bytes.clone());write_new(&recorded.directory.join(name),&bytes)?;Ok(())})();
                if saved.archive.is_err() || saved.returned.cut_completion.is_err() || saved.returned.authority_postcheck.is_err() {
                    return Err("new source returned with an unavailable cut/authority/archive; original return retained".into());
                }
                let usage=saved.returned.returned.as_ref().map_err(|error|format!("new source grant failed or is unknown: {error}"))?;
                let (_,request,operation)=recorded.first_grant_material(memory.as_ref(),index)?;
                if usage.policy_revision()!=1 || usage.owner_id()!=memory.owner_agent_id() || usage.consumer()!=&request.consumer
                    || usage.purpose()!=&request.purpose || usage.expires_at_unix_seconds()!=request.expires_at_unix_seconds
                    || usage.memory().id.memory_id!=request.memory_id || usage.memory().id.revision!=request.memory_revision
                    || saved.returned.operation!=operation || uses.iter().any(|old|old.policy_id()==usage.policy_id())
                    || !recorded.prepared.dataset.originals.iter().any(|source|usage.memory()==&source.memory) {
                    return Err("actual new source return differs from the cumulative intent".into());
                }
                uses.push(usage.clone());
            }
            if uses.len()!=recorded.prepared.dataset.originals.len() {return Err("complete cumulative live source set absent".into());}
            recorded.check_current()?;recorded.prepared.dataset.owner.memory.current_anchor().await?;Ok(())
        }.await;
        let original_return=serde_json::json!({"schema":"hepta.continued-readout.original-source-grants.v2",
            "intent_sha256":Digest32::of_bytes(recorded.prepared.payload()).to_string(),"full_session_originals_sha256":Digest32::of_bytes(&original_bytes).to_string(),
            "inherited_policy_count":recorded.prepared.inherited.len(),"expected_new_policy_returns":recorded.prepared.new_source_count(),
            "actual_grant_returns":grants.iter().map(|grant|serde_json::json!({"returned":description(&grant.returned),"archive_error":grant.archive.as_ref().err().map(ToString::to_string)})).collect::<Vec<_>>(),
            "completed_policy_coverage":uses.len(),"batch_error":result.as_ref().err().map(ToString::to_string),"actual_elapsed_nanos":started.elapsed().as_nanos(),
            "new_insert_count":null,"inherited_policies_reissued":false,"training_steps":0,"adoption":"NO_ADOPTION"});
        let original_return_bytes=serde_json::to_vec(&original_return)?;
        let archive=(|| -> Result<()> {write_new(&recorded.directory.join("CONTINUATION-SOURCE-RETURN.json"),&original_return_bytes)?;
            std::fs::File::open(&recorded.directory)?.sync_all()?;Ok(())})();
        let admission=(|| -> Result<_> {result?;
            if let Err(error)=&archive {return Err(format!("cumulative source return archive failed: {error}").into());}
            Ok(IssuedContinuedReadoutSourcesV2 {recorded,uses,original_return:original_return_bytes,grant_originals})})();
        Ok(ContinuedReadoutSourceIssueAttemptV2 {grants,original_return,archive,admission})
    }
}
