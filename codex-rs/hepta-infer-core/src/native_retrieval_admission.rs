//! Atomic native reservation plus retrieval intent in the original journal.
//! This profile deliberately cannot use the legacy native dispatch/stop path.
//! It preserves an unresolved first attempt; Agentd permission, ACK recovery,
//! exact Context delivery and the physical turn remain host responsibilities.
use std::collections::BTreeMap;
use std::sync::Arc;

use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::native::NativeJournal;
use super::native::NativeRequest;
use super::native::NativeReservationState;
use super::native::NativeRunRecord;

#[path = "native_retrieval_admission_types.rs"]
mod types;
pub use types::NativeRetrievalAdmissionV1;
pub use types::NativeRetrievalFirstAttemptV1;
pub use types::NativeRetrievalInputV1;
pub use types::NativeRetrievalIntentV1;
#[path = "native_retrieval_exchange.rs"]
mod exchange;
pub use exchange::NativeRetrievalExchangeKindV1;
pub use exchange::NativeRetrievalExchangeTicketV1;
pub use exchange::NativeRetrievalExchangeV1;
pub use exchange::NativeRetrievalReplyReceiptV1;
pub(super) const EXCHANGE_JOURNAL_PREFIX: &str = exchange::JOURNAL_PREFIX;
#[path = "native_retrieval_delivery.rs"]
mod delivery;
pub use delivery::NativeRetrievalDispatchInputV1;
pub use delivery::NativeRetrievalPreparedDispatchV1;
pub use delivery::NativeRetrievalPreparedV1;
pub use delivery::NativeRetrievalSendProofV1;
pub(super) const DELIVERY_JOURNAL_PREFIX: &str = delivery::JOURNAL_PREFIX;

pub(super) const JOURNAL_PREFIX: &str = "native-retrieval-v1|";
const MAX_EVENT_BYTES: usize = 64 * 1024;
// Before the first exchange, retain the original conservative recovery budget.
// Exchange custody replaces it with explicit pending-reply byte reservations;
// this never releases a native slot, an execution obligation, or a charge.
const PENDING_RECOVERY_BYTES: u64 = 6 * 64 * 1024 + 4096;

#[derive(Clone, Debug)]
pub(super) struct NativeRetrievalJournal {
    pub(super) records: BTreeMap<String, NativeRetrievalIntentV1>,
    identity: Arc<()>,
    exchanges: BTreeMap<String, Vec<NativeRetrievalExchangeV1>>,
    deliveries: BTreeMap<String, NativeRetrievalPreparedDispatchV1>,
}

impl Default for NativeRetrievalJournal {
    fn default() -> Self {
        Self {
            records: BTreeMap::new(),
            identity: Arc::new(()),
            exchanges: BTreeMap::new(),
            deliveries: BTreeMap::new(),
        }
    }
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Admit {
        request: NativeRequest,
        input: NativeRetrievalInputV1,
        maximum_in_flight: usize,
        operation_id: String,
        retrieval_request_digest: String,
        intent_digest: String,
    },
}

impl DurableInferenceControl {
    /// Persist both facts in one append/fsync, before any Memory I/O. A legacy
    /// Reserved record cannot be upgraded because its earlier I/O is unknown.
    /// Existing, including cold recovery, returns facts without a fresh token.
    pub fn reserve_native_retrieval_v1(
        &mut self,
        request: &NativeRequest,
        input: &NativeRetrievalInputV1,
        maximum_in_flight: usize,
    ) -> Result<NativeRetrievalAdmissionV1, Error> {
        self.require_retrieval_writer()?;
        let expected = types::intent(request, input, maximum_in_flight)?;
        if let Some(previous) = self.native_retrieval_intent_v1(&request.request_id)? {
            return if previous == &expected {
                Ok(NativeRetrievalAdmissionV1::Existing(previous.clone()))
            } else {
                Err(Error::Conflict)
            };
        }
        if self.records.contains_key(&request.request_id)
            || self.native.records.contains_key(&request.request_id)
            || self.neuron.records.contains_key(&request.request_id)
            || self.generation.records.contains_key(&request.request_id)
        {
            return Err(Error::Conflict);
        }
        if self.records.len()
            + self.native.records.len()
            + self.neuron.records.len()
            + self.generation.records.len()
            >= self.capacity
        {
            return Err(Error::CapacityExceeded);
        }
        self.ensure_native_dispatch_space()?;
        let event = Event::Admit {
            request: expected.request.clone(),
            input: expected.input.clone(),
            maximum_in_flight,
            operation_id: expected.operation_id.clone(),
            retrieval_request_digest: expected.retrieval_request_digest.clone(),
            intent_digest: expected.intent_digest.clone(),
        };
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).map_err(|_| Error::CorruptJournal("retrieval encode"))?
        );
        if encoded.len() > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let mut next_native = self.native.clone();
        let mut next_retrieval = self.native_retrieval.clone();
        next_retrieval.apply(event, &mut next_native)?;
        let headroom_after = super::maintenance::required_headroom(&self.records, &next_native)?;
        self.append_with_retrieval_budget(
            &encoded,
            headroom_after,
            next_retrieval.pending_response_bytes(),
        )?;
        self.reserved_headroom_bytes = headroom_after;
        self.native = next_native;
        self.native_retrieval = next_retrieval;
        Ok(NativeRetrievalAdmissionV1::Fresh(
            NativeRetrievalFirstAttemptV1 {
                owner: Arc::clone(&self.native_retrieval.identity),
                intent: expected,
            },
        ))
    }

    /// Original read-only facts, including after reopen. None does not prove
    /// that a Memory attempt did not happen and never grants redispatch.
    pub fn native_retrieval_intent_v1(
        &self,
        request_id: &str,
    ) -> Result<Option<&NativeRetrievalIntentV1>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        let Some(intent) = self.native_retrieval.records.get(request_id) else {
            return Ok(None);
        };
        self.native_retrieval
            .validate_native_record(intent, &self.native.records)?;
        Ok(Some(intent))
    }

    /// Consume the local handoff immediately before the host's first retrieval.
    /// Even a scope error consumes it. Returned facts are not a context lease,
    /// current Agentd permission or proof that Memory executed successfully.
    pub fn consume_native_retrieval_attempt_v1(
        &self,
        first: NativeRetrievalFirstAttemptV1,
        expected_request: &NativeRequest,
        expected_operation_id: &str,
    ) -> Result<NativeRetrievalIntentV1, Error> {
        self.require_retrieval_writer()?;
        if !Arc::ptr_eq(&first.owner, &self.native_retrieval.identity)
            || first.intent.request() != expected_request
            || first.intent.operation_id() != expected_operation_id
        {
            return Err(Error::Conflict);
        }
        let original = self
            .native_retrieval_intent_v1(&expected_request.request_id)?
            .ok_or(Error::RequestNotFound)?;
        if original != &first.intent {
            return Err(Error::Conflict);
        }
        Ok(first.intent)
    }

    fn require_retrieval_writer(&self) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity(
                    "retrieval journal must be owner-only",
                ));
            }
        }
        Ok(())
    }
}

impl NativeRetrievalJournal {
    pub(super) fn pending_response_bytes(&self) -> u64 {
        self.records
            .keys()
            .map(|id| match self.exchanges.get(id) {
                None => PENDING_RECOVERY_BYTES,
                Some(exchanges) => {
                    exchanges.iter().filter(|entry| entry.pending()).count() as u64
                        * exchange::REPLY_RESERVE_BYTES
                }
            })
            .sum::<u64>()
            + self.pending_delivery_bytes()
    }

    pub(super) fn same_retained_state(&self, other: &Self) -> bool {
        self.records == other.records
            && self.exchanges == other.exchanges
            && self.deliveries == other.deliveries
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        native: &mut NativeJournal,
    ) -> Result<String, Error> {
        if json.len() > MAX_EVENT_BYTES - JOURNAL_PREFIX.len() - 1 {
            return Err(Error::CapacityExceeded);
        }
        let event: Event =
            serde_json::from_str(json).map_err(|_| Error::CorruptJournal("retrieval decode"))?;
        let Event::Admit { request, .. } = &event;
        let request_id = request.request_id.clone();
        self.apply(event, native)?;
        Ok(request_id)
    }

    fn apply(&mut self, event: Event, native: &mut NativeJournal) -> Result<(), Error> {
        let Event::Admit {
            request,
            input,
            maximum_in_flight,
            operation_id,
            retrieval_request_digest,
            intent_digest,
        } = event;
        let intent = types::intent(&request, &input, maximum_in_flight)?;
        if operation_id != intent.operation_id
            || retrieval_request_digest != intent.retrieval_request_digest
            || intent_digest != intent.intent_digest
        {
            return Err(Error::CorruptJournal("retrieval identity"));
        }
        if self.records.contains_key(&request.request_id) {
            return Err(Error::Conflict);
        }
        native.reserve_for_retrieval(request.clone(), maximum_in_flight)?;
        self.records.insert(request.request_id, intent);
        Ok(())
    }

    /// The native cut must equal the exact dedicated successor's projection.
    /// No successor still requires the original unresolved Reserved state.
    pub(super) fn validate_native_cut(
        &self,
        native: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        for intent in self.records.values() {
            self.validate_native_record(intent, native)?;
        }
        Ok(())
    }

    fn validate_native_record(
        &self,
        intent: &NativeRetrievalIntentV1,
        native: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        let Some(prepared) = self.deliveries.get(&intent.request.request_id) else {
            return validate_native(intent, native);
        };
        if prepared.intent_digest() != intent.intent_digest()
            || prepared.native_request_id() != intent.request.request_id
            || prepared.current().request != intent.request
            || native.get(&intent.request.request_id) != Some(prepared.current())
            || prepared.current().revision < 2
            || prepared.current().state == NativeReservationState::Reserved
            || prepared.current().dispatch.as_ref() != Some(&prepared.input().dispatch)
        {
            return Err(Error::CorruptJournal("retrieval dedicated native cut"));
        }
        Ok(())
    }
}

fn validate_native(
    intent: &NativeRetrievalIntentV1,
    native: &BTreeMap<String, NativeRunRecord>,
) -> Result<(), Error> {
    let record = native
        .get(&intent.request.request_id)
        .ok_or(Error::RequestNotFound)?;
    if record.request != intent.request
        || record.revision != 1
        || record.state != NativeReservationState::Reserved
        || record.dispatch.is_some()
        || record.turn_id.is_some()
        || record.cancel_requested
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
        || record.observation.is_some()
    {
        return Err(Error::CorruptJournal("retrieval native reservation"));
    }
    Ok(())
}

#[cfg(test)]
#[path = "native_retrieval_admission_tests.rs"]
mod tests;
