//! Versioned, signed trust admission for canonical compaction.
//!
//! The pure selection/proof kernel remains authority-free. This module is the
//! only public construction boundary and requires independently enrolled
//! selector, semantic-generator, tokenizer and evaluator identities. Receipts
//! bind key id, trust epoch, validity, anti-replay nonce and exact subject
//! digests before the lower-level kernel can be reached.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_cognitive_types::CognitiveSnapshot;
use codex_hepta_cognitive_types::lane_c::CognitiveSnapshotKeyV1;
use codex_hepta_cognitive_types::lane_c::CompactionProofV2;
use codex_hepta_cognitive_types::lane_c::CompactionProofWitnessV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;

use crate::trusted::qualified;
use crate::trusted::qualified::CompactionInputRecordV3;
use crate::trusted::qualified::CompactionPolicyV3;
use crate::trusted::qualified::CompactionQualificationV3;
use crate::trusted::qualified::CompactionSemanticPayloadV2;
use crate::trusted::qualified::QualifiedCompactionCandidateV3;
use crate::trusted::qualified::QualifiedCompactionError;

pub const COMPACTION_TRUST_SCHEMA_VERSION: u32 = 1;
const TRUST_ENROLLMENT_DOMAIN: &[u8] = b"hepta.compaction.trust-enrollment.v1";
const SELECTION_RECEIPT_DOMAIN: &[u8] = b"hepta.compaction.selection-receipt.v1";
const GENERATION_RECEIPT_DOMAIN: &[u8] = b"hepta.compaction.generation-receipt.v1";
const EVALUATION_RECEIPT_DOMAIN: &[u8] = b"hepta.compaction.evaluation-receipt.v1";
const INPUT_MANIFEST_DOMAIN: &[u8] = b"hepta.compaction.input-manifest.v1";
const QUALIFICATION_DIGEST_DOMAIN: &[u8] = b"hepta.compaction.qualification-digest.v1";

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum CompactionTrustRoleV1 {
    RetentionSelector,
    SemanticGenerator,
    Tokenizer,
    Evaluator,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustEnrollmentV1 {
    pub schema_version: u32,
    pub role: CompactionTrustRoleV1,
    pub key_id: StableId,
    pub trust_epoch: u64,
    pub valid_from_unix_seconds: u64,
    pub valid_until_unix_seconds: u64,
    pub revoked_at_unix_seconds: Option<u64>,
    pub predecessor_key_digest: Option<Digest32>,
    pub implementation_digest: Digest32,
    pub attestation_digest: Digest32,
    pub verifying_key: [u8; 32],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedRetentionSelectorV1 {
    pub enrollment: TrustEnrollmentV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedSemanticGeneratorV1 {
    pub enrollment: TrustEnrollmentV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedTokenizerV1 {
    pub enrollment: TrustEnrollmentV1,
    pub tokenizer_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedCompactionEvaluatorV1 {
    pub enrollment: TrustEnrollmentV1,
    pub evaluator_id: StableId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedRetentionSelectionReceiptV1 {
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
    pub tokenizer_key_id: StableId,
    pub tokenizer_trust_epoch: u64,
    pub tokenizer_key_digest: Digest32,
    pub signature: [u8; 64],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedSemanticGenerationReceiptV1 {
    pub schema_version: u32,
    pub key_id: StableId,
    pub trust_epoch: u64,
    pub issued_at_unix_seconds: u64,
    pub expires_at_unix_seconds: u64,
    pub nonce: Digest32,
    pub source_snapshot_digest: Digest32,
    pub source_memory_snapshot_digest: Digest32,
    pub policy_digest: Digest32,
    pub selection_receipt_digest: Digest32,
    pub payload_digest: Digest32,
    pub tokenizer_key_id: StableId,
    pub tokenizer_trust_epoch: u64,
    pub tokenizer_key_digest: Digest32,
    pub tokenization_receipt_digest: Digest32,
    pub signature: [u8; 64],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedCompactionEvaluationReceiptV1 {
    pub schema_version: u32,
    pub key_id: StableId,
    pub trust_epoch: u64,
    pub issued_at_unix_seconds: u64,
    pub expires_at_unix_seconds: u64,
    pub nonce: Digest32,
    pub candidate_digest: Digest32,
    pub qualification_digest: Digest32,
    pub signature: [u8; 64],
}

pub struct QualifiedCandidateBuildRequestV1<'a> {
    pub source_snapshot: CognitiveSnapshotKeyV1,
    pub source_memory_snapshot: &'a CognitiveSnapshot,
    pub generation: Generation,
    pub predecessor_checkpoint_digest: Option<Digest32>,
    pub policy: &'a CompactionPolicyV3,
    pub semantic_payload: &'a CompactionSemanticPayloadV2,
    pub selector: &'a TrustedRetentionSelectorV1,
    pub selection_receipt: &'a SignedRetentionSelectionReceiptV1,
    pub generator: &'a TrustedSemanticGeneratorV1,
    pub generation_receipt: &'a SignedSemanticGenerationReceiptV1,
    pub tokenizer: &'a TrustedTokenizerV1,
    pub inputs: Vec<CompactionInputRecordV3>,
    pub verification_time_unix_seconds: u64,
}

pub fn build_qualified_candidate(
    request: QualifiedCandidateBuildRequestV1<'_>,
) -> Result<QualifiedCompactionCandidateV3, TrustedCompactionError> {
    request.selection_receipt.verify_current(
        request.selector,
        request.tokenizer,
        &request.source_snapshot,
        request.source_memory_snapshot,
        request.policy,
        &request.inputs,
        request.verification_time_unix_seconds,
    )?;
    request.generation_receipt.verify_current(
        request.generator,
        request.tokenizer,
        request.selection_receipt,
        &request.source_snapshot,
        request.source_memory_snapshot,
        request.policy,
        request.semantic_payload,
        request.verification_time_unix_seconds,
    )?;
    let tokenizer = request.tokenizer.kernel();
    qualified::build_qualified_candidate(
        request.source_snapshot,
        request.source_memory_snapshot,
        request.generation,
        request.predecessor_checkpoint_digest,
        request.policy,
        request.semantic_payload,
        &tokenizer,
        request.inputs,
    )
    .map_err(TrustedCompactionError::Kernel)
}

pub struct TrustedCompactionProofRequestV1<'a> {
    pub candidate: &'a QualifiedCompactionCandidateV3,
    pub evaluator: &'a TrustedCompactionEvaluatorV1,
    pub qualification: CompactionQualificationV3,
    pub evaluation_receipt: &'a SignedCompactionEvaluationReceiptV1,
    pub verification_time_unix_seconds: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TrustedCompactionProofV1 {
    pub proof: CompactionProofV2,
    pub witness: CompactionProofWitnessV1,
    pub evaluation_receipt_digest: Digest32,
    pub evaluator_key_id: StableId,
    pub evaluator_trust_epoch: u64,
    pub accepted_at_unix_seconds: u64,
}

pub fn prove_compaction(
    request: TrustedCompactionProofRequestV1<'_>,
) -> Result<TrustedCompactionProofV1, TrustedCompactionError> {
    request.evaluation_receipt.verify_current(
        request.evaluator,
        request.candidate,
        &request.qualification,
        request.verification_time_unix_seconds,
    )?;
    let witness = CompactionProofWitnessV1 {
        evaluator_verifying_key: request.evaluator.enrollment.verifying_key,
        qualification_signature: request.qualification.signature,
    };
    let evaluator = request.evaluator.kernel();
    let proof = qualified::prove_compaction(request.candidate, &evaluator, request.qualification)
        .map_err(TrustedCompactionError::Kernel)?;
    witness
        .verify_proof(&proof)
        .map_err(|_| TrustedCompactionError::BindingMismatch("proof witness"))?;
    Ok(TrustedCompactionProofV1 {
        proof,
        witness,
        evaluation_receipt_digest: request.evaluation_receipt.receipt_digest(),
        evaluator_key_id: request.evaluator.enrollment.key_id.clone(),
        evaluator_trust_epoch: request.evaluator.enrollment.trust_epoch,
        accepted_at_unix_seconds: request.verification_time_unix_seconds,
    })
}

#[must_use]
pub fn compaction_input_manifest_digest(inputs: &[CompactionInputRecordV3]) -> Digest32 {
    let mut digests = inputs
        .iter()
        .map(CompactionInputRecordV3::digest)
        .collect::<Vec<_>>();
    digests.sort();
    let mut bytes = Vec::new();
    bytes.extend_from_slice(INPUT_MANIFEST_DOMAIN);
    push_len(&mut bytes, digests.len());
    for digest in digests {
        push_digest(&mut bytes, digest);
    }
    Digest32::of_bytes(&bytes)
}

#[must_use]
pub fn compaction_qualification_digest(
    candidate_digest: Digest32,
    qualification: &CompactionQualificationV3,
) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(QUALIFICATION_DIGEST_DOMAIN);
    bytes.extend_from_slice(&qualification.signing_bytes(candidate_digest));
    bytes.extend_from_slice(&qualification.signature);
    Digest32::of_bytes(&bytes)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TrustedCompactionError {
    InvalidSchemaVersion,
    WrongTrustRole,
    InvalidTrustInterval,
    InvalidTrustRotation,
    InvalidTrustKey,
    TrustNotYetValid,
    TrustExpired,
    TrustRevoked,
    InvalidReceiptInterval,
    ReceiptExpired,
    EmptyDigest(&'static str),
    InvalidReplayNonce,
    InvalidSignature,
    BindingMismatch(&'static str),
    Kernel(QualifiedCompactionError),
}

impl fmt::Display for TrustedCompactionError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for TrustedCompactionError {}

impl From<QualifiedCompactionError> for TrustedCompactionError {
    fn from(error: QualifiedCompactionError) -> Self {
        Self::Kernel(error)
    }
}

#[allow(clippy::too_many_arguments)]
fn verify_receipt_header(
    enrollment: &TrustEnrollmentV1,
    schema_version: u32,
    key_id: &StableId,
    trust_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    nonce: Digest32,
    verification_or_acceptance_time: u64,
    historical: bool,
) -> Result<(), TrustedCompactionError> {
    if schema_version != COMPACTION_TRUST_SCHEMA_VERSION {
        return Err(TrustedCompactionError::InvalidSchemaVersion);
    }
    if key_id != &enrollment.key_id || trust_epoch != enrollment.trust_epoch {
        return Err(TrustedCompactionError::BindingMismatch("trust identity"));
    }
    if nonce.is_zero() {
        return Err(TrustedCompactionError::InvalidReplayNonce);
    }
    if historical {
        enrollment.validate_historical_receipt(
            issued_at,
            expires_at,
            verification_or_acceptance_time,
        )
    } else {
        enrollment.validate_current_receipt(issued_at, expires_at, verification_or_acceptance_time)
    }
}

fn verify_signature(
    enrollment: &TrustEnrollmentV1,
    message: &[u8],
    signature: &[u8; 64],
) -> Result<(), TrustedCompactionError> {
    VerifyingKey::from_bytes(&enrollment.verifying_key)
        .map_err(|_| TrustedCompactionError::InvalidTrustKey)?
        .verify_strict(message, &Signature::from_bytes(signature))
        .map_err(|_| TrustedCompactionError::InvalidSignature)
}

fn signed_digest(message: &[u8], signature: &[u8; 64]) -> Digest32 {
    let mut bytes = Vec::with_capacity(message.len().saturating_add(signature.len()));
    bytes.extend_from_slice(message);
    bytes.extend_from_slice(signature);
    Digest32::of_bytes(&bytes)
}

fn ensure_digest(label: &'static str, digest: Digest32) -> Result<(), TrustedCompactionError> {
    if digest.is_zero() {
        return Err(TrustedCompactionError::EmptyDigest(label));
    }
    Ok(())
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    push_len(bytes, raw.len());
    bytes.extend_from_slice(raw);
}

fn push_digest(bytes: &mut Vec<u8>, value: Digest32) {
    bytes.extend_from_slice(value.as_array());
}

fn push_len(bytes: &mut Vec<u8>, value: usize) {
    push_u64(bytes, u64::try_from(value).unwrap_or(u64::MAX));
}

fn push_u32(bytes: &mut Vec<u8>, value: u32) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

fn push_u64(bytes: &mut Vec<u8>, value: u64) {
    bytes.extend_from_slice(&value.to_be_bytes());
}

#[cfg(test)]
#[path = "trust_tests.rs"]
mod tests;

#[path = "trust/enrollment.rs"]
mod enrollment;
#[path = "trust/receipts.rs"]
mod receipts;
