//! Strict replay and bounded transitions for the Neuron-only journal namespace.

use std::collections::BTreeMap;
use std::sync::Arc;

use serde::Deserialize;
use serde::Serialize;

use super::super::Error;
use super::super::validate_digest;
use super::super::validate_identity;
use super::NeuronFeatureBindingV1;
use super::wire::TerminalWire;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureTerminalStatusV1;

pub(crate) const JOURNAL_PREFIX: &str = "neuron-feature-v1|";
pub(crate) const MAX_FRAME_BYTES: u64 = 32 * 1024;

/// Structural audit evidence. Deserialization or replay does not verify a
/// signature, consume a nonce or produce a live FinalUse token.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureDispatchEvidenceV1 {
    pub intent_digest: String,
    pub final_use_binding_sha256: String,
    pub signer_id: String,
    pub grant_id: String,
    pub authority_epoch: u64,
    pub claim_revocation_revision: u64,
    pub claim_revocation_head_sha256: String,
    pub claim_witness_sha256: String,
    pub entry_revocation_revision: u64,
    pub entry_witness_sha256: String,
    pub verified_at_unix_ms: u64,
}

impl NeuronFeatureDispatchEvidenceV1 {
    fn validate(&self, record: &NeuronFeatureRecordV1) -> Result<(), Error> {
        for value in [
            &self.intent_digest,
            &self.final_use_binding_sha256,
            &self.claim_revocation_head_sha256,
            &self.claim_witness_sha256,
            &self.entry_witness_sha256,
        ] {
            validate_digest(value, "neuron dispatch evidence")?;
        }
        for value in [&self.signer_id, &self.grant_id] {
            if value.is_empty()
                || value.len() > 128
                || !value
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"_-.:/".contains(&byte))
            {
                return Err(Error::InvalidIdentity("neuron authority evidence"));
            }
        }
        if self.intent_digest != record.binding.intent_digest(record.revision)?.to_string()
            || self.authority_epoch != record.binding.context().authority_epoch
            || self.claim_revocation_revision == 0
            || self.entry_revocation_revision < self.claim_revocation_revision
        {
            return Err(Error::AssignmentMismatch);
        }
        record.binding.validate_time(self.verified_at_unix_ms)
    }
}

/// A live local owner observed that its Driver entry was never crossed.
/// This is not a provider cancellation, a token measurement or a quota refund.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NeuronFeatureNoEffectReasonV1 {
    CurrentOwnerChanged,
    DeadlineExpired,
    WorkerPreflight,
    LocalPanicBeforeDriver,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronFeatureStateV1 {
    Assigned,
    Dispatching,
    Indeterminate,
    Completed,
    Failed,
    Cancelled,
    CancelledBeforeDispatch,
    ClosedBeforeEffect,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureRecordV1 {
    pub(super) binding: NeuronFeatureBindingV1,
    pub(super) revision: u64,
    pub(super) state: NeuronFeatureStateV1,
    pub(super) dispatch: Option<NeuronFeatureDispatchEvidenceV1>,
    pub(super) terminal: Option<TerminalWire>,
    pub(super) no_effect_reason: Option<NeuronFeatureNoEffectReasonV1>,
}

impl NeuronFeatureRecordV1 {
    pub fn binding(&self) -> &NeuronFeatureBindingV1 {
        &self.binding
    }
    pub fn revision(&self) -> u64 {
        self.revision
    }
    pub fn state(&self) -> NeuronFeatureStateV1 {
        self.state
    }
    pub fn dispatch_evidence(&self) -> Option<&NeuronFeatureDispatchEvidenceV1> {
        self.dispatch.as_ref()
    }
    pub fn terminal_receipt(&self) -> Result<Option<NeuronFeatureReceiptV1>, Error> {
        self.terminal
            .as_ref()
            .map(|terminal| terminal.receipt(&self.binding.request()?, self.binding.runtime()?))
            .transpose()
    }
    pub fn no_effect_reason(&self) -> Option<NeuronFeatureNoEffectReasonV1> {
        self.no_effect_reason
    }
    pub fn observed_tokens(&self) -> Option<u32> {
        self.terminal
            .as_ref()
            .and_then(|terminal| terminal.observed_tokens)
    }
    pub fn observed_usage_units(&self) -> Option<u64> {
        self.terminal
            .as_ref()
            .and_then(|terminal| terminal.observed_usage_units)
    }
    fn reserved_bytes(&self) -> u64 {
        let frames = match self.state {
            NeuronFeatureStateV1::Assigned => 3,
            NeuronFeatureStateV1::Dispatching => 2,
            NeuronFeatureStateV1::Indeterminate => 1,
            NeuronFeatureStateV1::Completed
            | NeuronFeatureStateV1::Failed
            | NeuronFeatureStateV1::Cancelled
            | NeuronFeatureStateV1::CancelledBeforeDispatch
            | NeuronFeatureStateV1::ClosedBeforeEffect => 0,
        };
        frames * MAX_FRAME_BYTES
    }
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) enum Event {
    Admit {
        binding: Box<NeuronFeatureBindingV1>,
    },
    Dispatch {
        request_id: String,
        expected_revision: u64,
        evidence: NeuronFeatureDispatchEvidenceV1,
    },
    Indeterminate {
        request_id: String,
        expected_revision: u64,
    },
    CancelBeforeDispatch {
        request_id: String,
        expected_revision: u64,
    },
    CloseBeforeEffect {
        request_id: String,
        expected_revision: u64,
        reason: NeuronFeatureNoEffectReasonV1,
    },
    Finish {
        request_id: String,
        expected_revision: u64,
        terminal: TerminalWire,
    },
}

impl Event {
    pub(super) fn request_id(&self) -> Result<String, Error> {
        match self {
            Self::Admit { binding } => binding.request_id(),
            Self::Dispatch { request_id, .. }
            | Self::Indeterminate { request_id, .. }
            | Self::CancelBeforeDispatch { request_id, .. }
            | Self::CloseBeforeEffect { request_id, .. }
            | Self::Finish { request_id, .. } => Ok(request_id.clone()),
        }
    }
    pub(super) fn encode(&self) -> Result<String, Error> {
        let json =
            serde_json::to_string(self).map_err(|_| Error::CorruptJournal("neuron event"))?;
        let encoded = format!("{JOURNAL_PREFIX}{json}\n");
        if encoded.len() as u64 > MAX_FRAME_BYTES {
            return Err(Error::CapacityExceeded);
        }
        Ok(encoded)
    }
}

#[derive(Debug, Default)]
pub(crate) struct NeuronJournal {
    // Never encoded. Every actual open/replay creates a new live incarnation.
    pub(super) instance: Arc<()>,
    pub(crate) records: BTreeMap<String, NeuronFeatureRecordV1>,
    pub(crate) reservation_owners: BTreeMap<String, String>,
    pending_bytes: u64,
}

pub(super) struct Staged {
    pub(super) request_id: String,
    pub(super) record: NeuronFeatureRecordV1,
    pub(super) pending_bytes: u64,
}

impl NeuronJournal {
    pub(crate) fn pending_completion_bytes(&self) -> u64 {
        self.pending_bytes
    }

    pub(crate) fn replay(&mut self, json: &str) -> Result<String, Error> {
        if json.len() as u64 + JOURNAL_PREFIX.len() as u64 + 1 > MAX_FRAME_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let event: Event =
            serde_json::from_str(json).map_err(|_| Error::CorruptJournal("neuron JSON"))?;
        let staged = self.stage(&event)?;
        let request_id = staged.request_id.clone();
        self.publish(staged);
        Ok(request_id)
    }

    pub(super) fn stage(&self, event: &Event) -> Result<Staged, Error> {
        let request_id = event.request_id()?;
        validate_identity(&request_id, "neuron request")?;
        let previous = self.records.get(&request_id);
        let record = match event {
            Event::Admit { binding } => {
                binding.validate()?;
                if previous.is_some()
                    || self
                        .reservation_owners
                        .contains_key(&binding.context().reservation_id)
                {
                    return Err(Error::Conflict);
                }
                NeuronFeatureRecordV1 {
                    binding: binding.as_ref().clone(),
                    revision: 1,
                    state: NeuronFeatureStateV1::Assigned,
                    dispatch: None,
                    terminal: None,
                    no_effect_reason: None,
                }
            }
            Event::Dispatch { .. }
            | Event::Indeterminate { .. }
            | Event::CancelBeforeDispatch { .. }
            | Event::CloseBeforeEffect { .. }
            | Event::Finish { .. } => {
                let mut record = previous.cloned().ok_or(Error::RequestNotFound)?;
                apply_transition(&mut record, event)?;
                record
            }
        };
        let pending_bytes = self
            .pending_bytes
            .checked_sub(previous.map_or(/*default*/ 0, NeuronFeatureRecordV1::reserved_bytes))
            .and_then(|bytes| bytes.checked_add(record.reserved_bytes()))
            .ok_or(Error::ArithmeticOverflow)?;
        Ok(Staged {
            request_id,
            record,
            pending_bytes,
        })
    }

    pub(super) fn publish(&mut self, staged: Staged) {
        self.reservation_owners.insert(
            staged.record.binding.context().reservation_id.clone(),
            staged.request_id.clone(),
        );
        self.pending_bytes = staged.pending_bytes;
        self.records.insert(staged.request_id, staged.record);
    }
}

fn apply_transition(record: &mut NeuronFeatureRecordV1, event: &Event) -> Result<(), Error> {
    let expected_revision = match event {
        Event::Admit { .. } => return Err(Error::Conflict),
        Event::Dispatch {
            expected_revision, ..
        }
        | Event::Indeterminate {
            expected_revision, ..
        }
        | Event::CancelBeforeDispatch {
            expected_revision, ..
        }
        | Event::CloseBeforeEffect {
            expected_revision, ..
        }
        | Event::Finish {
            expected_revision, ..
        } => *expected_revision,
    };
    if record.revision != expected_revision {
        return Err(Error::StaleRevision);
    }
    match event {
        Event::Dispatch { evidence, .. } => {
            if record.state != NeuronFeatureStateV1::Assigned {
                return Err(Error::InvalidTransition);
            }
            evidence.validate(record)?;
            record.dispatch = Some(evidence.clone());
            record.state = NeuronFeatureStateV1::Dispatching;
        }
        Event::Indeterminate { .. } => {
            if record.state != NeuronFeatureStateV1::Dispatching {
                return Err(Error::InvalidTransition);
            }
            record.state = NeuronFeatureStateV1::Indeterminate;
        }
        Event::CancelBeforeDispatch { .. } => {
            if record.state != NeuronFeatureStateV1::Assigned {
                return Err(Error::InvalidTransition);
            }
            record.state = NeuronFeatureStateV1::CancelledBeforeDispatch;
        }
        Event::CloseBeforeEffect { reason, .. } => {
            if record.state != NeuronFeatureStateV1::Dispatching {
                return Err(Error::InvalidTransition);
            }
            record.state = NeuronFeatureStateV1::ClosedBeforeEffect;
            record.no_effect_reason = Some(*reason);
        }
        Event::Finish { terminal, .. } => {
            if !matches!(
                record.state,
                NeuronFeatureStateV1::Dispatching | NeuronFeatureStateV1::Indeterminate
            ) {
                return Err(Error::InvalidTransition);
            }
            let context = record.binding.context();
            if terminal
                .observed_tokens
                .is_some_and(|tokens| tokens > context.maximum_tokens)
                || terminal
                    .observed_usage_units
                    .is_some_and(|units| units > context.quota_units)
            {
                return Err(Error::UsageExceeded);
            }
            let receipt =
                terminal.receipt(&record.binding.request()?, record.binding.runtime()?)?;
            record.state = match receipt.status {
                NeuronFeatureTerminalStatusV1::Succeeded => NeuronFeatureStateV1::Completed,
                NeuronFeatureTerminalStatusV1::Failed => NeuronFeatureStateV1::Failed,
                NeuronFeatureTerminalStatusV1::Cancelled => NeuronFeatureStateV1::Cancelled,
                NeuronFeatureTerminalStatusV1::Indeterminate => {
                    return Err(Error::TerminalObservationMissing);
                }
            };
            record.terminal = Some(terminal.clone());
        }
        Event::Admit { .. } => return Err(Error::Conflict),
    }
    record.revision = record
        .revision
        .checked_add(/*rhs*/ 1)
        .ok_or(Error::ArithmeticOverflow)?;
    Ok(())
}
