//! Complete original native Dataset receipt and Evaluator signature. Decoding
//! is descriptive only; the actual writer must authenticate the real prefix.
use super::*;
use codex_hepta_learning_ledger::{AuthenticatedPrincipalV1,DatasetSnapshotReceiptV3,DatasetSnapshotV2,LearningEvidenceRoleV1,SignedLearningEvidenceV1};
use codex_hepta_types::{AuthorityPosture,StableId};
use serde::{Deserialize,Serialize};

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct Principal {
    id:String,credential:String,key:String,scope:String,epoch:u64,authenticated_at:u64,expires_at:u64,
}
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct Receipt {
    snapshot_id:String,ledger_head:String,objective:String,eligible_frontier:u64,outcome_watermark:u64,source_records:Vec<String>,
    pending_outcomes:u32,censored_outcomes:u32,dataset:String,producer:Principal,correction_cut:String,revocation_cut:String,inclusion_policy:String,
}
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct Evidence {
    evidence_id:String,principal_id:String,role:String,trust:String,scope:String,objective:String,epoch:u64,
    issued_at:u64,expires_at:u64,payload_digest:String,signature:Vec<u8>,
}
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
struct Freeze {schema:String,receipt:Receipt,evidence:Evidence,original_signing_payload:Vec<u8>}
const SCHEMA:&str="hepta.fresh-readout.complete-original-native-freeze.v1";

pub(super) fn encode(receipt:&DatasetSnapshotReceiptV3,evidence:&SignedLearningEvidenceV1,payload:&[u8]) -> Result<Vec<u8>> {
    if evidence.role!=LearningEvidenceRoleV1::Evaluator || evidence.payload_digest!=Digest32::of_bytes(payload)
        || receipt.snapshot.authority!=AuthorityPosture::DENY_ALL {return Err("exact original Dataset freeze evidence required".into());}
    let s=&receipt.snapshot;let p=&receipt.producer;
    Ok(serde_json::to_vec(&Freeze {schema:SCHEMA.into(),receipt:Receipt {
        snapshot_id:s.snapshot_id.to_string(),ledger_head:s.ledger_head_digest.to_string(),objective:s.objective_digest.to_string(),
        eligible_frontier:s.eligible_frontier,outcome_watermark:s.outcome_watermark,source_records:s.source_record_digests.iter().map(ToString::to_string).collect(),
        pending_outcomes:s.pending_outcomes,censored_outcomes:s.censored_outcomes,dataset:s.dataset_digest.to_string(),
        producer:Principal {id:p.principal_id.to_string(),credential:p.credential_chain_digest.to_string(),key:p.signing_key_digest.to_string(),scope:p.scope_digest.to_string(),
            epoch:p.authority_epoch,authenticated_at:p.authenticated_at,expires_at:p.expires_at},correction_cut:receipt.correction_cut_digest.to_string(),
        revocation_cut:receipt.revocation_cut_digest.to_string(),inclusion_policy:receipt.inclusion_policy_digest.to_string(),
    },evidence:Evidence {evidence_id:evidence.evidence_id.to_string(),principal_id:evidence.principal_id.to_string(),role:"Evaluator".into(),trust:evidence.trust_digest.to_string(),
        scope:evidence.scope_digest.to_string(),objective:evidence.objective_digest.to_string(),epoch:evidence.authority_epoch,issued_at:evidence.issued_at,expires_at:evidence.expires_at,
        payload_digest:evidence.payload_digest.to_string(),signature:evidence.signature.to_vec()},original_signing_payload:payload.to_vec()})?)
}
pub(super) fn decode(bytes:&[u8]) -> Result<(DatasetSnapshotReceiptV3,SignedLearningEvidenceV1,Vec<u8>)> {
    if bytes.len()>128*1024 {return Err("original native freeze exceeds bounded profile".into());}
    let value:Freeze=serde_json::from_slice(bytes)?;
    if value.schema!=SCHEMA || value.evidence.role!="Evaluator" || value.receipt.source_records.len()>32 {return Err("original native freeze profile differs".into());}
    let r=value.receipt;let p=r.producer;let e=value.evidence;
    let receipt=DatasetSnapshotReceiptV3 {snapshot:DatasetSnapshotV2 {
        snapshot_id:StableId::new(r.snapshot_id)?,ledger_head_digest:r.ledger_head.parse()?,objective_digest:r.objective.parse()?,eligible_frontier:r.eligible_frontier,
        outcome_watermark:r.outcome_watermark,source_record_digests:r.source_records.iter().map(|v|v.parse()).collect::<std::result::Result<Vec<_>,_>>()?,
        pending_outcomes:r.pending_outcomes,censored_outcomes:r.censored_outcomes,dataset_digest:r.dataset.parse()?,authority:AuthorityPosture::DENY_ALL,
    },producer:AuthenticatedPrincipalV1 {principal_id:StableId::new(p.id)?,credential_chain_digest:p.credential.parse()?,signing_key_digest:p.key.parse()?,
        scope_digest:p.scope.parse()?,authority_epoch:p.epoch,authenticated_at:p.authenticated_at,expires_at:p.expires_at},
        correction_cut_digest:r.correction_cut.parse()?,revocation_cut_digest:r.revocation_cut.parse()?,inclusion_policy_digest:r.inclusion_policy.parse()?};
    let evidence=SignedLearningEvidenceV1 {evidence_id:StableId::new(e.evidence_id)?,principal_id:StableId::new(e.principal_id)?,role:LearningEvidenceRoleV1::Evaluator,
        trust_digest:e.trust.parse()?,scope_digest:e.scope.parse()?,objective_digest:e.objective.parse()?,authority_epoch:e.epoch,issued_at:e.issued_at,expires_at:e.expires_at,
        payload_digest:e.payload_digest.parse()?,signature:e.signature.as_slice().try_into()?};
    if encode(&receipt,&evidence,&value.original_signing_payload)?!=bytes {return Err("complete original freeze bytes differ".into());}
    Ok((receipt,evidence,value.original_signing_payload))
}
