//! Lifetime retention for identities that may have entered a WebView effect.

use std::collections::HashMap;

use super::StoredOperation;
use super::stable_id;

// This is a separate worker lifetime limit, not the host's active-operation
// budget or its terminal cache size. No accepted identity is evicted.
pub(super) const MAX_RETAINED_OPERATION_IDENTITIES: usize = 1024;

pub(super) struct OperationRegistry {
    entries: HashMap<String, StoredOperation>,
}

impl OperationRegistry {
    pub(super) fn new() -> Self {
        Self {
            entries: HashMap::new(),
        }
    }

    pub(super) fn replay(
        &self,
        operation_id: &str,
        payload_digest: &str,
    ) -> Result<Option<&StoredOperation>, String> {
        if !stable_id(operation_id) {
            return Err("operation identity must be a bounded stable identifier".to_string());
        }
        let prior = self.entries.get(operation_id);
        if prior.is_some_and(|stored| stored.payload_digest != payload_digest) {
            return Err("operation identity was reused with changed worker payload".to_string());
        }
        // Existing identities remain readable when admission of new IDs is
        // closed. In particular, no capacity error hides an accepted receipt.
        Ok(prior)
    }

    pub(super) fn reserve(
        &mut self,
        operation_id: &str,
        payload_digest: &str,
    ) -> Result<(), String> {
        if !stable_id(operation_id) {
            return Err("operation identity must be a bounded stable identifier".to_string());
        }
        if self.entries.contains_key(operation_id) {
            return Err("operation identity is already retained".to_string());
        }
        if self.entries.len() >= MAX_RETAINED_OPERATION_IDENTITIES {
            return Err("worker operation identity capacity exhausted".to_string());
        }
        self.entries.insert(
            operation_id.to_string(),
            StoredOperation {
                payload_digest: payload_digest.to_string(),
                terminal: None,
                pending_navigation: None,
                pending_script: None,
            },
        );
        Ok(())
    }

    pub(super) fn get(&self, operation_id: &str) -> Option<&StoredOperation> {
        self.entries.get(operation_id)
    }

    pub(super) fn get_mut(&mut self, operation_id: &str) -> Option<&mut StoredOperation> {
        self.entries.get_mut(operation_id)
    }
}

#[cfg(test)]
#[path = "operation_registry_tests.rs"]
mod tests;
