//! Real OS keys, formal owner and independent floor. The authored basis is
//! explicitly synthetic authority-mechanism input; no model was executed.
use super::*;
use crate::{FrozenSoftwareFeatureBasisV1,SemanticEncoderIdentityV1};
use std::collections::BTreeMap;
use std::time::Duration;

pub(super) fn authored_root() -> Result<AuthoredGoalErrorRootV1> {
    let d=Digest32::of_bytes(b"authored Artifact authority mechanism; no actual encoder").to_string();
    AuthoredGoalErrorRootV1::initialize(FrozenSoftwareFeatureBasisV1::new(SemanticEncoderIdentityV1 {
        model_repository:"unit/artifact-authority".into(),model_revision:"c".repeat(40),weight_files:BTreeMap::from([("model.safetensors".into(),d.clone())]),
        tokenizer_sha256:d.clone(),prompt_template_sha256:d.clone(),hidden_layer:-1,
        normalization:"none; final prompt token float32; no train/test shared whitening".into(),backend_sha256:d.clone(),
    },d.parse()?)?)
}

#[test]
fn actual_root_enrolled_artifact_owner_cold_opens_only_original_custody_floor_and_roles() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")},
        namespace:"research:artifact-owner-mechanism".into(),purpose_digest:Digest32::of_bytes(b"Artifact owner mechanics only"),objective_digest:Digest32::of_bytes(b"no program or fit"),
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=authored_root()?;let owner=namespace.create_readout_artifacts(&root)?;
    let identity=owner.identity.clone();let floor=owner.expected.clone();
    let original=std::fs::read(namespace.paths.data_directory.join(DIRECTORY).join("ROOT-ENROLLMENT.json"))?;
    let old:wire::SignedIdentity=serde_json::from_slice(&original)?;
    assert_eq!(serde_json::to_vec(&old)?,original);
    assert_eq!(wire::encode_signed(&old)?,original);
    assert_eq!(wire::decode_signed(profile::ArtifactProfile::Readout,&original)?.body,identity);
    assert!(wire::decode_signed(profile::ArtifactProfile::ToolState,&original).is_err());
    assert!(namespace.create_tool_state_artifacts(&tool_tests::tool_root()?).is_err());
    assert!(!namespace.paths.data_directory.join(profile::ArtifactProfile::ToolState.names().directory).exists());
    assert_ne!(identity.writer_key,identity.head_key);
    assert_eq!(owner.signing_key("writer",identity.writer_key)?.verifying_key().to_bytes(),identity.writer_key);
    assert!(owner.signing_key("head",identity.writer_key).is_err());
    assert!(namespace.create_readout_artifacts(&root).is_err());
    drop(owner);
    let reopened=namespace.open_readout_artifacts(&root)?;
    assert_eq!((&reopened.identity,&reopened.expected),(&identity,&floor));
    assert_eq!(reopened.owner.registry().records().len(),0);
    let store=reopened.root.clone();std::fs::rename(&store,store.with_extension("retained-original"))?;
    files::create_root(&store)?;
    assert!(reopened.current().is_err());
    std::fs::rename(&store,store.with_extension("replacement"))?;
    std::fs::rename(store.with_extension("retained-original"),&store)?;
    assert!(reopened.current().is_err());
    drop(reopened);
    let reopened=namespace.open_readout_artifacts(&root)?;
    assert_eq!(reopened.expected,floor);drop(reopened);
    let path=namespace.paths.custody_directory.join(DIRECTORY).join("independent-floor");
    std::fs::rename(&path,path.with_extension("retained-original"))?;
    assert!(namespace.open_readout_artifacts(&root).is_err());assert!(!path.exists());
    Ok(())
}

#[test]
fn actual_authored_root_publication_retains_signed_ack_floor_and_full_manifest_across_cold_open() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let objective=Digest32::of_bytes(b"authored constant publication mechanism; no Dataset or model execution");
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")},
        namespace:"research:artifact-publication-mechanism".into(),purpose_digest:objective,objective_digest:objective,
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=authored_root()?;let mut owner=namespace.create_readout_artifacts(&root)?;
    let now=owner.current()?;
    let full=root.manifest(crate::AuthoredGoalErrorRootPinsV1 {artifact_id:owner.identity.id("authored-readout-root")?,
        producer_id:owner.identity.id("fresh-readout-learner")?,objective_class_digest:objective,
        runtime_tuple_digest:Digest32::of_bytes(b"explicit synthetic authority-mechanism runtime"),
        device_profile_digest:Digest32::of_bytes(b"explicit synthetic authority-mechanism device")},now,owner.identity.expires_at)?;
    let published=owner.publish_authored_fixture(full.clone(),root.payload())?;
    let ack=published.checked()?.clone();
    assert_eq!(published.report()["adoption"],"NO_ADOPTION");
    let retained=owner.expected.clone();assert!(retained.pending.is_none());
    assert_eq!(retained.current.as_ref().ok_or("current floor absent")?.head,ack.registry_head_digest.to_string());
    let original=files::read(&owner.data,"ROOT-PUBLICATION-RETURN.json",64*1024)?;
    owner.require_manifest_current(&validate_artifact_manifest_v2(full.clone(),owner.current()?)?)?;
    // A rehashed descriptive full manifest cannot replace the actual registry's
    // authenticated support digest, even when every payload byte is identical.
    let mut false_full=full;false_full.runtime_tuple_digest=Digest32::of_bytes(b"different runtime claim");
    assert!(owner.require_manifest_current(&validate_artifact_manifest_v2(false_full,owner.current()?)?).is_err());
    drop(owner);
    let reopened=namespace.open_readout_artifacts(&root)?;
    assert_eq!(reopened.expected,retained);
    assert_eq!(files::read(&reopened.data,"ROOT-PUBLICATION-RETURN.json",64*1024)?,original);
    let full=manifest::decode(&files::read(&reopened.data,"ROOT-MANIFEST.json",128*1024)?,reopened.current()?)?;
    reopened.require_manifest_current(&full)?;
    let view=reopened.owner.current_registry_view(reopened.current()?)?;
    assert_eq!(view.receipt().head_digest,ack.registry_head_digest);
    assert_eq!(view.registry().records().len(),1);
    Ok(())
}
