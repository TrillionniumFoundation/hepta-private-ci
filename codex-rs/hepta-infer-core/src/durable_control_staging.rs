//! Stage only the event's request; publish it after the shared durable append.

use super::ControlReceipt;
use super::DurableInferenceControl;
use super::Error;
use super::Event;
use super::apply_event;
use super::encode_event;
use super::receipt;
use std::collections::BTreeMap;

impl DurableInferenceControl {
    pub(super) fn commit(&mut self, event: Event) -> Result<ControlReceipt, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        // Every ordinary event reads and changes only its own request ID.
        // Validation can partially change this candidate before returning an
        // error (including revision overflow), so never stage in the live map.
        let request_id = event.request_id();
        let mut next = BTreeMap::new();
        if let Some(record) = self.records.get(request_id) {
            next.insert(request_id.to_string(), record.clone());
        }
        apply_event(&mut next, &event, /*replay*/ false)?;
        let (request_id, record) = next
            .remove_entry(request_id)
            .ok_or(Error::RequestNotFound)?;
        let result = receipt(&record, /*idempotent*/ false);
        let encoded = format!("{}\n", encode_event(&event));
        self.append(&encoded)?;
        self.records.insert(request_id, record);
        self.local_candidate.observe_source(&event);
        Ok(result)
    }
}

pub(super) fn request_ids_overlap<L, R>(
    left: &BTreeMap<String, L>,
    right: &BTreeMap<String, R>,
) -> bool {
    if left.len() <= right.len() {
        left.keys().any(|id| right.contains_key(id))
    } else {
        right.keys().any(|id| left.contains_key(id))
    }
}
