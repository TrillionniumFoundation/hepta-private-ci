//! Actual owner metadata/withdrawal mechanics. Descendant payloads below are
//! explicitly authored test bytes; no Python, training or goal label is used.
use super::*;
use crate::EventMemoryProcessConfigV1;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use crate::current_artifact_replay_source::CurrentArtifactReplaySourceV1;
use crate::policy_tool_artifact_lineage::ToolArtifactLineageV1;
use crate::policy_tool_state_codec::PolicyToolStateIdentityV1;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use crate::policy_tool_state_update::POLICY_TOOL_STATE_ARTIFACT_PROFILE;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::Value;
use pretty_assertions::assert_eq;

type ImportResult<T> = crate::SemanticPredictionResultV1<T>;
#[path = "imported_count_publisher_tests_support.rs"]
mod publisher;
fn native<T>(value: ImportResult<T>) -> TestResult<T> { value.map_err(|e| e.to_string().into()) }
fn authored() -> TestResult<AuthoredToolStateRootV1> {
    let value: Value = serde_json::from_slice(include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json"))?;
    let expected = value["expected_identity"].clone();
    let config = native(PolicyToolStateProcessConfigV1::new(EventMemoryProcessConfigV1 {
        python:"/qualification-only/no-python-execution".into(), project_root:"/qualification-only/no-source-use".into(),
        python_sha256:expected["runtime"]["executable_sha256"].as_str().unwrap().parse()?,
        runtime_sha256:Digest32::of_bytes(&native(crate::policy_tool_state_codec::canonical(&expected["runtime"]))?),
        source_pins:expected["project_module_sha256"].as_object().unwrap().iter().map(|(p,h)| Ok((PathBuf::from(p),h.as_str().unwrap().parse()?))).collect::<TestResult<_>>()?,
        maximum_elapsed:Duration::from_secs(5),
    }))?;
    native(AuthoredToolStateRootV1::initialize(&native(PolicyToolStateIdentityV1::from_process(&config, expected))?))
}
fn derived(parent: &LearningArtifactManifestV2, bytes: &[u8]) -> TestResult<LearningArtifactManifestV2> {
    let mut m = parent.clone();
    m.artifact_id = StableId::new(format!("tool-lineage-generation-{}",parent.generation.get()+1))?;
    m.generation = Generation::new(parent.generation.get()+1)?;
    m.provenance_mode = ProvenanceModeV1::DatasetDerived;
    m.source_dataset_digests = vec![Digest32::of_bytes(m.artifact_id.as_str().as_bytes())];
    m.predecessor_ids = vec![parent.artifact_id.clone()]; m.rollback_predecessor = Some(parent.artifact_id.clone());
    m.schema_profile_digest = Digest32::of_bytes(POLICY_TOOL_STATE_ARTIFACT_PROFILE.as_bytes());
    m.bytes_digest = Digest32::of_bytes(bytes); m.encoded_size_bytes = bytes.len() as u64;
    Ok(m)
}

#[test]
fn full_tool_chain_rejects_missing_reordered_branched_or_relabelled_ancestry() -> TestResult<()> {
    let root = authored()?;
    let first = native(root.manifest(StableId::new("tool-root")?,StableId::new("author")?,10,100))?;
    let second = derived(&first,b"explicit authored middle fixture")?;
    let third = derived(&second,b"explicit authored leaf fixture")?;
    let original = vec![first.clone(),second.clone(),third.clone()];
    native(ToolArtifactLineageV1::from_manifests(&root,original.clone()))?;
    for chain in [vec![second.clone(),third.clone()],vec![first.clone(),third.clone()],vec![first.clone(),third.clone(),second.clone()]] {
        assert!(ToolArtifactLineageV1::from_manifests(&root,chain).is_err());
    }
    for mutation in 0..4 {
        let mut chain = original.clone();
        match mutation {
            0 => chain[2].predecessor_ids.push(first.artifact_id.clone()),
            1 => chain[1].provenance_mode=ProvenanceModeV1::DatasetIndependent,
            2 => chain[2].compatibility_digest=Digest32::of_bytes(b"another scope"),
            3 => chain[0].bytes_digest=Digest32::of_bytes(b"caller supplied learned root"),
            _ => unreachable!(),
        }
        assert!(ToolArtifactLineageV1::from_manifests(&root,chain).is_err());
    }
    Ok(())
}

async fn observe(memory: &HostCurrentCutMemoryV1, grant: &SharedExperienceGrantV1,
    usage: &SharedExperienceUseV1, source: &mut CurrentArtifactReplaySourceV1, lineage: &ToolArtifactLineageV1,
    owner: &LearningArtifactOwnerService) -> TestResult<ImportResult<()>> {
    let returned = memory.with_current_replay_sources_v1(&grant.consumer,&grant.purpose,std::slice::from_ref(usage),
        SharedReplayConsumerBudgetV1 {maximum_content_bytes:1024*1024,maximum_elapsed_micros:15_000_000},
        |live| source.with_current_source(live,|entry| lineage.check_current(entry,owner))).await?;
    returned.source_postcheck?;
    let artifact = returned.outcome?; artifact.source_postcheck?;
    Ok(artifact.outcome)
}

#[tokio::test]
async fn actual_full_tool_ancestry_blocks_a_withdrawn_middle_dataset_while_v1_leaf_remains_candidate() -> TestResult<()> {
    let root = authored()?;
    let temp = tempfile::tempdir()?;
    let c = Context::at(temp.path().canonicalize()?,root.parameter_scope())?;
    let memory = c.initialize().await?;
    let (grant,usage) = granted(&c,&memory).await?;
    let now = c.clock.now_unix_ms()? / 1000;
    let publisher = native(publisher::CountPublisher::new_tool(&c.root.join("lineage-artifacts"),now))?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let first = native(root.manifest(StableId::new("tool-lineage-generation-1")?,publisher.config.writer_lease.producer_id.clone(),now,now+90))?;
    let middle = b"explicit authored middle fixture"; let leaf = b"explicit authored leaf fixture";
    let second = derived(&first,middle)?; let third = derived(&second,leaf)?;
    let full = vec![first,second.clone(),third.clone()];
    let lineage = native(ToolArtifactLineageV1::from_manifests(&root,full.clone()))?;
    let mut head = None;
    for (index,(m,payload)) in full.iter().zip([root.payload(),middle.as_slice(),leaf.as_slice()]).enumerate() {
        let request = native(publisher.request(&owner,m.clone(),payload.to_vec(),&format!("tool-lineage-publication-{index}"),c.clock.now_unix_ms()? / 1000))?;
        head=Some(request.signed_current_head.clone()); assert!(!owner.publish(request)?.authority.grants_any());
    }
    let mut source = native(publisher.cold_source(&owner,&third.artifact_id,head.ok_or("actual head")?,c.clock.now_unix_ms()? / 1000))?;
    native(observe(&memory,&grant,&usage,&mut source,&lineage,&owner).await?)?;
    let mut forged = full;
    forged[1].source_dataset_digests=vec![Digest32::of_bytes(b"replacement Dataset not in native support digest")];
    let forged = native(ToolArtifactLineageV1::from_manifests(&root,forged))?;
    assert!(observe(&memory,&grant,&usage,&mut source,&forged,&owner).await?.is_err());
    let mut withdrawals = owner.withdrawal_registry().clone();
    withdrawals.append(DatasetWithdrawalNoticeV1 { notice_id:StableId::new("actual-middle-dataset-withdrawal")?,
        dataset_digest:second.source_dataset_digests[0],source_tombstone_digest:Digest32::of_bytes(b"explicit authority-mechanism tombstone"),
        authority_id:StableId::new("tool-state-dev-dataset-controller")?,credential_chain_digest:Digest32::of_bytes(b"authored contract fixture credential"),
        signing_key_digest:Digest32::of_bytes(b"authored contract fixture key"),authority_epoch:1,issued_at:c.clock.now_unix_ms()? / 1000 })?;
    owner.install_withdrawal_frontier(withdrawals)?;
    assert!(owner.registry().is_eligible(&third.artifact_id));
    assert!(owner.withdrawal_registry().admit_manifest(third.clone(),c.clock.now_unix_ms()? / 1000).is_ok());
    assert!(observe(&memory,&grant,&usage,&mut source,&lineage,&owner).await?.is_err());
    assert_eq!(owner.registry().manifest(&third.artifact_id).unwrap().content_digest,Digest32::of_bytes(leaf));
    memory.close().await;
    Ok(())
}

#[tokio::test]
async fn full_tool_ancestry_rechecks_real_ancestor_expiry_after_complete_validation() -> TestResult<()> {
    use crate::current_artifact_replay_source::ArtifactReadDelayTargetV1;
    let root = authored()?;
    let temp = tempfile::tempdir()?;
    let c = Context::at(temp.path().canonicalize()?,root.parameter_scope())?;
    let memory = c.initialize().await?;
    let (grant,usage) = granted(&c,&memory).await?;
    let publisher = native(publisher::CountPublisher::new_tool(&c.root.join("lineage-expiry"),c.clock.now_unix_ms()? / 1000))?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    let issued = c.clock.now_unix_ms()? / 1000;
    let first = native(root.manifest(StableId::new("short-tool-root")?,publisher.config.writer_lease.producer_id.clone(),issued,issued+6))?;
    let leaf = b"explicit authored fixture; no learned model";
    let mut second = derived(&first,leaf)?;
    second.expires_at = issued+90;
    let lineage = native(ToolArtifactLineageV1::from_manifests(&root,vec![first.clone(),second.clone()]))?;
    let mut head = None;
    for (index,(full,payload)) in [(&first,root.payload()),(&second,leaf.as_slice())].into_iter().enumerate() {
        let request = native(publisher.request(&owner,full.clone(),payload.to_vec(),&format!("expiry-publication-{index}"),c.clock.now_unix_ms()? / 1000))?;
        head=Some(request.signed_current_head.clone()); owner.publish(request)?;
    }
    let mut source = native(publisher.cold_source(&owner,&second.artifact_id,head.ok_or("actual signed head")?,c.clock.now_unix_ms()? / 1000))?;
    // Preparation is complete before the deliberate short boundary window.
    // Use the real clock, preserve the original six-second ancestor expiry,
    // and keep this wait outside the measured live Replay transaction.
    let before_window = c.clock.now_unix_ms()?;
    let window = (first.expires_at-2)*1000;
    if before_window < window { std::thread::sleep(Duration::from_millis(window-before_window)); }
    assert!(c.clock.now_unix_ms()? / 1000 <= first.expires_at,"actual fixture setup already crossed its original expiry");
    source.delay_current_read_after_for_test(ArtifactReadDelayTargetV1::SameOwner,/*matching_reads_before_delay*/1,Duration::from_secs(4));
    let original = memory.with_current_replay_sources_v1(&grant.consumer,&grant.purpose,std::slice::from_ref(&usage),
        SharedReplayConsumerBudgetV1 { maximum_content_bytes:1024*1024,maximum_elapsed_micros:15_000_000 },|live| {
            source.with_current_source(live,|entry| lineage.check_current(entry,&owner))
        }).await?;
    original.source_postcheck?;
    let artifact = original.outcome?;
    artifact.source_postcheck?;
    let error = artifact.outcome.err().ok_or("full guard accepted an ancestor that expired during final owner read")?;
    assert_eq!(error.to_string(),"full Tool ancestry time window expired during actual current verification");
    assert_eq!(source.delayed_current_reads_for_test(),1);
    assert_eq!(artifact.cost.owner_checks,2);
    assert!(artifact.cost.current_reads>=4);
    let fresh = c.clock.now_unix_ms()? / 1000;
    assert!(fresh>first.expires_at && fresh<=second.expires_at);
    assert!(owner.registry().is_eligible(&second.artifact_id));
    assert!(owner.withdrawal_registry().admit_manifest(second,fresh).is_ok());
    memory.close().await;
    Ok(())
}
