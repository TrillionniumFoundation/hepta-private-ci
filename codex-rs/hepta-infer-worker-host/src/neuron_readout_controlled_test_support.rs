//! Controlled role keys and fault clock for the real C1 reconstruction fixture.
//! No key or runtime/RSS/calibration fixture here is a deployed host authority.

use std::os::unix::fs::DirBuilderExt;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::FinalUseApproval;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseControlEnvelopeV1;
use codex_hepta_contracts::FinalUseControlProfileV1;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseIssuerTrustKey;
use codex_hepta_contracts::FinalUseRevocationUpdate;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::FinalUseTrustKey;
use codex_hepta_contracts::SignedFinalUseApproval;
use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::support::Fixture;

const ISSUER: &str = "fixture-reconstruction-issuer";
const APPROVER: &str = "fixture-reconstruction-approver";
const DISTRIBUTOR: &str = "fixture-reconstruction-distributor";

pub(super) enum Clock {
    Fixed(AtomicU64),
    System(codex_hepta_contracts::SystemAuthorityClock),
}

impl Clock {
    pub(super) fn set(&self, now: u64) {
        let Self::Fixed(value) = self else {
            panic!("a real host clock is immutable");
        };
        value.store(now, Ordering::SeqCst);
    }
}

impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        match self {
            Self::Fixed(value) => Ok(value.load(Ordering::SeqCst)),
            Self::System(clock) => clock.now_unix_ms(),
        }
    }
}

pub(super) struct Frontier {
    actual: FileAuthorityFrontierStoreV1<FinalUseFrontier>,
    clock: Arc<Clock>,
    pub(super) expire_after_cas: AtomicU64,
}

impl AuthorityFrontierStore<FinalUseFrontier> for Frontier {
    fn load(&self, owner: &str) -> Result<FinalUseFrontier, AuthorityTrustError> {
        self.actual.load(owner)
    }

    fn compare_and_set(
        &self,
        owner: &str,
        expected: &FinalUseFrontier,
        next: &FinalUseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        self.actual.compare_and_set(owner, expected, next)?;
        let expire = self.expire_after_cas.swap(0, Ordering::SeqCst);
        if expire != 0 {
            self.clock.set(expire);
        }
        Ok(())
    }
}

pub(super) struct ControlledFixture {
    pub(super) base: Fixture,
    pub(super) clock: Arc<Clock>,
    pub(super) frontier: Arc<Frontier>,
    approver: SigningKey,
    distributor: SigningKey,
    root: tempfile::TempDir,
    profile: FinalUseControlProfileV1,
    initial_head: FinalUseRevocations,
}

impl ControlledFixture {
    pub(super) fn new() -> Self {
        Self::with_clock(|now| Clock::Fixed(AtomicU64::new(now)))
    }

    pub(super) fn with_system_clock() -> Self {
        Self::with_clock(|_| Clock::System(codex_hepta_contracts::SystemAuthorityClock))
    }

    fn with_clock(create_clock: impl FnOnce(u64) -> Clock) -> Self {
        let mut base = Fixture::new();
        let root = tempfile::tempdir().expect("controlled owner roots");
        let external = root.path().join("external");
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(&external)
            .expect("separate private external frontier root");
        let approver = SigningKey::from_bytes(&[74; 32]);
        let distributor = SigningKey::from_bytes(&[75; 32]);
        let key = |key: &SigningKey, id: &str| FinalUseTrustKey {
            key_id: id.into(),
            verifying_key: key.verifying_key().to_bytes(),
            not_before_authority_epoch: 1,
            not_after_authority_epoch: 2,
        };
        let profile = FinalUseControlProfileV1::new(
            ISSUER.into(),
            vec![FinalUseIssuerTrustKey {
                key_id: "issuer-key".into(),
                verifying_key: base.signing.verifying_key().to_bytes(),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: 2,
            }],
            APPROVER.into(),
            vec![key(&approver, "approval-key")],
            DISTRIBUTOR.into(),
            vec![key(&distributor, "feed-key")],
        )
        .expect("three distinct pinned roles");
        let head = base.authority.revocation_head().expect("initial head");
        let clock = Arc::new(create_clock(base.now));
        let frontier = Arc::new(Frontier {
            actual: FileAuthorityFrontierStoreV1::create(
                std::fs::File::open(external).expect("external directory"),
                ISSUER.into(),
                profile
                    .initial_frontier(&head)
                    .expect("profile-bound floor"),
            )
            .expect("real file CAS owner"),
            clock: clock.clone(),
            expire_after_cas: AtomicU64::new(0),
        });
        base.authority = FinalUseAuthority::open_state_dir_with_control_profile(
            &root.path().join("authority"),
            profile.clone(),
            head.clone(),
            clock.clone(),
            frontier.clone(),
        )
        .expect("original durable controlled owner");
        Self {
            base,
            clock,
            frontier,
            approver,
            distributor,
            root,
            profile,
            initial_head: head,
        }
    }

    /// Drop both original owners, reopen the external frontier and the retained
    /// claims file separately, then reopen the worker metrics through Fixture.
    pub(super) fn into_cold(mut self) -> Self {
        let retained = self.base.authority.frontier().unwrap();
        drop(self.base.authority);
        drop(self.frontier);
        let actual = FileAuthorityFrontierStoreV1::open(
            std::fs::File::open(self.root.path().join("external")).unwrap(),
            ISSUER.into(),
        )
        .unwrap();
        assert_eq!(actual.load(ISSUER).unwrap(), retained);
        self.frontier = Arc::new(Frontier {
            actual,
            clock: self.clock.clone(),
            expire_after_cas: AtomicU64::new(0),
        });
        self.base.authority = FinalUseAuthority::open_state_dir_with_control_profile(
            &self.root.path().join("authority"),
            self.profile.clone(),
            self.initial_head.clone(),
            self.clock.clone(),
            self.frontier.clone(),
        )
        .unwrap();
        assert_eq!(self.base.authority.frontier().unwrap(), retained);
        self
    }

    pub(super) fn feed(
        &self,
        head: FinalUseRevocations,
        expires: u64,
    ) -> SignedFinalUseRevocationUpdate {
        self.feed_at(head, self.base.now, expires)
    }

    fn feed_at(
        &self,
        head: FinalUseRevocations,
        issued_now: u64,
        expires: u64,
    ) -> SignedFinalUseRevocationUpdate {
        let update = FinalUseRevocationUpdate::new(
            DISTRIBUTOR.into(),
            head,
            issued_now.saturating_sub(1000),
            expires,
        );
        let signature = self
            .distributor
            .sign(&update.signing_bytes().expect("feed bytes"))
            .to_bytes()
            .to_vec();
        SignedFinalUseRevocationUpdate { update, signature }
    }

    pub(super) fn envelope(&self) -> FinalUseControlEnvelopeV1 {
        self.approve_at(self.base.signed(&self.base.plan), self.base.now)
    }

    pub(super) fn approve_at(
        &self,
        grant: codex_hepta_contracts::SignedFinalUseGrant,
        issued_now: u64,
    ) -> FinalUseControlEnvelopeV1 {
        let approval = FinalUseApproval::for_grant(APPROVER.into(), &grant.grant)
            .expect("full grant approval");
        let signature = self
            .approver
            .sign(&approval.signing_bytes().expect("approval bytes"))
            .to_bytes()
            .to_vec();
        FinalUseControlEnvelopeV1 {
            schema_version: 1,
            grant,
            approval: SignedFinalUseApproval {
                approval,
                signature,
            },
            revocation_feed: self.feed_at(
                self.base
                    .authority
                    .revocation_head()
                    .expect("complete head"),
                issued_now,
                issued_now + 20_000,
            ),
        }
    }
}
