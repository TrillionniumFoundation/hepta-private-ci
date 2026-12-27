//! Retain each real boundary observation, including entered callback outcomes.
use super::*;
pub fn ab<'a>(
    a: &'a memory::Memory,
    b: &'a memory::Memory,
    leases: &'a [CellHeadSourceAuthorityLeaseV1; 2],
) -> [CellHeadSourceAuthorityOwnerV1<'a>; 2] {
    [
        CellHeadSourceAuthorityOwnerV1 {
            owner: &a.memory,
            lease: &leases[0],
        },
        CellHeadSourceAuthorityOwnerV1 {
            owner: &b.memory,
            lease: &leases[1],
        },
    ]
}
pub fn prep<'a>(
    a: &'a memory::Memory,
    b: &'a memory::Memory,
    leases: &'a [CellHeadSourceAuthorityPreparationLeaseV1; 2],
) -> [CellHeadSourceAuthorityPreparationOwnerV1<'a>; 2] {
    [
        CellHeadSourceAuthorityPreparationOwnerV1 {
            owner: &a.memory,
            lease: &leases[0],
        },
        CellHeadSourceAuthorityPreparationOwnerV1 {
            owner: &b.memory,
            lease: &leases[1],
        },
    ]
}
pub fn persist(
    root: &Path,
    label: &str,
    value: &impl std::fmt::Debug,
) -> Result<(), CellHeadPublicationErrorV1> {
    save(
        root,
        &format!("{label}-admission.json"),
        &json!({"actual":format!("{value:?}"),"fsync_before_callback":true}),
    )?;
    Ok(())
}
pub fn pair<T>(
    root: &Path,
    label: &str,
    v: CellHeadSourceAuthorityReplayOutcomeV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{label}-three-owner-boundary.json"),
        &json!({
            "callback_entered":v.callback_entered,
            "outcome_error":v.outcome.as_ref().err().map(ToString::to_string),
            "authority":format!("{:?}",v.authority_postchecks),
            "current":format!("{:?}",v.owner_current_postchecks),
            "metadata":format!("{:?}",v.origin_metadata_postchecks),
            "replay":format!("{:?}",v.replay_postcheck),"release":format!("{:?}",v.release_postcheck)
        }),
    )?;
    assert!(v.callback_entered);
    for p in v.authority_postchecks.ok_or("missing AB authority posts")? {
        p?;
    }
    for p in v.owner_current_postchecks {
        p?;
    }
    for p in v.origin_metadata_postchecks {
        p?;
    }
    v.replay_postcheck?;
    v.release_postcheck?;
    Ok(v.outcome?)
}
pub fn preparation<T>(
    root: &Path,
    label: &str,
    v: CellHeadSourceAuthorityPreparationAttemptV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{label}-artifact-boundary.json"),
        &json!({
            "source":format!("{:?}",v.source_postcheck),"artifact":format!("{:?}",v.artifact_postcheck),
            "authority":format!("{:?}",v.authority),"adopted":v.candidate_adopted,"elapsed_nanos":v.elapsed_nanos.to_string()
        }),
    )?;
    assert_eq!(v.authority, AuthorityPosture::DENY_ALL);
    assert!(!v.candidate_adopted);
    v.source_postcheck?;
    v.artifact_postcheck?;
    Ok(v.outcome)
}
pub fn parent<T>(
    root: &Path,
    label: &str,
    v: CellHeadSourceAuthorityParentAttemptV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{label}-artifact-boundary.json"),
        &json!({
            "source":format!("{:?}",v.source_postcheck),"artifact":format!("{:?}",v.artifact_postcheck),
            "authority":format!("{:?}",v.authority),"adopted":v.candidate_adopted,"elapsed_nanos":v.elapsed_nanos.to_string()
        }),
    )?;
    assert_eq!(v.authority, AuthorityPosture::DENY_ALL);
    assert!(!v.candidate_adopted);
    v.source_postcheck?;
    v.artifact_postcheck?;
    Ok(v.outcome)
}
pub fn triple<T>(
    root: &Path,
    label: &str,
    v: CellHeadThreeSourceAuthorityOutcomeV1<T>,
) -> TestResult<T> {
    save(
        root,
        &format!("{label}-all-three-boundary.json"),
        &json!({
            "callback_entered":v.callback_entered,
            "outcome_error":v.outcome.as_ref().err().map(ToString::to_string),
            "authority":format!("{:?}",v.authority_postchecks),"current":format!("{:?}",v.current_postchecks),
            "metadata":format!("{:?}",v.metadata_postchecks),"release":format!("{:?}",v.release_postcheck)
        }),
    )?;
    assert!(v.callback_entered);
    for p in v.authority_postchecks {
        p?;
    }
    for p in v.current_postchecks {
        p?;
    }
    for p in v.metadata_postchecks {
        p?;
    }
    v.release_postcheck?;
    Ok(v.outcome?)
}
pub async fn expire(m: &memory::Memory, label: &str) -> TestResult {
    let until = u64::try_from(m.expires_at)? * 1000 + 1;
    let wait_start_ms = m.clock.now_unix_ms()?;
    let mut waited = 0_u128;
    let mut requested = 0_u64;
    // Each real clock read durably checks and advances its retained frontier.
    // Expiry waiting is fixture setup, outside the protocol entry budget.
    // Sleep for the observed remainder instead of adding a polling history
    // to the later Current entry; recheck the original clock after every wake.
    loop {
        let now_ms = m.clock.now_unix_ms()?;
        if now_ms >= until {
            break;
        }
        let remaining_ms = until - now_ms;
        let began = std::time::Instant::now();
        tokio::time::sleep(std::time::Duration::from_millis(remaining_ms)).await;
        waited += began.elapsed().as_nanos();
        requested += remaining_ms;
    }
    let mut entered = false;
    let denied = m
        .memory
        .with_replay(
            &m.consumer,
            &m.target,
            &m.rows,
            &m.uses,
            memory::replay_budget(),
            |_| {
                entered = true;
                Ok(())
            },
        )
        .await;
    assert!(!entered);
    save(
        &m.root,
        &format!("{label}-expired-replay.json"),
        &json!({
            "original_expiry":m.expires_at,"actual_now_ms":m.clock.now_unix_ms()?,
            "error":format!("{:?}",denied.err()),"callback_entered":entered,"policy_renewed":false,
            "wait_start_ms":wait_start_ms,"explicit_wait_elapsed_nanos":waited.to_string(),
            "requested_sleep_ms":requested,"wait_is_test_control_not_protocol_work":true
        }),
    )?;
    Ok(())
}

pub fn phase(
    root: &Path,
    label: &str,
    started: std::time::Instant,
    start_ms: u64,
    clock: &dyn AuthorityClock,
) -> TestResult {
    let nanos = started.elapsed().as_nanos();
    let end_ms = clock.now_unix_ms()?;
    save(
        root,
        &format!("gen4-time-{label}.json"),
        &json!({
            "start_unix_ms":start_ms,"end_unix_ms":end_ms,"elapsed_monotonic_nanos":nanos.to_string(),
            "includes_nested_protocol_and_fixture_records":true,"own_record_write_excluded":true,
            "deliberate_expiry_wait_in_this_phase":false
        }),
    )?;
    Ok(())
}
