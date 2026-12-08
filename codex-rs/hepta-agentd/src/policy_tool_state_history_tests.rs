//! One real native original proof; all mutants are read-only data cases.
//! No original process, signer, namespace, tool or experiment is repeated.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use pretty_assertions::assert_eq;
use std::path::PathBuf;
use std::time::Duration;

const PROOF:&[u8]=include_bytes!("../tests/fixtures/policy_tool_state_process/native-initial-proof-v1.json");
const ORIGINAL_SHA:&str="2b2b36e8181f7918edf83749d22b4c09a27c80b3cf934cdb0d2b583a85fbdf9d";
struct Fixture {prior:Vec<u8>,payload:Vec<u8>,config:PolicyToolStateProcessConfigV1,identity:PolicyToolStateIdentityV1}
impl Fixture {
    fn new() -> Result<Self> {
        let p:Value=serde_json::from_slice(PROOF)?;
        let request:Value=serde_json::from_str(codec::text(&p["original_request_utf8"])?)?;
        let response:Value=serde_json::from_str(codec::text(&p["original_stdout_utf8"])?)?;
        let prep:Value=serde_json::from_str(codec::text(&p["original_preparation_utf8"])?)?;
        let expected=request["expected_identity"].clone();
        let config=PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
            python:"/read-only-original-no-execution".into(),project_root:"/read-only-original-no-worker".into(),
            python_sha256:codec::text(&expected["runtime"]["executable_sha256"])?.parse()?,
            runtime_sha256:Digest32::of_bytes(&codec::canonical(&expected["runtime"])?),
            source_pins:expected["project_module_sha256"].as_object().ok_or("original source pins")?.iter()
                .map(|(path,sha)|Ok((PathBuf::from(path),codec::text(sha)?.parse()?))).collect::<Result<_>>()?,
            maximum_elapsed:Duration::from_nanos(codec::count(&prep["maximum_elapsed_nanos"])?) })?;
        let identity=PolicyToolStateIdentityV1::from_process(&config,expected)?;
        Ok(Self {prior:codec::canonical_line(&request["prior_artifact"])?,payload:codec::canonical_line(&response["artifact"])?,config,identity})
    }
    fn decode(&self,proof:&[u8],digest:Digest32) -> Result<OriginalToolStateTransitionV1> {
        OriginalToolStateTransitionV1::decode(proof,digest,&self.prior,&self.payload,&self.config,&self.identity)
    }
}

#[test]
fn actual_native_original_proof_binds_full_empty_parent_output_and_model_records() -> Result<()> {
    let f=Fixture::new()?;assert_eq!(Digest32::of_bytes(PROOF).to_string(),ORIGINAL_SHA);
    let decoded=f.decode(PROOF,ORIGINAL_SHA.parse()?)?;
    let authored=AuthoredToolStateRootV1::from_original_bytes(&f.prior,Digest32::of_bytes(&f.prior),&f.identity)?;
    assert_eq!((decoded.prior_payload(),decoded.payload(),decoded.original_proof()),(authored.payload(),f.payload.as_slice(),PROOF));
    assert_eq!(decoded.dataset_digest().to_string(),"1bd13c2750f4667ce1eb3a0a80b037ebf511d877faf3b528a25a0910db60ab95");
    assert_eq!(Digest32::of_bytes(decoded.payload()).to_string(),"9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773");
    assert_eq!(decoded.prior_pin()["manifest"]["content_digest"],authored.digest().to_string());
    Ok(())
}

#[test]
fn original_commitment_and_complete_parent_cannot_be_replaced_by_valid_output_or_prefix() -> Result<()> {
    let f=Fixture::new()?;
    assert!(f.decode(PROOF,Digest32::of_bytes(b"other original proof")).is_err());
    assert!(f.decode(&PROOF[..PROOF.len()-1],ORIGINAL_SHA.parse()?).is_err());
    assert!(OriginalToolStateTransitionV1::decode(PROOF,ORIGINAL_SHA.parse()?,&f.payload,&f.payload,&f.config,&f.identity).is_err());
    assert!(OriginalToolStateTransitionV1::decode(PROOF,ORIGINAL_SHA.parse()?,&f.prior,&f.prior,&f.config,&f.identity).is_err());
    Ok(())
}

#[test]
fn complete_historical_prior_pin_matches_original_manifest_but_v1_cannot_claim_v2_lineage() -> Result<()> {
    use crate::policy_tool_artifact_lineage::{ToolArtifactLineageV1,decode_tool_manifest,projection};
    let f=Fixture::new()?;let decoded=f.decode(PROOF,ORIGINAL_SHA.parse()?)?;
    let pin=decoded.prior_spec()?;
    let bytes=include_bytes!("../tests/fixtures/policy_tool_state_process/native-root-manifest-v1.json");
    assert_eq!(Digest32::of_bytes(bytes).to_string(),"120ce0ba0cf2941949007268c0ddf0bd620a4cfa8fa0a3f3d0ce23d238afeb14");
    // Explicit data conversion retains every original field. This new storage
    // envelope is not represented as an old native record or current authority.
    let mut node:Value=serde_json::from_slice(bytes)?;
    assert_eq!(node["schema"],"hepta.tool-fixture.complete-v2-manifest.v1");
    node.as_object_mut().ok_or("original manifest")?.remove("schema");
    node["manifest_sha256"]=json!(pin.manifest.support_digest.to_string());
    let envelope=serde_json::to_vec(&json!({"schema":"hepta.full-tool-artifact-node.v1","node":node}))?;
    let full=decode_tool_manifest(&envelope,1796740511)?;
    assert_eq!(pin.manifest,projection(&full));assert_eq!(pin.registry_receipt.records,1);
    let root=AuthoredToolStateRootV1::from_original_bytes(&f.prior,Digest32::of_bytes(&f.prior),&f.identity)?;
    let lineage=ToolArtifactLineageV1::from_manifests(&root,vec![full.manifest])?;
    assert!(decoded.require_complete_prior_lineage(&lineage).is_err());
    // Original V1 proof lacks a full predecessor descriptor. It remains valid
    // historical data and cannot acquire a new source/grant ancestry capability.
    assert!(f.decode(PROOF,ORIGINAL_SHA.parse()?)?.into_original_grant_cut().is_err());
    for (pointer,value) in [("/manifest/kind",json!("model")),("/manifest/generation",json!(0)),("/registry/records",json!(-1)),
        ("/registry/head_digest",json!("not-an-original-digest"))] {
        let mut original=f.decode(PROOF,ORIGINAL_SHA.parse()?)?;
        *original.prior_pin.pointer_mut(pointer).ok_or("original prior field")?=value;
        assert!(original.prior_spec().is_err(),"{pointer}");
    }
    Ok(())
}

#[test]
fn complete_memory_bodies_join_public_inputs_without_counting_duplicate_grants_twice() -> Result<()> {
    let original:Value=serde_json::from_slice(PROOF)?;
    let descriptor:Value=serde_json::from_str(codec::text(&original["original_dataset_utf8"])?)?;
    let proposal:Value=serde_json::from_str(codec::text(&descriptor["complete_proposal_utf8"])?)?;
    let expected=memory_public_sources(&proposal)?;assert_eq!(expected.len(),14);
    let mut duplicate=proposal.clone();let mut row=duplicate["sources"][0].clone();row["policy_id"]=json!("different-retained-grant-data-only");
    duplicate["sources"].as_array_mut().ok_or("original rows")?.push(row);
    assert_eq!(memory_public_sources(&duplicate)?,expected);
    let mut changed=proposal.clone();changed["sources"][0]["memory"]["content_sha256"]=json!("f".repeat(64));
    assert!(memory_public_sources(&changed).is_err());
    let mut changed=proposal;
    changed["sources"][0]["memory"]=changed["sources"][1]["memory"].clone();
    assert_ne!(memory_public_sources(&changed)?,expected);
    let mut descriptor=descriptor;descriptor["complete_proposal_utf8"]=json!(serde_json::to_string(&changed)?);
    let f=Fixture::new()?;let request:Value=serde_json::from_str(codec::text(&original["original_request_utf8"])?)?;
    let error=check_descriptor(&serde_json::to_string(&descriptor)?,&request,&f.prior,&f.identity).unwrap_err().to_string();
    assert_eq!(error,"complete original Memory bodies differ from the exact public input set");
    Ok(())
}

#[test]
fn explicit_v3_memory_wrapper_keeps_all_original_bodies_and_rejects_accounting_or_legacy_reinterpretation() -> Result<()> {
    use crate::policy_tool_state_dataset::memory_content::{CONTENT_PROFILE,PolicyToolMemoryContentV1};
    let original:Value=serde_json::from_slice(PROOF)?;
    let descriptor:Value=serde_json::from_str(codec::text(&original["original_dataset_utf8"])?)?;
    let old:Value=serde_json::from_str(codec::text(&descriptor["complete_proposal_utf8"])?)?;
    let expected=memory_public_sources(&old)?;
    let bodies=expected.values().map(|raw|crate::PolicyEligibleToolExposureV2::from_original_bytes(raw,Digest32::of_bytes(raw))).collect::<Result<Vec<_>>>()?;
    let batch=PolicyToolMemoryContentV1::batch(&bodies)?;
    // Deliberate data-only metadata case, never claimed to be a native old row
    // or a new signed freeze. Actual citations/grants require the owner stage.
    let mut row=old["sources"][0].clone();
    row["memory"]["content"]=json!(std::str::from_utf8(batch.original_bytes())?);
    row["memory"]["content_sha256"]=json!(Digest32::of_bytes(batch.original_bytes()).to_string());
    let mut value=old.clone();value["sources"]=json!([row.clone()]);
    assert!(memory_public_sources(&value).is_err());
    // These are newly authored test metadata, not recovered original citation
    // bytes or grant authority. The complete old proof remains unchanged.
    let mut references=Vec::new();let mut metadata=Vec::new();let mut frame=Vec::new();
    let domain=b"hepta.shared-replay.citations.v1";
    frame.extend_from_slice(&(domain.len() as u64).to_be_bytes());frame.extend_from_slice(domain);
    for (index,body) in bodies.iter().enumerate() {
        let id=json!({"source_id":format!("source:v1:{}",Digest32::of_bytes(format!("synthetic-source-{index}").as_bytes())),"revision":1});
        let raw=format!("[{{\"source_id\":{},\"revision\":1}},{},\"file_observation\",{},{},0]",
            id["source_id"],row["memory"]["scope"],json!(body.digest().to_string()),body.original_bytes().len());
        frame.extend_from_slice(&(raw.len() as u64).to_be_bytes());frame.extend_from_slice(raw.as_bytes());
        references.push(id);metadata.push(raw);
    }
    row["memory"]["citations"]=json!(references);row["original_citation_metadata_utf8"]=json!(metadata);
    row["citations_sha256"]=json!(Digest32::of_bytes(&frame).to_string());value["sources"]=json!([row]);
    value["schema"]=json!("hepta.conditional-tool-state-dataset-proposal.v3");
    value["source_content_profile"]=json!(CONTENT_PROFILE);value["replay_grant_count"]=json!(1);
    value["source_body_copies"]=json!(14);value["unique_source_bodies"]=json!(14);
    assert_eq!(memory_public_sources(&value)?,expected);
    for field in ["replay_grant_count","source_body_copies","unique_source_bodies"] {
        let mut changed=value.clone();changed[field]=json!(0);
        assert!(memory_public_sources(&changed).is_err(),"{field}");
    }
    let mut changed=value.clone();changed["sources"][0]["memory"]["content"]=old["sources"][0]["memory"]["content"].clone();
    assert!(memory_public_sources(&changed).is_err());
    assert_eq!(memory_public_sources(&old)?,expected);
    Ok(())
}

#[test]
fn rehashed_outer_document_does_not_hide_broken_inner_native_and_state_links() -> Result<()> {
    let f=Fixture::new()?;let original:Value=serde_json::from_slice(PROOF)?;
    for (pointer,value) in [
        ("/historical_tool_execution_custody",json!(true)),("/native_dataset_v3",json!(true)),
        ("/prior_artifact_sha256",json!("f".repeat(64))),("/result_artifact_sha256",json!("e".repeat(64))),
        ("/actual_model_lease/binding/payload_sha256",json!(vec![0;32])),
        ("/actual_model_lease/binding/scope_sha256",json!(vec![0;32])),
        ("/original_capture/postchecks/memory/status",json!("FAILED")),
        ("/original_capture/process_sha256",json!("d".repeat(64))),
    ] {
        let mut changed=original.clone();*changed.pointer_mut(pointer).ok_or("original field")?=value;
        let bytes=serde_json::to_vec(&changed)?;
        assert!(f.decode(&bytes,Digest32::of_bytes(&bytes)).is_err(),"{pointer}");
    }
    for (field,pointer,value) in [
        ("original_model_admitted_utf8","/verified_dispatch_witness/boundary",json!("consumer_entry")),
        ("original_dataset_utf8","/original_observation/payload_digest",json!("d".repeat(64))),
        ("original_dataset_utf8","/complete_identity/runtime/python_version",json!("changed producer runtime")),
    ] {
        let mut changed=original.clone();let mut inner:Value=serde_json::from_str(codec::text(&changed[field])?)?;
        *inner.pointer_mut(pointer).ok_or("original nested field")?=value;changed[field]=json!(serde_json::to_string(&inner)?);
        let bytes=serde_json::to_vec(&changed)?;
        assert!(f.decode(&bytes,Digest32::of_bytes(&bytes)).is_err(),"{field}/{pointer}");
    }
    Ok(())
}
