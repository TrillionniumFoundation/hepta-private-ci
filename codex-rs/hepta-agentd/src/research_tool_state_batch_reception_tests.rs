//! Actual ordinary Memory/citation/revoke mechanics using nineteen previously
//! recorded public bodies. No child, tool call, new label or cohort is run.
use super::*;
use crate::policy_tool_state_codec as codec;
use crate::policy_tool_state_dataset::memory_content::check_original_citations;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::{EventMemoryProcessConfigV1,PolicyEligibleToolExposureV2};
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::time::Duration;

fn originals() -> Result<Vec<PolicyEligibleToolExposureV2>> {
    let first=include_bytes!("../tests/fixtures/policy_tool_exposure_v2/public-originals.json");
    let next=include_bytes!("../tests/fixtures/policy_tool_exposure_v2/next-task-public-originals-v1.json");
    assert_eq!(Digest32::of_bytes(next).to_string(),"45148363daab2aa6a2a784e3415101ebaa2d596f744b77bf80b6da844cccdcc8");
    let mut bodies=Vec::new();
    for raw in [first.as_slice(),next.as_slice()] {
        let value:Value=serde_json::from_slice(raw)?;
        for entry in value["entries"].as_array().ok_or("complete original public capsule")? {
            let raw=codec::text(&entry["body_utf8"])?.as_bytes();let digest=Digest32::of_bytes(raw);
            assert_eq!(entry["body_sha256"],digest.to_string());
            bodies.push(PolicyEligibleToolExposureV2::from_original_bytes(raw,digest)?);
        }
    }
    assert_eq!(bodies.len(),19);Ok(bodies)
}
fn identity() -> Result<PolicyToolStateIdentityV1> {
    let request:Value=serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"))?;
    let expected=request["expected_identity"].clone();
    let config=PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:"/mechanism-no-python".into(),project_root:"/mechanism-no-child".into(),
        python_sha256:codec::text(&expected["runtime"]["executable_sha256"])?.parse()?,runtime_sha256:Digest32::of_bytes(&codec::canonical(&expected["runtime"])?),
        source_pins:expected["project_module_sha256"].as_object().ok_or("complete original identity")?.iter()
            .map(|(path,hash)|Ok((PathBuf::from(path),codec::text(hash)?.parse()?))).collect::<Result<_>>()?,
        maximum_elapsed:Duration::from_secs(25),
    })?;PolicyToolStateIdentityV1::from_process(&config,expected)
}
async fn read(memory:&ResearchToolStateMemoryV1,purpose:&SharedExperiencePurposeV1,uses:&[SharedExperienceUseV1]) -> Result<Vec<Value>> {
    let result=memory.memory.with_current_replay_sources_v1(&memory.consumer,purpose,uses,budget(),|entry| -> Result<Vec<Value>> {
        entry.check_current()?;let mut captured=Vec::new();
        for source in entry.sources() {
            let usage=source.usage();let raw=usage.memory().content.as_bytes();
            let content=PolicyToolMemoryContentV1::decode(raw,Digest32::of_bytes(raw),true)?;
            let row=json!({"memory":usage.memory(),"citations_sha256":source.citations_digest().as_str(),
                "original_citation_metadata_utf8":source.original_citation_metadata_bytes().iter().map(|raw|
                    std::str::from_utf8(raw).map(str::to_owned)).collect::<std::result::Result<Vec<_>,_>>()?});
            check_original_citations(&row,&content)?;captured.push(row);
        }Ok(captured)
    }).await?;
    result.source_postcheck?;result.outcome
}

#[test]
fn explicit_layout_preserves_all_nineteen_bodies_and_rejects_omission_overflow_or_oversized_grant_lists() -> Result<()> {
    let bodies=originals()?;let batches=prepare_batches(&bodies,&[14,5])?;
    assert_eq!(batches.iter().map(|batch|batch.bodies().len()).collect::<Vec<_>>(),vec![14,5]);
    for sizes in [vec![],vec![14,4],vec![14,6],vec![0,19],vec![33],vec![1;17]] {
        assert!(prepare_batches(&bodies,&sizes).is_err());
    }Ok(())
}

#[tokio::test]
async fn actual_nineteen_source_citations_two_grants_cold_restore_and_whole_batch_withdrawal() -> Result<()> {
    let temporary=tempfile::tempdir()?;let base=std::fs::canonicalize(temporary.path())?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:base.join("data"),custody_directory:base.join("custody")},
        namespace:"research:tool-batch-citations-mechanism".into(),purpose_digest:Digest32::of_bytes(b"original nineteen public bytes and whole batch withdrawal"),
        objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),authority_lifetime_ms:300_000,
        clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let identity=identity()?;let root=AuthoredToolStateRootV1::initialize(&identity)?;
    let memory=namespace.create_tool_state_memory(&root,/*lifetime_ms*/120_000).await?;
    let bodies=originals()?;let batches=prepare_batches(&bodies,&[14,5])?;
    let journal=files::create_directory(&namespace._data,"explicit-batch-reception-mechanism")?;
    let mut progress=json!({});let (purpose,uses)=receive_batches(&namespace,&memory,&identity,&batches,&journal,&mut progress).await?;
    assert_eq!(uses.len(),2);assert_eq!(progress["source_append_attempts"],19);assert_eq!(progress["complete_returned_grants"],2);
    assert_eq!(uses.iter().map(|usage|usage.memory().citations.len()).collect::<Vec<_>>(),vec![14,5]);
    let observed=read(&memory,&purpose,&uses).await?;
    let copies=observed.iter().map(|row|PolicyToolMemoryContentV1::decode(codec::text(&row["memory"]["content"])?.as_bytes(),
        codec::text(&row["memory"]["content_sha256"])?.parse()?,true)).collect::<Result<Vec<_>>>()?;
    let actual=copies.iter().flat_map(|content|content.bodies().iter().map(|body|body.original_bytes().to_vec())).collect::<BTreeSet<_>>();
    assert_eq!(actual,bodies.iter().map(|body|body.original_bytes().to_vec()).collect());
    let cut=memory.memory.current_anchor().await?;memory.close().await?;
    let cold=namespace.open_tool_state_memory(&root).await?;assert_eq!(cold.memory.current_anchor().await?,cut);
    assert_eq!(read(&cold,&purpose,&uses).await?,observed);
    cold.memory.revoke_shared_experience(&cold.access,&uses[0]).await?;
    assert!(read(&cold,&purpose,&uses).await.is_err());
    let unaffected=read(&cold,&purpose,&uses[1..]).await?;assert_eq!(unaffected.len(),1);
    assert_eq!(unaffected[0]["memory"],serde_json::to_value(uses[1].memory())?);
    assert_eq!(observed.len(),2);cold.close().await?;Ok(())
}
