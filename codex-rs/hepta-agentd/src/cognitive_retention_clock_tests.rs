//! Controlled trusted-clock mechanism fixture; not a deployment clock claim.
use super::*;
use std::sync::atomic::{AtomicU64,Ordering};

struct ControlledClock(AtomicU64);
impl AuthorityClock for ControlledClock {
    fn now_unix_ms(&self) -> std::result::Result<u64,AuthorityTrustError> {Ok(self.0.load(Ordering::SeqCst))}
}
fn wall_ms() -> TestResult<u64> {
    Ok(u64::try_from(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_millis())?)
}

#[tokio::test]
async fn retention_uses_actual_registry_clock_when_wall_still_accepts_original_replay() -> TestResult {
    let c=Context::new()?;let initial=wall_ms()?;let clock=Arc::new(ControlledClock(AtomicU64::new(initial)));
    let frontier_path=c.root.join("independent-control-domain/controlled-registry-floor");private_dir(&frontier_path)?;
    let frontier=Arc::new(FileAuthorityFrontierStoreV1::create(File::open(&frontier_path)?,REGISTRY_OWNER.into(),
        AuthorityLeaseFrontier::for_empty_epoch(1)?)?);
    let admin=AuthorityLeaseRegistry::open_state_dir_with_trust(&c.root.join("independent-control-domain/controlled-registry"),
        REGISTRY_OWNER.into(),clock.clone(),frontier)?;
    admin.put_lease(AuthorityLease {schema_version:1,lease_id:LEASE.into(),authority_epoch:1,revision:1,
        binding:host_memory_recovery_binding_v1(&c.layout,&c.scope)?,issued_at_unix_ms:initial,
        expires_at_unix_ms:initial+120_000},/*expected_revision*/0)?;
    let authority=Arc::new(RegistryMemoryAuthorityV1::from_registry(&c.layout,c.scope.clone(),admin.verifier(),clock.clone(),LEASE,1)?);
    let owner=HostCurrentCutMemoryV1::initialize_absent(&c.layout,authority,c.cut.clone()).await?;
    let usage=original(&c,&owner,30).await?;let originals=[usage];clock.0.store(wall_ms()?,Ordering::SeqCst);
    let retain_until=i64::try_from(clock.now_unix_ms()?/1000)?+60;
    let plan=owner.prepare_retention_plan_v1(&originals,"controlled-retention-clock".into(),retain_until).await?;
    let retention=AuthorityLease {schema_version:1,lease_id:"controlled-retention-permission".into(),authority_epoch:1,revision:1,
        binding:owner.retained_replay_binding_v1(&plan)?,issued_at_unix_ms:clock.now_unix_ms()?,
        expires_at_unix_ms:u64::try_from(retain_until)?*1000};
    admin.put_lease(retention.clone(),/*expected_revision*/0)?;
    let end=u64::try_from(originals[0].expires_at_unix_seconds())?*1000;
    clock.0.store(end-1,Ordering::SeqCst);
    assert_eq!(owner.prepare_retention_plan_v1(&originals,"last-ms-plan".into(),retain_until).await?.prepared_at_unix_ms,end-1);
    clock.0.store(end,Ordering::SeqCst);
    // The old wall-based source read genuinely remains valid. The actual
    // Registry clock has reached the exact exclusive old source boundary.
    owner.store.revalidate_shared_experience(&originals[0]).await?;
    let current=c.cut.load(CUT_OWNER)?;
    let capture=owner.retain_replay_history_v1(&c.access(),&originals,&plan,&retention.lease_id,1).await?;
    assert!(capture.checked().is_err());let report=capture.report();
    assert_eq!(report["admission"][0]["verified_at_unix_ms"],end);
    assert_eq!(report["admission"][1]["verified_at_unix_ms"],end);
    assert!(report["admission_error"].as_str().is_some_and(|error|error.contains("shared use time window ended")));
    assert_eq!(c.cut.load(CUT_OWNER)?,current);
    assert_eq!(owner.current_anchor().await?,plan.original_cut);
    assert!(owner.prepare_retention_plan_v1(&originals,"expired-protected-plan".into(),retain_until).await.is_err());
    owner.store.revalidate_shared_experience(&originals[0]).await?;
    owner.close().await;Ok(())
}
