//! Owner-issued identities for distinct context publications.
//!
//! A wire request number is local to one client. It is correlation data, not a
//! durable observation identity. A fresh serving host uses an OS-random
//! incarnation and a checked sequence; both survive unchanged for one issued
//! publication and its repeated acknowledgments through the existing lease.

use std::fmt;
use std::sync::Mutex;
#[cfg(test)]
use std::sync::atomic::AtomicBool;
#[cfg(test)]
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use rand::TryRngCore;
use rand::rngs::OsRng;

use super::CognitiveContextError;
use super::CognitiveStoreError;
use super::conflict;
use super::push_bytes;

const PUBLICATION_ID_DOMAIN: &[u8] = b"hepta.agentd.context-publication.v1\0";

#[derive(Default)]
struct IdentityState {
    incarnation: Option<[u8; 32]>,
    sequence: u64,
}

#[derive(Default)]
pub(super) struct ContextPublicationIds {
    state: Mutex<IdentityState>,
    #[cfg(test)]
    fail_next_entropy: AtomicBool,
}

impl fmt::Debug for ContextPublicationIds {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        // The incarnation is identity material, not a diagnostic field.
        formatter
            .debug_struct("ContextPublicationIds")
            .finish_non_exhaustive()
    }
}

impl ContextPublicationIds {
    pub(super) fn issue(
        &self,
        owner: &AgentId,
        body_generation: u64,
        wire_request_id: Option<u64>,
    ) -> Result<Digest32, CognitiveContextError> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| conflict("context publication identity lock poisoned"))?;
        let next = state
            .sequence
            .checked_add(1)
            .ok_or_else(|| conflict("context publication identity sequence exhausted"))?;
        let incarnation = match state.incarnation {
            Some(incarnation) => incarnation,
            None => {
                #[cfg(test)]
                if self.fail_next_entropy.swap(false, Ordering::SeqCst) {
                    return Err(CognitiveStoreError::Unavailable(
                        "context publication entropy unavailable".to_string(),
                    )
                    .into());
                }
                let mut bytes = [0_u8; 32];
                OsRng.try_fill_bytes(&mut bytes).map_err(|_| {
                    CognitiveStoreError::Unavailable(
                        "context publication entropy unavailable".to_string(),
                    )
                })?;
                if bytes == [0; 32] {
                    return Err(CognitiveStoreError::Unavailable(
                        "context publication entropy was empty".to_string(),
                    )
                    .into());
                }
                state.incarnation = Some(bytes);
                bytes
            }
        };
        let mut encoded = PUBLICATION_ID_DOMAIN.to_vec();
        encoded.extend_from_slice(&incarnation);
        encoded.extend_from_slice(&next.to_be_bytes());
        push_bytes(&mut encoded, owner.as_str().as_bytes());
        encoded.extend_from_slice(&body_generation.to_be_bytes());
        match wire_request_id {
            Some(value) => {
                encoded.push(1);
                encoded.extend_from_slice(&value.to_be_bytes());
            }
            None => encoded.push(0),
        }
        let identity = Digest32::of_bytes(&encoded);
        if identity.is_zero() {
            return Err(conflict("context publication identity digest was empty"));
        }
        state.sequence = next;
        Ok(identity)
    }

    #[cfg(test)]
    pub(super) fn fail_next_entropy_for_test(&self) {
        assert!(self.state.lock().unwrap().incarnation.is_none());
        self.fail_next_entropy.store(true, Ordering::SeqCst);
    }

    #[cfg(test)]
    pub(super) fn exhaust_sequence_for_test(&self) {
        self.state.lock().unwrap().sequence = u64::MAX;
    }
}
