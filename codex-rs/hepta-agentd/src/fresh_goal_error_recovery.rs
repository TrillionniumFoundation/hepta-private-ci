//! Read only the exact original returned numerical bytes. This neither refits
//! nor reopens a source grant, ModelUpdate, Artifact CURRENT or adoption gate.
use super::*;
use crate::cell_semantic_process::{read_bounded,read_pinned};
use codex_hepta_contracts::authority_lease::AuthorityLease;
use serde_json::Value;
use std::path::Path;

pub(super) const FILES:[&str;11]=["INTENT.json","AUTHORED-ROOT.bin","ROWS.json","COMPLETE-SOURCES.bin","MODEL-LEASE.json","ADMITTED.json","UNADMITTED-READOUT.bin","MEASUREMENTS.json","NATIVE-DATASET-FREEZE.json","TRAINING-RUNTIME.json","REPLAY-USES.json"];
pub(crate) fn recover_fresh_readout_original_v1(directory:&Path,expected:Digest32) -> Result<(FreshGoalErrorReadoutV1,Value)> {
    if !directory.is_absolute() || expected.is_zero() { return Err("absolute pinned original numerical return required".into()); }
    let bytes=read_pinned(&directory.join("ORIGINAL-RETURN.json"),expected,128*1024)?;
    let original:Value=serde_json::from_slice(&bytes)?;
    let mut files=std::collections::BTreeMap::new();
    for name in FILES {
        let pin:Digest32=original["original_files"][name].as_str().ok_or("original file pin absent")?.parse()?;
        files.insert(name,read_pinned(&directory.join(name),pin,16*1024*1024)?);
    }
    let returned=decode_original_files(&bytes,&files)?;
    if read_bounded(&directory.join("ORIGINAL-RETURN.json"),128*1024)?!=bytes { return Err("original return changed during cold reading".into()); }
    Ok(returned)
}

pub(super) fn decode_original_files(bytes:&[u8],files:&std::collections::BTreeMap<&str,Vec<u8>>) -> Result<(FreshGoalErrorReadoutV1,Value)> {
    let original:Value=serde_json::from_slice(bytes)?;
    if bytes.len()>128*1024 || original["schema"]!="hepta.fresh-readout.original-numerical-return.v1" || original["adoption"]!="NO_ADOPTION"
        || !original["numerical_error"].is_null() || files.len()!=FILES.len() || original["original_files"].as_object().is_none_or(|v|v.len()!=FILES.len()) {
        return Err("original attempt has no complete numerical model; its error/progress must be retained".into());
    }
    for name in FILES {
        let raw=files.get(name).ok_or("complete original numerical file absent")?;
        if raw.len()>16*1024*1024 || original["original_files"][name]!=Digest32::of_bytes(raw).to_string() {return Err("complete numerical original bytes differ".into());}
    }
    let intent:Value=serde_json::from_slice(&files["INTENT.json"])?;
    let admitted:Value=serde_json::from_slice(&files["ADMITTED.json"])?;
    let lease:AuthorityLease=serde_json::from_slice(&files["MODEL-LEASE.json"])?;
    let intent_digest=Digest32::of_bytes(&files["INTENT.json"]);
    let model=FreshGoalErrorReadoutV1::from_original_bytes(&files["UNADMITTED-READOUT.bin"],
        original["readout_sha256"].as_str().ok_or("original numerical pin absent")?.parse()?)?;
    let scope=Digest32::of_bytes(&serde_json::to_vec(&(RECIPE,model.root.digest().to_string(),model.metadata.dataset.clone(),model.metadata.native_dataset.clone()))?);
    let lifetime=intent["lease_lifetime_ms"].as_u64().ok_or("original ModelUpdate lifetime absent")?;
    let rows:Value=serde_json::from_slice(&files["ROWS.json"])?;
    let (freeze,_,_)=super::freeze_wire::decode(&files["NATIVE-DATASET-FREEZE.json"])?;
    if intent["schema"]!="hepta.fresh-readout.bce-intent.v1" || intent["recipe"]!=RECIPE || intent["adoption"]!="NO_ADOPTION"
        || original["intent_sha256"]!=intent_digest.to_string() || admitted["intent_sha256"]!=intent_digest.to_string()
        || admitted["schema"]!="hepta.fresh-readout.bce-admitted.v1" || admitted["adoption"]!="NO_ADOPTION"
        || admitted["model_lease_sha256"]!=Digest32::of_bytes(&files["MODEL-LEASE.json"]).to_string()
        || files["AUTHORED-ROOT.bin"]!=model.root.payload() || files["MEASUREMENTS.json"]!=model.metadata_bytes()?
        || intent["authored_root_sha256"]!=model.root.digest().to_string() || intent["dataset_sha256"]!=model.metadata.dataset
        || intent["native_dataset_sha256"]!=model.metadata.native_dataset || intent["training_code_sha256"]!=model.metadata.training_code
        || intent["external_frozen_basis_sha256"]!=model.root.basis().digest().to_string()
        || intent["rows_sha256"]!=Digest32::of_bytes(&files["ROWS.json"]).to_string()
        || intent["complete_sources_sha256"]!=Digest32::of_bytes(&files["COMPLETE-SOURCES.bin"]).to_string()
        || intent["native_freeze_sha256"]!=Digest32::of_bytes(&files["NATIVE-DATASET-FREEZE.json"]).to_string()
        || intent["training_runtime_sha256"]!=Digest32::of_bytes(&files["TRAINING-RUNTIME.json"]).to_string()
        || freeze.snapshot.dataset_digest.to_string()!=model.metadata.native_dataset
        || intent["plan"]!=serde_json::from_slice::<Value>(&serde_json::to_vec(&model.metadata.plan)?)?
        || rows.as_array().is_none_or(|rows|rows.len()!=model.metadata.measurements.rows)
        || intent["actual_source_rows"].as_u64()!=Some(model.metadata.measurements.rows as u64)
        || lease.schema_version!=1 || lease.authority_epoch==0 || lease.revision!=1 || !(1_000..=60_000).contains(&lifetime)
        || lease.issued_at_unix_ms.checked_add(lifetime)!=Some(lease.expires_at_unix_ms)
        || lease.binding.scope_sha256!=scope.into_array() || intent["source_owner"]!=lease.binding.principal_id
        || intent["artifact_consumer"]!=lease.binding.principal_id
        || lease.binding.payload_sha256!=intent_digest.into_array() || lease.lease_id!=intent["model_lease_id"].as_str().ok_or("original lease id absent")?
        || lease.binding.operation_class!="cell.fresh-readout.bce.signed-f32.v1"
        || lease.binding.destination_id!="hepta.agentd.fresh-software-readout-research-candidate.v1" {
        return Err("original numerical return, full parameters or admitted source intent differs".into());
    }
    // Failed postchecks remain failures on descriptive cold reading. Nothing
    // here converts an old signature or lease into permission to use a model.
    Ok((model,original))
}
