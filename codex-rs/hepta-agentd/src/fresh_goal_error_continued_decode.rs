//! Descriptive joins only. Even a fully consistent bundle is not a signature,
//! current Dataset, Replay, ModelUse, ModelUpdate, or scientific qualification.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::{VerifiedUseAuthorityRefV1,VerifiedUseBoundaryV1,VerifiedUseTokenWitnessV1};

pub(super) fn validate(returned:&[u8],files:&BTreeMap<String,Vec<u8>>) -> Result<(CompleteGoalErrorReadoutV2,Vec<ValidatedArtifactManifestV2>)> {
    let report=canonical(returned)?;
    if report["schema"]!="hepta.continued-readout.original-training-return.v2" || report["adoption"]!="NO_ADOPTION"
        || report["original_files"].as_object().is_none_or(|pins|pins.len()!=files.len()) {
        return Err("complete original continued result profile required".into());
    }
    for name in ["numerical_error","authority_preparation_error","authority_admission_error","authority_archive_error",
        "model_use_postcheck_error","model_update_postcheck_error","parent_postcheck_error","dataset_postcheck_error","source_postcheck_error","archive_check_error"] {
        if report.get(name).is_none_or(|value|!value.is_null()) {return Err("failed original result remains unavailable as a candidate".into());}
    }
    for (name,bytes) in files {
        if report["original_files"][name]!=Digest32::of_bytes(bytes).to_string() {return Err("continued original full-file digest differs".into());}
    }
    let intent=canonical(&files["CONTINUATION-TRAINING-INTENT.json"])?;
    let intent_digest=Digest32::of_bytes(&files["CONTINUATION-TRAINING-INTENT.json"]);
    let model=CompleteGoalErrorReadoutV2::from_original_bytes(&files["UNADMITTED-CONTINUED-READOUT.bin"],
        report["readout_sha256"].as_str().ok_or("continued model original pin absent")?.parse()?)?;
    let parent=DecodedFreshReadoutArtifactV1::decode(&files["PARENT-ARTIFACT.bin"],Digest32::of_bytes(&files["PARENT-ARTIFACT.bin"]))?;
    let parents=crate::research_learning_namespace::decode_readout_manifest_chain_v1(&files["PARENT-MANIFESTS.json"])?;
    if parents.len()!=2 {return Err("exact complete gen1/gen2 parent manifests required".into());}
    parent.validate_lineage(&parents[0],&parents[1])?;
    for node in &parents {
        if codex_hepta_learning_artifacts::validate_artifact_manifest_v2(node.manifest.clone(),node.manifest.created_at)?!=*node {
            return Err("described parent manifest digest differs".into());
        }
    }
    let metadata:serde_json::Value=serde_json::from_slice(model.metadata_bytes())?;
    let (freeze,_,_)=freeze_wire::decode(&files["NATIVE-DATASET-FREEZE.json"])?;
    let rows:serde_json::Value=serde_json::from_slice(&files["ROWS.json"])?;
    if intent["schema"]!="hepta.continued-readout.bce-intent.v2" || intent["adoption"]!="NO_ADOPTION"
        || report["intent_sha256"]!=intent_digest.to_string() || model.continuation_depth()!=1
        || model.parent_readout_digest()!=Some(parent.readout_digest()) || model.root()!=parent.root()
        || files["PARENT-READOUT.bin"]!=parent.original_readout_bytes() || files["AUTHORED-ROOT.bin"]!=model.root().payload()
        || files["CONTINUED-MEASUREMENTS.json"]!=model.metadata_bytes() || intent["authored_root_sha256"]!=model.root().digest().to_string()
        || intent["external_frozen_basis_sha256"]!=model.root().basis().digest().to_string()
        || intent["parent_artifact_sha256"]!=parent.digest().to_string() || intent["parent_readout_sha256"]!=parent.readout_digest().to_string()
        || report["parent_readout_sha256"]!=parent.readout_digest().to_string()
        || intent["parent_full_manifests_sha256"]!=Digest32::of_bytes(&files["PARENT-MANIFESTS.json"]).to_string()
        || intent["native_dataset_sha256"]!=freeze.snapshot.dataset_digest.to_string() || metadata["native_dataset"]!=intent["native_dataset_sha256"]
        || metadata["dataset"]!=intent["complete_dataset_sha256"] || metadata["training_code"]!=intent["training_code_sha256"]
        || metadata["plan"]!=intent["plan"] || intent["plan"]["maximum_elapsed_micros"].as_u64().is_none_or(|n|n>5_000_000)
        || intent["planned_artifact_generation"]!=3 || intent["actual_rows"]!=metadata["measurements"]["rows"]
        || report["actual_model_write_calls"]!=2 || report["numerical_progress"]["phase"]!="returned_complete_continued_model"
        || report["numerical_progress"]["completed_parameter_steps"]!=metadata["measurements"]["steps"]
        || report["numerical_progress"]["completed_descent_checks"]!=metadata["measurements"]["steps"]
        || report["numerical_progress"]["planned_steps"]!=metadata["plan"]["steps"] || report["numerical_progress"]["rows"]!=intent["actual_rows"]
        || rows.as_array().is_none_or(|rows|Some(rows.len() as u64)!=intent["actual_rows"].as_u64()) {
        return Err("continued model, complete parent, Dataset or numerical intent differs".into());
    }
    let mut expected_union=vec![parent.dataset_digest()?,freeze.snapshot.dataset_digest];expected_union.sort();expected_union.dedup();
    if expected_union.len()!=2 || model.described_native_dataset_union()!=expected_union {
        return Err("continued numerical history omitted or changed an ancestor Dataset".into());
    }
    let expected_inputs=["AUTHORED-ROOT.bin","PARENT-ARTIFACT.bin","PARENT-READOUT.bin","PARENT-MANIFESTS.json",
        "ROWS.json","COMPLETE-SOURCES.bin","NATIVE-DATASET-FREEZE.json","TRAINING-RUNTIME.json"];
    if intent["original_files"].as_object().is_none_or(|pins|pins.len()!=expected_inputs.len()) {return Err("complete training input set differs".into());}
    for name in expected_inputs {
        if intent["original_files"][name]!=Digest32::of_bytes(&files[name]).to_string() {return Err("training intent full original input digest differs".into());}
    }
    check_sources(files,&intent)?;check_models(files,&intent,intent_digest)?;
    Ok((model,parents))
}

fn check_sources(files:&BTreeMap<String,Vec<u8>>,intent:&serde_json::Value) -> Result<()> {
    let source=canonical(&files["CONTINUATION-SOURCE-INTENT.json"])?;
    let returned=canonical(&files["CONTINUATION-SOURCE-RETURN.json"])?;
    if source["schema"]!="hepta.continued-readout.cumulative-source-intent.v2" || source["transaction_id"]!=intent["attempt_id"]
        || source["adoption"]!="NO_ADOPTION" || returned["schema"]!="hepta.continued-readout.original-source-grants.v2" || returned["adoption"]!="NO_ADOPTION"
        || source["parent_artifact_sha256"]!=intent["parent_artifact_sha256"] || source["parent_readout_sha256"]!=intent["parent_readout_sha256"]
        || source["authored_root_sha256"]!=intent["authored_root_sha256"] || source["new_native_dataset_sha256"]!=intent["native_dataset_sha256"]
        || source["complete_dataset_sha256"]!=intent["complete_dataset_sha256"]
        || source["rows_sha256"]!=Digest32::of_bytes(&files["ROWS.json"]).to_string()
        || source["complete_source_bytes_sha256"]!=Digest32::of_bytes(&files["COMPLETE-SOURCES.bin"]).to_string()
        || returned["intent_sha256"]!=Digest32::of_bytes(&files["CONTINUATION-SOURCE-INTENT.json"]).to_string()
        || returned["full_session_originals_sha256"]!=Digest32::of_bytes(&files["CONTINUATION-SESSION-ORIGINALS.bin"]).to_string()
        || intent["source_intent_sha256"]!=returned["intent_sha256"] || intent["source_return_sha256"]!=Digest32::of_bytes(&files["CONTINUATION-SOURCE-RETURN.json"]).to_string()
        || intent["source_session_originals_sha256"]!=returned["full_session_originals_sha256"] || !returned["batch_error"].is_null()
        || returned["inherited_policies_reissued"]!=false || returned["completed_policy_coverage"]!=intent["actual_rows"] {
        return Err("original cumulative source content and return differ".into());
    }
    let grants=returned["actual_grant_returns"].as_array().ok_or("actual new grant returns absent")?;
    if Some(grants.len() as u64)!=returned["expected_new_policy_returns"].as_u64() {return Err("new grant original coverage differs".into());}
    for (index,grant) in grants.iter().enumerate() {
        let original=canonical(&files[&format!("CONTINUATION-FIRST-GRANT-{index:02}.json")])?;
        if original!=grant["returned"] || !grant["archive_error"].is_null() || original["dispatch"]!="SUBMITTED"
            || original["original_return"].is_null() || !original["return_error"].is_null() || !original["cut_completion_error"].is_null()
            || !original["authority_postcheck_error"].is_null() {return Err("failed or missing actual new-source return cannot form a candidate".into());}
    }
    let mut tail=files["CONTINUATION-SESSION-ORIGINALS.bin"].strip_prefix(b"hepta.continued-readout.original-source-session.v2\0").ok_or("session archive profile differs")?;
    let count=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("session archive count absent")?.try_into()?))?;tail=&tail[8..];
    let manifest=source["source_session_originals"].as_array().ok_or("complete original session manifest absent")?;
    if count!=manifest.len() || !(1..=128).contains(&count) {return Err("bounded complete original session manifest required".into());}
    let mut names=BTreeSet::new();
    for expected in manifest {
        let name=std::str::from_utf8(frame(&mut tail)?)?;let raw=frame(&mut tail)?;
        if !names.insert(name.to_owned()) || name.len()>128 || !name.bytes().all(|c|c.is_ascii_alphanumeric() || b"_.-".contains(&c))
            || expected["name"]!=name || expected["bytes"].as_u64()!=Some(raw.len() as u64) || expected["sha256"]!=Digest32::of_bytes(raw).to_string() {
            return Err("complete original session bytes differ".into());
        }
    }
    if !tail.is_empty() || ["REQUESTED.json","PREPARED.json","SIGNED-RETURN.json","ORIGINAL-RETURN.json"].iter().any(|name|!names.contains(*name)) {
        return Err("complete signed source-session originals absent or trailing data present".into());
    }Ok(())
}

fn check_models(files:&BTreeMap<String,Vec<u8>>,intent:&serde_json::Value,intent_digest:Digest32) -> Result<()> {
    let model_intent=canonical(&files["CONTINUATION-MODEL-INTENT.json"])?;let terminal=canonical(&files["CONTINUATION-MODEL-RETURN.json"])?;
    let common=serde_json::to_vec(&("hepta.continued-readout.actual-model-permissions.v2",&intent["attempt_id"],
        &intent["source_intent_sha256"],&intent["source_return_sha256"],&intent["parent_artifact_sha256"],&intent["parent_readout_sha256"],
        &intent["authored_root_sha256"],&intent["native_dataset_sha256"],&intent["complete_dataset_sha256"],&intent["external_frozen_basis_sha256"]))?;
    if model_intent["schema"]!="hepta.continued-readout.model-authority-intent.v2" || model_intent["training_intent_sha256"]!=intent_digest.to_string()
        || model_intent["source_binding_sha256"]!=Digest32::of_bytes(&common).to_string() || model_intent["leases"].as_array().is_none_or(|v|v.len()!=2)
        || terminal["schema"]!="hepta.continued-readout.original-model-authority-return.v2" || terminal["actual_write_calls"]!=2
        || !terminal["admission_error"].is_null() || terminal["adoption"]!="NO_ADOPTION" {
        return Err("complete actual model authority intent and return required".into());
    }
    let mut ids=BTreeSet::new();
    for (index,role) in ["ModelUse","ModelUpdate"].iter().enumerate() {
        let lease:AuthorityLease=serde_json::from_slice(&files[&format!("CONTINUATION-MODEL-{index}-LEASE.json")])?;lease.validate()?;
        let encoded=serde_json::to_value(&lease)?;let returned=canonical(&files[&format!("CONTINUATION-MODEL-{index}-RETURN.json")])?;
        let admission=canonical(&files[&format!("CONTINUATION-MODEL-{index}-ADMITTED.json")])?;
        let scope=Digest32::of_bytes(&serde_json::to_vec(&(role,Digest32::of_bytes(&common).to_string()))?);
        let lifetime=intent["lease_lifetime_ms"].as_u64().ok_or("original model lifetime absent")?;
        let expected_id=if index==0 {&intent["model_use_lease_id"]} else {&intent["model_update_lease_id"]};
        if !ids.insert(lease.lease_id.clone()) || expected_id.as_str()!=Some(lease.lease_id.as_str()) || lease.revision!=1 || !(1_000..=60_000).contains(&lifetime)
            || lease.issued_at_unix_ms.checked_add(lifetime)!=Some(lease.expires_at_unix_ms) || model_intent["leases"][index]!=encoded
            || lease.binding.operation_class!=format!("cell.continued-readout.{role}.v2") || lease.binding.scope_sha256!=scope.into_array()
            || lease.binding.payload_sha256!=intent_digest.into_array() || lease.binding.destination_id!="hepta.agentd.continued-software-readout-research-candidate.v2"
            || returned["schema"]!="hepta.continued-readout.original-model-put.v2" || returned["declared_lease"]!=encoded || returned["actual_return"]["lease"]!=encoded
            || !returned["error"].is_null() || terminal["actual_returns"][index]["returned"]!=returned["actual_return"]
            || !terminal["actual_returns"][index]["error"].is_null() || admission["schema"]!="hepta.continued-readout.original-model-admission.v2"
            || admission["lease_sha256"]!=Digest32::of_bytes(&files[&format!("CONTINUATION-MODEL-{index}-LEASE.json")]).to_string()
            || admission["training_intent_sha256"]!=intent_digest.to_string() {
            return Err("original two model leases, returned writes or admissions differ".into());
        }
        let witness:VerifiedUseTokenWitnessV1=serde_json::from_value(admission["actual_witness"].clone())?;witness.validate()?;
        let mut binding=b"hepta.kernel.authority.verified-use-binding.authority-lease.v1\0".to_vec();binding.extend_from_slice(&serde_json::to_vec(&lease.binding)?);
        let VerifiedUseAuthorityRefV1::AuthorityLease(reference)=witness.authority_ref else {return Err("model admission witness family differs".into());};
        if witness.boundary!=VerifiedUseBoundaryV1::DispatchEntry || witness.authority_epoch!=lease.authority_epoch
            || witness.verified_at_unix_ms<lease.issued_at_unix_ms || witness.verified_at_unix_ms>=lease.expires_at_unix_ms
            || reference.owner_id!=model_intent["model_owner"].as_str().ok_or("actual model owner absent")? || reference.lease_id!=lease.lease_id
            || reference.lease_revision!=lease.revision || reference.binding_sha256!=Digest32::of_bytes(&binding).into_array()
            || returned["actual_return"]["store_revision"].as_u64().is_none_or(|n|n>reference.store_revision) {
            return Err("historical model witness differs from the original actual put".into());
        }
    }Ok(())
}
