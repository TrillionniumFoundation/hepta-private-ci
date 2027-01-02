//! Bounded, owner-local input commitments for the staged reservation protocol.
//!
//! These public values are assertions, like the other pure-core record types.
//! They authenticate no signer, grant no execution or training authority and do
//! not prove that no earlier physical work occurred. Production admission and
//! a fresh, non-reconstructible worker capability require separate integration.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::LedgerError;

/// Exact commitments to the bounded structured policy input, its original
/// capture and RunStart owners, and the frozen canonical execution context.
/// Original bytes remain at the capture owner; they are not copied into the
/// 64 KiB learning-ledger event. This profile does not cover all seven inputs.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InputReservationContextV1 {
    pub ledger_binding: Digest32,
    pub predecessor_chain_digest: Digest32,
    pub run_start_owner: StableId,
    pub run_start_sequence: u64,
    pub run_start_record_digest: Digest32,
    pub run_start_chain_digest: Digest32,
    pub run_start_authentication_digest: Digest32,
    pub capture_scope_digest: Digest32,
    pub capture_sequence: u64,
    pub capture_record_digest: Digest32,
    pub capture_chain_digest: Digest32,
    pub request_bytes: u32,
    pub request_digest: Digest32,
    pub run_context_bytes: u32,
    pub run_context_digest: Digest32,
    pub run_snapshot_digest: Digest32,
    pub objective_digest: Digest32,
    pub policy_digest: Digest32,
    pub input_profile_digest: Digest32,
    pub budget_digest: Digest32,
    pub lifecycle_fence_digest: Digest32,
    pub authority_epoch: u64,
    pub lifecycle_generation: u64,
}

/// An immutable reservation fact, permanently unique by episode/run ID in the
/// original ledger. Authentication metadata requires a real signed-evidence
/// verifier before production append; constructing this value is not proof.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthenticatedInputReservationRecordV1 {
    pub record_id: StableId,
    pub episode_id: StableId,
    pub context: InputReservationContextV1,
    pub generator_id: StableId,
    pub generator_controller_id: StableId,
    pub generator_credential_chain_digest: Digest32,
    pub generator_signing_key_digest: Digest32,
    pub generator_scope_digest: Digest32,
    pub generator_authority_epoch: u64,
    pub trust_distribution_digest: Digest32,
    pub trust_generation: u64,
    pub authentication_digest: Digest32,
}

impl InputReservationContextV1 {
    pub(crate) fn validate_structure(&self) -> Result<(), LedgerError> {
        let c = self;
        if c.input_profile_digest != Digest32::of_bytes(b"hepta.agentd.durable-invocation-input.v1")
            || c.run_start_sequence == 0
            || c.capture_sequence == 0
            || c.authority_epoch == 0
            || c.lifecycle_generation == 0
        {
            return Err(LedgerError::InputReservationBinding);
        }
        if !(1..=64 * 1024).contains(&c.request_bytes)
            || !(1..=64 * 1024).contains(&c.run_context_bytes)
        {
            return Err(LedgerError::InputReservationCapacity);
        }
        // A zero predecessor is valid only at genesis; the core checks exact
        // equality with its original head before admitting a new reservation.
        for digest in [
            c.ledger_binding,
            c.run_start_record_digest,
            c.run_start_chain_digest,
            c.run_start_authentication_digest,
            c.capture_scope_digest,
            c.capture_record_digest,
            c.capture_chain_digest,
            c.request_digest,
            c.run_context_digest,
            c.run_snapshot_digest,
            c.objective_digest,
            c.policy_digest,
            c.budget_digest,
            c.lifecycle_fence_digest,
        ] {
            if digest.is_zero() {
                return Err(LedgerError::EmptyDigest("input reservation commitment"));
            }
        }
        Ok(())
    }
}

impl AuthenticatedInputReservationRecordV1 {
    pub(crate) fn validate_structure(&self) -> Result<(), LedgerError> {
        // Preserve the original header-before-length/digest error precedence.
        if self.generator_authority_epoch == 0 || self.trust_generation == 0 {
            return Err(LedgerError::InputReservationBinding);
        }
        self.context.validate_structure()?;
        for digest in [
            self.generator_credential_chain_digest,
            self.generator_signing_key_digest,
            self.generator_scope_digest,
            self.trust_distribution_digest,
            self.authentication_digest,
        ] {
            if digest.is_zero() {
                return Err(LedgerError::EmptyDigest("input reservation commitment"));
            }
        }
        Ok(())
    }
}

pub(crate) fn encode_reservation(
    bytes: &mut Vec<u8>,
    value: &AuthenticatedInputReservationRecordV1,
) {
    push_id(bytes, &value.record_id);
    push_id(bytes, &value.episode_id);
    encode_context(bytes, &value.context);
    push_id(bytes, &value.generator_id);
    push_id(bytes, &value.generator_controller_id);
    for digest in [
        value.generator_credential_chain_digest,
        value.generator_signing_key_digest,
        value.generator_scope_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&value.generator_authority_epoch.to_be_bytes());
    bytes.extend_from_slice(value.trust_distribution_digest.as_array());
    bytes.extend_from_slice(&value.trust_generation.to_be_bytes());
    bytes.extend_from_slice(value.authentication_digest.as_array());
}

pub(crate) fn encode_context(bytes: &mut Vec<u8>, c: &InputReservationContextV1) {
    bytes.extend_from_slice(c.ledger_binding.as_array());
    bytes.extend_from_slice(c.predecessor_chain_digest.as_array());
    push_id(bytes, &c.run_start_owner);
    bytes.extend_from_slice(&c.run_start_sequence.to_be_bytes());
    for digest in [
        c.run_start_record_digest,
        c.run_start_chain_digest,
        c.run_start_authentication_digest,
        c.capture_scope_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&c.capture_sequence.to_be_bytes());
    bytes.extend_from_slice(c.capture_record_digest.as_array());
    bytes.extend_from_slice(c.capture_chain_digest.as_array());
    bytes.extend_from_slice(&c.request_bytes.to_be_bytes());
    bytes.extend_from_slice(c.request_digest.as_array());
    bytes.extend_from_slice(&c.run_context_bytes.to_be_bytes());
    for digest in [
        c.run_context_digest,
        c.run_snapshot_digest,
        c.objective_digest,
        c.policy_digest,
        c.input_profile_digest,
        c.budget_digest,
        c.lifecycle_fence_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&c.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&c.lifecycle_generation.to_be_bytes());
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let value = value.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u32).to_be_bytes());
    bytes.extend_from_slice(value);
}
