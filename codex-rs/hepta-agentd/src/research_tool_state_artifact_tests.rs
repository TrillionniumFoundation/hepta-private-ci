//! Actual common Artifact authority and cold floor; no worker or publication.
use super::*;
use crate::policy_tool_state_codec::{self as codec,PolicyToolStateIdentityV1};
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::EventMemoryProcessConfigV1;
use pretty_assertions::assert_eq;
use std::time::Duration;

pub(super) fn tool_profile() -> Result<(PolicyToolStateProcessConfigV1,PolicyToolStateIdentityV1)> {
    let raw:serde_json::Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"))?;
    let expected=raw["expected_identity"].clone();
    let config=PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:"/authored-mechanism-no-python".into(),project_root:"/authored-mechanism-no-worker".into(),
        python_sha256:codec::text(&expected["runtime"]["executable_sha256"])?.parse()?,runtime_sha256:Digest32::of_bytes(&codec::canonical(&expected["runtime"])?),
        source_pins:expected["project_module_sha256"].as_object().ok_or("complete fixture identity")?.iter()
            .map(|(p,h)|Ok((PathBuf::from(p),codec::text(h)?.parse()?))).collect::<Result<_>>()?,maximum_elapsed:Duration::from_secs(5),
    })?;
    let identity=PolicyToolStateIdentityV1::from_process(&config,expected)?;
    Ok((config,identity))
}
pub(super) fn tool_root() -> Result<AuthoredToolStateRootV1> {
    AuthoredToolStateRootV1::initialize(&tool_profile()?.1)
}

#[test]
fn ordinary_tool_artifact_enrollment_cold_opens_only_exact_profile_and_independent_floor() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")},
        namespace:"research:tool-artifact-authority-mechanism".into(),purpose_digest:Digest32::of_bytes(b"authored Tool authority mechanics; no child or observation"),
        objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),authority_lifetime_ms:300_000,
        clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let root=tool_root()?;let owner=namespace.create_tool_state_artifacts(&root)?;
    let names=profile::ArtifactProfile::ToolState.names();let identity=owner.0.identity.clone();let floor=owner.0.expected.clone();
    let original=std::fs::read(namespace.paths.data_directory.join(names.directory).join("ROOT-ENROLLMENT.json"))?;
    let value:serde_json::Value=serde_json::from_slice(&original)?;
    assert_eq!(value["body"]["tool_state_root"],root.digest().to_string());assert!(value["body"].get("readout_root").is_none());
    assert!(wire::decode_signed(profile::ArtifactProfile::Readout,&original).is_err());
    let decoded=wire::decode_signed(profile::ArtifactProfile::ToolState,&original)?;
    assert_eq!(decoded.body,identity);assert_eq!(wire::encode_signed(&decoded)?,original);
    assert_ne!(identity.writer_key,identity.head_key);
    assert_eq!(owner.0.signing_key("writer",identity.writer_key)?.verifying_key().to_bytes(),identity.writer_key);
    assert!(owner.0.signing_key("head",identity.writer_key).is_err());
    let mut changed=value.clone();changed["body"]["readout_root"]=root.digest().to_string().into();
    assert!(wire::decode_signed(profile::ArtifactProfile::ToolState,&serde_json::to_vec(&changed)?).is_err());
    changed=value;changed["body"]["schema"]=profile::ArtifactProfile::Readout.names().enrollment.into();
    assert!(wire::decode_signed(profile::ArtifactProfile::ToolState,&serde_json::to_vec(&changed)?).is_err());
    assert!(namespace.create_tool_state_artifacts(&root).is_err());
    assert_eq!(std::fs::read(namespace.paths.data_directory.join(names.directory).join("ROOT-ENROLLMENT.json"))?,original);
    assert!(namespace.open_readout_artifacts(&tests::authored_root()?).is_err());
    assert!(!namespace.paths.data_directory.join(DIRECTORY).exists());
    drop(owner);
    let reopened=namespace.open_tool_state_artifacts(&root)?;
    assert_eq!((&reopened.0.identity,&reopened.0.expected),(&identity,&floor));
    assert_eq!(reopened.0.owner.registry().records().len(),0);reopened.0.current()?;drop(reopened);
    let cut=namespace.paths.custody_directory.join(names.directory).join("independent-floor");
    std::fs::rename(&cut,cut.with_extension("retained-original"))?;
    assert!(namespace.open_tool_state_artifacts(&root).is_err());assert!(!cut.exists());
    Ok(())
}
