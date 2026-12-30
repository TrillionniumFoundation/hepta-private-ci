//! Actual signatures over the current owner view; keys are fixture-only.
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use super::cell_support::digest;
use super::cell_support::id;
use super::support::FixtureValue;

pub struct SelectionFixture {
    pub trust: ArtifactSelectionTrustV1,
    pub verifier: ArtifactSelectionVerifierV1,
    key: SigningKey,
}

impl SelectionFixture {
    pub fn new(owner_trust: &ArtifactOwnerTrustV1) -> Self {
        Self::with_seed(owner_trust, [23; 32], id("fixture:semantic-selector"))
    }

    pub fn rotated(owner_trust: &ArtifactOwnerTrustV1) -> Self {
        Self::with_seed(owner_trust, [24; 32], id("fixture:rotated-selector"))
    }

    fn with_seed(owner_trust: &ArtifactOwnerTrustV1, seed: [u8; 32], selector_id: StableId) -> Self {
        let key = SigningKey::from_bytes(&seed);
        let trust = ArtifactSelectionTrustV1 {
            registry_id: owner_trust.registry_id.clone(),
            withdrawal_scope_digest: owner_trust.withdrawal_scope_digest,
            minimum_authority_epoch: 1,
            selectors: vec![TrustedArtifactSelectorV1 {
                selector_id,
                verifying_key: key.verifying_key().to_bytes(),
                minimum_authority_epoch: 1,
                maximum_authority_epoch: 10,
                valid_from: 1,
                expires_at: 1_000,
                revoked_at: None,
            }],
        };
        let verifier = ArtifactSelectionVerifierV1::new(trust.clone(), owner_trust).fixture();
        Self { trust, verifier, key }
    }

    pub fn sign(
        &self,
        owner: &LearningArtifactOwnerService,
        artifact: &StableId,
        now: u64,
        expires_at: u64,
    ) -> SignedArtifactSelectionV1 {
        let view = owner.current_registry_view(now).fixture();
        let manifest = view.registry().manifest(artifact).fixture();
        let mut signed = SignedArtifactSelectionV1 {
            selection_id: id(&format!("select:{artifact}:{}", view.receipt().records)),
            artifact_id: artifact.clone(),
            registry_id: self.trust.registry_id.clone(),
            withdrawal_scope_digest: self.trust.withdrawal_scope_digest,
            registry_head_digest: view.receipt().head_digest,
            current_witness_digest: view.witness_digest(),
            current_trust_digest: view.trust_digest(),
            artifact_kind: manifest.kind,
            artifact_generation: manifest.generation,
            predecessor_id: manifest.predecessor_id.clone(),
            content_digest: manifest.content_digest,
            objective_digest: manifest.objective_digest,
            support_digest: manifest.support_digest,
            compatibility_digest: manifest.compatibility_digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            selector_id: self.trust.selectors[0].selector_id.clone(),
            selector_credential_digest: digest("fixture:independent-selector-credential"),
            signing_key_digest: Digest32::of_bytes(&self.key.verifying_key().to_bytes()),
            authority_epoch: 1,
            issued_at: now,
            expires_at,
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        signed
    }
}
