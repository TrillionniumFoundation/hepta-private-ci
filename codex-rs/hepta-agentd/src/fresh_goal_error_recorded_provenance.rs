//! Original full source bytes and historical native custody, checked against
//! actual owners. This preparation grants no Replay/current-use or ModelUpdate
//! permission and never renews the original Observer/Evaluator signatures.
use super::*;
use super::super::RegisteredSoftwareOutcomeOwnerV1;
use codex_hepta_learning_ledger::VerifiedRecordedDatasetFreezeV1;
use codex_hepta_memory::FederationConsumerAccess;
use std::collections::BTreeSet;
use std::sync::Arc;

pub(crate) struct OriginalReadoutProvenanceV2 {
    pub(super) owner:Arc<RegisteredSoftwareOutcomeOwnerV1>,pub(super) root:AuthoredGoalErrorRootV1,
    pub(super) freeze:VerifiedRecordedDatasetFreezeV1,pub(super) originals:Vec<original::Original>,
    pub(super) proofs:Vec<authentication::OriginalProof>,pub(super) original_uses:Vec<u8>,
    pub(super) artifact:Digest32,pub(super) model:Digest32,pub(super) preparation_elapsed_nanos:u128,
}
fn frame<'a>(tail:&mut &'a[u8]) -> Result<&'a[u8]> {
    let n=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("original source frame missing")?.try_into()?))?;
    *tail=&tail[8..];let value=tail.get(..n).ok_or("original source frame incomplete")?;*tail=&tail[n..];Ok(value)
}
impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) async fn prepare_original_readout_provenance_v2(self:&Arc<Self>,decoded:&DecodedFreshReadoutArtifactV1,
        consumer:&FederationConsumerAccess) -> Result<OriginalReadoutProvenanceV2> {
        let started=std::time::Instant::now();
        if consumer.agent_id()!=self.memory.owner_agent_id() {return Err("actual original readout consumer required".into());}
        self.memory.current_anchor().await?;
        let archive=&decoded.files["COMPLETE-SOURCES.bin"];
        let mut tail=archive.strip_prefix(b"hepta.fresh-readout.original-Dataset-sources.v1").ok_or("original Dataset source profile differs")?;
        let n=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("original source count absent")?.try_into()?))?;tail=&tail[8..];
        if !(1..=16).contains(&n) || frame(&mut tail)?!=decoded.root().payload() {return Err("exact authored root and bounded original source set required".into());}
        let mut originals=Vec::new();let mut unique=BTreeSet::new();
        for _ in 0..n {
            let original=frame(&mut tail)?;
            let mut source=original.strip_prefix(b"hepta.fresh-readout.complete-native-source.v1").ok_or("complete original source profile differs")?;
            let descriptor:serde_json::Value=serde_json::from_slice(frame(&mut source)?)?;
            let id=descriptor["id"]["memory_id"].as_str().ok_or("original Memory identity absent")?;
            if !unique.insert(id.to_owned()) {return Err("duplicate original Memory cannot multiply training evidence".into());}
            let (memory,citations)=self.memory.read_memory_citation_bundle(&self.access,&id.try_into()?).await?;
            let actual=original::decode(decoded.root(),memory,citations)?;
            if actual.complete_source!=original {return Err("cold original bytes differ from actual current Memory and citations".into());}
            originals.push(actual);
        }
        let (receipt,evidence,payload)=freeze_wire::decode(&decoded.files["NATIVE-DATASET-FREEZE.json"])?;
        if frame(&mut tail)?!=payload || frame(&mut tail)?!=dataset::original_freeze_evidence(&receipt,&evidence)? || !tail.is_empty()
            || receipt.inclusion_policy_digest!=Digest32::of_bytes(RECIPE.as_bytes()) {return Err("exact original Dataset freeze byte domains differ".into());}
        let (freeze,proofs)=self.learning.try_with_writer(|writer| -> Result<_> {
            let now=self.clock.now_unix_ms()?;
            let freeze=writer.verify_recorded_dataset_freeze_v1(&receipt,&evidence,now)?;
            if freeze.payload_digest()!=Digest32::of_bytes(&payload) {return Err("original freeze payload does not describe the real writer prefix".into());}
            let records=writer.read_dataset_records(&receipt,now)?;
            if records.len()!=2*originals.len() {return Err("exact original Decision and Outcome coverage required".into());}
            let mut covered=BTreeSet::new();let mut proofs=Vec::new();
            for original in &originals {
                proofs.push(authentication::authenticate_recorded(writer,&records,original,&freeze,now)?);
                if !covered.insert(original.row.decision_event.clone()) || !covered.insert(original.row.outcome_event.clone()) {
                    return Err("native Decision or Outcome appears twice in cold sources".into());
                }
            }
            if records.iter().any(|record|!covered.contains(&record.event_digest.to_string())) {return Err("current native Dataset source coverage differs".into());}
            Ok((freeze,proofs))
        })??;
        let mut rows=originals.iter().map(|original|original.row.clone()).collect::<Vec<_>>();rows.sort_by(|a,b|a.relation.cmp(&b.relation));
        let digest=Digest32::of_bytes(&serde_json::to_vec(&(RECIPE,decoded.root().digest().to_string(),receipt.snapshot.dataset_digest.to_string(),
            Digest32::of_bytes(archive).to_string(),&rows))?);
        if digest.to_string()!=decoded.model.metadata.dataset || receipt.snapshot.dataset_digest.to_string()!=decoded.model.metadata.native_dataset
            || serde_json::to_vec(&rows)?!=decoded.files["ROWS.json"] {return Err("actual cold source targets differ from trained native Dataset".into());}
        self.memory.current_anchor().await?;
        Ok(OriginalReadoutProvenanceV2 {owner:Arc::clone(self),root:decoded.root().clone(),freeze,originals,proofs,
            original_uses:decoded.files["REPLAY-USES.json"].clone(),artifact:decoded.digest(),model:decoded.model.digest(),
            preparation_elapsed_nanos:started.elapsed().as_nanos()})
    }
}
