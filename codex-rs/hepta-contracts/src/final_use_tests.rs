use super::*;
use crate::VERIFIED_USE_TOKEN_WITNESS_SCHEMA_VERSION;
use crate::VerifiedUseAuthorityRefV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::future::Future;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::Mutex;
use std::task::Context;
use std::task::Poll;
use std::task::Waker;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[derive(Debug)]
struct FixedClock(u64);

impl AuthorityClock for FixedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0)
    }
}

#[derive(Debug)]
struct MemoryFinalUseFrontier(Mutex<FinalUseFrontier>);

impl AuthorityFrontierStore<FinalUseFrontier> for MemoryFinalUseFrontier {
    fn load(&self, _owner_id: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        self.0
            .lock()
            .map(|frontier| *frontier)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }

    fn compare_and_set(
        &self,
        _owner_id: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut current = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *current != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *current = *next;
        Ok(())
    }
}

fn fixture()
-> Result<(FinalUseAuthority, SignedFinalUseGrant, tempfile::TempDir), Box<dyn std::error::Error>> {
    let issuer = SigningKey::from_bytes(&[47; 32]);
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis() as u64;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "security-owner".into(),
        authority_epoch: 9,
        grant_id: "read-one".into(),
        nonce: [5; 32],
        binding: FinalUseBinding {
            subject_id: "agent-one".into(),
            destination_id: "provider:heptabao".into(),
            request_sha256: [1; 32],
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        not_before_unix_ms: now - 1000,
        expires_at_unix_ms: now + 30_000,
    };
    let signature = issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let authority = FinalUseAuthority::open_state_dir(
        directory.path(),
        "security-owner".into(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    Ok((
        authority,
        SignedFinalUseGrant { grant, signature },
        directory,
    ))
}

#[test]
fn signed_claim_is_single_use_and_delivers_under_same_owner() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = &signed.grant.binding;
    let token = authority.claim(&signed, binding).unwrap();
    assert_eq!(
        authority.claim(&signed, binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    assert_eq!(authority.with_verified_use(token, binding, || 7), Ok(7));
}

#[test]
fn verified_use_witness_binds_the_actual_consumer_entry() {
    let (authority, signed, _directory) = fixture().unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    let (value, witness) =
        deliver_final_use_with_witness(&authority, token, &signed.grant.binding, || 11).unwrap();
    assert_eq!(value, 11);
    witness.validate().unwrap();
    assert_eq!(
        witness.schema_version,
        VERIFIED_USE_TOKEN_WITNESS_SCHEMA_VERSION
    );
    assert_eq!(witness.authority_epoch, signed.grant.authority_epoch);
    assert_eq!(witness.boundary, VerifiedUseBoundaryV1::ConsumerEntry);
    match witness.authority_ref {
        VerifiedUseAuthorityRefV1::FinalUse(reference) => {
            assert_eq!(reference.signer_id, signed.grant.signer_id);
            assert_eq!(reference.grant_id, signed.grant.grant_id);
            assert_eq!(reference.revocation_revision, 1);
            assert_ne!(reference.binding_sha256, [0; 32]);
        }
        other => panic!("unexpected witness authority: {other:?}"),
    }
}

#[test]
fn async_effect_entry_rechecks_revocation_and_consumes_the_token() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    let witness = token.witness_sha256();
    let entered = authority.enter_verified_use(token, &binding).unwrap();
    assert!(entered.matches(&binding));
    assert_eq!(entered.witness_sha256(), witness);

    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id]),
        })
        .unwrap();
    assert!(entered.matches(&binding));
}

#[test]
fn async_effect_entry_is_denied_if_revoked_after_claim_before_entry() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id]),
        })
        .unwrap();
    assert_eq!(
        authority.enter_verified_use(token, &binding).unwrap_err(),
        FinalUseError::Revoked
    );
}

#[test]
fn unrelated_frontier_advance_after_claim_requires_a_fresh_claim() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    assert_eq!(token.claimed_authority_epoch(), 9);
    assert_eq!(token.claimed_revocation_revision(), 1);
    assert_ne!(token.claimed_revocation_head_sha256(), [0; 32]);
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::new(),
        })
        .unwrap();
    assert_eq!(
        token.enter(&binding).unwrap_err(),
        FinalUseError::StaleRevocationHead
    );
}

#[test]
fn changing_signed_data_or_substituting_a_key_does_not_authorize() {
    let (authority, mut signed, _directory) = fixture().unwrap();
    signed.grant.binding.request_sha256 = [6; 32];
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::InvalidSignature
    );
    let attacker = SigningKey::from_bytes(&[63; 32]);
    signed.signature = attacker
        .sign(&signed.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::InvalidSignature
    );
}

#[test]
fn revocation_after_claim_prevents_delivery_and_cannot_be_rolled_back() {
    let (authority, signed, _directory) = fixture().unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .unwrap();
    let mut called = false;
    assert_eq!(
        authority.with_verified_use(token, &signed.grant.binding, || called = true),
        Err(FinalUseError::Revoked)
    );
    assert!(!called);
    assert_eq!(
        authority.update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 3,
            revoked_grant_ids: BTreeSet::new(),
        }),
        Err(FinalUseError::StaleRevocationHead)
    );
}

#[test]
fn epoch_change_fences_outstanding_claims_and_old_grants() {
    let (authority, signed, _directory) = fixture().unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 10,
            revision: 2,
            revoked_grant_ids: BTreeSet::new(),
        })
        .unwrap();
    assert_eq!(
        authority.with_verified_use(token, &signed.grant.binding, || ()),
        Err(FinalUseError::EpochMismatch)
    );
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::EpochMismatch
    );
}

#[test]
fn capacity_snapshot_tracks_claims_revocations_and_epoch_rollover() {
    let (authority, signed, _directory) = fixture().unwrap();
    let empty = authority.capacity().unwrap();
    assert_eq!(empty.authority_epoch, 9);
    assert_eq!(empty.revision, 1);
    assert_eq!(empty.used_nonces, 0);
    assert_eq!(empty.revoked_grants, 0);
    assert_eq!(empty.remaining_claims(), empty.max_claims);
    assert!(!empty.rollover_required_with_reserve(/*reserve*/ 0));

    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    drop(token);
    let claimed = authority.capacity().unwrap();
    assert_eq!(claimed.used_nonces, 1);
    assert_eq!(claimed.remaining_claims(), claimed.max_claims - 1);

    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id]),
        })
        .unwrap();
    let revoked = authority.capacity().unwrap();
    assert_eq!(revoked.revision, 2);
    assert_eq!(revoked.revoked_grants, 1);

    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 10,
            revision: 3,
            revoked_grant_ids: BTreeSet::new(),
        })
        .unwrap();
    let rolled = authority.capacity().unwrap();
    assert_eq!(rolled.authority_epoch, 10);
    assert_eq!(rolled.used_nonces, 0);
    assert_eq!(rolled.revoked_grants, 0);
    assert_eq!(
        (
            [
                empty.remaining_revocations(),
                revoked.remaining_revocations(),
                rolled.remaining_revocations(),
            ],
            [
                revoked.rollover_required_with_reserve(MAX_REVOKED_GRANTS - 2),
                revoked.rollover_required_with_reserve(MAX_REVOKED_GRANTS - 1),
                rolled.rollover_required_with_reserve(MAX_REVOKED_GRANTS - 1),
            ],
        ),
        (
            [
                MAX_REVOKED_GRANTS,
                MAX_REVOKED_GRANTS - 1,
                MAX_REVOKED_GRANTS,
            ],
            [false, true, false],
        ),
    );
}

#[test]
fn expired_grant_is_denied_using_verifier_clock() {
    let (authority, mut signed, _directory) = fixture().unwrap();
    signed.grant.not_before_unix_ms = 1;
    signed.grant.expires_at_unix_ms = 2;
    signed.signature = SigningKey::from_bytes(&[47; 32])
        .sign(&signed.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::Expired
    );
}

fn reopen(directory: &std::path::Path) -> Result<FinalUseAuthority, FinalUseError> {
    FinalUseAuthority::open_state_dir(
        directory,
        "security-owner".into(),
        SigningKey::from_bytes(&[47; 32]).verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
}

#[test]
fn injected_clock_is_the_only_final_use_time_source() {
    let issuer = SigningKey::from_bytes(&[57; 32]);
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "clock-owner".into(),
        authority_epoch: 3,
        grant_id: "clock-use".into(),
        nonce: [8; 32],
        binding: FinalUseBinding {
            subject_id: "agent-one".into(),
            destination_id: "provider:heptabao".into(),
            request_sha256: [11; 32],
            scope_sha256: [12; 32],
            payload_sha256: [13; 32],
        },
        not_before_unix_ms: 1_000,
        expires_at_unix_ms: 3_000,
    };
    let signed = SignedFinalUseGrant {
        signature: issuer
            .sign(&grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec(),
        grant,
    };
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let authority = FinalUseAuthority::open_state_dir_with_clock(
        directory.path(),
        "clock-owner".into(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 3,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        Arc::new(FixedClock(2_000)),
    )
    .unwrap();
    assert!(authority.claim(&signed, &signed.grant.binding).is_ok());
}

#[test]
fn external_final_use_frontier_detects_restored_claim_snapshot() {
    let issuer = SigningKey::from_bytes(&[58; 32]);
    let head = FinalUseRevocations {
        authority_epoch: 4,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "frontier-owner".into(),
        authority_epoch: 4,
        grant_id: "frontier-use".into(),
        nonce: [14; 32],
        binding: FinalUseBinding {
            subject_id: "agent-one".into(),
            destination_id: "provider:heptabao".into(),
            request_sha256: [15; 32],
            scope_sha256: [16; 32],
            payload_sha256: [17; 32],
        },
        not_before_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    };
    let signed = SignedFinalUseGrant {
        signature: issuer
            .sign(&grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec(),
        grant,
    };
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let frontier_store = Arc::new(MemoryFinalUseFrontier(Mutex::new(
        FinalUseFrontier::for_initial_head(&head).unwrap(),
    )));
    let authority = FinalUseAuthority::open_state_dir_with_trust(
        directory.path(),
        "frontier-owner".into(),
        issuer.verifying_key().to_bytes(),
        head.clone(),
        Arc::new(FixedClock(2_000)),
        frontier_store.clone(),
    )
    .unwrap();
    let initial = std::fs::read(directory.path().join("authority.json")).unwrap();
    let initial_claims = std::fs::read(directory.path().join("authority.claims")).unwrap();
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    drop(token);
    let advanced = frontier_store.load("frontier-owner").unwrap();
    assert_ne!(advanced, FinalUseFrontier::for_initial_head(&head).unwrap());
    drop(authority);
    std::fs::write(directory.path().join("authority.json"), initial).unwrap();
    std::fs::write(directory.path().join("authority.claims"), initial_claims).unwrap();
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_trust(
            directory.path(),
            "frontier-owner".into(),
            issuer.verifying_key().to_bytes(),
            head,
            Arc::new(FixedClock(2_000)),
            frontier_store,
        )
        .unwrap_err(),
        FinalUseError::AntiRollbackViolation
    );
}

#[test]
fn issuer_key_ring_supports_overlap_and_epoch_retirement() {
    let old = SigningKey::from_bytes(&[61; 32]);
    let next = SigningKey::from_bytes(&[62; 32]);
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let frontier_store = Arc::new(MemoryFinalUseFrontier(Mutex::new(
        FinalUseFrontier::for_initial_head(&head).unwrap(),
    )));
    let authority = FinalUseAuthority::open_state_dir_with_issuer_keys(
        directory.path(),
        "rotating-owner".into(),
        vec![
            FinalUseIssuerTrustKey {
                key_id: "old".into(),
                verifying_key: old.verifying_key().to_bytes(),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: 9,
            },
            FinalUseIssuerTrustKey {
                key_id: "next".into(),
                verifying_key: next.verifying_key().to_bytes(),
                not_before_authority_epoch: 9,
                not_after_authority_epoch: 20,
            },
        ],
        head,
        Arc::new(FixedClock(2_000)),
        frontier_store,
    )
    .unwrap();
    assert_eq!(authority.issuer_key_ids(), vec!["next", "old"]);

    let make = |grant_id: &str, nonce: [u8; 32], signer: &SigningKey| {
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "rotating-owner".into(),
            authority_epoch: 9,
            grant_id: grant_id.into(),
            nonce,
            binding: FinalUseBinding {
                subject_id: "agent-one".into(),
                destination_id: "provider:heptabao".into(),
                request_sha256: [21; 32],
                scope_sha256: [22; 32],
                payload_sha256: [23; 32],
            },
            not_before_unix_ms: 1_000,
            expires_at_unix_ms: 3_000,
        };
        SignedFinalUseGrant {
            signature: signer
                .sign(&grant.signing_bytes().unwrap())
                .to_bytes()
                .to_vec(),
            grant,
        }
    };
    let old_grant = make("old-key-use", [24; 32], &old);
    let next_grant = make("next-key-use", [25; 32], &next);
    assert!(
        authority
            .claim(&old_grant, &old_grant.grant.binding)
            .is_ok()
    );
    assert!(
        authority
            .claim(&next_grant, &next_grant.grant.binding)
            .is_ok()
    );

    let retired_head = FinalUseRevocations {
        authority_epoch: 10,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let retired_dir = tempfile::tempdir().unwrap();
    std::fs::set_permissions(retired_dir.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let retired_frontier = Arc::new(MemoryFinalUseFrontier(Mutex::new(
        FinalUseFrontier::for_initial_head(&retired_head).unwrap(),
    )));
    let retired = FinalUseAuthority::open_state_dir_with_issuer_keys(
        retired_dir.path(),
        "rotating-owner".into(),
        vec![
            FinalUseIssuerTrustKey {
                key_id: "old".into(),
                verifying_key: old.verifying_key().to_bytes(),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: 9,
            },
            FinalUseIssuerTrustKey {
                key_id: "next".into(),
                verifying_key: next.verifying_key().to_bytes(),
                not_before_authority_epoch: 9,
                not_after_authority_epoch: 20,
            },
        ],
        retired_head,
        Arc::new(FixedClock(2_000)),
        retired_frontier,
    )
    .unwrap();
    let mut retired_old = old_grant;
    retired_old.grant.authority_epoch = 10;
    retired_old.grant.grant_id = "retired-old-key".into();
    retired_old.grant.nonce = [26; 32];
    retired_old.signature = old
        .sign(&retired_old.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        retired
            .claim(&retired_old, &retired_old.grant.binding)
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
}

#[test]
fn external_final_use_frontier_ahead_after_local_failure_fences_reopen() {
    #[derive(Debug)]
    struct FailLocalAppendAfterCas {
        frontier: MemoryFinalUseFrontier,
        directory: std::path::PathBuf,
    }
    impl AuthorityFrontierStore<FinalUseFrontier> for FailLocalAppendAfterCas {
        fn load(&self, owner_id: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
            self.frontier.load(owner_id)
        }

        fn compare_and_set(
            &self,
            owner_id: &str,
            expected: &FinalUseFrontier,
            next: &FinalUseFrontier,
        ) -> Result<(), AuthorityTrustError> {
            self.frontier.compare_and_set(owner_id, expected, next)?;
            // The live-owner check now rejects a pre-existing fault before
            // CAS. Inject after CAS to retain the external-ahead crash case.
            std::fs::rename(
                self.directory.join("authority.claims"),
                self.directory.join("saved.claims"),
            )
            .and_then(|()| std::fs::create_dir(self.directory.join("authority.claims")))
            .map_err(|_| AuthorityTrustError::Unavailable)
        }
    }
    let issuer = SigningKey::from_bytes(&[59; 32]);
    let head = FinalUseRevocations {
        authority_epoch: 6,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "failure-owner".into(),
        authority_epoch: 6,
        grant_id: "failure-use".into(),
        nonce: [31; 32],
        binding: FinalUseBinding {
            subject_id: "agent-one".into(),
            destination_id: "provider:heptabao".into(),
            request_sha256: [32; 32],
            scope_sha256: [33; 32],
            payload_sha256: [34; 32],
        },
        not_before_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    };
    let signed = SignedFinalUseGrant {
        signature: issuer
            .sign(&grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec(),
        grant,
    };
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let frontier_store = Arc::new(FailLocalAppendAfterCas {
        frontier: MemoryFinalUseFrontier(Mutex::new(
            FinalUseFrontier::for_initial_head(&head).unwrap(),
        )),
        directory: directory.path().to_path_buf(),
    });
    let authority = FinalUseAuthority::open_state_dir_with_trust(
        directory.path(),
        "failure-owner".into(),
        issuer.verifying_key().to_bytes(),
        head.clone(),
        Arc::new(FixedClock(2_000)),
        frontier_store.clone(),
    )
    .unwrap();

    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::Unavailable
    );
    assert_eq!(
        authority.capacity().unwrap_err(),
        FinalUseError::Unavailable
    );
    assert_ne!(
        frontier_store.load("failure-owner").unwrap(),
        FinalUseFrontier::for_initial_head(&head).unwrap()
    );

    std::fs::remove_dir(directory.path().join("authority.claims")).unwrap();
    std::fs::rename(
        directory.path().join("saved.claims"),
        directory.path().join("authority.claims"),
    )
    .unwrap();
    drop(authority);
    assert_eq!(
        FinalUseAuthority::open_state_dir_with_trust(
            directory.path(),
            "failure-owner".into(),
            issuer.verifying_key().to_bytes(),
            head,
            Arc::new(FixedClock(2_000)),
            frontier_store,
        )
        .unwrap_err(),
        FinalUseError::AntiRollbackViolation
    );
}

#[test]
fn replay_state_survives_owner_restart_and_prevents_concurrent_owners() {
    let (authority, signed, directory) = fixture().unwrap();
    assert_eq!(
        reopen(directory.path()).unwrap_err(),
        FinalUseError::StateLocked
    );
    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    drop(token);
    drop(authority);
    let reopened = reopen(directory.path()).unwrap();
    assert_eq!(
        reopened.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

#[test]
fn revocation_survives_restart_and_missing_state_is_not_reset() {
    let (authority, signed, directory) = fixture().unwrap();
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        })
        .unwrap();
    drop(authority);
    let reopened = reopen(directory.path()).unwrap();
    assert_eq!(
        reopened.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::Revoked
    );
    drop(reopened);
    std::fs::remove_file(directory.path().join("authority.json")).unwrap();
    assert_eq!(
        reopen(directory.path()).unwrap_err(),
        FinalUseError::InvalidTrust
    );
}

#[cfg(unix)]
#[test]
fn authority_rejects_shared_state_directory_and_symlinked_files() {
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(
        reopen(directory.path()).unwrap_err(),
        FinalUseError::UnsafeStateDirectory
    );
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700)).unwrap();
    let target = tempfile::NamedTempFile::new().unwrap();
    std::os::unix::fs::symlink(target.path(), directory.path().join("authority.lock")).unwrap();
    assert!(reopen(directory.path()).is_err());
}

#[test]
fn killed_owner_releases_lock_but_keeps_claim() {
    const CHILD_STATE: &str = "HEPTA_FINAL_USE_TEST_CHILD_STATE";
    if let Some(path) = std::env::var_os(CHILD_STATE) {
        let (_, signed, _fixture_directory) = fixture().unwrap();
        let authority = reopen(std::path::Path::new(&path)).unwrap();
        let _token = authority.claim(&signed, &signed.grant.binding).unwrap();
        std::fs::write(std::path::Path::new(&path).join("ready"), b"ready").unwrap();
        loop {
            std::thread::park();
        }
    }
    let (authority, signed, directory) = fixture().unwrap();
    drop(authority);
    let mut child = std::process::Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "final_use::tests::killed_owner_releases_lock_but_keeps_claim",
            "--nocapture",
        ])
        .env(CHILD_STATE, directory.path())
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .unwrap();
    let ready = directory.path().join("ready");
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(5);
    while !ready.exists() && std::time::Instant::now() < deadline {
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    let was_ready = ready.exists();
    let locked = if was_ready {
        reopen(directory.path()).unwrap_err()
    } else {
        FinalUseError::Unavailable
    };
    child.kill().unwrap();
    child.wait().unwrap();
    assert!(was_ready, "child did not persist its claim");
    assert_eq!(locked, FinalUseError::StateLocked);
    let reopened = reopen(directory.path()).unwrap();
    assert_eq!(
        reopened.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

#[test]
fn startup_trusted_head_can_advance_but_cannot_rollback_persisted_revocations() {
    let (authority, signed, directory) = fixture().unwrap();
    drop(authority);
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 2,
        revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
    };
    let reopened = FinalUseAuthority::open_state_dir(
        directory.path(),
        "security-owner".into(),
        SigningKey::from_bytes(&[47; 32]).verifying_key().to_bytes(),
        head,
    )
    .unwrap();
    assert_eq!(
        reopened.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::Revoked
    );
    drop(reopened);
    let stale_startup = reopen(directory.path()).unwrap();
    assert_eq!(
        stale_startup
            .claim(&signed, &signed.grant.binding)
            .unwrap_err(),
        FinalUseError::Revoked
    );
}

#[test]
fn synchronous_final_use_rejects_a_concurrent_revocation_commit() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    let updater = authority.clone();
    let grant_id = signed.grant.grant_id.clone();

    let result = authority
        .with_verified_effect(token, &binding, || {
            updater.update_revocations(FinalUseRevocations {
                authority_epoch: 9,
                revision: 2,
                revoked_grant_ids: BTreeSet::from([grant_id]),
            })
        })
        .unwrap();

    assert_eq!(result, Err(FinalUseError::DispatchInProgress));
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id]),
        })
        .unwrap();
}

#[test]
fn async_final_use_fence_survives_pending_and_releases_on_cancellation() {
    let (authority, signed, _directory) = fixture().unwrap();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    let mut future = Box::pin(
        authority.with_verified_use_async(token, &binding, || async {
            std::future::pending::<()>().await
        }),
    );
    let waker = Waker::noop();
    let mut context = Context::from_waker(waker);

    assert!(matches!(future.as_mut().poll(&mut context), Poll::Pending));
    assert_eq!(
        authority.update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
        }),
        Err(FinalUseError::DispatchInProgress)
    );

    drop(future);
    authority
        .update_revocations(FinalUseRevocations {
            authority_epoch: 9,
            revision: 2,
            revoked_grant_ids: BTreeSet::from([signed.grant.grant_id]),
        })
        .unwrap();
}

#[test]
fn replay_claims_use_fixed_width_journal_and_state_snapshot_stays_small() {
    let (authority, signed, directory) = fixture().unwrap();
    let _token = authority.claim(&signed, &signed.grant.binding).unwrap();

    let claims = std::fs::read(directory.path().join("authority.claims")).unwrap();
    assert_eq!(claims.len(), 40);

    let mut second = signed;
    second.grant.grant_id = "read-two".into();
    second.grant.nonce = [6; 32];
    second.signature = SigningKey::from_bytes(&[47; 32])
        .sign(&second.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    let _token = authority.claim(&second, &second.grant.binding).unwrap();

    let claims = std::fs::read(directory.path().join("authority.claims")).unwrap();
    assert_eq!(claims.len(), 80);
    let snapshot = std::fs::read(directory.path().join("authority.json")).unwrap();
    assert!(snapshot.len() < 16 * 1024);
    let snapshot_text = String::from_utf8(snapshot).unwrap();
    assert!(!snapshot_text.contains("used_nonces"));
}

#[test]
fn missing_or_truncated_claim_journal_fails_closed_on_restart() {
    for corruption in ["missing", "truncated"] {
        let (authority, signed, directory) = fixture().unwrap();
        let token = authority.claim(&signed, &signed.grant.binding).unwrap();
        drop(token);
        drop(authority);
        let path = directory.path().join("authority.claims");
        if corruption == "missing" {
            std::fs::remove_file(path).unwrap();
        } else {
            std::fs::OpenOptions::new()
                .write(true)
                .open(path)
                .unwrap()
                .set_len(39)
                .unwrap();
        }
        assert_eq!(
            reopen(directory.path()).unwrap_err(),
            FinalUseError::InvalidTrust
        );
    }
}

#[test]
fn readonly_head_digest_tracks_complete_head_without_claiming_a_nonce() {
    let (authority, signed, _directory) = fixture().unwrap();
    let before = authority.frontier().unwrap();
    let initial = authority.revocation_head_sha256().unwrap();
    assert_eq!(authority.revocation_head_sha256().unwrap(), initial);
    assert_eq!(authority.frontier().unwrap(), before);

    let token = authority.claim(&signed, &signed.grant.binding).unwrap();
    assert_eq!(initial, token.claimed_revocation_head_sha256());
    assert_eq!(authority.revocation_head_sha256().unwrap(), initial);
    assert_ne!(authority.frontier().unwrap(), before);
    drop(token);

    let updated = FinalUseRevocations {
        authority_epoch: 9,
        revision: 2,
        revoked_grant_ids: BTreeSet::from(["different-grant".to_string()]),
    };
    authority.update_revocations(updated.clone()).unwrap();
    let after = authority.frontier().unwrap();
    let updated_digest = authority.revocation_head_sha256().unwrap();
    let mut expected = b"hepta.kernel.authority.revocation-head.v1\0".to_vec();
    expected.extend(serde_json::to_vec(&updated).unwrap());
    let expected_digest: [u8; 32] = Sha256::digest(expected).into();
    assert_eq!(updated_digest, expected_digest);
    assert_ne!(updated_digest, initial);
    assert_eq!(authority.frontier().unwrap(), after);
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

#[test]
fn readonly_head_digest_refuses_after_durable_owner_failure() {
    let (authority, signed, directory) = fixture().unwrap();
    authority.revocation_head_sha256().unwrap();
    std::fs::rename(
        directory.path().join("authority.claims"),
        directory.path().join("saved.claims"),
    )
    .unwrap();
    std::fs::create_dir(directory.path().join("authority.claims")).unwrap();
    assert_eq!(
        authority.claim(&signed, &signed.grant.binding).unwrap_err(),
        FinalUseError::Unavailable
    );
    assert_eq!(
        authority.revocation_head_sha256(),
        Err(FinalUseError::Unavailable)
    );
}

#[test]
fn classical_revocation_capacity_matches_the_durable_owner_limit() {
    let (authority, _signed, directory) = fixture().unwrap();
    let ceiling = MAX_REVOKED_GRANTS;
    let initial = authority.capacity().unwrap();
    assert_eq!(initial.max_claims, MAX_CLAIMS);
    assert_eq!(initial.max_revocations, ceiling);
    assert!(initial.max_revocations < initial.max_claims);

    let mut head = authority.revocation_head().unwrap();
    head.revision += 1;
    head.revoked_grant_ids = (0..ceiling - 1).map(|id| format!("revoked:{id}")).collect();
    authority.update_revocations(head.clone()).unwrap();
    let almost_full = authority.capacity().unwrap();
    assert_eq!(almost_full.remaining_revocations(), 1);
    assert!(!almost_full.rollover_required_with_reserve(/*reserve*/ 0));
    assert!(almost_full.rollover_required_with_reserve(/*reserve*/ 1));

    head.revision += 1;
    assert!(head.revoked_grant_ids.insert("revoked:last".into()));
    authority.update_revocations(head.clone()).unwrap();
    let full = authority.capacity().unwrap();
    assert_eq!(full.revoked_grants, ceiling);
    assert_eq!(full.remaining_revocations(), 0);
    assert!(full.rollover_required_with_reserve(/*reserve*/ 0));
    let frontier = authority.frontier().unwrap();
    let snapshot_path = directory.path().join("authority.json");
    let snapshot = std::fs::read(&snapshot_path).unwrap();

    let mut overflow = head.clone();
    overflow.revision += 1;
    assert!(overflow.revoked_grant_ids.insert("revoked:overflow".into()));
    assert_eq!(
        authority.update_revocations(overflow),
        Err(FinalUseError::StaleRevocationHead)
    );
    assert_eq!(authority.revocation_head().unwrap(), head);
    assert_eq!(authority.capacity().unwrap(), full);
    assert_eq!(authority.frontier().unwrap(), frontier);
    assert_eq!(std::fs::read(snapshot_path).unwrap(), snapshot);
}

#[test]
fn live_claim_journal_loss_denies_existing_tokens_at_every_final_entry() {
    #[derive(Clone, Copy, Debug)]
    enum Damage {
        Truncate,
        Replace,
        Remove,
    }
    #[derive(Clone, Copy, Debug)]
    enum Boundary {
        Token,
        Consumer,
        Effect,
        Dispatch,
        Async,
    }
    for damage in [Damage::Truncate, Damage::Replace, Damage::Remove] {
        for boundary in [
            Boundary::Token,
            Boundary::Consumer,
            Boundary::Effect,
            Boundary::Dispatch,
            Boundary::Async,
        ] {
            let (authority, signed, directory) = fixture().unwrap();
            let binding = signed.grant.binding.clone();
            let token = authority.claim(&signed, &binding).unwrap();
            let clone = authority.clone();
            let claims_path = directory.path().join("authority.claims");
            let claims = std::fs::read(&claims_path).unwrap();
            match damage {
                Damage::Truncate => std::fs::OpenOptions::new()
                    .write(true)
                    .open(&claims_path)
                    .unwrap()
                    .set_len(0)
                    .unwrap(),
                Damage::Replace => {
                    std::fs::rename(&claims_path, directory.path().join("moved.claims")).unwrap();
                    std::fs::write(&claims_path, &claims).unwrap();
                    std::fs::set_permissions(&claims_path, std::fs::Permissions::from_mode(0o600))
                        .unwrap();
                }
                Damage::Remove => std::fs::remove_file(&claims_path).unwrap(),
            }
            let entered = std::cell::Cell::new(false);
            let result = match boundary {
                Boundary::Token => token.enter(&binding).map(|_| entered.set(true)),
                Boundary::Consumer => {
                    authority.with_verified_use(token, &binding, || entered.set(true))
                }
                Boundary::Effect => {
                    authority.with_verified_effect(token, &binding, || entered.set(true))
                }
                Boundary::Dispatch => {
                    authority.with_dispatch_boundary(token, &binding, || entered.set(true))
                }
                Boundary::Async => {
                    let mut future =
                        Box::pin(authority.with_verified_use_async(token, &binding, || {
                            entered.set(true);
                            std::future::ready(())
                        }));
                    let mut context = Context::from_waker(Waker::noop());
                    match future.as_mut().poll(&mut context) {
                        Poll::Ready(result) => result,
                        Poll::Pending => panic!("refused effect must not reach its future"),
                    }
                }
            };
            assert_eq!(
                result,
                Err(FinalUseError::Unavailable),
                "{damage:?}/{boundary:?}"
            );
            assert!(!entered.get(), "{damage:?}/{boundary:?}");
            // The failure belongs to the shared owner, even if bytes return.
            std::fs::write(&claims_path, &claims).unwrap();
            std::fs::set_permissions(&claims_path, std::fs::Permissions::from_mode(0o600)).unwrap();
            assert_eq!(clone.revocation_head(), Err(FinalUseError::Unavailable));
            assert_eq!(
                clone.claim(&signed, &binding).unwrap_err(),
                FinalUseError::Unavailable
            );
        }
    }
}

#[test]
fn journal_loss_during_clock_callback_is_rechecked_before_dispatch() {
    #[derive(Debug)]
    struct JournalLossClock {
        now_unix_ms: u64,
        claims_path: std::path::PathBuf,
        armed: std::sync::atomic::AtomicBool,
    }
    impl AuthorityClock for JournalLossClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            if self.armed.swap(false, Ordering::AcqRel) {
                std::fs::OpenOptions::new()
                    .write(true)
                    .open(&self.claims_path)
                    .and_then(|file| file.set_len(0))
                    .map_err(|_| AuthorityTrustError::Unavailable)?;
            }
            Ok(self.now_unix_ms)
        }
    }
    let (mut authority, signed, directory) = fixture().unwrap();
    let clock = Arc::new(JournalLossClock {
        now_unix_ms: signed.grant.not_before_unix_ms + 1000,
        claims_path: directory.path().join("authority.claims"),
        armed: std::sync::atomic::AtomicBool::new(false),
    });
    Arc::get_mut(&mut authority.0).unwrap().clock = clock.clone();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    let claims = std::fs::read(&clock.claims_path).unwrap();
    clock.armed.store(true, Ordering::Release);
    let entered = std::cell::Cell::new(false);
    assert_eq!(
        authority.with_dispatch_boundary(token, &binding, || entered.set(true)),
        Err(FinalUseError::Unavailable)
    );
    assert!(!entered.get());
    std::fs::write(&clock.claims_path, claims).unwrap();
    assert_eq!(authority.revocation_head(), Err(FinalUseError::Unavailable));
}

#[test]
fn grant_expiring_between_time_samples_is_denied_at_final_entry() {
    #[derive(Debug)]
    struct ExpiringClock {
        now_unix_ms: std::sync::atomic::AtomicU64,
        expires_at_unix_ms: u64,
        expire_next: std::sync::atomic::AtomicBool,
    }
    impl AuthorityClock for ExpiringClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            let now = self.now_unix_ms.load(Ordering::Acquire);
            if self.expire_next.swap(false, Ordering::AcqRel) {
                self.now_unix_ms
                    .store(self.expires_at_unix_ms, Ordering::Release);
            }
            Ok(now)
        }
    }
    let (mut authority, signed, _directory) = fixture().unwrap();
    let clock = Arc::new(ExpiringClock {
        now_unix_ms: std::sync::atomic::AtomicU64::new(signed.grant.not_before_unix_ms + 1000),
        expires_at_unix_ms: signed.grant.expires_at_unix_ms,
        expire_next: std::sync::atomic::AtomicBool::new(false),
    });
    Arc::get_mut(&mut authority.0).unwrap().clock = clock.clone();
    let binding = signed.grant.binding.clone();
    let token = authority.claim(&signed, &binding).unwrap();
    clock.expire_next.store(true, Ordering::Release);
    let entered = std::cell::Cell::new(false);
    assert_eq!(
        authority.with_dispatch_boundary(token, &binding, || entered.set(true)),
        Err(FinalUseError::Expired)
    );
    assert!(!entered.get());
    assert_eq!(
        authority.claim(&signed, &binding).unwrap_err(),
        FinalUseError::Expired
    );
}

#[test]
fn unrelated_revocation_head_advance_denies_every_final_entry() {
    #[derive(Clone, Copy, Debug)]
    enum Boundary {
        Token,
        Consumer,
        Effect,
        Dispatch,
        Async,
    }
    for boundary in [
        Boundary::Token,
        Boundary::Consumer,
        Boundary::Effect,
        Boundary::Dispatch,
        Boundary::Async,
    ] {
        let (authority, signed, _directory) = fixture().unwrap();
        let binding = signed.grant.binding.clone();
        let token = authority.claim(&signed, &binding).unwrap();
        let mut advanced = authority.revocation_head().unwrap();
        advanced.revision += 1;
        authority.update_revocations(advanced).unwrap();
        let entered = std::cell::Cell::new(false);
        let result = match boundary {
            Boundary::Token => token.enter(&binding).map(|_| entered.set(true)),
            Boundary::Consumer => {
                authority.with_verified_use(token, &binding, || entered.set(true))
            }
            Boundary::Effect => {
                authority.with_verified_effect(token, &binding, || entered.set(true))
            }
            Boundary::Dispatch => {
                authority.with_dispatch_boundary(token, &binding, || entered.set(true))
            }
            Boundary::Async => {
                let mut future =
                    Box::pin(authority.with_verified_use_async(token, &binding, || {
                        entered.set(true);
                        std::future::ready(())
                    }));
                let mut context = Context::from_waker(Waker::noop());
                match future.as_mut().poll(&mut context) {
                    Poll::Ready(result) => result,
                    Poll::Pending => panic!("stale head must not enter its effect future"),
                }
            }
        };
        assert_eq!(
            result,
            Err(FinalUseError::StaleRevocationHead),
            "{boundary:?}"
        );
        assert!(!entered.get(), "{boundary:?}");
    }
}

#[test]
fn external_frontier_change_fences_existing_claim_and_shared_owner() {
    let (original, signed, directory) = fixture().unwrap();
    let head = original.revocation_head().unwrap();
    let initial_frontier = original.frontier().unwrap();
    drop(original);
    let frontier_store = Arc::new(MemoryFinalUseFrontier(Mutex::new(initial_frontier)));
    let issuer = SigningKey::from_bytes(&[47; 32]);
    let authority = FinalUseAuthority::open_state_dir_with_trust(
        directory.path(),
        signed.grant.signer_id.clone(),
        issuer.verifying_key().to_bytes(),
        head,
        Arc::new(FixedClock(signed.grant.not_before_unix_ms + 1)),
        frontier_store.clone(),
    )
    .unwrap();
    let binding = &signed.grant.binding;
    let token = authority.claim(&signed, binding).unwrap();
    let current = frontier_store.load(&signed.grant.signer_id).unwrap();
    // Restore a real earlier frontier while the original claim remains live.
    *frontier_store.0.lock().unwrap() = initial_frontier;
    let clone = authority.clone();
    let entered = std::cell::Cell::new(false);
    assert_eq!(
        authority.with_dispatch_boundary(token, binding, || entered.set(true)),
        Err(FinalUseError::AntiRollbackViolation)
    );
    assert!(!entered.get());
    // A detected independent frontier mismatch permanently fences all clones.
    *frontier_store.0.lock().unwrap() = current;
    assert_eq!(clone.revocation_head(), Err(FinalUseError::Unavailable));
    assert_eq!(
        clone.claim(&signed, binding).unwrap_err(),
        FinalUseError::Unavailable
    );
}

#[test]
fn either_clock_sample_must_leave_the_original_journal_live_at_every_entry() {
    #[derive(Debug)]
    struct CountedJournalClock {
        now_unix_ms: u64,
        claims_path: std::path::PathBuf,
        remaining: std::sync::atomic::AtomicUsize,
    }
    impl AuthorityClock for CountedJournalClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            if self
                .remaining
                .fetch_update(Ordering::AcqRel, Ordering::Acquire, |calls| {
                    calls.checked_sub(1)
                })
                == Ok(1)
            {
                std::fs::OpenOptions::new()
                    .write(true)
                    .open(&self.claims_path)
                    .and_then(|file| file.set_len(0))
                    .map_err(|_| AuthorityTrustError::Unavailable)?;
            }
            Ok(self.now_unix_ms)
        }
    }
    #[derive(Clone, Copy, Debug)]
    enum Boundary {
        Token,
        Consumer,
        Effect,
        Dispatch,
        Async,
    }
    for sample in [1, 2] {
        for boundary in [
            Boundary::Token,
            Boundary::Consumer,
            Boundary::Effect,
            Boundary::Dispatch,
            Boundary::Async,
        ] {
            let (mut authority, signed, directory) = fixture().unwrap();
            let clock = Arc::new(CountedJournalClock {
                now_unix_ms: signed.grant.not_before_unix_ms + 1000,
                claims_path: directory.path().join("authority.claims"),
                remaining: std::sync::atomic::AtomicUsize::new(0),
            });
            Arc::get_mut(&mut authority.0).unwrap().clock = clock.clone();
            let binding = signed.grant.binding.clone();
            let token = authority.claim(&signed, &binding).unwrap();
            let claims = std::fs::read(&clock.claims_path).unwrap();
            let clone = authority.clone();
            clock.remaining.store(sample, Ordering::Release);
            let entered = std::cell::Cell::new(false);
            let result = match boundary {
                Boundary::Token => token.enter(&binding).map(|_| entered.set(true)),
                Boundary::Consumer => {
                    authority.with_verified_use(token, &binding, || entered.set(true))
                }
                Boundary::Effect => {
                    authority.with_verified_effect(token, &binding, || entered.set(true))
                }
                Boundary::Dispatch => {
                    authority.with_dispatch_boundary(token, &binding, || entered.set(true))
                }
                Boundary::Async => {
                    let mut future =
                        Box::pin(authority.with_verified_use_async(token, &binding, || {
                            entered.set(true);
                            std::future::ready(())
                        }));
                    let mut context = Context::from_waker(Waker::noop());
                    match future.as_mut().poll(&mut context) {
                        Poll::Ready(result) => result,
                        Poll::Pending => {
                            panic!("changed journal must refuse before polling an effect")
                        }
                    }
                }
            };
            assert_eq!(
                result,
                Err(FinalUseError::Unavailable),
                "{boundary:?}, clock sample {sample}"
            );
            assert!(!entered.get());
            assert_eq!(clock.remaining.load(Ordering::Acquire), 0);
            std::fs::write(&clock.claims_path, claims).unwrap();
            assert_eq!(clone.revocation_head(), Err(FinalUseError::Unavailable));
            assert_eq!(
                clone.claim(&signed, &binding).unwrap_err(),
                FinalUseError::Unavailable
            );
        }
    }
}

#[path = "final_use_pq_tests.rs"]
mod pq;

fn second_batch_grant(
    original: &SignedFinalUseGrant,
    nonce: u8,
) -> Result<SignedFinalUseGrant, FinalUseError> {
    let issuer = SigningKey::from_bytes(&[47; 32]);
    let mut signed = original.clone();
    signed.grant.grant_id = format!("batch-{nonce}");
    signed.grant.nonce = [nonce; 32];
    signed.grant.binding.request_sha256 = [nonce; 32];
    signed.signature = issuer
        .sign(&signed.grant.signing_bytes()?)
        .to_bytes()
        .to_vec();
    Ok(signed)
}

#[test]
fn batch_claim_durably_commits_all_nonces_before_one_effect() {
    let (authority, original, dir) = fixture().unwrap();
    let first = second_batch_grant(&original, /*nonce*/ 70).unwrap();
    let second = second_batch_grant(&original, /*nonce*/ 71).unwrap();
    let entries = [
        (&first, &first.grant.binding),
        (&second, &second.grant.binding),
    ];
    let tokens = authority.claim_batch(&entries).unwrap();
    assert_eq!(tokens.len(), 2);
    assert_eq!(authority.capacity().unwrap().used_nonces, 2);
    assert_eq!(
        std::fs::read(dir.path().join("authority.claims"))
            .unwrap()
            .len(),
        80
    );
    let claims = tokens
        .into_iter()
        .zip(entries.iter())
        .map(|(token, (_, binding))| (token, (**binding).clone()))
        .collect();
    assert_eq!(authority.with_verified_effect_batch(claims, || 7), Ok(7));
    assert_eq!(
        authority.claim_batch(&entries).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    drop(authority);
    let reopened = reopen(dir.path()).unwrap();
    assert_eq!(
        reopened.claim(&first, &first.grant.binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    assert_eq!(
        reopened.claim(&second, &second.grant.binding).unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
}

#[test]
fn invalid_or_duplicate_batch_member_never_burns_valid_nonce() {
    let (authority, original, dir) = fixture().unwrap();
    let first = second_batch_grant(&original, /*nonce*/ 72).unwrap();
    let mut invalid = second_batch_grant(&original, /*nonce*/ 73).unwrap();
    invalid.signature[0] ^= 0x80;
    assert_eq!(
        authority
            .claim_batch(&[
                (&first, &first.grant.binding),
                (&invalid, &invalid.grant.binding),
            ])
            .unwrap_err(),
        FinalUseError::InvalidSignature
    );
    assert_eq!(authority.capacity().unwrap().used_nonces, 0);
    assert_eq!(
        std::fs::read(dir.path().join("authority.claims"))
            .unwrap()
            .len(),
        0
    );

    let mut duplicate = second_batch_grant(&original, /*nonce*/ 72).unwrap();
    duplicate.grant.grant_id = "different-id-same-nonce".into();
    duplicate.signature = SigningKey::from_bytes(&[47; 32])
        .sign(&duplicate.grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    assert_eq!(
        authority
            .claim_batch(&[
                (&first, &first.grant.binding),
                (&duplicate, &duplicate.grant.binding),
            ])
            .unwrap_err(),
        FinalUseError::AlreadyClaimed
    );
    assert_eq!(authority.capacity().unwrap().used_nonces, 0);
    assert!(authority.claim(&first, &first.grant.binding).is_ok());
}

#[test]
fn batch_limits_and_control_profile_refuse_before_consuming_nonces() {
    let (authority, signed, directory) = fixture().unwrap();
    assert_eq!(
        authority.claim_batch(&[]).unwrap_err(),
        FinalUseError::CapacityExceeded
    );
    let too_many = vec![(&signed, &signed.grant.binding); MAX_BATCH_CLAIMS + 1];
    assert_eq!(
        authority.claim_batch(&too_many).unwrap_err(),
        FinalUseError::CapacityExceeded
    );
    assert_eq!(authority.capacity().unwrap().used_nonces, 0);
    assert!(
        std::fs::read(directory.path().join("authority.claims"))
            .unwrap()
            .is_empty()
    );

    let issuer = SigningKey::from_bytes(&[47; 32]);
    let approver = SigningKey::from_bytes(&[48; 32]);
    let distributor = SigningKey::from_bytes(&[49; 32]);
    let role_key = |id: &str, key: &SigningKey| crate::FinalUseTrustKey {
        key_id: id.to_owned(),
        verifying_key: key.verifying_key().to_bytes(),
        not_before_authority_epoch: 9,
        not_after_authority_epoch: 9,
    };
    let profile = FinalUseControlProfileV1::new(
        "security-owner".to_owned(),
        vec![FinalUseIssuerTrustKey {
            key_id: "batch-issuer".to_owned(),
            verifying_key: issuer.verifying_key().to_bytes(),
            not_before_authority_epoch: 9,
            not_after_authority_epoch: 9,
        }],
        "batch-approver".to_owned(),
        vec![role_key("approver-key", &approver)],
        "batch-distributor".to_owned(),
        vec![role_key("distributor-key", &distributor)],
    )
    .unwrap();
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let frontier = Arc::new(MemoryFinalUseFrontier(Mutex::new(
        profile.initial_frontier(&head).unwrap(),
    )));
    let controlled_dir = tempfile::tempdir().unwrap();
    std::fs::set_permissions(
        controlled_dir.path(),
        std::fs::Permissions::from_mode(0o700),
    )
    .unwrap();
    let controlled = FinalUseAuthority::open_state_dir_with_control_profile(
        controlled_dir.path(),
        profile,
        head,
        Arc::new(FixedClock(signed.grant.not_before_unix_ms + 1000)),
        frontier,
    )
    .unwrap();
    assert_eq!(
        controlled
            .claim_batch(&[(&signed, &signed.grant.binding)])
            .unwrap_err(),
        FinalUseError::ControlRequired,
    );
    assert_eq!(controlled.capacity().unwrap().used_nonces, 0);
    assert!(
        std::fs::read(controlled_dir.path().join("authority.claims"))
            .unwrap()
            .is_empty()
    );
}

#[test]
fn batch_effect_refuses_bad_binding_or_foreign_owner_before_any_callback() {
    for foreign in [false, true] {
        let (authority, original, _directory) = fixture().unwrap();
        let (other, other_signed, _other_directory) = fixture().unwrap();
        let first = second_batch_grant(&original, /*nonce*/ 74).unwrap();
        let second = second_batch_grant(&original, /*nonce*/ 75).unwrap();
        let first_token = authority.claim(&first, &first.grant.binding).unwrap();
        let (second_token, binding) = if foreign {
            (
                other
                    .claim(&other_signed, &other_signed.grant.binding)
                    .unwrap(),
                other_signed.grant.binding.clone(),
            )
        } else {
            let token = authority.claim(&second, &second.grant.binding).unwrap();
            let mut binding = second.grant.binding.clone();
            binding.destination_id = "different-destination".to_owned();
            (token, binding)
        };
        let called = std::cell::Cell::new(/*value*/ false);
        assert_eq!(
            authority.with_verified_effect_batch(
                vec![
                    (first_token, first.grant.binding.clone()),
                    (second_token, binding)
                ],
                || called.set(/*val*/ true),
            ),
            Err(FinalUseError::BindingMismatch),
        );
        assert!(!called.get());
        assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
        assert_eq!(
            authority.claim(&first, &first.grant.binding).unwrap_err(),
            FinalUseError::AlreadyClaimed,
        );
    }
}

#[test]
fn batch_effect_holds_one_fence_and_releases_it_on_unwind() {
    let (authority, original, _directory) = fixture().unwrap();
    let first = second_batch_grant(&original, /*nonce*/ 76).unwrap();
    let second = second_batch_grant(&original, /*nonce*/ 77).unwrap();
    let tokens = authority
        .claim_batch(&[
            (&first, &first.grant.binding),
            (&second, &second.grant.binding),
        ])
        .unwrap();
    let claims = tokens
        .into_iter()
        .zip([first.grant.binding, second.grant.binding])
        .collect();
    let head = FinalUseRevocations {
        authority_epoch: 9,
        revision: 2,
        revoked_grant_ids: BTreeSet::new(),
    };
    let calls = std::cell::Cell::new(/*value*/ 0);
    let unwind = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        authority.with_verified_effect_batch(claims, || -> () {
            calls.set(calls.get() + 1);
            assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 1);
            assert_eq!(
                authority.update_revocations(head.clone()),
                Err(FinalUseError::DispatchInProgress)
            );
            panic!("test consumer unwind");
        })
    }));
    assert!(unwind.is_err());
    assert_eq!(calls.get(), 1);
    assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
    assert_eq!(authority.update_revocations(head), Ok(()));
}

#[test]
fn batch_expiry_after_append_or_during_last_entry_never_dispatches() {
    #[derive(Debug)]
    struct BatchClock {
        early: u64,
        late: u64,
        samples: AtomicUsize,
        advance_at: AtomicUsize,
    }
    impl AuthorityClock for BatchClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            let sample = self.samples.fetch_add(/*val*/ 1, Ordering::AcqRel);
            Ok(if sample >= self.advance_at.load(Ordering::Acquire) {
                self.late
            } else {
                self.early
            })
        }
    }
    for during_append in [true, false] {
        let (mut authority, original, directory) = fixture().unwrap();
        let first = second_batch_grant(&original, /*nonce*/ 78).unwrap();
        let mut second = second_batch_grant(&original, /*nonce*/ 79).unwrap();
        second.grant.expires_at_unix_ms += 30_000;
        second.signature = SigningKey::from_bytes(&[47; 32])
            .sign(&second.grant.signing_bytes().unwrap())
            .to_bytes()
            .to_vec();
        let clock = Arc::new(BatchClock {
            early: first.grant.not_before_unix_ms + 1000,
            late: first.grant.expires_at_unix_ms,
            samples: AtomicUsize::default(),
            advance_at: AtomicUsize::new(usize::MAX),
        });
        Arc::get_mut(&mut authority.0).unwrap().clock = clock.clone();
        let entries = [
            (&first, &first.grant.binding),
            (&second, &second.grant.binding),
        ];
        if during_append {
            clock.advance_at.store(/*val*/ 1, Ordering::Release);
            assert_eq!(
                authority.claim_batch(&entries).unwrap_err(),
                FinalUseError::Expired
            );
        } else {
            let tokens = authority.claim_batch(&entries).unwrap();
            clock.samples.store(/*val*/ 0, Ordering::Release);
            clock.advance_at.store(/*val*/ 2, Ordering::Release);
            let claims = tokens
                .into_iter()
                .zip([first.grant.binding.clone(), second.grant.binding.clone()])
                .collect();
            let called = std::cell::Cell::new(/*value*/ false);
            assert_eq!(
                authority.with_verified_effect_batch(claims, || called.set(/*val*/ true)),
                Err(FinalUseError::Expired),
            );
            assert!(!called.get());
            assert_eq!(clock.samples.load(Ordering::Acquire), 3);
            assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
        }
        assert_eq!(authority.capacity().unwrap().used_nonces, 2);
        assert_eq!(
            std::fs::read(directory.path().join("authority.claims"))
                .unwrap()
                .len(),
            80
        );
    }
}

#[test]
fn batch_effect_revalidates_the_journal_at_every_clock_callback() {
    #[derive(Debug)]
    struct BatchJournalClock {
        now: u64,
        path: std::path::PathBuf,
        remaining: AtomicUsize,
    }
    impl AuthorityClock for BatchJournalClock {
        fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
            if self
                .remaining
                .fetch_update(Ordering::AcqRel, Ordering::Acquire, |n| {
                    n.checked_sub(/*rhs*/ 1)
                })
                == Ok(1)
            {
                std::fs::OpenOptions::new()
                    .write(/*write*/ true)
                    .open(&self.path)
                    .and_then(|file| file.set_len(/*size*/ 0))
                    .map_err(|_| AuthorityTrustError::Unavailable)?;
            }
            Ok(self.now)
        }
    }
    for sample in [1, 2, 3] {
        let (mut authority, original, directory) = fixture().unwrap();
        let first = second_batch_grant(&original, /*nonce*/ 82).unwrap();
        let second = second_batch_grant(&original, /*nonce*/ 83).unwrap();
        let clock = Arc::new(BatchJournalClock {
            now: original.grant.not_before_unix_ms + 1000,
            path: directory.path().join("authority.claims"),
            remaining: AtomicUsize::default(),
        });
        Arc::get_mut(&mut authority.0).unwrap().clock = clock.clone();
        let tokens = authority
            .claim_batch(&[
                (&first, &first.grant.binding),
                (&second, &second.grant.binding),
            ])
            .unwrap();
        let bytes = std::fs::read(&clock.path).unwrap();
        let clone = authority.clone();
        clock.remaining.store(sample, Ordering::Release);
        let claims = tokens
            .into_iter()
            .zip([first.grant.binding.clone(), second.grant.binding.clone()])
            .collect();
        let called = std::cell::Cell::new(/*value*/ false);
        assert_eq!(
            authority.with_verified_effect_batch(claims, || called.set(/*val*/ true)),
            Err(FinalUseError::Unavailable),
        );
        assert!(!called.get());
        assert_eq!(authority.0.active_dispatches.load(Ordering::Acquire), 0);
        assert_eq!(clock.remaining.load(Ordering::Acquire), 0);
        std::fs::write(&clock.path, bytes).unwrap();
        assert_eq!(clone.revocation_head(), Err(FinalUseError::Unavailable));
    }
}

#[test]
fn batch_claim_uses_one_frontier_transition_and_fences_uncertain_append() {
    #[derive(Debug)]
    struct BatchFrontier {
        inner: MemoryFinalUseFrontier,
        calls: AtomicUsize,
        fail_after_cas: bool,
        directory: std::path::PathBuf,
    }
    impl AuthorityFrontierStore<FinalUseFrontier> for BatchFrontier {
        fn load(&self, owner_id: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
            self.inner.load(owner_id)
        }
        fn compare_and_set(
            &self,
            owner_id: &str,
            expected: &FinalUseFrontier,
            next: &FinalUseFrontier,
        ) -> Result<(), AuthorityTrustError> {
            self.inner.compare_and_set(owner_id, expected, next)?;
            self.calls.fetch_add(/*val*/ 1, Ordering::AcqRel);
            if self.fail_after_cas {
                std::fs::rename(
                    self.directory.join("authority.claims"),
                    self.directory.join("saved.claims"),
                )
                .and_then(|()| std::fs::create_dir(self.directory.join("authority.claims")))
                .map_err(|_| AuthorityTrustError::Unavailable)?;
            }
            Ok(())
        }
    }
    for fail_after_cas in [false, true] {
        let (mut authority, original, directory) = fixture().unwrap();
        let first = second_batch_grant(&original, /*nonce*/ 80).unwrap();
        let second = second_batch_grant(&original, /*nonce*/ 81).unwrap();
        let head = authority.revocation_head().unwrap();
        let initial = FinalUseFrontier::for_initial_head(&head).unwrap();
        let frontier = Arc::new(BatchFrontier {
            inner: MemoryFinalUseFrontier(Mutex::new(initial)),
            calls: AtomicUsize::default(),
            fail_after_cas,
            directory: directory.path().to_path_buf(),
        });
        Arc::get_mut(&mut authority.0).unwrap().frontier_store = Some(frontier.clone());
        let result = authority.claim_batch(&[
            (&first, &first.grant.binding),
            (&second, &second.grant.binding),
        ]);
        assert_eq!(frontier.calls.load(Ordering::Acquire), 1);
        assert_ne!(
            frontier.load(/*owner_id*/ "security-owner").unwrap(),
            initial
        );
        if fail_after_cas {
            assert_eq!(result.unwrap_err(), FinalUseError::Unavailable);
            assert_eq!(
                authority.capacity().unwrap_err(),
                FinalUseError::Unavailable
            );
            std::fs::remove_dir(directory.path().join("authority.claims")).unwrap();
            std::fs::rename(
                directory.path().join("saved.claims"),
                directory.path().join("authority.claims"),
            )
            .unwrap();
            drop(authority);
            assert_eq!(
                FinalUseAuthority::open_state_dir_with_trust(
                    directory.path(),
                    "security-owner".to_owned(),
                    SigningKey::from_bytes(&[47; 32]).verifying_key().to_bytes(),
                    head,
                    Arc::new(FixedClock(original.grant.not_before_unix_ms + 1000)),
                    frontier,
                )
                .unwrap_err(),
                FinalUseError::AntiRollbackViolation,
            );
        } else {
            assert_eq!(result.unwrap().len(), 2);
            assert_eq!(authority.capacity().unwrap().used_nonces, 2);
            assert_eq!(
                std::fs::read(directory.path().join("authority.claims"))
                    .unwrap()
                    .len(),
                80
            );
        }
    }
}

#[path = "final_use_nonce_tests.rs"]
mod nonce_tests;

#[path = "final_use_owned_effect_tests.rs"]
mod owned_effect_tests;
