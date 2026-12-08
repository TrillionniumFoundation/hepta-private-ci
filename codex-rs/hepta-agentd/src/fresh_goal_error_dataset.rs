//! Freeze from the actual current ledger and read exact source bytes from its
//! original Memory owner. This is descriptive preprocessing, not fitting.
use super::*;
use super::super::RegisteredSoftwareOutcomeOwnerV1;
use codex_hepta_learning_ledger::{DatasetFreezePlanV2, DatasetSnapshotReceiptV3, LearningEvidenceRoleV1,
    SignedLearningEvidenceV1, VerifiedLearningEvidenceV1, dataset_freeze_signing_payload_v2};
use codex_hepta_memory::StableMemoryId;
use std::collections::BTreeSet;
use std::sync::Arc;

pub(crate) struct FreshGoalErrorReferenceV1 {
    pub(crate) memory_id:StableMemoryId,
    pub(crate) revision:u64,
    pub(crate) content_digest:Digest32,
}

/// Only actual preparation below constructs this object. It is neither Clone
/// nor Deserialize and cannot turn caller arrays into a native Dataset.
pub(crate) struct FreshGoalErrorDatasetV1 {
    pub(super) owner:Arc<RegisteredSoftwareOutcomeOwnerV1>,
    pub(super) root:AuthoredGoalErrorRootV1,
    pub(super) frozen:DatasetSnapshotReceiptV3,
    pub(super) originals:Vec<super::original::Original>,
    pub(super) proofs:Vec<super::authentication::OriginalProof>,
    pub(super) evaluator:VerifiedLearningEvidenceV1,
    pub(super) rows:Vec<FreshGoalErrorRowV1>,
    pub(super) digest:Digest32,
    archive:Vec<u8>,
    pub(super) original_freeze:Vec<u8>,
    elapsed:u128,
}

impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) async fn fresh_snapshot_payload(&self,plan:&DatasetFreezePlanV2) -> Result<Vec<u8>> {
        if plan.inclusion_policy_digest!=Digest32::of_bytes(RECIPE.as_bytes()) { return Err("new selected-software DEV-fit recipe required".into()); }
        self.memory.current_anchor().await?;
        self.learning.try_with_writer(|writer|Ok::<_,Box<dyn std::error::Error+Send+Sync>>(
            dataset_freeze_signing_payload_v2(&writer.snapshot()?,plan)?))?
    }

    pub(crate) async fn prepare_fresh_dataset(self:&Arc<Self>,root:AuthoredGoalErrorRootV1,plan:DatasetFreezePlanV2,
        evaluator:&SignedLearningEvidenceV1,references:&[FreshGoalErrorReferenceV1]) -> Result<FreshGoalErrorDatasetV1> {
        let started=std::time::Instant::now();
        if !(1..=16).contains(&references.len()) || plan.inclusion_policy_digest!=Digest32::of_bytes(RECIPE.as_bytes()) {
            return Err("bounded new readout DEV feedback recipe required".into());
        }
        let mut unique=BTreeSet::new();
        let mut originals=Vec::new();
        let mut archive=b"hepta.fresh-readout.original-Dataset-sources.v1".to_vec();
        archive.extend_from_slice(&(references.len() as u64).to_le_bytes());
        archive.extend_from_slice(&(root.payload().len() as u64).to_le_bytes());archive.extend_from_slice(root.payload());
        for reference in references {
            if !unique.insert(reference.memory_id.as_str()) { return Err("duplicate original feedback Memory".into()); }
            let (memory,sources)=self.memory.read_memory_citation_bundle(&self.access,&reference.memory_id).await?;
            if memory.id.revision!=reference.revision || Digest32::of_bytes(memory.content.as_bytes())!=reference.content_digest {
                return Err("actual original feedback index changed or was withdrawn".into());
            }
            let original=super::original::decode(&root,memory,sources)?;
            archive.extend_from_slice(&(original.complete_source.len() as u64).to_le_bytes());archive.extend_from_slice(&original.complete_source);
            if archive.len()>16*1024*1024 { return Err("full actual source archive exceeds bound".into()); }
            originals.push(original);
        }
        let (frozen,proofs,authority,payload)=self.learning.try_with_writer(|writer| -> Result<_> {
            let now=self.clock.now_unix_ms()?;
            let payload=dataset_freeze_signing_payload_v2(&writer.snapshot()?,&plan)?;
            let authority=writer.verifier().verify(LearningEvidenceRoleV1::Evaluator,evaluator,&payload,now)?;
            let frozen=writer.freeze_dataset(plan,evaluator,now)?;
            let records=writer.read_dataset_records(&frozen,now)?;
            if records.len()!=2*originals.len() { return Err("full native Dataset must contain exactly these Decision and Outcome pairs".into()); }
            let mut covered=BTreeSet::new();
            let mut proofs=Vec::new();
            for original in &originals {
                proofs.push(super::authentication::authenticate(writer,&records,original,&authority,now)?);
                if !covered.insert(original.row.decision_event.clone()) || !covered.insert(original.row.outcome_event.clone()) {
                    return Err("one actual Decision or Outcome cannot be counted twice".into());
                }
            }
            if records.iter().any(|record|!covered.contains(&record.event_digest.to_string())) { return Err("actual Dataset source coverage differs".into()); }
            Ok((frozen,proofs,authority,payload))
        })??;
        // Preserve the original snapshot payload and signature in their own
        // byte domains. These are not renewed by later training or recovery.
        let evidence=original_freeze_evidence(&frozen,evaluator)?;
        for bytes in [&payload,&evidence] { archive.extend_from_slice(&(bytes.len() as u64).to_le_bytes());archive.extend_from_slice(bytes); }
        if archive.len()>16*1024*1024 { return Err("full original Dataset archive exceeds bound".into()); }
        let mut rows=originals.iter().map(|original|original.row.clone()).collect::<Vec<_>>();
        rows.sort_by(|a,b|a.relation.cmp(&b.relation));
        let digest=Digest32::of_bytes(&serde_json::to_vec(&(RECIPE,root.digest().to_string(),frozen.snapshot.dataset_digest.to_string(),
            Digest32::of_bytes(&archive).to_string(),&rows))?);
        self.memory.current_anchor().await?;
        let original_freeze=super::freeze_wire::encode(&frozen,evaluator,&payload)?;
        Ok(FreshGoalErrorDatasetV1 {owner:Arc::clone(self),root,frozen,originals,proofs,evaluator:authority,rows,digest,archive,original_freeze,elapsed:started.elapsed().as_nanos()})
    }
}

impl FreshGoalErrorDatasetV1 {
    pub(crate) fn digest(&self) -> Digest32 { self.digest }
    pub(crate) fn native_receipt(&self) -> &DatasetSnapshotReceiptV3 { &self.frozen }
    pub(crate) fn complete_sources(&self) -> &[u8] { &self.archive }
    pub(crate) fn row_count(&self) -> usize { self.rows.len() }
    pub(crate) fn preprocessing_elapsed_nanos(&self) -> u128 { self.elapsed }
}

/// Exact original descriptive bytes, shared only by preparation and cold verification.
pub(super) fn original_freeze_evidence(receipt:&DatasetSnapshotReceiptV3,evaluator:&SignedLearningEvidenceV1) -> Result<Vec<u8>> {
    Ok(serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.original-freeze-evidence.v1",
            "role":"Evaluator","evidence_id":evaluator.evidence_id.as_str(),"principal_id":evaluator.principal_id.as_str(),
            "trust":evaluator.trust_digest.to_string(),"scope":evaluator.scope_digest.to_string(),"objective":evaluator.objective_digest.to_string(),
            "authority_epoch":evaluator.authority_epoch,"issued_at":evaluator.issued_at,"expires_at":evaluator.expires_at,
            "payload_digest":evaluator.payload_digest.to_string(),"signature":evaluator.signature.to_vec(),
            "native_dataset_sha256":receipt.snapshot.dataset_digest.to_string(),"independence":"DEV; no independent qualification"}))?)
}
