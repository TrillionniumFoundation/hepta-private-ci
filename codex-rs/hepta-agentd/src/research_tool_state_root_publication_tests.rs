//! Actual enrolled owner, original ACK and complete cold bytes. No learner,
//! environment execution, derived Dataset or scientific outcome is fabricated.
use super::*;
use pretty_assertions::assert_eq;
use std::time::Duration;

#[test]
fn ordinary_tool_root_publication_cold_reopens_complete_original_and_retains_ack() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")},
        namespace:"research:tool-root-publication-mechanism".into(),
        purpose_digest:Digest32::of_bytes(b"authored root publication mechanism only; no worker"),
        objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),authority_lifetime_ms:300_000,
        clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=super::super::tool_tests::tool_root()?;let mut owner=namespace.create_tool_state_artifacts(&root)?;
    assert!(owner.cold_authored_tool_root(&root).is_err());
    let captured=owner.publish_authored_tool_root(&root)?;
    let receipt=captured.checked()?;
    assert!(!receipt.authority.grants_any());assert_eq!(receipt.registry_head_digest,owner.0.owner.registry().snapshot().head_digest);
    let manifest=captured.manifest.clone();let report=captured.report();let floor=owner.0.expected.clone();
    assert_eq!(manifest.manifest.kind,ArtifactKind::Policy);assert_eq!(manifest.manifest.source_dataset_digests,vec![]);
    assert!(floor.pending.is_none());assert!(floor.current.is_some());
    owner.0.recheck_tool_observed_time(namespace.clock.now_unix_ms()?)?;
    assert!(owner.0.recheck_tool_observed_time(namespace.identity.issued_at_unix_ms-1).is_err());
    assert!(owner.0.recheck_tool_observed_time(namespace.identity.expires_at_unix_ms+1).is_err());
    let original=files::read(&owner.0.data,"GENERATION-1-PUBLICATION-RETURN.json",128*1024)?;
    assert!(owner.publish_authored_tool_root(&root).is_err());
    assert_eq!(files::read(&owner.0.data,"GENERATION-1-PUBLICATION-RETURN.json",128*1024)?,original);
    let (_,lineage)=owner.cold_authored_tool_root(&root)?;
    let description=lineage.descriptor_bytes().to_vec();drop(owner);
    let reopened=namespace.open_tool_state_artifacts(&root)?;
    let (_,lineage)=reopened.cold_authored_tool_root(&root)?;
    assert_eq!(lineage.descriptor_bytes(),description);assert_eq!(reopened.0.expected,floor);
    assert_eq!(reopened.0.owner.registry().records().len(),1);
    let (config,identity)=super::super::tool_tests::tool_profile()?;
    let (_,complete)=reopened.cold_tool_state(&root,&config,&identity)?;
    assert_eq!(complete.lineage().descriptor_bytes(),description);
    assert_eq!(complete.payload(),root.payload());assert_eq!(complete.leaf(),&manifest);
    assert_eq!(complete.report()["original_proof_sha256"],json!([]));
    assert_eq!(reopened.next_tool_artifact_ids(&complete)?,(reopened.0.identity.id("conditional-tool-state-generation-2")?,
        reopened.0.identity.id("conditional-tool-state-learner")?));
    reopened.0.require_tool_history_current(&complete)?;
    let path=reopened.0.root.join("payloads").join(format!("{}-{}.bin",manifest.manifest.artifact_id,manifest.manifest.bytes_digest));
    let mut changed=std::fs::read(&path)?;assert_eq!(changed,root.payload());changed[0]^=1;std::fs::write(&path,changed)?;
    assert!(reopened.cold_authored_tool_root(&root).is_err());
    assert!(reopened.cold_tool_state(&root,&config,&identity).is_err());
    // A later refusal cannot erase or reclassify the original successful effect.
    assert_eq!(captured.report(),report);assert!(captured.checked().is_ok());
    assert_eq!(files::read(&reopened.0.data,"GENERATION-1-PUBLICATION-RETURN.json",128*1024)?,original);
    Ok(())
}

#[test]
fn full_policy_storage_refuses_model_alias_missing_support_and_noncanonical_bytes() -> Result<()> {
    let root=super::super::tool_tests::tool_root()?;
    let full=validate_artifact_manifest_v2(root.manifest(StableId::new("tool-root-codec")?,StableId::new("tool-learner-codec")?,10,20)?,10)?;
    let bytes=encode_tool_manifest(&full)?;
    assert_eq!(decode_tool_manifest(&bytes,10)?,full);
    let original:Value=serde_json::from_slice(&bytes)?;
    for (field,value) in [("kind",json!("Model")),("encoded_size_bytes",json!(1)),("lineage_digests",json!([])),("predecessor_ids",json!(["missing-parent"]))] {
        let mut changed=original.clone();changed["node"][field]=value;
        assert!(decode_tool_manifest(&serde_json::to_vec(&changed)?,10).is_err());
    }
    let mut incomplete=original;incomplete["node"].as_object_mut().ok_or("node map")?.remove("training_code_digest");
    assert!(decode_tool_manifest(&serde_json::to_vec(&incomplete)?,10).is_err());
    let mut padding=bytes.clone();padding.push(b'\n');assert!(decode_tool_manifest(&padding,10).is_err());
    assert!(decode_tool_manifest(&bytes,9).is_err());assert!(decode_tool_manifest(&bytes,21).is_err());
    Ok(())
}
