use super::*;
use pretty_assertions::assert_eq;

fn host() -> HostObservation {
    HostObservation {
        host_id: "host.1".to_string(),
        failure_domain_id: "rack.1".to_string(),
        generation: 1,
        observed_at_ms: 100,
        valid_until_ms: 1_000,
        capacity: Resources {
            cpu_millis: 1_000,
            memory_bytes: 4_096,
            accelerator_millis: 0,
        },
    }
}

fn grant(id: &str, cpu: u64) -> AllocationGrant {
    AllocationGrant {
        allocation_id: id.to_string(),
        request_id: format!("request.{id}"),
        principal_id: "principal.1".to_string(),
        host_id: "host.1".to_string(),
        failure_domain_id: "rack.1".to_string(),
        host_generation: 1,
        authority_epoch: 3,
        lease_generation: 1,
        expires_at_ms: 800,
        resources: Resources {
            cpu_millis: cpu,
            memory_bytes: 1_024,
            accelerator_millis: 0,
        },
        semantic_digest: "1".repeat(64),
        revoked: false,
    }
}

#[test]
fn conserves_capacity_and_reuses_identical_grant() {
    let mut ledger = LeaseLedger::new();
    ledger.admit_host(host()).expect("host");
    let first = grant("one", /*cpu*/ 600);
    let receipt = ledger.issue(/*now_ms*/ 200, first.clone()).expect("grant");
    assert_eq!(receipt.outcome, LeaseOutcome::Issued);
    assert_eq!(
        ledger
            .issue(/*now_ms*/ 200, first)
            .expect("identical")
            .outcome,
        LeaseOutcome::Unchanged
    );
    assert_eq!(
        ledger.issue(/*now_ms*/ 200, grant("two", /*cpu*/ 500)),
        Err(Error::CapacityExceeded)
    );
}

#[test]
fn renewal_and_revocation_are_generation_fenced() {
    let mut ledger = LeaseLedger::new();
    ledger.admit_host(host()).expect("host");
    ledger
        .issue(/*now_ms*/ 200, grant("one", /*cpu*/ 500))
        .expect("grant");
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 300,
            "one",
            /*expected_lease_generation*/ 2,
            /*authority_epoch*/ 3,
            &"1".repeat(64),
            LeaseDisposition::Revoke,
        ),
        Err(Error::StaleLease)
    );
    let revoked = ledger
        .renew_or_revoke(
            /*now_ms*/ 300,
            "one",
            /*expected_lease_generation*/ 1,
            /*authority_epoch*/ 3,
            &"1".repeat(64),
            LeaseDisposition::Revoke,
        )
        .expect("revoke");
    assert!(revoked.revoked);
    assert_eq!(revoked.lease_generation, 2);
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 300,
            "one",
            /*expected_lease_generation*/ 2,
            /*authority_epoch*/ 3,
            &"1".repeat(64),
            LeaseDisposition::Renew { expires_at_ms: 900 },
        ),
        Err(Error::Revoked)
    );
}

#[test]
fn active_renewal_keeps_capacity_and_exact_replay() -> Result<(), Error> {
    let mut ledger = LeaseLedger::new();
    ledger.admit_host(host())?;
    let first = grant("full", /*cpu*/ 1_000);
    ledger.issue(/*now_ms*/ 200, first.clone())?;
    let mut expected = first.clone();
    expected.lease_generation = 2;
    expected.expires_at_ms = 900;
    let expected_receipt = LeaseReceipt {
        allocation_id: first.allocation_id.clone(),
        lease_generation: 2,
        expires_at_ms: 900,
        revoked: false,
        outcome: LeaseOutcome::Renewed,
        semantic_digest: first.semantic_digest.clone(),
    };
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 300,
            &first.allocation_id,
            /*expected_lease_generation*/ 1,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Renew { expires_at_ms: 900 },
        )?,
        expected_receipt
    );
    assert_eq!(ledger.get(&first.allocation_id), Some(&expected));
    assert_eq!(
        ledger.committed_resources(&first.host_id, /*now_ms*/ 300)?,
        first.resources
    );
    let mut replay_receipt = expected_receipt;
    replay_receipt.outcome = LeaseOutcome::Unchanged;
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 301,
            &first.allocation_id,
            /*expected_lease_generation*/ 2,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Renew { expires_at_ms: 900 },
        )?,
        replay_receipt
    );
    assert_eq!(ledger.get(&first.allocation_id), Some(&expected));
    Ok(())
}

#[test]
fn expired_renewal_readmits_at_and_after_expiry() -> Result<(), Error> {
    for now_ms in [800, 801] {
        let mut ledger = LeaseLedger::new();
        ledger.admit_host(host())?;
        let first = grant("first", /*cpu*/ 600);
        ledger.issue(/*now_ms*/ 200, first.clone())?;
        let mut replacement = grant("replacement", /*cpu*/ 400);
        replacement.expires_at_ms = 900;
        ledger.issue(now_ms, replacement.clone())?;
        let renewed = ledger.renew_or_revoke(
            now_ms,
            &first.allocation_id,
            first.lease_generation,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Renew { expires_at_ms: 950 },
        )?;
        let mut expected = first.clone();
        expected.lease_generation = 2;
        expected.expires_at_ms = 950;
        assert_eq!(renewed.outcome, LeaseOutcome::Renewed);
        assert_eq!(ledger.get(&first.allocation_id), Some(&expected));
        assert_eq!(ledger.get(&replacement.allocation_id), Some(&replacement));
        assert_eq!(
            ledger.committed_resources(&first.host_id, now_ms)?,
            Resources {
                cpu_millis: 1_000,
                memory_bytes: 2_048,
                accelerator_millis: 0,
            }
        );
    }
    Ok(())
}

#[test]
fn expired_renewal_preserves_state_when_any_axis_is_full() -> Result<(), Error> {
    let replacements = [
        Resources {
            cpu_millis: 500,
            memory_bytes: 512,
            accelerator_millis: 100,
        },
        Resources {
            cpu_millis: 100,
            memory_bytes: 3_072,
            accelerator_millis: 100,
        },
        Resources {
            cpu_millis: 100,
            memory_bytes: 512,
            accelerator_millis: 500,
        },
    ];
    for resources in replacements {
        let mut ledger = LeaseLedger::new();
        let mut observation = host();
        observation.capacity.accelerator_millis = 1_000;
        ledger.admit_host(observation)?;
        let mut first = grant("first", /*cpu*/ 600);
        first.resources.memory_bytes = 1_536;
        first.resources.accelerator_millis = 600;
        ledger.issue(/*now_ms*/ 200, first.clone())?;
        let mut replacement = grant("replacement", /*cpu*/ 100);
        replacement.resources = resources;
        replacement.expires_at_ms = 900;
        ledger.issue(/*now_ms*/ 800, replacement)?;
        let before = (ledger.hosts.clone(), ledger.grants.clone());
        assert_eq!(
            ledger.renew_or_revoke(
                /*now_ms*/ 800,
                &first.allocation_id,
                first.lease_generation,
                first.authority_epoch,
                &first.semantic_digest,
                LeaseDisposition::Renew { expires_at_ms: 950 },
            ),
            Err(Error::CapacityExceeded)
        );
        assert_eq!((&ledger.hosts, &ledger.grants), (&before.0, &before.1));
    }
    Ok(())
}

#[test]
fn expired_renewal_resource_addition_overflow_preserves_state() -> Result<(), Error> {
    let mut ledger = LeaseLedger::new();
    let mut observation = host();
    observation.capacity.cpu_millis = u64::MAX;
    ledger.admit_host(observation)?;
    let first = grant("first", /*cpu*/ u64::MAX);
    ledger.issue(/*now_ms*/ 200, first.clone())?;
    let mut replacement = grant("replacement", /*cpu*/ 1);
    replacement.expires_at_ms = 900;
    ledger.issue(/*now_ms*/ 800, replacement)?;
    let before = (ledger.hosts.clone(), ledger.grants.clone());
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 800,
            &first.allocation_id,
            first.lease_generation,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Renew { expires_at_ms: 950 },
        ),
        Err(Error::ArithmeticOverflow)
    );
    assert_eq!((&ledger.hosts, &ledger.grants), (&before.0, &before.1));
    Ok(())
}

#[test]
fn generation_exhaustion_preserves_renew_and_revoke_state() -> Result<(), Error> {
    for disposition in [
        LeaseDisposition::Renew { expires_at_ms: 900 },
        LeaseDisposition::Revoke,
    ] {
        let mut ledger = LeaseLedger::new();
        ledger.admit_host(host())?;
        let mut first = grant("last", /*cpu*/ 500);
        first.lease_generation = u64::MAX;
        ledger.issue(/*now_ms*/ 200, first.clone())?;
        let before = (ledger.hosts.clone(), ledger.grants.clone());
        assert_eq!(
            ledger
                .renew_or_revoke(
                    /*now_ms*/ 300,
                    &first.allocation_id,
                    first.lease_generation,
                    first.authority_epoch,
                    &first.semantic_digest,
                    LeaseDisposition::Renew {
                        expires_at_ms: first.expires_at_ms,
                    },
                )?
                .outcome,
            LeaseOutcome::Unchanged
        );
        assert_eq!(
            ledger.renew_or_revoke(
                /*now_ms*/ 301,
                &first.allocation_id,
                first.lease_generation,
                first.authority_epoch,
                &first.semantic_digest,
                disposition,
            ),
            Err(Error::ArithmeticOverflow)
        );
        assert_eq!((&ledger.hosts, &ledger.grants), (&before.0, &before.1));
    }
    Ok(())
}

#[test]
fn final_generation_revocation_keeps_replay_and_fences() -> Result<(), Error> {
    let mut ledger = LeaseLedger::new();
    ledger.admit_host(host())?;
    let mut first = grant("last", /*cpu*/ 500);
    first.lease_generation = u64::MAX - 1;
    ledger.issue(/*now_ms*/ 200, first.clone())?;
    let revoked = ledger.renew_or_revoke(
        /*now_ms*/ 300,
        &first.allocation_id,
        first.lease_generation,
        first.authority_epoch,
        &first.semantic_digest,
        LeaseDisposition::Revoke,
    )?;
    let mut expected = first.clone();
    expected.lease_generation = u64::MAX;
    expected.revoked = true;
    assert_eq!(revoked.outcome, LeaseOutcome::Revoked);
    assert_eq!(ledger.get(&first.allocation_id), Some(&expected));
    let before = (ledger.hosts.clone(), ledger.grants.clone());
    let mut replay_receipt = revoked;
    replay_receipt.outcome = LeaseOutcome::Unchanged;
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 301,
            &first.allocation_id,
            /*expected_lease_generation*/ u64::MAX,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Revoke,
        )?,
        replay_receipt
    );
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 302,
            &first.allocation_id,
            /*expected_lease_generation*/ u64::MAX,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Renew { expires_at_ms: 900 },
        ),
        Err(Error::Revoked)
    );
    assert_eq!(
        ledger.renew_or_revoke(
            /*now_ms*/ 303,
            &first.allocation_id,
            first.lease_generation,
            first.authority_epoch,
            &first.semantic_digest,
            LeaseDisposition::Revoke,
        ),
        Err(Error::StaleLease)
    );
    assert_eq!((&ledger.hosts, &ledger.grants), (&before.0, &before.1));
    Ok(())
}
