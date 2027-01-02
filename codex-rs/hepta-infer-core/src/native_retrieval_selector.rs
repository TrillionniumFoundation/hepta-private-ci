//! Versioned historical ACK binding written by the existing inference owner.
//!
//! The selector is an untrusted coordinate into a separate Ledger owner. This
//! journal proves when this process retained it relative to Dispatch/Started;
//! only a fresh query of the original Ledger can establish an active assignment.

use std::collections::BTreeMap;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::NativeRetrievalTerminalViewV1;
use super::native::NativePreEffectAbortToken;
use super::native::NativeReservationState;
use super::native::NativeRunRecord;
use super::retrieval::NativeRetrievalIntentV1;
use super::validate_digest;
use super::validate_identity;

pub(super) const JOURNAL_PREFIX: &str = "native-retrieval-selector-v1|";

/// Serializable coordinates, not an authenticated fact or a public constructor
/// for the borrowed terminal view. The Worker explicitly adapts its negotiated
/// Agentd response into this inference-domain transport shape.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetrievalAssignmentSelectorV1 {
    pub schema_version: u32,
    pub owner_agent_id: String,
    pub owner_generation: u64,
    pub publication_id: String,
    pub original_request_id: u64,
    pub ledger_binding_digest: String,
    pub record_id: String,
    pub episode_id: String,
    pub sequence: u64,
    pub event_digest: String,
    pub predecessor_chain_digest: String,
    pub chain_digest: String,
    pub context_exposed: bool,
    pub published_context_digest: Option<String>,
}

impl NativeRetrievalAssignmentSelectorV1 {
    fn validate_for(&self, record: &NativeRunRecord) -> Result<(), Error> {
        validate_identity(&self.owner_agent_id, "retrieval selector owner")?;
        if self.schema_version != 1
            || self.owner_generation == 0
            || self.sequence == 0
            || self.owner_agent_id != record.request.principal_id
            || self.owner_generation != record.request.worker_generation
        {
            return Err(Error::AssignmentMismatch);
        }
        for (value, name) in [
            (&self.publication_id, "retrieval publication"),
            (&self.ledger_binding_digest, "retrieval ledger binding"),
            (&self.event_digest, "retrieval assignment event"),
            (&self.chain_digest, "retrieval assignment chain"),
        ] {
            validate_digest(value, name)?;
        }
        if self.sequence == 1 {
            if self.predecessor_chain_digest != "0".repeat(64) {
                return Err(Error::AssignmentMismatch);
            }
        } else {
            validate_digest(&self.predecessor_chain_digest, "retrieval predecessor")?;
        }
        let publication = self
            .publication_id
            .parse::<Digest32>()
            .map_err(|_| Error::InvalidDigest("retrieval publication"))?;
        let mut identity = b"hepta.agentd.retrieval-assignment.v2".to_vec();
        identity.extend_from_slice(
            &u64::try_from(self.owner_agent_id.len())
                .map_err(|_| Error::ArithmeticOverflow)?
                .to_be_bytes(),
        );
        identity.extend_from_slice(self.owner_agent_id.as_bytes());
        identity.extend_from_slice(&self.owner_generation.to_be_bytes());
        identity.extend_from_slice(&self.original_request_id.to_be_bytes());
        identity.extend_from_slice(publication.as_array());
        if self.record_id != format!("retrieval-assignment-v2:{}", Digest32::of_bytes(&identity))
            || self.episode_id
                != format!(
                    "retrieval-episode-v2:{}:{}",
                    self.original_request_id, self.publication_id
                )
            || self.context_exposed != self.published_context_digest.is_some()
        {
            return Err(Error::AssignmentMismatch);
        }
        let dispatch = record.dispatch.as_ref().ok_or(Error::InvalidTransition)?;
        let context = dispatch
            .owner_context_digest
            .as_ref()
            .ok_or(Error::AssignmentMismatch)?;
        validate_digest(context, "native owner context")?;
        if let Some(published) = &self.published_context_digest {
            validate_digest(published, "retrieval published context")?;
            if published != context {
                return Err(Error::AssignmentMismatch);
            }
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct NativeRetrievalBindingV1 {
    schema_version: u32,
    request_id: String,
    dispatch_revision: u64,
    native_request_digest: String,
    native_dispatch_digest: String,
    owner_context_digest: String,
    selector: NativeRetrievalAssignmentSelectorV1,
}

impl NativeRetrievalBindingV1 {
    fn new(
        record: &NativeRunRecord,
        selector: NativeRetrievalAssignmentSelectorV1,
    ) -> Result<Self, Error> {
        selector.validate_for(record)?;
        let dispatch = record.dispatch.as_ref().ok_or(Error::InvalidTransition)?;
        Ok(Self {
            schema_version: 1,
            request_id: record.request.request_id.clone(),
            dispatch_revision: record.revision,
            native_request_digest: json_digest(&record.request)?.to_string(),
            native_dispatch_digest: json_digest(dispatch)?.to_string(),
            owner_context_digest: dispatch
                .owner_context_digest
                .clone()
                .ok_or(Error::AssignmentMismatch)?,
            selector,
        })
    }

    fn validate_record(&self, record: &NativeRunRecord) -> Result<(), Error> {
        self.selector.validate_for(record)?;
        let dispatch = record.dispatch.as_ref().ok_or(Error::InvalidTransition)?;
        if self.schema_version != 1
            || self.request_id != record.request.request_id
            || self.native_request_digest != json_digest(&record.request)?.to_string()
            || self.native_dispatch_digest != json_digest(dispatch)?.to_string()
            || Some(self.owner_context_digest.as_str()) != dispatch.owner_context_digest.as_deref()
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(())
    }

    fn digest(&self) -> Result<Digest32, Error> {
        if self.schema_version != 1 {
            return Err(Error::CorruptJournal("retrieval selector schema"));
        }
        codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1(
            &self.request_id,
            self.dispatch_revision,
            &self.native_request_digest,
            &self.native_dispatch_digest,
            &self.owner_context_digest,
            &self.selector,
        )
        .map_err(|_| Error::CorruptJournal("retrieval selector encode"))
    }
}

#[derive(Debug, Default, Eq, PartialEq)]
pub(super) struct NativeRetrievalSelectorJournal {
    records: BTreeMap<String, NativeRetrievalBindingV1>,
}

impl NativeRetrievalSelectorJournal {
    pub(super) fn is_empty(&self) -> bool {
        self.records.is_empty()
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        records: &BTreeMap<String, NativeRunRecord>,
        typed_retrieval: &BTreeMap<String, NativeRetrievalIntentV1>,
    ) -> Result<(), Error> {
        let binding = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("retrieval selector decode"))?;
        if self.validate_binding(&binding, records, typed_retrieval)? {
            self.records.insert(binding.request_id.clone(), binding);
        }
        Ok(())
    }

    /// Validate against the current owner without copying its historical index.
    /// `true` requires one insertion; an exact existing binding is read-only.
    fn validate_binding(
        &self,
        binding: &NativeRetrievalBindingV1,
        records: &BTreeMap<String, NativeRunRecord>,
        typed_retrieval: &BTreeMap<String, NativeRetrievalIntentV1>,
    ) -> Result<bool, Error> {
        // Dispatching alone cannot admit a dedicated retrieval preparation
        // into the older publication-selector journal domain.
        if typed_retrieval.contains_key(&binding.request_id) {
            return Err(Error::InvalidTransition);
        }
        let record = records
            .get(&binding.request_id)
            .ok_or(Error::RequestNotFound)?;
        require_pre_effect_record(record, binding.dispatch_revision)?;
        binding.validate_record(record)?;
        if let Some(previous) = self.records.get(&binding.request_id) {
            return if previous == binding {
                Ok(false)
            } else {
                Err(Error::Conflict)
            };
        }
        // Every entry requires an existing bounded native request. One request
        // has one immutable binding, so this index cannot outgrow that owner.
        Ok(true)
    }
}

/// The terminal view and selector event are borrowed from one existing native
/// owner. The separate Ledger binding remains a lookup coordinate until the
/// original configured Ledger owner observes it again.
#[derive(Debug)]
pub struct NativeRetrievalAssignmentTerminalViewV1<'owner> {
    terminal: NativeRetrievalTerminalViewV1<'owner>,
    binding: &'owner NativeRetrievalBindingV1,
    binding_digest: Digest32,
}

impl<'owner> NativeRetrievalAssignmentTerminalViewV1<'owner> {
    pub fn terminal(&self) -> &NativeRetrievalTerminalViewV1<'owner> {
        &self.terminal
    }

    pub fn selector(&self) -> &'owner NativeRetrievalAssignmentSelectorV1 {
        &self.binding.selector
    }

    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }

    pub fn dispatch_revision(&self) -> u64 {
        self.binding.dispatch_revision
    }

    pub fn native_request_digest(&self) -> &str {
        &self.binding.native_request_digest
    }

    pub fn native_dispatch_digest(&self) -> &str {
        &self.binding.native_dispatch_digest
    }
}

impl DurableInferenceControl {
    /// Persist the negotiated ACK through this same journal before any Started
    /// event. A shared borrow of the original live-owner token preserves the
    /// caller's ability to abort before the external effect. No native revision
    /// is changed and no new physical-send permission is created.
    pub fn retain_native_retrieval_selector(
        &mut self,
        token: &NativePreEffectAbortToken,
        selector: NativeRetrievalAssignmentSelectorV1,
    ) -> Result<Digest32, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if !Arc::ptr_eq(&self.native.instance, &token.journal_instance) {
            return Err(Error::InvalidTransition);
        }
        let record = self
            .native
            .records
            .get(&token.request_id)
            .ok_or(Error::RequestNotFound)?;
        require_pre_effect_record(record, token.dispatch_revision)?;
        let binding = NativeRetrievalBindingV1::new(record, selector)?;
        let is_new = self.retrieval_selectors.validate_binding(
            &binding,
            &self.native.records,
            &self.native_retrieval.records,
        )?;
        let digest = binding.digest()?;
        if !is_new {
            return Ok(digest);
        }
        let json = serde_json::to_string(&binding)
            .map_err(|_| Error::CorruptJournal("retrieval selector encode"))?;
        self.append(&format!("{JOURNAL_PREFIX}{json}\n"))?;
        self.retrieval_selectors
            .records
            .insert(binding.request_id.clone(), binding);
        Ok(digest)
    }

    /// Exact lookup by native request identity, not a context-digest scan. This
    /// historical digest alone conveys neither terminality nor active Ledger state.
    pub fn native_retrieval_selector_binding_digest(
        &self,
        request_id: &str,
    ) -> Result<Digest32, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        self.retrieval_selectors
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?
            .digest()
    }

    pub fn current_native_retrieval_assignment_terminal(
        &self,
        request_id: &str,
        expected_physical_record_digest: Digest32,
        expected_binding_digest: Digest32,
    ) -> Result<NativeRetrievalAssignmentTerminalViewV1<'_>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        if expected_binding_digest.is_zero() {
            return Err(Error::InvalidDigest("retrieval selector binding"));
        }
        let binding = self
            .retrieval_selectors
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        let digest = binding.digest()?;
        if digest != expected_binding_digest {
            return Err(Error::Conflict);
        }
        let context = binding
            .owner_context_digest
            .parse::<Digest32>()
            .map_err(|_| Error::InvalidDigest("retrieval selector context"))?;
        let terminal = self.current_native_retrieval_terminal(
            request_id,
            expected_physical_record_digest,
            context,
        )?;
        binding.validate_record(terminal.record())?;
        if binding.dispatch_revision >= terminal.started_revision() {
            return Err(Error::TerminalObservationMissing);
        }
        Ok(NativeRetrievalAssignmentTerminalViewV1 {
            terminal,
            binding,
            binding_digest: digest,
        })
    }
}

fn require_pre_effect_record(record: &NativeRunRecord, revision: u64) -> Result<(), Error> {
    if record.state != NativeReservationState::Dispatching
        || record.revision != revision
        || record.turn_id.is_some()
        || record.observation.is_some()
        || record.dispatch_rejection.is_some()
        || record.cancel_requested
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

fn json_digest(value: &impl Serialize) -> Result<Digest32, Error> {
    serde_json::to_vec(value)
        .map(|bytes| Digest32::of_bytes(&bytes))
        .map_err(|_| Error::CorruptJournal("retrieval selector binding encode"))
}

#[cfg(test)]
#[path = "native_retrieval_selector_tests.rs"]
mod tests;
