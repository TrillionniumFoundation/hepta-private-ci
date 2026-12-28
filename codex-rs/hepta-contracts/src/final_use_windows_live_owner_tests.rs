//! Native shared-owner refusal controls. These require the same Windows
//! namespace prerequisites as their original parent tests; no fake owner is used.

use super::*;
use crate::windows_private_owner::OwnerLock;
use crate::windows_private_owner::PrivateFileAccess;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::sync::atomic::AtomicBool;

struct SharedOwnerFixture {
    fixture: Fixture,
    probe: Option<Arc<OwnerLock>>,
}

impl SharedOwnerFixture {
    fn new() -> Result<(Self, PrivateStoreDirectory)> {
        let (fixture, input) = Fixture::new()?;
        let PrivateStoreDirectory::Fresh(mut directory) = input else {
            return Err(io::Error::other("expected original fresh fixture").into());
        };
        let probe = Arc::new(directory.lock_owner("effect-probe.lock")?);
        Ok((
            Self {
                fixture,
                probe: Some(probe),
            },
            PrivateStoreDirectory::Fresh(directory),
        ))
    }

    fn probe(&self) -> &Arc<OwnerLock> {
        self.probe.as_ref().expect("retained native probe lock")
    }
}

impl Drop for SharedOwnerFixture {
    fn drop(&mut self) {
        drop(self.probe.take());
        let _ = fs::remove_file(self.fixture.path("effect-probe.lock"));
    }
}

fn refuse_shared_owner(owner: &OwnerLock) -> std::result::Result<(), AuthorityTrustError> {
    // The actual native open fails under the same held namespace. Its current
    // OwnerLock contract permanently refuses that shared directory context.
    if owner
        .open_existing_file(
            "missing-refusal-probe",
            /*maximum*/ 1024,
            PrivateFileAccess::Read,
        )
        .is_ok()
        || owner.revalidate_shared().is_ok()
    {
        return Err(AuthorityTrustError::Unavailable);
    }
    Ok(())
}

fn signed_grant(nonce: [u8; 32]) -> Result<SignedFinalUseGrant> {
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "security-owner".into(),
        authority_epoch: 9,
        grant_id: "held-owner-entry".into(),
        nonce,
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
    let signature = SigningKey::from_bytes(&[47; 32])
        .sign(&grant.signing_bytes()?)
        .to_bytes()
        .to_vec();
    Ok(SignedFinalUseGrant { grant, signature })
}

#[test]
fn native_explicit_owner_refusal_after_claim_denies_effect_and_all_clones() -> Result {
    let (fixture, input) = SharedOwnerFixture::new()?;
    let frontier = Arc::new(Frontier(Mutex::new(FinalUseFrontier::for_initial_head(
        &head(),
    )?)));
    let owner = open(input, frontier)?;
    let clone = owner.clone();
    let signed = signed_grant(/*nonce*/ [51; 32])?;
    let token = owner.claim(&signed, &signed.grant.binding)?;
    let claims = fs::read(fixture.fixture.path("authority.claims"))?;
    assert_eq!(claims.len(), 40);
    refuse_shared_owner(fixture.probe())?;

    let entered = Cell::new(/*value*/ false);
    assert_eq!(
        owner.with_verified_use(token, &signed.grant.binding, || entered
            .set(/*val*/ true)),
        Err(FinalUseError::Unavailable),
    );
    assert!(!entered.get());
    assert_eq!(fs::read(fixture.fixture.path("authority.claims"))?, claims,);
    assert_eq!(
        clone.current_external_frontier(),
        Err(FinalUseError::Unavailable),
    );
    Ok(())
}

struct RefusingClock {
    probe: Arc<OwnerLock>,
    armed: AtomicBool,
}

impl AuthorityClock for RefusingClock {
    fn now_unix_ms(&self) -> std::result::Result<u64, AuthorityTrustError> {
        if self.armed.swap(/*val*/ false, Ordering::SeqCst) {
            refuse_shared_owner(&self.probe)?;
        }
        SystemAuthorityClock.now_unix_ms()
    }
}

#[test]
fn native_explicit_owner_rechecks_refusal_from_entry_clock_callback() -> Result {
    let (fixture, input) = SharedOwnerFixture::new()?;
    let frontier = Arc::new(Frontier(Mutex::new(FinalUseFrontier::for_initial_head(
        &head(),
    )?)));
    let clock = Arc::new(RefusingClock {
        probe: Arc::clone(fixture.probe()),
        armed: AtomicBool::new(/*v*/ false),
    });
    let owner = FinalUseAuthority::open_windows_private_with_trust(
        input,
        "security-owner".into(),
        SigningKey::from_bytes(&[47; 32]).verifying_key().to_bytes(),
        head(),
        clock.clone(),
        frontier,
    )?;
    let signed = signed_grant(/*nonce*/ [52; 32])?;
    let token = owner.claim(&signed, &signed.grant.binding)?;
    let claims = fs::read(fixture.fixture.path("authority.claims"))?;
    clock.armed.store(/*val*/ true, Ordering::SeqCst);

    let entered = Cell::new(/*value*/ false);
    assert_eq!(
        owner.with_verified_use(token, &signed.grant.binding, || entered
            .set(/*val*/ true)),
        Err(FinalUseError::Unavailable),
    );
    assert!(!clock.armed.load(Ordering::SeqCst));
    assert!(!entered.get());
    assert_eq!(fs::read(fixture.fixture.path("authority.claims"))?, claims,);
    assert_eq!(
        owner.current_external_frontier(),
        Err(FinalUseError::Unavailable),
    );
    Ok(())
}
