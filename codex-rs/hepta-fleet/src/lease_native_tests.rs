use super::*;
use pretty_assertions::assert_eq;

fn host() -> HostObservation {
    HostObservation {
        host_id: "host.1".into(),
        failure_domain_id: "rack.1".into(),
        generation: 1,
        observed_at_ms: 100,
        valid_until_ms: u64::MAX,
        capacity: Resources {
            cpu_millis: u64::MAX,
            memory_bytes: u64::MAX,
            accelerator_millis: u64::MAX,
        },
    }
}

fn grant(id: &str) -> AllocationGrant {
    AllocationGrant {
        allocation_id: id.into(),
        request_id: format!("request.{id}"),
        principal_id: "principal.1".into(),
        host_id: "host.1".into(),
        failure_domain_id: "rack.1".into(),
        host_generation: 1,
        authority_epoch: 3,
        lease_generation: 1,
        expires_at_ms: 800,
        resources: Resources {
            cpu_millis: 11,
            memory_bytes: 13,
            accelerator_millis: 17,
        },
        semantic_digest: "1".repeat(64),
        revoked: false,
    }
}

#[test]
fn addition_admission_checks_each_full_width_axis_without_a_fallback() -> Result<(), Error> {
    let left = Resources {
        cpu_millis: u64::MAX - 1,
        memory_bytes: u64::MAX - 2,
        accelerator_millis: u64::MAX - 3,
    };
    let right = Resources {
        cpu_millis: 1,
        memory_bytes: 2,
        accelerator_millis: 3,
    };
    let reply = Reply {
        status: 0,
        values: [u64::MAX; 3],
    };
    assert_eq!(admit_add(reply, left, right)?, host().capacity);
    for axis in 0..3 {
        let mut altered = reply;
        altered.values[axis] -= 1;
        assert_eq!(admit_add(altered, left, right), Err(Error::NativeBoundary));
    }
    assert_eq!(
        admit_add(
            Reply {
                status: 0,
                values: [0; 3]
            },
            host().capacity,
            right
        ),
        Err(Error::NativeBoundary)
    );
    Ok(())
}

#[test]
fn positive_capacity_admission_cannot_authorize_any_axis_overcommit() {
    let fits = Reply {
        status: 0,
        values: [1, 0, 0],
    };
    for usage in [
        Resources {
            cpu_millis: 2,
            memory_bytes: 1,
            accelerator_millis: 1,
        },
        Resources {
            cpu_millis: 1,
            memory_bytes: 2,
            accelerator_millis: 1,
        },
        Resources {
            cpu_millis: 1,
            memory_bytes: 1,
            accelerator_millis: 2,
        },
    ] {
        let capacity = Resources {
            cpu_millis: 1,
            memory_bytes: 1,
            accelerator_millis: 1,
        };
        assert_eq!(
            admit_fits(fits, usage, capacity),
            Err(Error::NativeBoundary)
        );
    }
    assert_eq!(
        admit_fits(
            Reply {
                status: 0,
                values: [2, 0, 0]
            },
            Resources::default(),
            host().capacity
        ),
        Err(Error::NativeBoundary)
    );
}

#[test]
fn host_transition_admission_binds_identity_generation_and_count() -> Result<(), Error> {
    let current = host();
    let insert = Reply {
        status: 0,
        values: [0; 3],
    };
    let unchanged = Reply {
        status: 1,
        values: [0; 3],
    };
    assert_eq!(
        admit_host(unchanged, MAX_HOSTS, Some(&current), &current)?,
        HostDecision::Unchanged
    );
    assert_eq!(
        admit_host(insert, MAX_HOSTS, None, &current),
        Err(Error::NativeBoundary)
    );
    assert_eq!(
        admit_host(insert, MAX_HOSTS, Some(&current), &current),
        Err(Error::NativeBoundary)
    );
    let mut later = current.clone();
    later.generation = u64::MAX;
    assert_eq!(
        admit_host(insert, MAX_HOSTS, Some(&current), &later)?,
        HostDecision::Insert
    );
    later.host_id = "host.2".into();
    assert_eq!(
        admit_host(insert, MAX_HOSTS, Some(&current), &later),
        Err(Error::NativeBoundary)
    );
    Ok(())
}

#[test]
fn issue_replay_admission_preserves_original_revoked_equivalence() -> Result<(), Error> {
    let observation = host();
    let proposed = grant("one");
    let mut current = proposed.clone();
    current.revoked = true;
    let input = IssueInput {
        now_ms: 200,
        grant_count: MAX_ACTIVE_GRANTS,
        grant: &proposed,
        host: Some(&observation),
        current: Some(&current),
    };
    assert_eq!(
        admit_issue(
            Reply {
                status: 1,
                values: [0; 3]
            },
            &input
        )?,
        IssueDecision::Unchanged
    );
    assert_eq!(
        admit_issue(
            Reply {
                status: 0,
                values: [0; 3]
            },
            &input
        ),
        Err(Error::NativeBoundary)
    );
    let mut different = current.clone();
    different.request_id.push('x');
    let changed = IssueInput {
        current: Some(&different),
        ..input
    };
    assert_eq!(
        admit_issue(
            Reply {
                status: 1,
                values: [0; 3]
            },
            &changed
        ),
        Err(Error::NativeBoundary)
    );
    Ok(())
}

#[test]
fn renewal_admission_binds_expired_readmission_and_keeps_original_lower_clock_scope()
-> Result<(), Error> {
    let observation = host();
    let current = grant("one");
    let disposition = LeaseDisposition::Renew { expires_at_ms: 900 };
    let input = RenewInput {
        now_ms: 50,
        allocation_id: &current.allocation_id,
        expected_generation: current.lease_generation,
        authority_epoch: current.authority_epoch,
        semantic_digest: &current.semantic_digest,
        disposition: &disposition,
        current: Some(&current),
        host: Some(&observation),
    };
    assert_eq!(
        admit_renew(
            Reply {
                status: 3,
                values: [2, 900, 0]
            },
            &input
        )?,
        RenewDecision::Renew {
            generation: 2,
            expires_at_ms: 900,
            readmit: false
        }
    );
    let expired = RenewInput {
        now_ms: 800,
        ..input
    };
    assert_eq!(
        admit_renew(
            Reply {
                status: 3,
                values: [2, 900, 0]
            },
            &expired
        ),
        Err(Error::NativeBoundary)
    );
    assert_eq!(
        admit_renew(
            Reply {
                status: 3,
                values: [2, 900, 1]
            },
            &expired
        )?,
        RenewDecision::Renew {
            generation: 2,
            expires_at_ms: 900,
            readmit: true
        }
    );
    for values in [[1, 900, 1], [2, 901, 1], [2, 900, 2]] {
        assert_eq!(
            admit_renew(Reply { status: 3, values }, &expired),
            Err(Error::NativeBoundary)
        );
    }
    Ok(())
}

#[test]
fn final_generation_admission_keeps_unchanged_replays_but_refuses_wrapped_mutations()
-> Result<(), Error> {
    let observation = host();
    let mut current = grant("one");
    current.lease_generation = u64::MAX;
    let replay = LeaseDisposition::Renew {
        expires_at_ms: current.expires_at_ms,
    };
    let input = RenewInput {
        now_ms: 200,
        allocation_id: &current.allocation_id,
        expected_generation: current.lease_generation,
        authority_epoch: current.authority_epoch,
        semantic_digest: &current.semantic_digest,
        disposition: &replay,
        current: Some(&current),
        host: Some(&observation),
    };
    assert_eq!(
        admit_renew(
            Reply {
                status: 1,
                values: [0; 3]
            },
            &input
        )?,
        RenewDecision::Unchanged
    );
    let revoke = RenewInput {
        disposition: &LeaseDisposition::Revoke,
        ..input
    };
    assert_eq!(
        admit_renew(
            Reply {
                status: 2,
                values: [0; 3]
            },
            &revoke
        ),
        Err(Error::NativeBoundary)
    );
    let renew = RenewInput {
        disposition: &LeaseDisposition::Renew { expires_at_ms: 900 },
        ..revoke
    };
    assert_eq!(
        admit_renew(
            Reply {
                status: 3,
                values: [0, 900, 0]
            },
            &renew
        ),
        Err(Error::NativeBoundary)
    );
    Ok(())
}

#[test]
fn fold_admission_checks_all_contributions_filters_and_incoming_axes() -> Result<(), Error> {
    let first = grant("first");
    let second = grant("second");
    let mut other_host = grant("other");
    other_host.host_id = "host.2".into();
    let mut expired = grant("expired");
    expired.expires_at_ms = 200;
    let mut revoked = grant("revoked");
    revoked.revoked = true;
    let rows = [&first, &other_host, &expired, &second, &revoked];
    let incoming = Resources {
        cpu_millis: 19,
        memory_bytes: 23,
        accelerator_millis: 29,
    };
    let reply = Reply {
        status: 0,
        values: [41, 49, 63],
    };
    assert_eq!(
        admit_fold(
            reply,
            incoming,
            &rows,
            &first.host_id,
            /* now_ms */ 200
        )?,
        Resources {
            cpu_millis: 41,
            memory_bytes: 49,
            accelerator_millis: 63
        }
    );
    for axis in 0..3 {
        for altered in [reply.values[axis] - 1, reply.values[axis] + 1] {
            let mut changed = reply;
            changed.values[axis] = altered;
            assert_eq!(
                admit_fold(
                    changed,
                    incoming,
                    &rows,
                    &first.host_id,
                    /* now_ms */ 200
                ),
                Err(Error::NativeBoundary)
            );
        }
    }
    assert_eq!(
        admit_fold(
            reply,
            Resources::default(),
            &rows,
            &first.host_id,
            /* now_ms */ 200
        ),
        Err(Error::NativeBoundary)
    );
    Ok(())
}
