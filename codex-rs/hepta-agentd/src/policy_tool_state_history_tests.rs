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
