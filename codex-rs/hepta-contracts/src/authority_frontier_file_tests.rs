use super::*;
use crate::AuthorityClock;
use crate::authority_lease::AuthorityLease;
use crate::authority_lease::AuthorityLeaseBinding;
use crate::authority_lease::AuthorityLeaseError;
use crate::authority_lease::AuthorityLeaseFrontier;
use crate::authority_lease::AuthorityLeaseRegistry;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::Barrier;

type TestResult = Result<(), Box<dyn std::error::Error + Send + Sync>>;
type FrontierStore = FileAuthorityFrontierStoreV1<AuthorityLeaseFrontier>;
const OWNER: &str = "single-operator-authority";

fn private_directory() -> std::io::Result<tempfile::TempDir> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    Ok(directory)
}

fn sample(revision: u64) -> AuthorityLeaseFrontier {
    AuthorityLeaseFrontier {
        authority_epoch: 1,
        store_revision: revision,
        state_sha256: [revision as u8; 32],
    }
}

#[test]
fn private_frontier_cas_is_exclusive_durable_and_owner_bound() -> TestResult {
    let directory = private_directory()?;
    let store = FrontierStore::create(
        File::open(directory.path())?,
        OWNER.into(),
        sample(/*revision*/ 1),
    )?;
    assert_eq!(store.load(OWNER)?, sample(/*revision*/ 1));
    assert_eq!(store.load("another-owner"), Err(E::Invalid));
    assert!(matches!(
        FrontierStore::open(File::open(directory.path())?, OWNER.into()),
        Err(E::Conflict)
    ));
    assert!(matches!(
        FrontierStore::create(
            File::open(directory.path())?,
            OWNER.into(),
            sample(/*revision*/ 1)
        ),
        Err(E::Conflict)
    ));
    store.compare_and_set(OWNER, &sample(/*revision*/ 1), &sample(/*revision*/ 2))?;
    assert_eq!(
        store.compare_and_set(OWNER, &sample(/*revision*/ 1), &sample(/*revision*/ 3)),
        Err(E::Conflict)
    );
    store.compare_and_set(OWNER, &sample(/*revision*/ 2), &sample(/*revision*/ 2))?;
    drop(store);
    assert!(FrontierStore::open(File::open(directory.path())?, "another-owner".into()).is_err());
    let reopened = FrontierStore::open(File::open(directory.path())?, OWNER.into())?;
    assert_eq!(reopened.load(OWNER)?, sample(/*revision*/ 2));
    assert_eq!(
        std::fs::metadata(directory.path().join(NAME))?
            .permissions()
            .mode()
            & 0o777,
        0o600
    );
    Ok(())
}

#[test]
fn concurrent_cas_has_one_winner_without_lost_updates() -> TestResult {
    let directory = private_directory()?;
    let store = Arc::new(FrontierStore::create(
        File::open(directory.path())?,
        OWNER.into(),
        sample(/*revision*/ 1),
    )?);
    let barrier = Arc::new(Barrier::new(3));
    let mut handles = Vec::new();
    for revision in [2, 3] {
        let owner = Arc::clone(&store);
        let start = Arc::clone(&barrier);
        handles.push(std::thread::spawn(move || {
            start.wait();
            owner.compare_and_set(OWNER, &sample(/*revision*/ 1), &sample(revision))
        }));
    }
    barrier.wait();
    let results: Vec<_> = handles
        .into_iter()
        .map(|handle| handle.join().expect("CAS thread"))
        .collect();
    assert_eq!(results.iter().filter(|result| result.is_ok()).count(), 1);
    assert_eq!(
        results
            .iter()
            .filter(|result| **result == Err(E::Conflict))
            .count(),
        1
    );
    let value = store.load(OWNER)?;
    assert!(value == sample(/*revision*/ 2) || value == sample(/*revision*/ 3));
    Ok(())
}

#[test]
fn damage_poisons_live_owner_and_incomplete_reopen_never_repairs() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().join(NAME);
    let store = FrontierStore::create(
        File::open(directory.path())?,
        OWNER.into(),
        sample(/*revision*/ 1),
    )?;
    let original = std::fs::read(&path)?;
    let mut damaged = original.clone();
    damaged[MAGIC.len() + 4 + 10] ^= 1;
    std::fs::write(&path, &damaged)?;
    assert!(store.load(OWNER).is_err());
    std::fs::write(&path, &original)?;
    assert_eq!(store.load(OWNER), Err(E::Unavailable));
    drop(store);
    let reopened = FrontierStore::open(File::open(directory.path())?, OWNER.into())?;
    assert_eq!(reopened.load(OWNER)?, sample(/*revision*/ 1));
    drop(reopened);
    std::fs::write(&path, &original[..original.len() - 1])?;
    assert!(FrontierStore::open(File::open(directory.path())?, OWNER.into()).is_err());
    assert_eq!(std::fs::read(&path)?, original[..original.len() - 1]);
    Ok(())
}

#[test]
fn replaced_linked_or_exposed_storage_cannot_acknowledge_cas() -> TestResult {
    enum Fault {
        Replace,
        Hardlink,
        Permissions,
    }
    for failure in [Fault::Replace, Fault::Hardlink, Fault::Permissions] {
        let directory = private_directory()?;
        let path = directory.path().join(NAME);
        let store = FrontierStore::create(
            File::open(directory.path())?,
            OWNER.into(),
            sample(/*revision*/ 1),
        )?;
        match failure {
            Fault::Replace => {
                std::fs::rename(&path, directory.path().join("original"))?;
                let mut replacement = std::fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&path)?;
                replacement.write_all(&std::fs::read(directory.path().join("original"))?)?;
                replacement.set_permissions(std::fs::Permissions::from_mode(0o600))?;
            }
            Fault::Hardlink => std::fs::hard_link(&path, directory.path().join("alias"))?,
            Fault::Permissions => {
                std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o644))?
            }
        }
        assert!(
            store
                .compare_and_set(OWNER, &sample(/*revision*/ 1), &sample(/*revision*/ 2))
                .is_err()
        );
        assert_eq!(store.load(OWNER), Err(E::Unavailable));
    }
    Ok(())
}

#[test]
fn absent_and_oversized_inputs_do_not_silently_initialize() -> TestResult {
    let directory = private_directory()?;
    assert!(FrontierStore::open(File::open(directory.path())?, OWNER.into()).is_err());
    assert!(!directory.path().join(NAME).exists());
    assert!(
        FileAuthorityFrontierStoreV1::create(
            File::open(directory.path())?,
            OWNER.into(),
            "x".repeat(MAX_FRAME * 2),
        )
        .is_err()
    );
    assert!(!directory.path().join(NAME).exists());
    Ok(())
}

struct TestClock;
impl AuthorityClock for TestClock {
    fn now_unix_ms(&self) -> Result<u64, E> {
        Ok(2_000)
    }
}

#[test]
fn real_lease_owner_rejects_local_snapshot_rollback_against_external_frontier() -> TestResult {
    let local = private_directory()?;
    let custody = private_directory()?;
    let initial = AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?;
    let external = Arc::new(FrontierStore::create(
        File::open(custody.path())?,
        OWNER.into(),
        initial,
    )?);
    let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(
        local.path(),
        OWNER.into(),
        Arc::new(TestClock),
        external.clone(),
    )?;
    let original = std::fs::read(local.path().join("authority-leases.json"))?;
    let binding = AuthorityLeaseBinding {
        principal_id: "agent-one".into(),
        operation_class: "model.update".into(),
        destination_id: "cell:router".into(),
        scope_sha256: [2; 32],
        payload_sha256: [3; 32],
    };
    registry.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "lease-one".into(),
            authority_epoch: 1,
            revision: 1,
            binding,
            issued_at_unix_ms: 1_000,
            expires_at_unix_ms: 30_000,
        },
        /*expected_revision*/ 0,
    )?;
    assert_eq!(external.load(OWNER)?, registry.frontier()?);
    assert!(external.load(OWNER)? != initial);
    drop(registry);
    std::fs::write(local.path().join("authority-leases.json"), original)?;
    assert!(matches!(
        AuthorityLeaseRegistry::open_state_dir_with_trust(
            local.path(),
            OWNER.into(),
            Arc::new(TestClock),
            external,
        ),
        Err(AuthorityLeaseError::AntiRollbackViolation)
    ));
    Ok(())
}

#[test]
fn frontier_custody_is_an_explicit_external_assumption() -> TestResult {
    let directory = private_directory()?;
    let path = directory.path().join(NAME);
    let store = FrontierStore::create(
        File::open(directory.path())?,
        OWNER.into(),
        sample(/*revision*/ 1),
    )?;
    let old_external = std::fs::read(&path)?;
    store.compare_and_set(OWNER, &sample(/*revision*/ 1), &sample(/*revision*/ 2))?;
    drop(store);
    // Deliberately violate external custody. A checksum cannot authenticate
    // freshness if its own complete trusted history is rolled back as well.
    std::fs::write(&path, old_external)?;
    let reopened = FrontierStore::open(File::open(directory.path())?, OWNER.into())?;
    assert_eq!(reopened.load(OWNER)?, sample(/*revision*/ 1));
    Ok(())
}
