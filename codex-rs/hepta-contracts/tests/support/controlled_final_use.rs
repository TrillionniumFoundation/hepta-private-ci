//! Deterministic test-only role keys, clock, and external-CAS fault injection.
//! The durable authority/nonce journal is the real repository implementation.

use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

pub const NOW: u64 = 10_000;
pub const OWNER: &str = "controlled-issuer";
pub const APPROVER: &str = "controlled-approver";
pub const DISTRIBUTOR: &str = "controlled-distributor";
pub const EPOCH: u64 = 7;

/// Match the durable owner's real Unix directory contract regardless of the
/// runner's umask; never relax the product check to accommodate a fixture.
pub fn private_tempdir() -> tempfile::TempDir {
    let directory = tempfile::tempdir()
        .unwrap_or_else(|error| panic!("failed to create the fixture directory: {error:?}"));
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))
        .unwrap_or_else(|error| panic!("failed to set fixture directory permissions: {error:?}"));
    directory
}

#[derive(Default)]
pub struct Clock {
    value: AtomicU64,
    pub unavailable: AtomicBool,
}

impl Clock {
    pub fn set(&self, value: u64) {
        self.value.store(value, Ordering::SeqCst);
    }
}

impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        if self.unavailable.load(Ordering::SeqCst) {
            return Err(AuthorityTrustError::Unavailable);
        }
        Ok(self.value.load(Ordering::SeqCst))
    }
}

pub struct Frontier {
    pub value: Mutex<FinalUseFrontier>,
    pub commits: AtomicUsize,
    pub advance_clock_after_cas: AtomicU64,
    pub fail_after_cas: AtomicBool,
    clock: Arc<Clock>,
}

impl Frontier {
    pub fn new(value: FinalUseFrontier, clock: Arc<Clock>) -> Self {
        Self {
            value: Mutex::new(value),
            commits: AtomicUsize::new(0),
            advance_clock_after_cas: AtomicU64::new(0),
            fail_after_cas: AtomicBool::new(false),
            clock,
        }
    }
}

impl AuthorityFrontierStore<FinalUseFrontier> for Frontier {
    fn load(&self, owner: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        if owner != OWNER {
            return Err(AuthorityTrustError::Invalid);
        }
        self.value
            .lock()
            .map(|value| *value)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }

    fn compare_and_set(
        &self,
        owner: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        if owner != OWNER {
            return Err(AuthorityTrustError::Invalid);
        }
        let mut value = self
            .value
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if &*value != expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *value = *next;
        self.commits.fetch_add(1, Ordering::SeqCst);
        let advanced = self.advance_clock_after_cas.swap(0, Ordering::SeqCst);
        if advanced != 0 {
            self.clock.set(advanced);
        }
        if self.fail_after_cas.swap(false, Ordering::SeqCst) {
            return Err(AuthorityTrustError::Unavailable);
        }
        Ok(())
    }
}

pub struct Keys {
    pub issuer: SigningKey,
    pub approver: SigningKey,
    pub distributor: SigningKey,
}

impl Default for Keys {
    fn default() -> Self {
        Self {
            issuer: SigningKey::from_bytes(&[61; 32]),
            approver: SigningKey::from_bytes(&[71; 32]),
            distributor: SigningKey::from_bytes(&[81; 32]),
        }
    }
}

impl Keys {
    pub fn issuer_keys(&self) -> Vec<FinalUseIssuerTrustKey> {
        vec![FinalUseIssuerTrustKey {
            key_id: "issuer-key".into(),
            verifying_key: self.issuer.verifying_key().to_bytes(),
            not_before_authority_epoch: EPOCH,
            not_after_authority_epoch: EPOCH + 1,
        }]
    }

    pub fn control_key(key: &SigningKey, id: &str) -> FinalUseTrustKey {
        FinalUseTrustKey {
            key_id: id.into(),
            verifying_key: key.verifying_key().to_bytes(),
            not_before_authority_epoch: EPOCH,
            not_after_authority_epoch: EPOCH + 1,
        }
    }

    pub fn profile(&self) -> FinalUseControlProfileV1 {
        FinalUseControlProfileV1::new(
            OWNER.into(),
            self.issuer_keys(),
            APPROVER.into(),
            vec![Self::control_key(&self.approver, "approval-key")],
            DISTRIBUTOR.into(),
            vec![Self::control_key(&self.distributor, "feed-key")],
        )
        .unwrap_or_else(|error| panic!("failed to construct fixture authority profile: {error:?}"))
    }

    pub fn sign_grant(&self, grant: FinalUseGrant) -> SignedFinalUseGrant {
        let signature = self
            .issuer
            .sign(
                &grant
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("failed to encode fixture grant: {error:?}")),
            )
            .to_bytes()
            .to_vec();
        SignedFinalUseGrant { grant, signature }
    }

    pub fn approve(&self, grant: &SignedFinalUseGrant) -> SignedFinalUseApproval {
        let approval = FinalUseApproval::for_grant(APPROVER.into(), &grant.grant)
            .unwrap_or_else(|error| panic!("failed to construct fixture approval: {error:?}"));
        let signature = self
            .approver
            .sign(
                &approval
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("failed to encode fixture approval: {error:?}")),
            )
            .to_bytes()
            .to_vec();
        SignedFinalUseApproval {
            approval,
            signature,
        }
    }

    pub fn feed(&self, head: FinalUseRevocations, expires: u64) -> SignedFinalUseRevocationUpdate {
        let update = FinalUseRevocationUpdate::new(DISTRIBUTOR.into(), head, NOW - 1_000, expires);
        let signature =
            self.distributor
                .sign(&update.signing_bytes().unwrap_or_else(|error| {
                    panic!("failed to encode fixture revocations: {error:?}")
                }))
                .to_bytes()
                .to_vec();
        SignedFinalUseRevocationUpdate { update, signature }
    }

    pub fn envelope(&self, nonce: u8) -> FinalUseControlEnvelopeV1 {
        let grant = self.sign_grant(FinalUseGrant {
            schema_version: 1,
            signer_id: OWNER.into(),
            authority_epoch: EPOCH,
            grant_id: format!("control-grant-{nonce}"),
            nonce: [nonce; 32],
            binding: FinalUseBinding {
                subject_id: "cell-subject".into(),
                destination_id: "neuron.microbatch.worker.v1".into(),
                request_sha256: [nonce; 32],
                scope_sha256: [2; 32],
                payload_sha256: [3; 32],
            },
            not_before_unix_ms: NOW - 1_000,
            expires_at_unix_ms: NOW + 90_000,
        });
        let approval = self.approve(&grant);
        FinalUseControlEnvelopeV1 {
            schema_version: 1,
            grant,
            approval,
            revocation_feed: self.feed(head(), NOW + 30_000),
        }
    }
}

pub fn head() -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: EPOCH,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    }
}

pub struct Fixture {
    pub authority: FinalUseAuthority,
    pub directory: tempfile::TempDir,
    pub keys: Keys,
    pub clock: Arc<Clock>,
    pub frontier: Arc<Frontier>,
    pub profile: FinalUseControlProfileV1,
}

impl Fixture {
    pub fn new() -> Self {
        Self::with_profile(Keys::default().profile())
    }

    pub fn with_profile(profile: FinalUseControlProfileV1) -> Self {
        let directory = private_tempdir();
        let clock = Arc::new(Clock::default());
        clock.set(NOW);
        let frontier = Arc::new(Frontier::new(
            profile.initial_frontier(&head()).unwrap_or_else(|error| {
                panic!("failed to construct initial fixture frontier: {error:?}")
            }),
            clock.clone(),
        ));
        let authority = FinalUseAuthority::open_state_dir_with_control_profile(
            directory.path(),
            profile.clone(),
            head(),
            clock.clone(),
            frontier.clone(),
        )
        .unwrap_or_else(|error| panic!("failed to open fixture authority: {error:?}"));
        Self {
            authority,
            directory,
            keys: Keys::default(),
            clock,
            frontier,
            profile,
        }
    }

    pub fn assert_unclaimed(&self) {
        assert_eq!(
            self.authority
                .capacity()
                .unwrap_or_else(|error| panic!("failed to read fixture capacity: {error:?}"))
                .used_nonces,
            0
        );
        assert_eq!(self.frontier.commits.load(Ordering::SeqCst), 0);
        assert_eq!(
            std::fs::read(self.directory.path().join("authority.claims"))
                .unwrap_or_else(|error| panic!("failed to read fixture claim journal: {error:?}")),
            Vec::<u8>::new()
        );
    }
}
