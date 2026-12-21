//! Only public selector inputs cross the process boundary. No signing key type.
use super::*;
use serde::{Deserialize, Serialize};
use wire::{Hash, generation, hash, require, signature, stable};

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SelectorWire { id: String, verifying_key: Hash, numbers: [u64; 4], revoked_at: Option<u64> }
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct PublicTrustWire { registry: String, scope: Hash, epoch: u64, selectors: Vec<SelectorWire>, expected_digest: Hash }
impl PublicTrustWire {
    pub fn require_distinct_ingress_key(&self, key: &[u8; 32]) -> PipelineResult {
        require(self.selectors.iter().all(|selector| &selector.verifying_key != key), "task ingress is not the original selector")
    }
    pub fn capture(v: &ArtifactSelectionTrustV1, expected: Digest32) -> Self {
        Self { registry: v.registry_id.to_string(), scope: v.withdrawal_scope_digest.into_array(), epoch: v.minimum_authority_epoch,
            selectors: v.selectors.iter().map(|s| SelectorWire { id: s.selector_id.to_string(), verifying_key: s.verifying_key,
                numbers: [s.minimum_authority_epoch, s.maximum_authority_epoch, s.valid_from, s.expires_at], revoked_at: s.revoked_at }).collect(),
            expected_digest: expected.into_array() }
    }
    pub fn restore(&self, owner: &ArtifactOwnerTrustV1) -> PipelineResult<Arc<ArtifactSelectionVerifierV1>> {
        require(self.selectors.len() == 1, "one original independent selector")?;
        let selectors = self.selectors.iter().map(|s| Ok(TrustedArtifactSelectorV1 { selector_id: stable(&s.id)?,
            verifying_key: s.verifying_key, minimum_authority_epoch: s.numbers[0], maximum_authority_epoch: s.numbers[1],
            valid_from: s.numbers[2], expires_at: s.numbers[3], revoked_at: s.revoked_at })).collect::<PipelineResult<Vec<_>>>()?;
        let verifier = ArtifactSelectionVerifierV1::new(ArtifactSelectionTrustV1 { registry_id: stable(&self.registry)?,
            withdrawal_scope_digest: hash(self.scope), minimum_authority_epoch: self.epoch, selectors }, owner)?;
        require(verifier.trust_digest() == hash(self.expected_digest), "same original selector public trust")?;
        Ok(Arc::new(verifier))
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct SelectionWire { ids: [String; 4], predecessor: Option<String>, hashes: [Hash; 10], numbers: [u64; 5], signature: Vec<u8> }
impl SelectionWire {
    pub fn capture(v: &SignedArtifactSelectionV1) -> PipelineResult<Self> {
        require(v.artifact_kind == ArtifactKind::Policy, "selected Policy artifact")?;
        Ok(Self { ids: [v.selection_id.to_string(), v.artifact_id.to_string(), v.registry_id.to_string(), v.selector_id.to_string()],
            predecessor: v.predecessor_id.as_ref().map(ToString::to_string), hashes: [v.withdrawal_scope_digest, v.registry_head_digest,
                v.current_witness_digest, v.current_trust_digest, v.content_digest, v.objective_digest, v.support_digest,
                v.compatibility_digest, v.selector_credential_digest, v.signing_key_digest].map(Digest32::into_array),
            numbers: [v.artifact_generation.get(), v.encoded_size_bytes, v.authority_epoch, v.issued_at, v.expires_at], signature: v.signature.to_vec() })
    }
    pub fn restore(&self) -> PipelineResult<SignedArtifactSelectionV1> {
        Ok(SignedArtifactSelectionV1 { selection_id: stable(&self.ids[0])?, artifact_id: stable(&self.ids[1])?,
            registry_id: stable(&self.ids[2])?, selector_id: stable(&self.ids[3])?, predecessor_id: self.predecessor.as_deref().map(stable).transpose()?,
            artifact_kind: ArtifactKind::Policy, artifact_generation: generation(self.numbers[0])?, encoded_size_bytes: self.numbers[1],
            authority_epoch: self.numbers[2], issued_at: self.numbers[3], expires_at: self.numbers[4],
            withdrawal_scope_digest: hash(self.hashes[0]), registry_head_digest: hash(self.hashes[1]), current_witness_digest: hash(self.hashes[2]),
            current_trust_digest: hash(self.hashes[3]), content_digest: hash(self.hashes[4]), objective_digest: hash(self.hashes[5]),
            support_digest: hash(self.hashes[6]), compatibility_digest: hash(self.hashes[7]), selector_credential_digest: hash(self.hashes[8]),
            signing_key_digest: hash(self.hashes[9]), signature: signature(&self.signature)? })
    }
}
