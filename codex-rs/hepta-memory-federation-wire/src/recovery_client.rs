use codex_hepta_types::StableId;

use super::AttemptState;
use super::DurableFederationStateV1;
use super::FederationRecoveryError;
use super::FederationRecoveryLimitsV1;

/// Validated durable state that requires client-side correlation metadata.
pub(crate) struct ClientAttemptRecordRef<'a> {
    pub(crate) peer_id: &'a str,
    pub(crate) query_id: &'a str,
    pub(crate) query_binding_digest: [u8; 32],
    pub(crate) expires_unix_ms: u64,
    pub(crate) cancellation_id: Option<&'a str>,
}

impl DurableFederationStateV1 {
    pub fn restore(
        local_peer_id: StableId,
        limits: FederationRecoveryLimitsV1,
        now_unix_ms: u64,
        bytes: &[u8],
    ) -> Result<Self, FederationRecoveryError> {
        Self::restore_with_persisted_clock(local_peer_id, limits, now_unix_ms, bytes)
            .map(|(state, _)| state)
    }

    pub(crate) fn client_attempts(&self) -> impl Iterator<Item = ClientAttemptRecordRef<'_>> {
        self.attempts.iter().filter_map(|(identity, entry)| {
            let cancellation_id = match &entry.state {
                AttemptState::Pending => None,
                AttemptState::Cancelled {
                    cancellation_id, ..
                } => Some(cancellation_id.as_str()),
                AttemptState::Terminal { .. } => return None,
            };
            Some(ClientAttemptRecordRef {
                peer_id: &identity.peer_id,
                query_id: &identity.query_id,
                query_binding_digest: identity.query_binding_digest,
                expires_unix_ms: entry.expires_unix_ms,
                cancellation_id,
            })
        })
    }
}
