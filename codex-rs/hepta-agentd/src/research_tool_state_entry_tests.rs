//! Explicit new persistent ordinary owner fixture; the caller freezes all
//! paths/pins before this opt-in test. No historical operation is replayed.
use super::*;
use crate::cell_semantic_process::read_pinned;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use std::os::unix::fs::DirBuilderExt;
use std::time::Duration;
use pretty_assertions::assert_eq;

#[tokio::test]
#[ignore="actual ordinary Tool owners, one pinned child, derived publication and both cold owners; requires unique explicit task/realm"]
async fn ordinary_tool_entry_updates_publishes_reopens_full_originals_and_refuses_replay() -> Result<()> {
    let root=PathBuf::from(std::env::var("HEPTA_ORDINARY_TOOL_REALM")?);
    if !root.is_absolute() {return Err("absolute new persistent ordinary Tool realm required".into());}
    std::fs::DirBuilder::new().mode(0o700).create(&root)?;
    let path=PathBuf::from(std::env::var("HEPTA_ORDINARY_TOOL_TASK")?);
    let digest:Digest32=std::env::var("HEPTA_ORDINARY_TOOL_TASK_SHA256")?.parse()?;
    let raw=read_pinned(&path,digest,256*1024)?;
    let task:ResearchToolStateTaskV1=serde_json::from_slice(&raw)?;
    if task.sources.len()!=14 || task.windows.len()!=2 {return Err("frozen original fourteen-source two-window fixture required".into());}
    crate::cell_semantic_process::write_new(&root.join("ORIGINAL-TASK.json"),&raw)?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:root.join("data"),custody_directory:root.join("custody")},
        namespace:"research:ordinary-tool-state-chain".into(),
        purpose_digest:Digest32::of_bytes(b"ordinary conditional state initialization and actual owner cold lifecycle"),
        objective_digest:Digest32::of_bytes(b"hepta.conditional-state-function-constraint.v1"),authority_lifetime_ms:300_000,
        clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    crate::cell_semantic_process::write_new(&root.join("ORIGINAL-NAMESPACE-PIN.json"),&serde_json::to_vec(namespace.pin())?)?;
    let returned=initialize_research_tool_state_v1(&namespace,task.clone()).await;
    crate::cell_semantic_process::write_new(&root.join("ORIGINAL-ENTRY-RETURN.json"),&serde_json::to_vec(&json!({
        "original":returned.as_ref().ok().map(|v|v.receipt()),"error":returned.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?)?;
    let original=returned?;original.completion().map_err(ToOwned::to_owned)?;
    let output=&original.receipt()["original_result"];
    assert_eq!((output["actual_source_count"].as_u64(),output["actual_window_count"].as_u64(),output["generation"].as_u64()),(Some(14),Some(2),Some(2)));
    assert_eq!(output["complete_payload_sha256"],"9a2429551c286d96555b804bd6059b994591e591f3e28d7ea15f1f3cd639a773");
    assert_eq!(output["complete_payload_bytes"],22405);
    assert_eq!(output["original_cold_source_read"]["complete_owner_policy_returns"],14);
    assert!(output["original_cold_source_read"]["error"].is_null());
    let before=serde_json::to_vec(original.receipt())?;
    assert!(initialize_research_tool_state_v1(&namespace,task).await.is_err());
    assert_eq!(serde_json::to_vec(original.receipt())?,before);
    Ok(())
}
