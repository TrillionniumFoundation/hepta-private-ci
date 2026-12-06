//! Verified, replayable publication material for the existing cognitive owner.
//!
//! No caller-supplied candidate/proof images or public keys are accepted here.
//! Every archive reconstructs the exact candidate and signed proof from its
//! source snapshot, policy, inputs and receipts against an installed manifest.

use codex_hepta_cognitive_types::CognitiveSnapshot;
use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;

use crate::trusted::CompactionInputRecordV3;
use crate::trusted::CompactionPolicyV3;
use crate::trusted::CompactionQualificationV3;
use crate::trusted::CompactionSemanticPayloadV2;
use crate::trusted::CompactionTrustRoleV1;
use crate::trusted::QualifiedCandidateBuildRequestV1;
use crate::trusted::QualifiedCompactionCandidateV3;
use crate::trusted::SignedCompactionEvaluationReceiptV1;
use crate::trusted::SignedRetentionSelectionReceiptV1;
use crate::trusted::SignedSemanticGenerationReceiptV1;
use crate::trusted::TrustedCompactionEvaluatorV1;
use crate::trusted::TrustedCompactionProofRequestV1;
use crate::trusted::TrustedCompactionProofV1;
use crate::trusted::TrustedRetentionSelectorV1;
use crate::trusted::TrustedSemanticGeneratorV1;
use crate::trusted::TrustedTokenizerV1;
use crate::trusted::archive_codec::Decoder;
use crate::trusted::archive_codec::Encoder;
use crate::trusted::archive_codec::Wire;
use crate::trusted::archive_codec::WireError;
use crate::trusted::archive_codec::wire_struct;
use crate::trusted::compaction_input_manifest_digest;
use crate::trusted::trust_registry::CompactionAdmissionErrorV1;
use crate::trusted::trust_registry::CompactionTrustedPrincipalV1;
use crate::trusted::trust_registry::VerifiedCompactionTrustRegistryV1;

const ARCHIVE_DOMAIN: &[u8] = b"hepta.compaction.publication-archive.v1\0";
const REQUEST_DOMAIN: &[u8] = b"hepta.compaction.publication-request.v1\0";
const TOKEN_ACCOUNTING_DOMAIN: &[u8] = b"hepta.compaction.token-accounting-batch.v1\0";

/// A fresh tokenizer attestation over the entire request. Per-record immutable
/// token certificates remain useful for caching; this receipt additionally
/// binds their use to a key epoch, validity interval, purpose and unique nonce.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedCompactionTokenAccountingV1 {
    pub schema_version: u32,
    pub key_id: StableId,
    pub trust_epoch: u64,
    pub issued_at_unix_seconds: u64,
    pub expires_at_unix_seconds: u64,
    pub nonce: Digest32,
    pub source_snapshot_digest: Digest32,
    pub source_memory_snapshot_digest: Digest32,
    pub policy_digest: Digest32,
    pub input_manifest_digest: Digest32,
    pub payload_digest: Digest32,
    pub payload_tokenization_receipt_digest: Digest32,
    pub signature: [u8; 64],
}

wire_struct!(SignedCompactionTokenAccountingV1 {
    schema_version: u32,
    key_id: StableId,
    trust_epoch: u64,
    issued_at_unix_seconds: u64,
    expires_at_unix_seconds: u64,
    nonce: Digest32,
    source_snapshot_digest: Digest32,
    source_memory_snapshot_digest: Digest32,
    policy_digest: Digest32,
    input_manifest_digest: Digest32,
    payload_digest: Digest32,
    payload_tokenization_receipt_digest: Digest32,
    signature: [u8; 64]
});

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionPublicationEvidenceV1 {
    pub policy: CompactionPolicyV3,
    pub semantic_payload: CompactionSemanticPayloadV2,
    pub inputs: Vec<CompactionInputRecordV3>,
    pub selection_receipt: SignedRetentionSelectionReceiptV1,
    pub generation_receipt: SignedSemanticGenerationReceiptV1,
    pub token_accounting_receipt: SignedCompactionTokenAccountingV1,
    pub qualification: CompactionQualificationV3,
    pub evaluation_receipt: SignedCompactionEvaluationReceiptV1,
}

wire_struct!(CompactionPublicationEvidenceV1 {
    policy: CompactionPolicyV3, semantic_payload: CompactionSemanticPayloadV2,
    inputs: Vec<CompactionInputRecordV3>, selection_receipt: SignedRetentionSelectionReceiptV1,
    generation_receipt: SignedSemanticGenerationReceiptV1,
    token_accounting_receipt: SignedCompactionTokenAccountingV1,
    qualification: CompactionQualificationV3, evaluation_receipt: SignedCompactionEvaluationReceiptV1
});

/// Source fields are filled from an opaque owner-acquired cut by the cognitive
/// coordinator. Standalone construction remains a non-authorizing proposal.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionPublicationRequestV1 {
    pub source_snapshot: CognitiveSnapshotKeyV1,
    pub source_memory_snapshot: CognitiveSnapshot,
    pub generation: Generation,
    pub predecessor_checkpoint_digest: Option<Digest32>,
    pub evidence: CompactionPublicationEvidenceV1,
}

wire_struct!(CompactionPublicationRequestV1 {
    source_snapshot: CognitiveSnapshotKeyV1, source_memory_snapshot: CognitiveSnapshot,
    generation: Generation, predecessor_checkpoint_digest: Option<Digest32>,
    evidence: CompactionPublicationEvidenceV1
});

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompactionNonceBindingV1 {
    pub role: CompactionTrustRoleV1,
    pub key_id: StableId,
    pub trust_epoch: u64,
    pub nonce: Digest32,
    pub receipt_digest: Digest32,
}

/// Sealed verification result, not a writer capability. The durable owner must
/// still compare owner/root/manifest/source/deployment/lease in its transaction.
#[derive(Clone, Debug)]
pub struct VerifiedCompactionPublicationV1 {
    candidate: QualifiedCompactionCandidateV3,
    proof: TrustedCompactionProofV1,
    principals: [CompactionTrustedPrincipalV1; 4],
    nonce_bindings: [CompactionNonceBindingV1; 4],
    owner_id: StableId,
    root_key_digest: Digest32,
    registry_digest: Digest32,
    accepted_at_unix_seconds: u64,
    request_digest: Digest32,
    archive: Vec<u8>,
}

#[path = "publication/operations.rs"]
mod operations;
