use codex_hepta_context_compiler::verify_admission_snapshot_successor_v2;
use codex_hepta_context_compiler::verify_admission_snapshot_v2;
use codex_hepta_context_compiler::verify_admission_v2;

use pretty_assertions::assert_eq;

use super::*;

fn session(
    owner: &AuthorityLeaseRegistry,
    row: &ContextAdmissionRecordV2,
) -> Result<AgentdAuthorityAdmissionSessionV1, AgentdError> {
    AgentdAuthorityAdmissionSessionV1::open(
        owner.verifier(),
        id("principal"),
        1,
        vec![row.clone()],
        id("initial"),
        id("successor"),
    )
}

#[test]
fn actual_record_owner_retains_complete_revocations_and_exact_records_on_reopen() -> TestResult {
    let owner = Owner::open()?;
    let selected = record("selected");
    let other = record("other-principal");
    issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &selected)?;
    issue_context_admission_record_v1(&owner.registry, "second".into(), 1, &other)?;
    owner
        .registry
        .revoke(other.admission_id.as_str(), 1, [7; 32])?;
    let reader = session(&owner.registry, &selected)?;
    let raw = reader.initial_snapshot()?;
    assert_eq!(raw.scope_digest, selected.scope_digest);
    assert_eq!(
        raw.authority_domain_digest,
        selected.authority_domain_digest
    );
    assert_eq!(raw.revoked_admission_ids, vec![other.admission_id]);
    let verified = verify_admission_snapshot_v2(raw.clone(), &reader)?;
    verify_admission_v2(selected.clone(), &verified, &reader)?;
    let mut incomplete = raw.clone();
    incomplete.revoked_admission_ids.clear();
    incomplete.snapshot_digest = incomplete.compute_digest();
    assert!(verify_admission_snapshot_v2(incomplete, &reader).is_err());
    let mut forged = selected.clone();
    forged.source_digest = Digest32::of_bytes(b"another-read");
    forged.record_digest = forged.compute_digest();
    assert!(verify_admission_v2(forged, &verified, &reader).is_err());
    drop(reader);
    drop(owner.registry);
    let reopened = AuthorityLeaseRegistry::open_state_dir_with_trust(
        &owner.directory.path().join("authority"),
        "context-owner".into(),
        owner.clock,
        owner.frontier,
    )?;
    assert_eq!(session(&reopened, &selected)?.initial_snapshot()?, raw);
    Ok(())
}

#[test]
fn two_real_successor_reads_are_byte_stable_but_expiry_remains_current() -> TestResult {
    let owner = Owner::open()?;
    let selected = record("selected");
    let other = record("other-principal");
    issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &selected)?;
    issue_context_admission_record_v1(&owner.registry, "other-principal".into(), 1, &other)?;
    let reader = session(&owner.registry, &selected)?;
    let initial = verify_admission_snapshot_v2(reader.initial_snapshot()?, &reader)?;
    owner
        .registry
        .revoke(other.admission_id.as_str(), 1, [7; 32])?;
    let first = reader.current_successor(&initial)?;
    assert!(first.revocation_epoch > initial.revocation_epoch());
    assert_eq!(first.revoked_admission_ids, vec![other.admission_id]);
    verify_admission_snapshot_successor_v2(first.clone(), &initial, &reader)?;
    owner.clock.0.store(2_001, Ordering::SeqCst);
    let second = reader.current_successor(&initial)?;
    assert_eq!(first, second);
    verify_admission_snapshot_successor_v2(second.clone(), &initial, &reader)?;
    assert!(reader.verify_record(&selected));
    owner.clock.0.store(1_999, Ordering::SeqCst);
    assert!(!reader.verify_record(&selected));
    assert!(reader.current_successor(&initial).is_err());
    owner
        .clock
        .0
        .store(selected.expires_unix_ms, Ordering::SeqCst);
    assert!(reader.current_successor(&initial).is_err());
    assert!(!reader.verify_snapshot(&second));
    assert!(!reader.verify_record(&selected));
    Ok(())
}

#[test]
fn final_observation_rejects_real_unrelated_writer_replacement_revoke_and_rollover() -> TestResult {
    for mutation in 0..4 {
        let owner = Owner::open()?;
        let selected = record("selected");
        let issued =
            issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &selected)?;
        let reader = session(&owner.registry, &selected)?;
        let initial = verify_admission_snapshot_v2(reader.initial_snapshot()?, &reader)?;
        let first = reader.current_successor(&initial)?;
        match mutation {
            0 => {
                let mut unrelated = record("unrelated");
                unrelated.scope_digest = Digest32::of_bytes(b"another-scope");
                unrelated.record_digest = unrelated.compute_digest();
                std::thread::scope(|threads| {
                    threads
                        .spawn(|| {
                            issue_context_admission_record_v1(
                                &owner.registry,
                                "another-principal".into(),
                                1,
                                &unrelated,
                            )
                        })
                        .join()
                })
                .map_err(|_| "actual writer panicked")??;
            }
            1 => {
                owner
                    .registry
                    .revoke(selected.admission_id.as_str(), 1, [8; 32])?;
            }
            2 => {
                let mut replacement = issued.lease;
                replacement.revision += 1;
                owner.registry.put_lease(replacement, 1)?;
            }
            3 => {
                owner
                    .registry
                    .advance_epoch(owner.registry.frontier()?.store_revision, 2)?;
            }
            _ => unreachable!(),
        }
        assert!(reader.current_successor(&initial).is_err());
        assert!(!reader.verify_snapshot(&first));
        assert!(!reader.verify_record(&selected));
    }
    Ok(())
}

#[test]
fn identical_record_from_another_real_principal_cannot_enter_this_reader() -> TestResult {
    let owner = Owner::open()?;
    let selected = record("selected");
    let issued = issue_context_admission_record_v1(
        &owner.registry,
        "another-principal".into(),
        1,
        &selected,
    )?;
    assert_eq!(
        issued.lease.binding.payload_sha256,
        *selected.record_digest.as_array()
    );
    let before = owner.registry.frontier()?;
    assert!(session(&owner.registry, &selected).is_err());
    assert_eq!(owner.registry.frontier()?, before);
    let actual_principal = AgentdAuthorityAdmissionSessionV1::open(
        owner.registry.verifier(),
        id("another-principal"),
        1,
        vec![selected.clone()],
        id("initial"),
        id("successor"),
    )?;
    let snapshot =
        verify_admission_snapshot_v2(actual_principal.initial_snapshot()?, &actual_principal)?;
    verify_admission_v2(selected, &snapshot, &actual_principal)?;
    Ok(())
}
