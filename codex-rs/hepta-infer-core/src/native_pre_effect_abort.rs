//! One-way pre-effect compensation. Live tokens are never recoverable; only a
//! durable intent that already forbids effect entry retains a spent abort proof.

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::Event;
use super::NativeDispatch;
use super::NativeReservationState;
use super::NativeRunRecord;
use super::validate_digest;
use super::validate_identity;

/// Exact owner identity frozen before the first dispatch RPC. Its lifecycle
/// generation is the Fleet handoff generation, independent of worker spawn.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeOwnerDispatchBinding {
    pub run_id: String,
    pub pre_dispatch_revision: u64,
    pub dispatch_digest: String,
    pub generation: u64,
    pub context_digest: String,
    pub compilation_receipt_digest: String,
}

impl NativeOwnerDispatchBinding {
    pub(super) fn validate(&self, dispatch: &NativeDispatch) -> Result<(), Error> {
        validate_identity(&self.run_id, "native owner run")?;
        validate_digest(&self.dispatch_digest, "native owner dispatch")?;
        validate_digest(&self.context_digest, "native owner context")?;
        validate_digest(
            &self.compilation_receipt_digest,
            "native owner compilation receipt",
        )?;
        if self.pre_dispatch_revision == 0 || self.generation == 0 {
            return Err(Error::InvalidIdentity("native owner revision/generation"));
        }
        if dispatch.agent_run_id.as_deref() != Some(self.run_id.as_str())
            || dispatch.agent_dispatch_binding_digest.as_deref()
                != Some(self.dispatch_digest.as_str())
            || dispatch.agent_expected_dispatch_revision != Some(self.pre_dispatch_revision)
            || dispatch
                .codex_request_digest
                .as_ref()
                .is_some_and(|digest| digest != &self.dispatch_digest)
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(())
    }
}

/// Exact owner CAS target selected from a verified status observation before
/// compensation. Retaining it preserves an existing drain/deadline reason
/// even when the abort acknowledgement is lost and recovery resumes later.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeAbortOwnerAttempt {
    pub expected_revision: u64,
    pub cancel_reason: String,
}

impl NativeAbortOwnerAttempt {
    pub(super) fn validate(&self, owner: &NativeOwnerDispatchBinding) -> Result<(), Error> {
        let revision = Some(self.expected_revision);
        if revision != Some(owner.pre_dispatch_revision)
            && revision != owner.pre_dispatch_revision.checked_add(1)
            && revision != owner.pre_dispatch_revision.checked_add(2)
            && revision != owner.pre_dispatch_revision.checked_add(3)
        {
            return Err(Error::AssignmentMismatch);
        }
        if self.cancel_reason.trim().is_empty()
            || self.cancel_reason.len() > 512
            || self.cancel_reason.as_bytes().contains(&0)
        {
            return Err(Error::InvalidIdentity("native owner abort reason"));
        }
        Ok(())
    }
}

/// Ordinary owner cancellation at the exact ContextAttached successor. This is
/// evidence that owner dispatch never occurred, not an abort RPC acknowledgement.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCancelledOwnerPredecessor {
    pub revision: u64,
    pub cancel_reason: String,
}

impl NativeCancelledOwnerPredecessor {
    pub(super) fn validate(&self, owner: &NativeOwnerDispatchBinding) -> Result<(), Error> {
        if Some(self.revision) != owner.pre_dispatch_revision.checked_add(1) {
            return Err(Error::AssignmentMismatch);
        }
        if self.cancel_reason.trim().is_empty()
            || self.cancel_reason.len() > 512
            || self.cancel_reason.as_bytes().contains(&0)
        {
            return Err(Error::InvalidIdentity("native cancelled owner predecessor"));
        }
        Ok(())
    }
}

/// Proof owned only by the live process before physical effect entry. It cannot
/// be cloned, serialized, or reconstructed from a Dispatch journal event.
pub struct NativePreEffectAbortToken {
    request_id: String,
    dispatch_revision: u64,
    nonce: [u8; 32],
}

impl NativePreEffectAbortToken {
    pub fn proof_digest(&self) -> String {
        Digest32::of_bytes(&self.nonce).to_string()
    }

    /// Proof material for the exact owner abort transition, never effect entry.
    pub fn proof_nonce_hex(&self) -> String {
        encode_hex(&self.nonce)
    }
}

impl std::fmt::Debug for NativePreEffectAbortToken {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NativePreEffectAbortToken([LOCAL ONLY])")
    }
}

/// A consumed proof whose durable intent permanently forbids effect entry.
/// Recovery may replay this exact compensation, but cannot obtain a live token.
#[derive(Clone, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativePreparedAbortProof {
    nonce: [u8; 32],
}

impl NativePreparedAbortProof {
    pub fn proof_digest(&self) -> String {
        Digest32::of_bytes(&self.nonce).to_string()
    }

    pub fn proof_nonce_hex(&self) -> String {
        encode_hex(&self.nonce)
    }

    pub(super) fn validate(&self, dispatch: &NativeDispatch) -> Result<(), Error> {
        if self.nonce.iter().all(|byte| *byte == 0)
            || dispatch.pre_effect_abort_digest.as_deref() != Some(self.proof_digest().as_str())
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(())
    }
}

impl std::fmt::Debug for NativePreparedAbortProof {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NativePreparedAbortProof([SPENT ABORT ONLY])")
    }
}

impl DurableInferenceControl {
    /// Commit write-ahead dispatch and issue the one-shot live pre-effect proof.
    pub fn dispatch_native_with_pre_effect_abort(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
    ) -> Result<(NativeRunRecord, NativePreEffectAbortToken), Error> {
        self.dispatch_native_with_abort_owner(request_id, dispatch, /*owner_dispatch*/ None)
    }

    /// Persist the complete lifecycle owner together with the local dispatch,
    /// before either the owner RPC or physical App Server effect can begin.
    pub fn dispatch_native_with_pre_effect_abort_bound(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
        owner_dispatch: NativeOwnerDispatchBinding,
    ) -> Result<(NativeRunRecord, NativePreEffectAbortToken), Error> {
        self.dispatch_native_with_abort_owner(request_id, dispatch, Some(owner_dispatch))
    }

    fn dispatch_native_with_abort_owner(
        &mut self,
        request_id: &str,
        mut dispatch: NativeDispatch,
        owner_dispatch: Option<NativeOwnerDispatchBinding>,
    ) -> Result<(NativeRunRecord, NativePreEffectAbortToken), Error> {
        if dispatch.pre_effect_abort_digest.is_some() {
            return Err(Error::Conflict);
        }
        self.ensure_native_dispatch_space()?;
        let nonce = loop {
            let candidate = rand::random::<[u8; 32]>();
            if candidate.iter().any(|byte| *byte != 0) {
                break candidate;
            }
        };
        dispatch.pre_effect_abort_digest = Some(Digest32::of_bytes(&nonce).to_string());
        let record = self.commit_native(
            request_id,
            Event::Dispatch {
                request_id: request_id.to_string(),
                dispatch,
                owner_dispatch,
            },
        )?;
        Ok((
            record.clone(),
            NativePreEffectAbortToken {
                request_id: request_id.to_string(),
                dispatch_revision: record.revision,
                nonce,
            },
        ))
    }

    /// Consume the live proof and persist the irreversible abort intent before
    /// contacting the owner. Only the spent proof is recoverable afterward.
    pub fn prepare_native_abort_before_effect(
        &mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> Result<NativeRunRecord, Error> {
        self.validate_native_abort_token(&token)?;
        self.commit_native(
            &token.request_id,
            Event::PrepareAbortBeforeEffect {
                request_id: token.request_id.clone(),
                reason,
                proof: NativePreparedAbortProof { nonce: token.nonce },
            },
        )
    }

    /// Release local capacity after the trusted host has checked the exact owner
    /// abort acknowledgement. Repeating an already completed intent is a no-op.
    pub fn complete_native_abort_before_effect(
        &mut self,
        request_id: &str,
    ) -> Result<NativeRunRecord, Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.state == NativeReservationState::Released
            && !record.pre_effect_abort_pending
            && record.pre_effect_abort_proof.is_some()
            && record.pre_dispatch_stop.is_some()
        {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::CompleteAbortBeforeEffect {
                request_id: request_id.to_string(),
            },
        )
    }

    /// Persist the exact current owner CAS target before sending compensation.
    /// A later lifecycle transition may advance this target, never move it back
    /// or replace the reason at an already recorded revision.
    pub fn bind_native_abort_owner(
        &mut self,
        request_id: &str,
        attempt: NativeAbortOwnerAttempt,
    ) -> Result<NativeRunRecord, Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.pre_effect_abort_pending
            && record.pre_effect_abort_owner.as_ref() == Some(&attempt)
        {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::BindAbortOwner {
                request_id: request_id.to_string(),
                attempt,
            },
        )
    }

    /// Complete only after the trusted host validates ordinary cancellation of
    /// the exact undispatched owner predecessor. Retain that distinct evidence
    /// rather than inventing an abort RPC attempt or acknowledgement.
    pub fn complete_native_abort_before_owner_dispatch(
        &mut self,
        request_id: &str,
        predecessor: NativeCancelledOwnerPredecessor,
    ) -> Result<NativeRunRecord, Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.state == NativeReservationState::Released
            && record.pre_effect_abort_owner_predecessor.as_ref() == Some(&predecessor)
        {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::CompleteAbortBeforeOwnerDispatch {
                request_id: request_id.to_string(),
                predecessor,
            },
        )
    }

    /// Release only this local dispatch with its still-live proof. This does not
    /// cancel a remote winner; paired compensation uses the two-phase methods.
    pub fn abort_native_before_effect(
        &mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> Result<NativeRunRecord, Error> {
        self.validate_native_abort_token(&token)?;
        self.commit_native(
            &token.request_id,
            Event::AbortBeforeEffect {
                request_id: token.request_id.clone(),
                reason,
            },
        )
    }

    fn validate_native_abort_token(&self, token: &NativePreEffectAbortToken) -> Result<(), Error> {
        let record = self
            .native
            .records
            .get(&token.request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.state != NativeReservationState::Dispatching
            || record.revision != token.dispatch_revision
            || record.turn_id.is_some()
            || record.observation.is_some()
            || record.dispatch_rejection.is_some()
            || record.cancel_requested
            || record.pre_effect_abort_pending
            || record.pre_effect_abort_proof.is_some()
        {
            return Err(Error::InvalidTransition);
        }
        if record
            .dispatch
            .as_ref()
            .and_then(|dispatch| dispatch.pre_effect_abort_digest.as_deref())
            != Some(token.proof_digest().as_str())
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(())
    }
}

fn encode_hex(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut encoded = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        encoded.push(char::from(HEX[usize::from(byte >> 4)]));
        encoded.push(char::from(HEX[usize::from(byte & 0x0f)]));
    }
    encoded
}
