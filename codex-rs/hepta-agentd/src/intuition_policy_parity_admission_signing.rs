//! Current-clock form of the existing intuition_policy_product_v3 signers.
//!
//! The keys, three independent controllers, root activation and signing APIs
//! are the original fixture's normal paths. No verifier or clock is replaced.

use std::sync::Arc;

use anyhow::Context as _;
use anyhow::Result;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

const AUTHORITY_EPOCH: u64 = 9;
const FIXTURE_VALIDITY_MS: u64 = 600_000;
const FIXTURE_EPOCH_MARGIN_MS: u64 = 60_000;
pub(super) const GENERATOR_SIGNER: usize = 0;
pub(super) const EVALUATOR_SIGNER: usize = 1;
pub(super) const OBSERVER_SIGNER: usize = 2;

pub(super) struct Signers {
    pub(super) verifier: Arc<LearningEvidenceVerifierV1>,
    keys: [SigningKey; 3],
    principals: [AuthenticatedPrincipalV1; 3],
    issued_at: u64,
    expires_at: u64,
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn id(value: &str) -> Result<StableId> {
    Ok(StableId::new(value)?)
}

pub(super) fn trust(
    now: u64,
    objective_digest: Digest32,
) -> Result<(ActivatedLearningTrustV1, Signers)> {
    let earliest = now
        .checked_sub(FIXTURE_EPOCH_MARGIN_MS)
        .context("fixture clock epoch")?;
    let expires_at = now
        .checked_add(FIXTURE_VALIDITY_MS)
        .context("fixture evidence expiry")?;
    let keys = [
        SigningKey::from_bytes(&[11; 32]),
        SigningKey::from_bytes(&[23; 32]),
        SigningKey::from_bytes(&[37; 32]),
    ];
    let scope_digest = digest("scope:intuition-product-v3");
    let principal = |name: &str, key: &SigningKey| -> Result<AuthenticatedPrincipalV1> {
        Ok(AuthenticatedPrincipalV1 {
            principal_id: id(name)?,
            credential_chain_digest: digest(&format!("credential:{name}")),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest,
            authority_epoch: AUTHORITY_EPOCH,
            authenticated_at: earliest,
            expires_at,
        })
    };
    let principals = [
        principal("generator", &keys[0])?,
        principal("evaluator", &keys[1])?,
        principal("observer", &keys[2])?,
    ];
    let roles = [
        LearningEvidenceRoleV1::Generator,
        LearningEvidenceRoleV1::Evaluator,
        LearningEvidenceRoleV1::Observer,
    ];
    let controllers = [
        "controller:generator",
        "controller:evaluator",
        "controller:observer",
    ];
    let mut trusted = Vec::with_capacity(keys.len());
    for (index, role) in roles.into_iter().enumerate() {
        trusted.push(TrustedLearningSignerV1 {
            principal: principals[index].clone(),
            controller_id: id(controllers[index])?,
            verifying_key: keys[index].verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        });
    }
    let root_key = SigningKey::from_bytes(&[97; 32]);
    let root = LearningTrustRootV1 {
        root_id: id("root:intuition-product-v3")?,
        scope_digest,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: earliest,
        expires_at,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("distribution:intuition-product-v3")?,
            generation: 1,
            effective_at: earliest + 20,
            trust: LearningEvidenceTrustV1 {
                scope_digest,
                objective_digest,
                authority_epoch: AUTHORITY_EPOCH,
                signers: trusted,
            },
        },
        root_id: root.root_id.clone(),
        issued_at: earliest + 10,
        expires_at,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
    let previous_distribution = None;
    let activated = activate_learning_trust(&root, signed, previous_distribution, now)?;
    let verifier = Arc::new(activated.verifier().clone());
    Ok((
        activated,
        Signers {
            verifier,
            keys,
            principals,
            issued_at: now,
            expires_at,
        },
    ))
}

impl Signers {
    pub(super) fn evidence(
        &self,
        signer_index: usize,
        role: LearningEvidenceRoleV1,
        evidence_id: &str,
        payload: &[u8],
    ) -> Result<SignedLearningEvidenceV1> {
        let principal = self
            .principals
            .get(signer_index)
            .context("fixture principal")?;
        let key = self.keys.get(signer_index).context("fixture signing key")?;
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(evidence_id)?,
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: self.verifier.trust_digest(),
            scope_digest: principal.scope_digest,
            objective_digest: self.verifier.objective_digest(),
            authority_epoch: principal.authority_epoch,
            issued_at: self.issued_at,
            expires_at: self.expires_at,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
        Ok(evidence)
    }
}
