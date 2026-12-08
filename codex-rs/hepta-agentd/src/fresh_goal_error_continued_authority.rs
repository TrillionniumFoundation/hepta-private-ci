//! Two independent real model leases for the exact continued training intent.
//! The Registry is obtained only from the actual opaque source realm. Durable
//! admissions precede fitting; partial Registry returns remain historical data.
use super::*;
use crate::cell_semantic_process::write_new;
use codex_hepta_contracts::authority_lease::{AuthorityLease,AuthorityLeaseBinding,AuthorityLeaseReadV1,AuthorityLeaseVerifier,dispatch_authority_lease_with_witness};
use std::collections::BTreeMap;

pub(super) struct ContinuedModelRequestV2<'a> {
    pub use_id:&'a str,pub update_id:&'a str,pub lifetime_ms:u64,pub training_intent:&'a [u8],
}
pub(super) struct ContinuedModelPermissionsV2 {
    verifier:AuthorityLeaseVerifier,leases:[AuthorityLease;2],
}
pub(super) struct ContinuedModelAuthorityAttemptV2 {
    pub originals:BTreeMap<String,Vec<u8>>,
    pub actual_returns:Vec<Result<AuthorityLeaseReadV1>>,
    pub admission:Result<ContinuedModelPermissionsV2>,
    pub archive:Result<()>,
}
impl ContinuedModelPermissionsV2 {
    pub(super) fn check_current(&self) -> [Result<()>;2] {
        self.leases.each_ref().map(|lease|self.verifier.verify_use(&lease.lease_id,lease.revision,&lease.binding).map(|_|()).map_err(Into::into))
    }
    /// Both original Registry consumers precede the final actual source check.
    /// Neither consumer retains the Registry mutex, so the source can safely
    /// revalidate its own lease in this same Registry. This is a bounded entry
    /// check, not irrevocable authority throughout the numerical calculation.
    pub(super) fn enter<T>(&self,source:&ReadoutNumericalSourceEntryV1<'_>,consume:impl FnOnce(u64)->T) -> Result<T> {
        let [usage,update]=&self.leases;
        let use_token=self.verifier.verify_use(&usage.lease_id,usage.revision,&usage.binding)?;
        self.verifier.with_verified_use(use_token,&usage.binding,|| -> Result<T> {
            let update_token=self.verifier.verify_use(&update.lease_id,update.revision,&update.binding)?;
            self.verifier.with_verified_use(update_token,&update.binding,|| {
                source.with_current(|now| -> Result<T> {
                    // Source current checks may themselves wait for I/O. Both
                    // model windows are tightened again at its final actual
                    // clock sample, without another Registry lock or hash.
                    for lease in &self.leases {
                        if now<lease.issued_at_unix_ms || now>=lease.expires_at_unix_ms {
                            return Err(codex_hepta_contracts::authority_lease::AuthorityLeaseError::Expired.into());
                        }
                    }Ok(consume(now))
                })?
            })?
        })?
    }
}

impl IssuedContinuedReadoutSourcesV2<'_, '_, '_> {
    pub(super) fn issue_model_permissions(&self,request:ContinuedModelRequestV2<'_>) -> Result<ContinuedModelAuthorityAttemptV2> {
        let started=std::time::Instant::now();let source=&self.recorded.prepared;let admin=source.model_registry;
        if !crate::cell_semantic_wire::identifier(request.use_id) || !crate::cell_semantic_wire::identifier(request.update_id)
            || request.use_id==request.update_id || !(1_000..=60_000).contains(&request.lifetime_ms)
            || request.training_intent.is_empty() || request.training_intent.len()>1024*1024
            || admin.read_lease(request.use_id)?.is_some() || admin.read_lease(request.update_id)?.is_some() {
            return Err("two unused distinct exact model permissions and bounded original intent required".into());
        }
        self.check_original_files()?;source.check_current()?;
        let common=serde_json::to_vec(&("hepta.continued-readout.actual-model-permissions.v2",&source.transaction,
            Digest32::of_bytes(source.payload()).to_string(),Digest32::of_bytes(&self.original_return).to_string(),
            source.parent.artifact_digest().to_string(),source.parent.model_digest().to_string(),
            source.dataset.root.digest().to_string(),source.dataset.frozen.snapshot.dataset_digest.to_string(),
            source.dataset.digest.to_string(),source.dataset.root.basis().digest().to_string()))?;
        let issued=source.dataset.owner.clock.now_unix_ms()?;let epoch=admin.frontier()?.authority_epoch;
        let make=|id:&str,role:&str| -> Result<AuthorityLease> {
            let scope=serde_json::to_vec(&(role,Digest32::of_bytes(&common).to_string()))?;
            Ok(AuthorityLease {schema_version:1,lease_id:id.into(),authority_epoch:epoch,revision:1,
                binding:AuthorityLeaseBinding {principal_id:source.parent.session.prepared.consumer.agent_id().to_string(),
                    operation_class:format!("cell.continued-readout.{role}.v2"),destination_id:"hepta.agentd.continued-software-readout-research-candidate.v2".into(),
                    scope_sha256:Digest32::of_bytes(&scope).into_array(),payload_sha256:Digest32::of_bytes(request.training_intent).into_array()},
                issued_at_unix_ms:issued,expires_at_unix_ms:issued.checked_add(request.lifetime_ms).ok_or("model permission expiry overflow")?})
        };
        let leases=[make(request.use_id,"ModelUse")?,make(request.update_id,"ModelUpdate")?];
        let mut originals=BTreeMap::new();
        originals.insert("CONTINUATION-MODEL-INTENT.json".into(),serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.continued-readout.model-authority-intent.v2","source_binding_sha256":Digest32::of_bytes(&common).to_string(),
            "training_intent_sha256":Digest32::of_bytes(request.training_intent).to_string(),"model_owner":admin.owner_id(),
            "leases":&leases,"expected_revision":0,"insert_count":null,"adoption":"NO_ADOPTION"}))?);
        for (index,lease) in leases.iter().enumerate() {
            originals.insert(format!("CONTINUATION-MODEL-{index}-LEASE.json"),serde_json::to_vec(lease)?);
        }
        for (name,bytes) in &originals {write_new(&self.recorded.directory.join(name),bytes)?;}
        std::fs::File::open(&self.recorded.directory)?.sync_all()?;
        let mut actual_returns=Vec::new();
        let admission=(|| -> Result<ContinuedModelPermissionsV2> {
            let verifier=admin.verifier();
            for (index,lease) in leases.iter().enumerate() {
                source.check_current()?;
                // Capture the actual return before serialization or any later
                // gate. An error can represent a fenced/unknown durable write.
                actual_returns.push(admin.put_lease(lease.clone(),0).map_err(Into::into));
                let returned=actual_returns.last().ok_or("actual model write return absent")?;
                let bytes=serde_json::to_vec(&serde_json::json!({"schema":"hepta.continued-readout.original-model-put.v2",
                    "declared_lease":lease,"actual_return":returned.as_ref().ok(),"error":returned.as_ref().err().map(ToString::to_string),
                    "automatic_retry":false}))?;
                let name=format!("CONTINUATION-MODEL-{index}-RETURN.json");originals.insert(name.clone(),bytes.clone());
                write_new(&self.recorded.directory.join(name),&bytes)?;
                if returned.as_ref().map_err(|e|format!("original model put failed or is unknown: {e}"))?.lease!=*lease {
                    return Err("actual model return differs from the exact declared lease".into());
                }
                let token=verifier.verify_use(&lease.lease_id,lease.revision,&lease.binding)?;
                let (saved,_)=dispatch_authority_lease_with_witness(&verifier,token,&lease.binding,|witness| -> Result<()> {
                    let name=format!("CONTINUATION-MODEL-{index}-ADMITTED.json");
                    let bytes=serde_json::to_vec(&serde_json::json!({"schema":"hepta.continued-readout.original-model-admission.v2",
                        "lease_sha256":Digest32::of_bytes(&serde_json::to_vec(lease)?).to_string(),"actual_witness":witness,
                        "training_intent_sha256":Digest32::of_bytes(request.training_intent).to_string(),"unknown_until_original_return":true}))?;
                    originals.insert(name.clone(),bytes.clone());write_new(&self.recorded.directory.join(name),&bytes)?;
                    std::fs::File::open(&self.recorded.directory)?.sync_all()?;Ok(())
                })?;saved?;
            }
            let permissions=ContinuedModelPermissionsV2 {verifier,leases};
            for current in permissions.check_current() {current?;}
            source.check_current()?;Ok(permissions)
        })();
        let archive=(|| -> Result<()> {
            let bytes=serde_json::to_vec(&serde_json::json!({"schema":"hepta.continued-readout.original-model-authority-return.v2",
                "actual_write_calls":actual_returns.len(),"actual_returns":actual_returns.iter().map(|r|serde_json::json!({"returned":r.as_ref().ok(),
                    "error":r.as_ref().err().map(ToString::to_string)})).collect::<Vec<_>>(),"admission_error":admission.as_ref().err().map(ToString::to_string),
                "actual_elapsed_nanos":started.elapsed().as_nanos(),"training_steps":0,"adoption":"NO_ADOPTION"}))?;
            let name="CONTINUATION-MODEL-RETURN.json".to_owned();originals.insert(name.clone(),bytes.clone());
            write_new(&self.recorded.directory.join(name),&bytes)?;std::fs::File::open(&self.recorded.directory)?.sync_all()?;Ok(())
        })();
        let admission=admission.and_then(|permissions| {
            if let Err(error)=&archive {return Err(format!("model authority return archive failed: {error}").into());}Ok(permissions)
        });
        Ok(ContinuedModelAuthorityAttemptV2 {originals,actual_returns,admission,archive})
    }
}

#[cfg(test)]
#[path="fresh_goal_error_continued_authority_tests.rs"]
mod tests;
