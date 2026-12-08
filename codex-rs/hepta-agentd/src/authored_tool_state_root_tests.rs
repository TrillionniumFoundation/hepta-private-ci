//! Byte reconstruction gates; no learner, tool or old checkpoint is executed.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use pretty_assertions::assert_eq;
use std::path::PathBuf;

fn identity() -> Result<PolicyToolStateIdentityV1> {
    let request: Value = serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"))?;
    let value = &request["expected_identity"];
    let config = PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:PathBuf::from("/qualification-only/no-execution/python"), project_root:PathBuf::from("/qualification-only/no-execution/project"),
        python_sha256:codec::text(&value["runtime"]["executable_sha256"])?.parse()?,
        runtime_sha256:Digest32::of_bytes(&codec::canonical(&value["runtime"])?),
        source_pins:value["project_module_sha256"].as_object().ok_or("pins")?.iter()
            .map(|(key, value)| Ok((PathBuf::from(key), codec::text(value)?.parse()?))).collect::<Result<_>>()?,
        maximum_elapsed:std::time::Duration::from_secs(2),
    })?;
    PolicyToolStateIdentityV1::from_process(&config, value.clone())
}

#[test]
fn complete_empty_root_recovers_and_cannot_import_rehashed_trained_state() -> Result<()> {
    let identity = identity()?;
    let root = AuthoredToolStateRootV1::initialize(&identity)?;
    assert_eq!(AuthoredToolStateRootV1::from_original_bytes(root.payload(), root.digest(), &identity)?.payload(), root.payload());
    let original: Value = serde_json::from_slice(root.payload())?;
    for (pointer, value) in [("/checkpoint/derived/functional_facts", json!(1)), ("/checkpoint/derived/native_authority", json!(true)),
        ("/checkpoint/derived/qualified_risk", json!(0)), ("/checkpoint/derived/contexts", json!([{"caller":"learned"}]))] {
        let mut changed = original.clone();
        *changed.pointer_mut(pointer).ok_or("original empty slot")? = value;
        let raw = codec::canonical_line(&changed)?;
        assert!(AuthoredToolStateRootV1::from_original_bytes(&raw, Digest32::of_bytes(&raw), &identity).is_err());
    }
    let learned = include_bytes!("../tests/fixtures/policy_tool_state_process/artifact-worker-02.json");
    assert!(AuthoredToolStateRootV1::from_original_bytes(learned, Digest32::of_bytes(learned), &identity).is_err());
    Ok(())
}

#[test]
fn authored_root_manifest_is_only_the_exact_empty_policy_and_has_no_dataset() -> Result<()> {
    let identity = identity()?;
    let root = AuthoredToolStateRootV1::initialize(&identity)?;
    let manifest = root.manifest(StableId::new("new-tool-empty-root")?, StableId::new("explicit-tool-writer")?,
        /*created_at*/ 10, /*expires_at*/ 20)?;
    assert_eq!((manifest.kind, manifest.provenance_mode, manifest.bytes_digest, manifest.source_dataset_digests),
        (ArtifactKind::Policy, ProvenanceModeV1::DatasetIndependent, root.digest(), Vec::<Digest32>::new()));
    assert_eq!(root.parameter_scope(), identity.parameter_scope());
    assert!(root.manifest(StableId::new("expired")?, StableId::new("explicit-tool-writer")?, /*created_at*/ 20, /*expires_at*/ 10).is_err());
    Ok(())
}
