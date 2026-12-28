//! Explicit new source ParentUse crosses actual original Replay/Memory expiry.
//! Two independent synthetic lineages; no new fit, adoption, Evaluation or reward.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_learning_artifacts::*;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

#[path = "support/cell_head_parent_use_fixture.rs"]
mod fixture;
#[path = "support/cell_head_artifact_memory.rs"]
mod memory;
#[path = "support/cell_head_artifact_numeric.rs"]
mod numeric;
#[path = "support/cell_head_artifact_owner.rs"]
mod publisher;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
fn id(s: &str) -> StableId {
    match StableId::new(s) {
        Ok(id) => id,
        Err(error) => panic!("bounded authored fixture identity: {error:?}"),
    }
}
fn d(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn private_dir(p: &Path) -> std::io::Result<()> {
    std::fs::create_dir_all(p)?;
    std::fs::set_permissions(p, std::fs::Permissions::from_mode(0o700))
}
fn new_file(p: &Path) -> std::io::Result<File> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(p)
}
fn write_new(p: &Path, bytes: &[u8]) -> std::io::Result<()> {
    let mut f = new_file(p)?;
    f.write_all(bytes)?;
    f.sync_all()?;
    File::open(p.parent().ok_or_else(|| std::io::Error::other("parent"))?)?.sync_all()
}
fn save(root: &Path, name: &str, value: &Value) -> std::io::Result<()> {
    write_new(
        &root.join(name),
        &serde_json::to_vec(value).map_err(std::io::Error::other)?,
    )
}
fn root(case: &str) -> TestResult<PathBuf> {
    let base = if let Some(p) = std::env::var_os("HEPTA_PARENT_USE_TEST_ROOT") {
        let p = PathBuf::from(p);
        assert!(p.is_absolute());
        private_dir(&p)?;
        p.canonicalize()?
    } else {
        let p = tempfile::tempdir()?.keep();
        private_dir(&p)?;
        p.canonicalize()?
    };
    let p = base.join(case);
    std::fs::create_dir(&p)?;
    std::fs::set_permissions(&p, std::fs::Permissions::from_mode(0o700))?;
    Ok(p)
}

async fn refused(
    f: &fixture::Fixture,
    origin: &CellHeadParentUseOriginV1,
    request: &CellHeadParentUseRequestV1,
    lease: &CellHeadParentUseLeaseV1,
    name: &str,
) -> TestResult<HostCurrentCutMemoryErrorV1> {
    let result = f
        .memory
        .memory
        .with_parent_use::<()>(origin, request, lease, memory::replay_budget(), |_| {
            panic!("refused derived source entered")
        })
        .await;
    let error = match result {
        Err(e) => e,
        Ok(_) => return Err("unexpected derived source admission".into()),
    };
    save(
        &f.root,
        &format!("{name}.json"),
        &json!({
            "actual_error":format!("{error:?}"),"callback_entered":false,
        }),
    )?;
    Ok(error)
}

#[tokio::test]
async fn separate_parent_use_survives_expiry_and_original_source_revoke_blocks() -> TestResult {
    let mut f = fixture::Fixture::new("source-revocation").await?;
    f.expire_original().await?;
    let missing = CellHeadParentUseLeaseV1::new(id("current-derived-parent"), 1)?;
    assert!(matches!(
        refused(
            &f,
            &f.origin,
            &f.request,
            &missing,
            "missing-current-parentuse"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    // Same owner string and exact binding in a distinct real registry cannot
    // replace the original host's retained actual registry handle.
    let foreign_root = f.root.join("foreign-same-id");
    private_dir(&foreign_root)?;
    let floor = Arc::new(FileAuthorityFrontierStoreV1::create(
        File::open(&foreign_root)?,
        memory::ADMIN.into(),
        AuthorityLeaseFrontier::for_empty_epoch(1)?,
    )?);
    let foreign = AuthorityLeaseRegistry::open_state_dir_with_trust(
        &f.root.join("foreign-registry"),
        memory::ADMIN.into(),
        f.memory.clock.clone(),
        floor,
    )?;
    let now = f.memory.clock.now_unix_ms()?;
    foreign.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "foreign-only".into(),
            authority_epoch: 1,
            revision: 1,
            binding: cell_head_parent_use_binding_v1(&f.preview, &f.request)?,
            issued_at_unix_ms: now,
            expires_at_unix_ms: now + 60_000,
        },
        0,
    )?;
    let foreign_selection = CellHeadParentUseLeaseV1::new(id("foreign-only"), 1)?;
    assert!(matches!(
        refused(
            &f,
            &f.origin,
            &f.request,
            &foreign_selection,
            "foreign-same-owner-name"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let lease = f.issue("current-derived-parent", 120_000)?;
    f.read(&lease, "after-original-expiry").await?;
    let mut wrong_work = f.request.clone();
    wrong_work.successor_work_digest = d("other-fresh-work");
    assert!(matches!(
        refused(&f, &f.origin, &wrong_work, &lease, "wrong-work").await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let mut wrong_consumer = f.request.clone();
    wrong_consumer.consumer_workspace = Sha256Digest::for_bytes(b"other-consumer");
    assert!(matches!(
        refused(&f, &f.origin, &wrong_consumer, &lease, "wrong-consumer").await?,
        HostCurrentCutMemoryErrorV1::Invalid(_)
    ));
    let mut encoded = serde_json::to_value(&f.origin)?;
    encoded["publication"]["artifact_digest"] =
        serde_json::to_value(Digest32::of_bytes(numeric::PARENT).into_array())?;
    let forged: CellHeadParentUseOriginV1 = serde_json::from_value(encoded)?;
    assert!(matches!(
        refused(&f, &forged, &f.request, &lease, "forged-origin").await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let mut wrong_purpose = cell_head_parent_use_binding_v1(&f.preview, &f.request)?;
    wrong_purpose.operation_class =
        "cell.head.fit.budgeted-strict-source-set.action-only.v1".into();
    let now = f.memory.clock.now_unix_ms()?;
    f.memory.admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "wrong-purpose".into(),
            authority_epoch: 1,
            revision: 1,
            binding: wrong_purpose,
            issued_at_unix_ms: now,
            expires_at_unix_ms: now + 60_000,
        },
        0,
    )?;
    let wrong = CellHeadParentUseLeaseV1::new(id("wrong-purpose"), 1)?;
    assert!(matches!(
        refused(
            &f,
            &f.origin,
            &f.request,
            &wrong,
            "modelupdate-is-not-parentuse"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let short = f.issue("one-second-parentuse", 1000)?;
    tokio::time::sleep(std::time::Duration::from_millis(1100)).await;
    assert!(matches!(
        refused(&f, &f.origin, &f.request, &short, "fresh-parentuse-expired").await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let revoked = f.issue("revoked-parentuse", 60_000)?;
    f.memory.admin.revoke("revoked-parentuse", 1, [7; 32])?;
    assert!(matches!(
        refused(
            &f,
            &f.origin,
            &f.request,
            &revoked,
            "fresh-parentuse-revoked"
        )
        .await?,
        HostCurrentCutMemoryErrorV1::Authority(_)
    ));
    let raced = f.issue("postcheck-parentuse", 60_000)?;
    let entered = f
        .memory
        .memory
        .with_parent_use(
            &f.origin,
            &f.request,
            &raced,
            memory::replay_budget(),
            |_| {
                // Actual revocation between entry and postcheck. It is deliberate
                // boundary fault injection, not an ordinary fitting callback.
                f.memory.admin.revoke("postcheck-parentuse", 1, [8; 32])
            },
        )
        .await?;
    assert!(entered.outcome.is_ok());
    assert!(matches!(
        entered.authority_postcheck,
        Err(HostCurrentCutMemoryErrorV1::Authority(_))
    ));
    assert!(entered.current_postcheck.is_ok() && entered.metadata_postcheck.is_ok());
    save(
        &f.root,
        "entered-outcome-retained.json",
        &json!({
            "outcome":format!("{:?}",entered.outcome),
            "authority_postcheck":format!("{:?}",entered.authority_postcheck),
            "current_postcheck":format!("{:?}",entered.current_postcheck),
            "metadata_postcheck":format!("{:?}",entered.metadata_postcheck),
            "callback_ran_once":true,
        }),
    )?;
    f.read(&lease, "still-current-clean-lineage").await?;
    f.memory
        .memory
        .revoke_shared_experience(
            &CognitiveAccess::agent_private(f.memory.memory.owner_agent_id().clone()),
            &f.memory.uses[0],
        )
        .await?;
    assert!(matches!(
        refused(&f, &f.origin, &f.request, &lease, "original-source-revoked").await?,
        HostCurrentCutMemoryErrorV1::Memory(CognitiveStoreError::AccessDenied(_))
    ));
    f.unchanged_training()?;
    save(
        &f.root,
        "summary.json",
        &json!({
            "authorized_fits":1,"provider_calls":0,"publications":2,
            "derived_parent_callbacks":f.shadow.attempted_parent_reads(),
            "source_revoke_independent_clean_lineage":true,
            "original_replay_and_memory_expired":true,"new_parentuse_issued_after_original_expiry":true,
            "published_value_retained":true,"full_process_cold_after_expiry":false,
            "artifact_and_recovery_authority_renewed":false,"adopted":false,
            "evaluation_authority":false,"proof_of_useful_work":false,
        }),
    )?;
    f.memory.memory.close().await;
    Ok(())
}

#[tokio::test]
async fn ancestor_withdrawal_blocks_independently_under_fresh_parentuse() -> TestResult {
    let mut f = fixture::Fixture::new("ancestor-withdrawal").await?;
    f.expire_original().await?;
    let lease = f.issue("ancestor-case-parentuse", 120_000)?;
    f.read(&lease, "before-ancestor-withdrawal").await?;
    f.publisher
        .withdraw_parent(&mut f.owner, f.memory.clock.now_unix_ms()? / 1000)?;
    let result = f
        .memory
        .memory
        .with_parent_use(
            &f.origin,
            &f.request,
            &lease,
            memory::replay_budget(),
            |entry| {
                f.shadow.with_derived_parent(
                    entry,
                    &f.owner,
                    f.memory.clock.as_ref(),
                    &f.read,
                    |_| panic!("withdrawn ancestor admission"),
                    |_| panic!("withdrawn ancestor consumed"),
                )
            },
        )
        .await?;
    assert!(matches!(
        result.outcome,
        Err(CellHeadPublicationErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert!(
        result.authority_postcheck.is_ok()
            && result.current_postcheck.is_ok()
            && result.metadata_postcheck.is_ok()
    );
    save(
        &f.root,
        "ancestor-refusal.json",
        &json!({
            "actual":format!("{:?}",result.outcome),
            "authority_postcheck":format!("{:?}",result.authority_postcheck),
            "current_postcheck":format!("{:?}",result.current_postcheck),
            "metadata_postcheck":format!("{:?}",result.metadata_postcheck),
            "source_grant_unrevoked":true,"independent_clean_lineage":true,
        }),
    )?;
    f.unchanged_training()?;
    save(
        &f.root,
        "summary.json",
        &json!({
            "authorized_fits":1,"provider_calls":0,"publications":2,
            "derived_parent_callbacks":f.shadow.attempted_parent_reads(),
            "ancestor_withdrawal_independent":true,"published_value_retained":true,
            "full_process_cold_after_expiry":false,"adopted":false,
            "evaluation_authority":false,"proof_of_useful_work":false,
        }),
    )?;
    f.memory.memory.close().await;
    Ok(())
}
