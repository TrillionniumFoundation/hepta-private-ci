//! Real Registry/revocation with scalar mechanism callbacks, not a model task.
//! Ranking inputs below are explicit synthetic probabilities, never labels.
use super::*;
use crate::registered_software_outcome::fresh::ReadoutNumericalSourceEntryV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::SystemAuthorityClock;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use pretty_assertions::assert_eq;
use std::cell::Cell;

#[test]
fn ranking_numerical_entry_rejects_rebound_scope_and_retains_return_across_real_revocation()
-> Result<()> {
    let temporary = tempfile::tempdir()?;
    let admin = AuthorityLeaseRegistry::open_state_dir(
        &temporary.path().join("registry"),
        "ranking-mechanism".into(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
    )?;
    let binding = AuthorityLeaseBinding {
        principal_id: "research:ranking-mechanism".into(),
        operation_class: "cell.fresh-readout.single-head.ranking-numerical-use.v1".into(),
        destination_id: "hepta.agentd.fresh-software-readout-research-ranking-proposal.v1".into(),
        scope_sha256: Digest32::of_bytes(b"mechanism-scope-no-model").into_array(),
        payload_sha256: Digest32::of_bytes(b"no-model").into_array(),
    };
    let now = SystemAuthorityClock.now_unix_ms()?;
    let lease = AuthorityLease {
        schema_version: 1,
        lease_id: "actual-ranking-mechanism-lease".into(),
        authority_epoch: 1,
        revision: 1,
        binding: binding.clone(),
        issued_at_unix_ms: now,
        expires_at_unix_ms: now + 30_000,
    };
    admin.put_lease(lease.clone(), /*expected_revision*/ 0)?;
    let verifier = admin.verifier();
    let digest = Digest32::of_bytes(&serde_json::to_vec(&lease)?);
    let mut other = binding.clone();
    other.scope_sha256[0] ^= 1;
    let wrong = NumericalUse::Ranking {
        verifier: &verifier,
        lease_id: &lease.lease_id,
        revision: 1,
        binding: other,
        lease_digest: digest,
    };
    let calls = Cell::new(0_u32);
    assert!(
        wrong
            .compute(|| {
                calls.set(calls.get() + 1);
                Ok(6_u64)
            })
            .is_err()
    );
    assert_eq!(calls.get(), 0);
    let actual = NumericalUse::Ranking {
        verifier: &verifier,
        lease_id: &lease.lease_id,
        revision: 1,
        binding,
        lease_digest: digest,
    };
    let original = actual.compute(|| {
        calls.set(calls.get() + 1);
        let original = vec![2_u64 * 3];
        admin.revoke(
            &lease.lease_id,
            /*expected_revision*/ 1,
            Digest32::of_bytes(b"actual admin withdrawal").into_array(),
        )?;
        Ok(original)
    })?;
    assert_eq!(original, vec![6]);
    assert!(actual.check_current().is_err());
    assert!(
        actual
            .compute(|| {
                calls.set(calls.get() + 1);
                Ok(6_u64)
            })
            .is_err()
    );
    assert_eq!(calls.get(), 1);
    Ok(())
}

fn score(candidate: &str, probability: f64, source: &str) -> Score {
    Score {
        candidate_id: candidate.into(),
        evidence_sha256: source.into(),
        feature_operation: format!("fixture-{candidate}"),
        feature_f32le_sha256: Digest32::of_bytes(b"synthetic-feature").to_string(),
        authored_baseline: 0.5,
        new_uncalibrated_goal_error: probability,
        qualified_upper_risk: None,
    }
}

#[test]
fn uncalibrated_ranking_preserves_target_direction_public_tie_and_abstain_boundary() -> Result<()> {
    let mut values = vec![
        score("program.left", 0.7, &"1".repeat(64)),
        score("program.right", 0.2, &"f".repeat(64)),
    ];
    assert_eq!(preferred_program(&values)?, "program.right");
    values[0].new_uncalibrated_goal_error = 0.2;
    assert_eq!(preferred_program(&values)?, "program.left");
    values[0].qualified_upper_risk = Some(0.1);
    assert!(preferred_program(&values).is_err());
    values[0].qualified_upper_risk = None;
    values[0].new_uncalibrated_goal_error = f64::NAN;
    assert!(preferred_program(&values).is_err());
    values.remove(0);
    assert!(preferred_program(&values).is_err());
    Ok(())
}

fn source_and_model_fixture(
    source_lifetime_ms: u64,
) -> Result<(
    tempfile::TempDir,
    AuthorityLeaseRegistry,
    AuthorityLease,
    AuthorityLease,
)> {
    let directory = tempfile::tempdir()?;
    let admin = AuthorityLeaseRegistry::open_state_dir(
        &directory.path().join("registry"),
        "real-last-source-registry".into(),
        AuthorityLeaseFrontier::for_empty_epoch(1)?,
    )?;
    let now = SystemAuthorityClock.now_unix_ms()?;
    let binding = AuthorityLeaseBinding {
        principal_id: "research:last-source-order-fixture".into(),
        operation_class: "actual-model-use-mechanism".into(),
        destination_id: "authored-scalar-no-model".into(),
        scope_sha256: [23; 32],
        payload_sha256: [24; 32],
    };
    let model = AuthorityLease {
        schema_version: 1,
        lease_id: "actual-model-entry".into(),
        authority_epoch: 1,
        revision: 1,
        binding: binding.clone(),
        issued_at_unix_ms: now,
        expires_at_unix_ms: now + 30_000,
    };
    let source = AuthorityLease {
        lease_id: "actual-source-entry".into(),
        binding: AuthorityLeaseBinding {
            operation_class: "actual-source-use-mechanism".into(),
            ..binding
        },
        expires_at_unix_ms: now + source_lifetime_ms,
        ..model.clone()
    };
    admin.put_lease(model.clone(), 0)?;
    admin.put_lease(source.clone(), 0)?;
    Ok((directory, admin, source, model))
}

#[test]
fn model_registry_wait_cannot_reuse_source_time_sampled_before_wait() -> Result<()> {
    let (_directory, admin, source, model) = source_and_model_fixture(5_000)?;
    let verifier = admin.verifier();
    let current = || -> Result<u64> {
        let token = verifier.verify_use(&source.lease_id, source.revision, &source.binding)?;
        Ok(verifier.with_verified_use(token, &source.binding, || {
            SystemAuthorityClock.now_unix_ms()
        })??)
    };
    // This cfg(test)-only constructor admits no product source capability.
    // Its checker uses a real source lease in the same actual Registry.
    let entry = ReadoutNumericalSourceEntryV1::new(&current);
    entry.with_current(|_| ())?;
    let blocker = verifier.clone();
    let blocker_binding = model.binding.clone();
    let token = blocker.verify_use(&model.lease_id, model.revision, &blocker_binding)?;
    let deadline = source.expires_at_unix_ms;
    let (locked_tx, locked_rx) = std::sync::mpsc::channel();
    // Created before consumer entry; no live Memory entry is sent or spawned.
    let worker = std::thread::spawn(move || -> Result<()> {
        blocker.with_dispatch_boundary(token, &blocker_binding, || -> Result<()> {
            locked_tx.send(())?;
            // Bounded local owner-fence delay, using actual elapsed time. It
            // cannot alter either lease or substitute a simulated clock.
            std::thread::sleep(std::time::Duration::from_millis(
                deadline.saturating_sub(SystemAuthorityClock.now_unix_ms()?) + 20,
            ));
            Ok(())
        })??;
        Ok(())
    });
    locked_rx.recv_timeout(std::time::Duration::from_secs(10))?;
    let actual = NumericalUse::Ranking {
        verifier: &verifier,
        lease_id: &model.lease_id,
        revision: model.revision,
        binding: model.binding.clone(),
        lease_digest: Digest32::of_bytes(&serde_json::to_vec(&model)?),
    };
    let calls = Cell::new(0_u32);
    let returned = actual.compute_with_source(
        &entry,
        || Ok(()),
        |_| {
            calls.set(calls.get() + 1);
            Ok(6_u64)
        },
    );
    worker
        .join()
        .map_err(|_| "actual Registry-fence fixture panicked")??;
    let error = returned
        .err()
        .ok_or("expired source reached scalar after actual ModelUse wait")?;
    assert_eq!(
        error.downcast_ref::<AuthorityLeaseError>(),
        Some(&AuthorityLeaseError::Expired)
    );
    assert_eq!(calls.get(), 0);
    actual.check_current()?;
    Ok(())
}

#[test]
fn same_registry_source_revocation_at_model_entry_refuses_or_retains_actual_scalar() -> Result<()> {
    for before_scalar in [true, false] {
        let (_directory, admin, source, model) = source_and_model_fixture(30_000)?;
        let verifier = admin.verifier();
        let current = || -> Result<u64> {
            let token = verifier.verify_use(&source.lease_id, source.revision, &source.binding)?;
            Ok(verifier.with_verified_use(token, &source.binding, || {
                SystemAuthorityClock.now_unix_ms()
            })??)
        };
        let entry = ReadoutNumericalSourceEntryV1::new(&current);
        entry.with_current(|_| ())?;
        let actual = NumericalUse::Ranking {
            verifier: &verifier,
            lease_id: &model.lease_id,
            revision: model.revision,
            binding: model.binding.clone(),
            lease_digest: Digest32::of_bytes(&serde_json::to_vec(&model)?),
        };
        let calls = Cell::new(0_u32);
        let returned = actual.compute_with_source(
            &entry,
            || {
                if before_scalar {
                    admin.revoke(&source.lease_id, 1, [25; 32])?;
                }
                Ok(())
            },
            |_| {
                calls.set(calls.get() + 1);
                let original = vec![2_u64 * 3];
                admin.revoke(&source.lease_id, 1, [26; 32])?;
                Ok(original)
            },
        );
        if before_scalar {
            let error = returned
                .err()
                .ok_or("revoked source reached scalar callback")?;
            assert_eq!(
                error.downcast_ref::<AuthorityLeaseError>(),
                Some(&AuthorityLeaseError::RevisionMismatch)
            );
            assert_eq!(calls.get(), 0);
        } else {
            assert_eq!((returned?, calls.get()), (vec![6], 1));
        }
        assert_eq!(
            current()
                .err()
                .and_then(|e| e.downcast_ref::<AuthorityLeaseError>().copied()),
            Some(AuthorityLeaseError::RevisionMismatch)
        );
        let tombstone = admin
            .read_revocation(&source.lease_id)?
            .ok_or("actual source tombstone absent")?;
        assert_eq!(
            (
                tombstone.revocation.lease_revision,
                tombstone.revocation.reason_sha256
            ),
            (2, if before_scalar { [25; 32] } else { [26; 32] })
        );
        assert_eq!(
            verifier
                .verify_use(
                    &source.lease_id,
                    tombstone.revocation.lease_revision,
                    &source.binding
                )
                .err(),
            Some(AuthorityLeaseError::Revoked)
        );
        actual.check_current()?;
    }
    Ok(())
}
