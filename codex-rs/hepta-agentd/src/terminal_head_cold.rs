//! Read-only cold recovery; no Prepared, historical Cell fence or adoption recovery.
//! A Policy descriptor and independently retained request pin require TWO real owner ACKs.
use super::PublishedTerminalHeadV1;
use super::TerminalHeadPublicationErrorV1;
use super::current_host_time;
use super::registry_manifest;
use super::required_lineage;
use super::validate_source;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
#[path = "terminal_head_cold_binding.rs"]
mod binding;
#[path = "terminal_head_cold_codec.rs"]
mod codec;
#[path = "terminal_head_cold_consumer.rs"]
mod consumer;
#[path = "terminal_head_cold_publication.rs"]
mod publication;
#[path = "terminal_head_cold_wire.rs"]
mod wire;
use binding::descriptor_lineage;
use binding::require_ack;
use binding::validate_descriptor;
use binding::validate_descriptor_manifest;
pub use consumer::ColdTerminalHeadConsumerV1;
pub use consumer::TerminalHeadColdFilesV1;
pub use consumer::load_terminal_head_cold_v1;
pub use publication::PreparedTerminalHeadProvenancePublicationV1;
pub use publication::TerminalHeadProvenanceDraftV1;
const DESCRIPTOR_DOMAIN: &[u8] = b"hepta.terminal-head.provenance-descriptor.v1\0";
const PIN_DOMAIN: &[u8] = b"hepta.terminal-head.retained-publication.v1\0";
const MAX_DESCRIPTOR_BYTES: usize = 256 * 1024;
const MAX_PIN_BYTES: usize = 64 * 1024;
#[derive(Debug, thiserror::Error)]
pub enum TerminalHeadColdErrorV1 {
    #[error("terminal head cold metadata: {0}")]
    Encoding(&'static str),
    #[error("terminal head cold binding: {0}")]
    Binding(&'static str),
    #[error("terminal head publication: {0}")]
    Publication(#[from] TerminalHeadPublicationErrorV1),
}
/// Schema identity also fixes the current-owner/source revalidation protocol.
pub fn terminal_head_provenance_schema_digest_v1() -> Digest32 {
    Digest32::of_bytes(DESCRIPTOR_DOMAIN)
}
#[derive(Clone, Debug, Eq, PartialEq)]
struct ColdPublicationHeaderV1 {
    operation_id: StableId,
    admission: WithdrawalBoundArtifactAdmissionV3,
    signed_current_head: SignedCurrentArtifactHeadV1,
    expected_registry_predecessor_head: Digest32,
    request_time: u64,
}
impl ColdPublicationHeaderV1 {
    fn from_request(v: &LearningArtifactPublishRequestV1) -> Self {
        Self {
            operation_id: v.operation_id.clone(),
            admission: v.admission.clone(),
            signed_current_head: v.signed_current_head.clone(),
            expected_registry_predecessor_head: v.expected_registry_predecessor_head,
            request_time: v.now,
        }
    }
    fn request(&self, payload: &[u8]) -> LearningArtifactPublishRequestV1 {
        LearningArtifactPublishRequestV1 {
            operation_id: self.operation_id.clone(),
            admission: self.admission.clone(),
            signed_current_head: self.signed_current_head.clone(),
            expected_registry_predecessor_head: self.expected_registry_predecessor_head,
            now: self.request_time,
            payload: payload.to_vec(),
        }
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
struct TerminalHeadDescriptorV1 {
    head: ColdPublicationHeaderV1,
    head_ack: ArtifactPublicationReceiptV1,
    dataset: DatasetSnapshotReceiptV3,
    storage_binding: Digest32,
    artifact_trust_digest: Digest32,
    ledger_trust_digest: Digest32,
    ledger_distribution_digest: Digest32,
    ledger_scope_digest: Digest32,
    ledger_trust_generation: u64,
    source_bindings: [Digest32; 11],
    credit_profile_bytes: Vec<u8>,
}
/// Bounded retry evidence, never standalone authentication. Retain its digest independently.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetainedTerminalHeadColdPinV1 {
    descriptor: ColdPublicationHeaderV1,
    descriptor_ack: ArtifactPublicationReceiptV1,
}
impl RetainedTerminalHeadColdPinV1 {
    pub fn canonical_bytes(&self) -> Result<Vec<u8>, TerminalHeadColdErrorV1> {
        codec::encode_pin(self)
    }
    pub fn digest(&self) -> Result<Digest32, TerminalHeadColdErrorV1> {
        Ok(Digest32::of_bytes(&self.canonical_bytes()?))
    }
    pub fn descriptor_receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.descriptor_ack
    }
    /// The expected digest comes from a separately retained host pin, never these suspect bytes.
    pub fn decode(
        bytes: &[u8],
        expected_digest: Digest32,
    ) -> Result<Self, TerminalHeadColdErrorV1> {
        codec::decode_pin(bytes, expected_digest)
    }
}
#[cfg(test)]
#[path = "terminal_head_cold_tests.rs"]
mod tests;
