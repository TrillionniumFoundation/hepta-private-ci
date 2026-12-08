//! The actual ordinary owner is closed/reopened; only the old short source
//! window expires. No new root, old-expiry rewrite, Tool call or learned label.
use super::*;
use crate::cognitive_current_cut_host::RetainedReplayUsePlanV1;
use std::cell::Cell;

#[tokio::test]
async fn ordinary_retained_short_use_crosses_old_replay_expiry_and_keeps_actual_withdrawal() -> Result<()> {
    let (_temporary,namespace,root,memory,usage)=fixture_with_lifetime("short-u",12).await?;let originals=[usage.clone()];
    let (prepared,_)=namespace.prepare_retained_tool_history_v1(&memory,&originals,"same-owner",
        i64::try_from(namespace.clock.now_unix_ms()?/1000)?+90).await?.into_parts();let mut retained=prepared?;
    let captured=retained.retain(&namespace,&memory,&originals).await?;
    assert_eq!(captured["availability"]["returned"]["phase"]["phase"],"available","{captured}");
    let pin=retained.historical_pin()?.clone();let paths=namespace.paths.clone();let namespace_pin=namespace.pin().clone();
    let directory=profile::Profile::ToolState(&root).names().directory;
    let archive=paths.data_directory.join(directory).join("retained-same-owner/HOST-RETURN.json");let original_archive=std::fs::read(&archive)?;
    drop(retained);memory.close().await?;drop(namespace);
    let deadline=std::time::Instant::now()+Duration::from_secs(16);
    while i64::try_from(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_secs())?<usage.expires_at_unix_seconds() {
        assert!(std::time::Instant::now()<deadline);tokio::time::sleep(Duration::from_millis(20)).await;
    }
    let namespace=ResearchLearningNamespaceV1::open(paths,namespace_pin,HostAuthorityClockPolicyV1 {
        maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)})?;
    let memory=namespace.open_tool_state_memory(&root).await?;let retained=namespace.open_retained_tool_history_v1(&memory,"same-owner").await?;
    assert_eq!(retained.historical_pin()?,&pin);
    let budget=SharedReplayConsumerBudgetV1 {maximum_content_bytes:1024*1024,maximum_elapsed_micros:15_000_000};
    assert!(memory.memory.with_current_replay_sources_v1(&memory.consumer,usage.purpose(),&originals,budget,|_|()).await.is_err());
    let read=retained.read_original_bodies_v1(&namespace,&memory,"after-original-expiry",20_000,budget).await?;
    assert_eq!(read["completed_read"],true,"{read}");assert_eq!(read["future_use_granted"],false);
    let output=&read["use_return"]["dispatch"]["original_return"]["originals"];
    assert_eq!(output.as_array().ok_or("complete original body list absent")?.len(),1);
    assert_eq!(output[0]["body_utf8"],usage.memory().content);
    assert_eq!(output[0]["full_original_identity_sha256"],usage.retention_identity_v1()?.2.as_str());
    assert_eq!(std::fs::read(&archive)?,original_archive);
    let use_lease:AuthorityLease=serde_json::from_value(read["original_lease_return"]["original_return"]["lease"].clone())?;
    let use_plan:RetainedReplayUsePlanV1=serde_json::from_value(read["use_return"]["plan"].clone())?;
    memory.admin.revoke(&use_lease.lease_id,use_lease.revision,[83;32])?;
    let entered=Cell::new(0);let a=retained.available_entry(&namespace,&memory).await?;
    assert!(memory.memory.with_retained_source_use_v1(&memory.access,&a,&use_plan,&use_lease.lease_id,use_lease.revision,
        |_|entered.set(entered.get()+1)).await.is_err());assert_eq!(entered.get(),0);drop(a);
    memory.memory.revoke_shared_experience(&memory.access,&usage).await?;
    let leases=memory.admin.capacity()?.leases;
    assert!(retained.read_original_bodies_v1(&namespace,&memory,"after-original-withdrawal",20_000,budget).await.is_err());
    assert_eq!(memory.admin.capacity()?.leases,leases);assert_eq!(std::fs::read(&archive)?,original_archive);
    drop(retained);memory.close().await?;Ok(())
}
