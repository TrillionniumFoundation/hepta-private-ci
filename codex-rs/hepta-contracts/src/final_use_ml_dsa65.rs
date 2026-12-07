//! Explicit ML-DSA-65 authentication for the existing FinalUse owner.
//!
//! The issuer is external. This module holds public keys only and reuses the
//! original nonce journal, revocation checks, clock and frontier CAS. Existing
//! SHA-256 operation/frontier commitments are unchanged; this is not a claim
//! of whole-system post-quantum qualification or private-key custody assurance.

use super::*;
use ml_dsa::KeyInit;
use ml_dsa::MlDsa65;
use ml_dsa::Signature as MlSignature;
use ml_dsa::Verifier;
use ml_dsa::VerifyingKey as MlVerifyingKey;
use sha2::Sha512;

const PUBLIC_KEY_BYTES: usize = 1952;
const SIGNATURE_BYTES: usize = 3309;
const SIGNING_DOMAIN: &[u8] = b"hepta.kernel.authority.final-use.ml-dsa-65.v1\0";

/// An independently configured raw FIPS 204 public key and its epoch window.
/// Request-supplied keys are never used for authentication.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MlDsa65FinalUseIssuerTrustKeyV1 {
    pub key_id: String,
    pub public_key: Vec<u8>,
    pub not_before_authority_epoch: u64,
    pub not_after_authority_epoch: u64,
}

/// A distinct wire type for pure ML-DSA-65 with an empty FIPS 204 context.
/// The complete versioned domain and original operation grant are signed.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SignedMlDsa65FinalUseGrantV1 {
    pub grant: FinalUseGrant,
    pub signature: Vec<u8>,
}

impl FinalUseGrant {
    /// Signing input for the external ML-DSA-65 issuer, never an authorization.
    /// This cannot be substituted for the classical V1 signing input.
    pub fn ml_dsa65_signing_bytes_v1(&self) -> Result<Vec<u8>, FinalUseError> {
        let operation = self.signing_bytes()?;
        let mut input = Vec::with_capacity(SIGNING_DOMAIN.len() + operation.len());
        input.extend_from_slice(SIGNING_DOMAIN);
        input.extend_from_slice(&operation);
        Ok(input)
    }
}

pub(super) struct PinnedMlDsa65IssuerKey {
    pub(super) key_id: String,
    key: MlVerifyingKey<MlDsa65>,
    not_before_authority_epoch: u64,
    not_after_authority_epoch: u64,
}

impl FinalUseAuthority {
    /// Selects only ML-DSA-65 under durable schema V4. Classical state cannot
    /// be silently migrated, reopened or used as a fallback. Hosts must supply
    /// their original protected clock and independently durable frontier.
    pub fn open_state_dir_with_ml_dsa65_issuer_keys(
        directory: &std::path::Path,
        signer_id: String,
        mut issuer_keys: Vec<MlDsa65FinalUseIssuerTrustKeyV1>,
        head: FinalUseRevocations,
        clock: Arc<dyn AuthorityClock>,
        frontier_store: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    ) -> Result<Self, FinalUseError> {
        if !identifier(&signer_id)
            || !valid_head(&head)
            || issuer_keys.is_empty()
            || issuer_keys.len() > MAX_ISSUER_TRUST_KEYS
        {
            return Err(FinalUseError::InvalidTrust);
        }
        clock.now_unix_ms().map_err(map_trust_error)?;
        issuer_keys.sort_by(|left, right| left.key_id.cmp(&right.key_id));
        let mut ids = BTreeSet::new();
        let mut public_keys = BTreeSet::new();
        let mut trust = Sha512::new();
        trust.update(b"hepta.kernel.authority.final-use.ml-dsa-65-issuer-trust.v1\0");
        trust.update((issuer_keys.len() as u64).to_le_bytes());
        let mut pinned = Vec::with_capacity(issuer_keys.len());
        for candidate in issuer_keys {
            if !identifier(&candidate.key_id)
                || candidate.public_key.len() != PUBLIC_KEY_BYTES
                || candidate.not_before_authority_epoch == 0
                || candidate.not_after_authority_epoch < candidate.not_before_authority_epoch
                || !ids.insert(candidate.key_id.clone())
                || !public_keys.insert(candidate.public_key.clone())
            {
                return Err(FinalUseError::InvalidTrust);
            }
            let key = MlVerifyingKey::<MlDsa65>::new_from_slice(&candidate.public_key)
                .map_err(|_| FinalUseError::InvalidTrust)?;
            trust.update((candidate.key_id.len() as u64).to_le_bytes());
            trust.update(candidate.key_id.as_bytes());
            trust.update(&candidate.public_key);
            trust.update(candidate.not_before_authority_epoch.to_le_bytes());
            trust.update(candidate.not_after_authority_epoch.to_le_bytes());
            pinned.push(PinnedMlDsa65IssuerKey {
                key_id: candidate.key_id,
                key,
                not_before_authority_epoch: candidate.not_before_authority_epoch,
                not_after_authority_epoch: candidate.not_after_authority_epoch,
            });
        }
        let digest = trust.finalize();
        let mut commitment = [[0_u8; 32]; 2];
        commitment[0].copy_from_slice(&digest[..32]);
        commitment[1].copy_from_slice(&digest[32..]);
        let (store, state) =
            store::Store::open_ml_dsa65_key_ring_exact(directory, &signer_id, commitment, head)?;
        let trusted = frontier_store.load(&signer_id).map_err(map_trust_error)?;
        if trusted != frontier_for_state(&state) {
            return Err(FinalUseError::AntiRollbackViolation);
        }
        Ok(Self(Arc::new(Inner {
            signer_id,
            issuer_keys: PinnedIssuerAuthentication::MlDsa65(pinned),
            state: Mutex::new(state),
            active_dispatches: AtomicUsize::new(0),
            store,
            clock,
            frontier_store: Some(frontier_store),
        })))
    }

    /// Authenticates under the selected ML-DSA-65 owner before entering the
    /// original durable claim path. A failed signature never consumes a nonce;
    /// a later persistence, expiry or dispatch failure never refunds one.
    pub fn claim_ml_dsa65(
        &self,
        signed: &SignedMlDsa65FinalUseGrantV1,
        expected: &FinalUseBinding,
    ) -> Result<VerifiedUseToken, FinalUseError> {
        let PinnedIssuerAuthentication::MlDsa65(keys) = &self.0.issuer_keys else {
            return Err(FinalUseError::InvalidTrust);
        };
        let input = signed.grant.ml_dsa65_signing_bytes_v1()?;
        if signed.grant.signer_id != self.0.signer_id || &signed.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        if signed.signature.len() != SIGNATURE_BYTES {
            return Err(FinalUseError::InvalidSignature);
        }
        let signature = MlSignature::<MlDsa65>::try_from(signed.signature.as_slice())
            .map_err(|_| FinalUseError::InvalidSignature)?;
        if !keys.iter().any(|candidate| {
            signed.grant.authority_epoch >= candidate.not_before_authority_epoch
                && signed.grant.authority_epoch <= candidate.not_after_authority_epoch
                && candidate.key.verify(&input, &signature).is_ok()
        }) {
            return Err(FinalUseError::InvalidSignature);
        }
        self.claim_authenticated(&signed.grant, &input, &signed.signature)
    }
}
