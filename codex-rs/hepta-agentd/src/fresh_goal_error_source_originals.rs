//! Complete read-only original session records. These checks do not construct
//! a signature authority or grant; actual owners must separately admit use.
use super::*;
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;

pub(crate) struct ReadoutSourceSessionRecoveryPinsV2 {
    pub(crate) session_id:StableId,
    pub(crate) signed_intent_sha256:Digest32,
    pub(crate) original_return_sha256:Digest32,
}
pub(super) struct SourceSessionOriginalsV2 {
    pub(super) raw:BTreeMap<String,Vec<u8>>,
    pub(super) reservation:Value,pub(super) prepared:Value,pub(super) signature:SignatureReturn,
    pub(super) terminal:Value,pub(super) grants:Vec<Value>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SignatureReturn {
    schema:String,session_id:String,evidence_id:String,principal_id:String,role:String,
    trust_digest:String,scope_digest:String,objective_digest:String,authority_epoch:u64,
    issued_at_original_unix_ms:u64,expires_at_original_unix_ms:u64,payload_digest:String,signature:Vec<u8>,
    current_error:Option<String>,pub(super) preparation_elapsed_nanos:u128,
}
impl SignatureReturn {
    pub(super) fn original(&self,session:&StableId,payload:&[u8]) -> Result<SignedLearningEvidenceV1> {
        if self.schema!="hepta.readout-source-session.signature-return.v2" || self.session_id!=session.as_str()
            || self.role!="Evaluator" || self.current_error.is_some() || self.payload_digest!=Digest32::of_bytes(payload).to_string() {
            return Err("original successful source-session signature return differs".into());
        }
        Ok(SignedLearningEvidenceV1 {evidence_id:StableId::new(&self.evidence_id)?,principal_id:StableId::new(&self.principal_id)?,
            role:LearningEvidenceRoleV1::Evaluator,trust_digest:self.trust_digest.parse()?,scope_digest:self.scope_digest.parse()?,
            objective_digest:self.objective_digest.parse()?,authority_epoch:self.authority_epoch,issued_at:self.issued_at_original_unix_ms,
            expires_at:self.expires_at_original_unix_ms,payload_digest:self.payload_digest.parse()?,signature:self.signature.as_slice().try_into()?})
    }
}

pub(super) fn exact_keys(value:&Value,keys:&[&str]) -> Result<()> {
    let object=value.as_object().ok_or("source-session original must be an object")?;
    if object.len()!=keys.len() || keys.iter().any(|key|!object.contains_key(*key)) {return Err("complete exact source-session original fields required".into());}Ok(())
}
impl SourceSessionOriginalsV2 {
    pub(super) fn read(journal:&ReadoutSourceSessionJournalV2,pins:&ReadoutSourceSessionRecoveryPinsV2) -> Result<Self> {
        Self::read_with(pins,|name,bound|journal.read_original(name,bound))
    }
    fn read_with(pins:&ReadoutSourceSessionRecoveryPinsV2,mut original:impl FnMut(&str,usize)->Result<Vec<u8>>) -> Result<Self> {
        if pins.signed_intent_sha256.is_zero() || pins.original_return_sha256.is_zero() {return Err("independently retained exact original source-session pins required".into());}
        let mut raw=BTreeMap::new();
        let mut read=|name:&str,bound:usize| -> Result<Value> {
            let bytes=original(name,bound)?;
            if bytes.len()>bound {return Err("complete source-session original exceeds its bound".into());}
            let value:Value=serde_json::from_slice(&bytes)?;
            if serde_json::to_vec(&value)?!=bytes {return Err("original native session JSON is not exact compact roundtrip; duplicate/ambiguous fields refused".into());}
            raw.insert(name.to_owned(),bytes);Ok(value)
        };
        let reservation=read("REQUESTED.json",128*1024)?;
        exact_keys(&reservation,&["schema","session_id","initial_parent_observation","status"])?;
        if reservation["schema"]!="hepta.readout-source-session-reservation.v2" || reservation["session_id"]!=pins.session_id.as_str()
            || reservation["status"]!="PENDING; existing session is never silently reissued" {return Err("exact original reservation absent".into());}
        let prepared=read("PREPARED.json",1024*1024)?;
        let sign=read("SIGNED-RETURN.json",64*1024)?;
        exact_keys(&sign,&["schema","session_id","evidence_id","principal_id","role","trust_digest","scope_digest","objective_digest",
            "authority_epoch","issued_at_original_unix_ms","expires_at_original_unix_ms","payload_digest","signature","current_error","preparation_elapsed_nanos"])?;
        let terminal=read("ORIGINAL-RETURN.json",1024*1024)?;
        exact_keys(&terminal,&["schema","session_id","original_evidence_id","signed_intent_sha256","original_signature","original_model_sha256",
            "original_native_dataset_sha256","grant_returns","completed_grants","expected_grants","batch_error","elapsed_nanos","scope","training_steps","selection","adoption"])?;
        let returns=terminal["grant_returns"].as_array().ok_or("original complete grant returns absent")?;
        if !(1..=16).contains(&returns.len()) || terminal["schema"]!="hepta.readout-source-session.original-return.v2"
            || terminal["session_id"]!=pins.session_id.as_str() || terminal["batch_error"]!=Value::Null
            || terminal["completed_grants"].as_u64()!=Some(returns.len() as u64) || terminal["expected_grants"].as_u64()!=Some(returns.len() as u64)
            || terminal["signed_intent_sha256"]!=pins.signed_intent_sha256.to_string() || terminal["training_steps"]!=0 || terminal["selection"]!=false
            || terminal["adoption"]!="NO_ADOPTION" || terminal["scope"]!="new bounded Replay only; every use rechecks current owners"
            || terminal["elapsed_nanos"].as_u64().is_none() {return Err("source-session partial/failed original batch cannot be resumed as current".into());}
        let mut grants=Vec::new();
        for (index,returned) in returns.iter().enumerate() {
            exact_keys(returned,&["returned","archive_error"])?;
            let grant=read(&format!("GRANT-{index:02}.json"),128*1024)?;
            exact_keys(&grant,&["operation_sha256","dispatch","original_return","return_error","cut_completion_error","authority_postcheck_error","elapsed_nanos"])?;
            if returned["archive_error"]!=Value::Null || returned["returned"]!=grant || grant["dispatch"]!="SUBMITTED"
                || grant["return_error"]!=Value::Null || grant["cut_completion_error"]!=Value::Null || grant["authority_postcheck_error"]!=Value::Null
                || !grant["original_return"].is_object() || grant["elapsed_nanos"].as_u64().is_none() {
                return Err("actual original grant or its cut/authority/archive completion is unavailable".into());
            }grants.push(grant);
        }
        if Digest32::of_bytes(&raw["PREPARED.json"])!=pins.signed_intent_sha256 || Digest32::of_bytes(&raw["ORIGINAL-RETURN.json"])!=pins.original_return_sha256 {
            return Err("original session bytes differ from the explicitly retained pins".into());
        }
        let signature:SignatureReturn=serde_json::from_slice(&raw["SIGNED-RETURN.json"])?;
        let original=signature.original(&pins.session_id,&raw["PREPARED.json"])?;
        if terminal["original_evidence_id"]!=original.evidence_id.as_str() || terminal["original_signature"]!=serde_json::json!(original.signature.to_vec()) {
            return Err("original signature and complete batch return do not join".into());
        }
        Ok(Self {raw,reservation,prepared,signature,terminal,grants})
    }
}

#[cfg(test)]
#[path="fresh_goal_error_source_originals_tests.rs"]
mod tests;
