//! Three-role verification inside the original FinalUse owner and entry fence.
//! This module has no signer, transport, default trust, or second nonce store.

use super::*;
use crate::FinalUseApprovalVerifier;
use crate::FinalUseControlError;
use crate::FinalUseRevocationFeedVerifier;
use crate::FinalUseRevocationReceipt;
use crate::FinalUseTrustKey;
use crate::SignedFinalUseApproval;
use crate::SignedFinalUseRevocationUpdate;

/// Untrusted transport evidence for one exact grant. Possession does not claim
/// a nonce; a controlled owner verifies all three roles at its own boundary.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FinalUseControlEnvelopeV1 {
    pub schema_version: u32,
    pub grant: SignedFinalUseGrant,
    pub approval: SignedFinalUseApproval,
    pub revocation_feed: SignedFinalUseRevocationUpdate,
}

/// Immutable host-selected issuer, approver, and distributor trust. Each role
/// uses the existing bounded epoch-key verifier, and no public key may occupy
/// two roles. Custody and the meaning of an operator approval remain external.
#[derive(Clone)]
pub struct FinalUseControlProfileV1 {
    signer_id: String,
    issuer_keys: Vec<PinnedIssuerKey>,
    approval: FinalUseApprovalVerifier,
    feed: FinalUseRevocationFeedVerifier,
    digest: [u8; 32],
}

impl fmt::Debug for FinalUseControlProfileV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("FinalUseControlProfileV1([PINNED THREE-ROLE TRUST])")
    }
}

impl FinalUseControlProfileV1 {
    pub fn new(
        signer_id: String,
        issuer_keys: Vec<FinalUseIssuerTrustKey>,
        approver_id: String,
        mut approver_keys: Vec<FinalUseTrustKey>,
        distributor_id: String,
        mut distributor_keys: Vec<FinalUseTrustKey>,
    ) -> Result<Self, FinalUseError> {
        if !identifier(&signer_id)
            || signer_id == approver_id
            || signer_id == distributor_id
            || approver_id == distributor_id
        {
            return Err(FinalUseError::InvalidTrust);
        }
        let (issuer_keys, _) = pin_issuer_keys(issuer_keys)?;
        let issuer_public_keys = issuer_keys
            .iter()
            .map(|key| match &key.key {
                PinnedAuthorityKey::Classical(key) => Ok(key.to_bytes()),
                PinnedAuthorityKey::MlDsa65(_) => Err(FinalUseError::InvalidTrust),
            })
            .collect::<Result<Vec<_>, _>>()?;
        approver_keys.sort_by(|left, right| left.key_id.cmp(&right.key_id));
        distributor_keys.sort_by(|left, right| left.key_id.cmp(&right.key_id));
        let approval =
            FinalUseApprovalVerifier::new_with_keys(approver_id.clone(), approver_keys.clone())
                .map_err(|_| FinalUseError::InvalidTrust)?;
        let feed = FinalUseRevocationFeedVerifier::new_with_keys(
            distributor_id.clone(),
            distributor_keys.clone(),
        )
        .map_err(|_| FinalUseError::InvalidTrust)?;
        let mut unique = BTreeSet::new();
        for key in issuer_public_keys
            .iter()
            .copied()
            .chain(approver_keys.iter().map(|key| key.verifying_key))
            .chain(distributor_keys.iter().map(|key| key.verifying_key))
        {
            if !unique.insert(key) {
                return Err(FinalUseError::InvalidTrust);
            }
        }
        let mut hash = Sha256::new();
        hash.update(b"hepta.kernel.authority.final-use-control-profile.v1\0");
        hash_role(
            &mut hash,
            "issuer",
            &signer_id,
            issuer_keys
                .iter()
                .zip(&issuer_public_keys)
                .map(|(key, public_key)| {
                    (
                        key.key_id.as_str(),
                        *public_key,
                        key.not_before_authority_epoch,
                        key.not_after_authority_epoch,
                    )
                }),
        );
        for (role, id, keys) in [
            ("approver", &approver_id, &approver_keys),
            ("distributor", &distributor_id, &distributor_keys),
        ] {
            hash_role(
                &mut hash,
                role,
                id,
                keys.iter().map(|key| {
                    (
                        key.key_id.as_str(),
                        key.verifying_key,
                        key.not_before_authority_epoch,
                        key.not_after_authority_epoch,
                    )
                }),
            );
        }
        Ok(Self {
            signer_id,
            issuer_keys,
            approval,
            feed,
            digest: hash.finalize().into(),
        })
    }

    /// Read-only identity of the complete pinned trust profile.
    pub fn digest(&self) -> [u8; 32] {
        self.digest
    }

    /// Expected initial value for a genuinely new external owner. This creates
    /// no store and must not replace retained history after a restart/refusal.
    pub fn initial_frontier(
        &self,
        head: &FinalUseRevocations,
    ) -> Result<FinalUseFrontier, FinalUseError> {
        Ok(self.bind_frontier(FinalUseFrontier::for_initial_head(head)?))
    }

    fn bind_frontier(&self, mut base: FinalUseFrontier) -> FinalUseFrontier {
        let mut hash = Sha256::new();
        hash.update(b"hepta.kernel.authority.final-use-controlled-frontier.v1\0");
        hash.update(self.digest);
        hash.update(base.authority_epoch.to_le_bytes());
        hash.update(base.revocation_revision.to_le_bytes());
        hash.update(base.state_sha256);
        base.state_sha256 = hash.finalize().into();
        base
    }

    pub(super) fn verify_feed(
        &self,
        signed: &SignedFinalUseRevocationUpdate,
        now_unix_ms: u64,
    ) -> Result<VerifiedFeedV1, FinalUseError> {
        let receipt = self
            .feed
            .authenticated_receipt(signed, now_unix_ms)
            .map_err(map_control_error)?;
        Ok(VerifiedFeedV1 {
            profile_digest: self.digest,
            head: signed.update.head.clone(),
            not_before_unix_ms: signed.update.issued_at_unix_ms,
            receipt,
        })
    }

    pub(super) fn verify_control(
        &self,
        envelope: &FinalUseControlEnvelopeV1,
        now_unix_ms: u64,
    ) -> Result<VerifiedControlV1, FinalUseError> {
        if envelope.schema_version != 1 {
            return Err(FinalUseError::InvalidControlEvidence);
        }
        self.approval
            .verify(&envelope.grant, &envelope.approval)
            .map_err(map_control_error)?;
        let feed = self.verify_feed(&envelope.revocation_feed, now_unix_ms)?;
        let mut hash = Sha256::new();
        hash.update(b"hepta.kernel.authority.final-use-controlled-approval.v1\0");
        hash.update(
            envelope
                .approval
                .approval
                .signing_bytes()
                .map_err(map_control_error)?,
        );
        hash.update(&envelope.approval.signature);
        Ok(VerifiedControlV1 {
            feed,
            approval_digest: hash.finalize().into(),
        })
    }
}

fn hash_role<'a>(
    hash: &mut Sha256,
    role: &str,
    id: &str,
    keys: impl ExactSizeIterator<Item = (&'a str, [u8; 32], u64, u64)>,
) {
    for value in [role, id] {
        hash.update((value.len() as u64).to_le_bytes());
        hash.update(value.as_bytes());
    }
    hash.update((keys.len() as u64).to_le_bytes());
    for (id, key, first, last) in keys {
        hash.update((id.len() as u64).to_le_bytes());
        hash.update(id.as_bytes());
        hash.update(key);
        hash.update(first.to_le_bytes());
        hash.update(last.to_le_bytes());
    }
}

/// Private authenticated material. Only application to the same owner may
/// release its receipt; verifying a signature alone is not an applied head.
pub(super) struct VerifiedFeedV1 {
    profile_digest: [u8; 32],
    head: FinalUseRevocations,
    not_before_unix_ms: u64,
    receipt: FinalUseRevocationReceipt,
}

impl VerifiedFeedV1 {
    fn validate_live(
        &self,
        profile: &FinalUseControlProfileV1,
        head: &FinalUseRevocations,
        now_unix_ms: u64,
    ) -> Result<(), FinalUseError> {
        if self.profile_digest != profile.digest {
            return Err(FinalUseError::ControlProfileMismatch);
        }
        if &self.head != head {
            return Err(FinalUseError::StaleRevocationHead);
        }
        if now_unix_ms < self.not_before_unix_ms {
            return Err(FinalUseError::ControlNotYetValid);
        }
        if now_unix_ms >= self.receipt.valid_until_unix_ms() {
            return Err(FinalUseError::StaleControlEvidence);
        }
        Ok(())
    }
}

pub(super) struct VerifiedControlV1 {
    pub(super) feed: VerifiedFeedV1,
    approval_digest: [u8; 32],
}

impl VerifiedControlV1 {
    pub(super) fn append_witness(&self, bytes: &mut Vec<u8>) {
        bytes.extend_from_slice(&self.feed.profile_digest);
        bytes.extend_from_slice(&self.approval_digest);
        bytes.extend_from_slice(&self.feed.receipt.update_sha256());
    }
}

impl Inner {
    pub(super) fn frontier_for_state(&self, state: &State) -> FinalUseFrontier {
        let base = frontier_for_state_with_profile(state, self.profile);
        match &self.control_profile {
            Some(profile) => profile.bind_frontier(base),
            None => base,
        }
    }

    /// Single live rule shared by claim, post-persistence, and every original
    /// token entry. Callers hold this owner's state lock while supplying head.
    pub(super) fn validate_grant_live(
        &self,
        grant: &FinalUseGrant,
        control: Option<&VerifiedControlV1>,
        head: &FinalUseRevocations,
        now_unix_ms: u64,
    ) -> Result<(), FinalUseError> {
        validate_live(grant, head, now_unix_ms)?;
        match (&self.control_profile, control) {
            (None, None) => Ok(()),
            (Some(profile), Some(control)) => {
                control.feed.validate_live(profile, head, now_unix_ms)
            }
            (Some(_), None) => Err(FinalUseError::ControlRequired),
            (None, Some(_)) => Err(FinalUseError::ControlProfileMismatch),
        }
    }
}

impl FinalUseAuthority {
    /// Open the original durable owner with mandatory three-role controls.
    /// Issuer identity/keys are part of profile, not a second independent input.
    /// Legacy stores/frontiers are never silently upgraded or downgraded.
    pub fn open_state_dir_with_control_profile(
        directory: &std::path::Path,
        profile: FinalUseControlProfileV1,
        head: FinalUseRevocations,
        clock: Arc<dyn AuthorityClock>,
        frontier_store: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    ) -> Result<Self, FinalUseError> {
        if !valid_head(&head) {
            return Err(FinalUseError::InvalidTrust);
        }
        clock.now_unix_ms().map_err(map_trust_error)?;
        let (store, state) = store::Store::open_control_profile_exact(
            directory,
            &profile.signer_id,
            profile.digest,
            head,
        )?;
        let observed = profile.bind_frontier(frontier_for_state(&state));
        let trusted = frontier_store
            .load(&profile.signer_id)
            .map_err(map_trust_error)?;
        if trusted != observed {
            return Err(FinalUseError::AntiRollbackViolation);
        }
        Ok(Self(Arc::new(Inner {
            signer_id: profile.signer_id.clone(),
            profile: FinalUseAuthenticationProfile::ClassicalV1,
            issuer_keys: profile.issuer_keys.clone(),
            state: Mutex::new(state),
            active_dispatches: AtomicUsize::new(0),
            store,
            clock,
            frontier_store: Some(frontier_store),
            control_profile: Some(profile),
        })))
    }

    /// Apply only this owner's pinned distributor feed, using its live clock.
    /// Re-signing an unchanged head refreshes evidence without a new transition.
    /// This does not create a claim or replace the need for evidence at claim.
    pub fn refresh_controlled_revocations(
        &self,
        signed: &SignedFinalUseRevocationUpdate,
    ) -> Result<FinalUseRevocationReceipt, FinalUseError> {
        let profile = self
            .0
            .control_profile
            .as_ref()
            .ok_or(FinalUseError::ControlProfileMismatch)?;
        let feed = profile.verify_feed(signed, self.now_unix_ms()?)?;
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let mut state = self.0.ensure_current_effect_state(state)?;
        self.apply_controlled_feed_locked(&mut state, &feed)?;
        Ok(feed.receipt)
    }

    pub(super) fn apply_controlled_feed_locked(
        &self,
        state: &mut std::sync::MutexGuard<'_, State>,
        feed: &VerifiedFeedV1,
    ) -> Result<(), FinalUseError> {
        let profile = self
            .0
            .control_profile
            .as_ref()
            .ok_or(FinalUseError::ControlProfileMismatch)?;
        feed.validate_live(profile, &feed.head, self.now_unix_ms()?)?;
        if state.head != feed.head {
            self.update_revocations_locked(state, feed.head.clone())?;
        }
        // A head publication may block. Never report stale knowledge as fresh.
        feed.validate_live(profile, &state.head, self.now_unix_ms()?)
    }
}

fn map_control_error(error: FinalUseControlError) -> FinalUseError {
    match error {
        FinalUseControlError::RevocationFeedStale => FinalUseError::StaleControlEvidence,
        FinalUseControlError::RevocationFeedNotYetValid => FinalUseError::ControlNotYetValid,
        FinalUseControlError::Authority(error) => error,
        FinalUseControlError::InvalidTrust
        | FinalUseControlError::InvalidApproval
        | FinalUseControlError::InvalidRevocationUpdate
        | FinalUseControlError::InvalidRevocationAck
        | FinalUseControlError::InvalidRevocationNodeTrust
        | FinalUseControlError::UnknownRevocationNode
        | FinalUseControlError::DuplicateRevocationAck
        | FinalUseControlError::InvalidSignature => FinalUseError::InvalidControlEvidence,
    }
}
