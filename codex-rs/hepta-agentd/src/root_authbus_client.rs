//! Two typed AuthBus operations on the original protected Root transport.
//! This handle has no grant or text-signing API. Its grant-only sibling keeps
//! its existing interface; both retain the same serialized stream, pidfd and
//! absolute end. Uncertainty in either operation fences that same transport.

use super::*;
use crate::AuthBusObjectiveBody;
use crate::AuthBusObjectiveIngress;
use crate::AuthBusTextIngress;
use crate::text_session::TextOwnerReceipt;
use codex_hepta_types::Digest32;
use std::sync::Arc;

const SIGN_OBJECTIVE: &str = "runtime.authbus.objective.sign.v1";
const SIGNED_OBJECTIVE: &str = "runtime.authbus.objective.signed.v1";

pub(crate) struct OriginalRootAuthBusClientV1 {
    provider: Arc<AgentdUnixFinalUseGrantProvider>,
}

impl OriginalRootAuthBusClientV1 {
    /// Derive this private typed handle only from the original protected Root
    /// transport retained by the actual production attachment. No socket, FD,
    /// clock, deadline, signer, lease or policy is created by this conversion.
    pub(crate) fn from_original_root(
        provider: Arc<AgentdUnixFinalUseGrantProvider>,
    ) -> Result<Self, AgentdFinalUseIssuerError> {
        {
            let root = provider
                .protected_root
                .as_ref()
                .ok_or(AgentdFinalUseIssuerError::InvalidConfiguration)?;
            if root.original_uid != 0 {
                return Err(AgentdFinalUseIssuerError::PeerDenied);
            }
            provider.check_root()?;
            remaining(root.end)?;
            let slot = provider.stream.try_lock().map_err(|error| match error {
                std::sync::TryLockError::WouldBlock => AgentdFinalUseIssuerError::Busy,
                std::sync::TryLockError::Poisoned(_) => AgentdFinalUseIssuerError::ChannelClosed,
            })?;
            if slot.is_none() {
                return Err(AgentdFinalUseIssuerError::ChannelClosed);
            }
            provider.check_root()?;
            remaining(root.end)?;
        }
        Ok(Self { provider })
    }

    /// Request the canonical service's original AuthBus signature. Call only
    /// from a bounded blocking worker, after the original operation is retained.
    /// This accepts a typed body, never an arbitrary signing preimage. The
    /// returned ingress still needs the original pinned AuthBus verifier at
    /// admission; neither a transport ACK nor structural parsing grants effects.
    pub(crate) fn sign_objective(
        &self,
        body: &AuthBusObjectiveBody,
    ) -> Result<AuthBusObjectiveIngress, AgentdFinalUseIssuerError> {
        if self.provider.protected_root.is_none() {
            return Err(AgentdFinalUseIssuerError::InvalidConfiguration);
        }
        // Prevent unbounded serialization of caller-owned strings before the
        // complete encoded request receives its independent 64-KiB check.
        let size = [
            &body.run_id,
            &body.source_envelope_json,
            &body.runtime_body_digest,
            &body.preference_state_digest,
            &body.model_tuple_digest,
            &body.prompt_registry_digest,
            &body.artifact_set_digest,
        ]
        .into_iter()
        .try_fold(0usize, |total, field| total.checked_add(field.len()));
        if size.is_none_or(|size| size > MAX_RESPONSE_BYTES)
            || body.spawn_generation == 0
            || body.authority_epoch == 0
        {
            return Err(AgentdFinalUseIssuerError::InvalidGrant);
        }
        let request = encode_bounded(
            &ObjectiveSignRequest {
                schema_version: SCHEMA_VERSION,
                operation: SIGN_OBJECTIVE,
                body,
            },
            MAX_RESPONSE_BYTES,
        )?;
        if request.len() > MAX_RESPONSE_BYTES {
            return Err(AgentdFinalUseIssuerError::InvalidGrant);
        }
        self.provider.exchange_guarded(|stream, deadline| {
            let bytes = exchange_frame(stream, &request, deadline)?;
            let reply: ObjectiveSignResponse = serde_json::from_slice(&bytes)
                .map_err(|_| AgentdFinalUseIssuerError::MalformedResponse)?;
            if reply.schema_version != SCHEMA_VERSION
                || reply.operation != SIGNED_OBJECTIVE
                || reply.ingress.body != *body
                || reply.ingress.key_epoch != body.authority_epoch
                || reply.ingress.sequence == 0
                || reply.ingress.issuer_id.is_empty()
                || reply.ingress.message_id.is_empty()
                || reply.ingress.expires_at_ms == 0
                || reply.ingress.signature_hex.len() != 128
                || !reply
                    .ingress
                    .signature_hex
                    .bytes()
                    .all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f'))
            {
                return Err(AgentdFinalUseIssuerError::MalformedResponse);
            }
            Ok(reply.ingress)
        })
    }

    /// Verify that this exact original text signature was retained atomically
    /// by this Root's authenticated human UI lane. This neither signs text nor
    /// prepares an Objective, issues a grant, renews authority or retries I/O.
    pub(crate) fn verify_original_human_text(
        &self,
        ingress: &AuthBusTextIngress,
    ) -> Result<TextOwnerReceipt, AgentdFinalUseIssuerError> {
        if self.provider.protected_root.is_none()
            || ingress.issuer_id.len() > 192
            || ingress.message_id.len() > 192
            || ingress.signature_hex.len() != 128
            || ingress.body.thread_id.len() > 128
            || ingress.body.text.len() > 8192
        {
            return Err(AgentdFinalUseIssuerError::InvalidConfiguration);
        }
        let encoded = encode_bounded(ingress, /*bound*/ 32 * 1024)?;
        let digest = Digest32::of_bytes(&encoded).to_string();
        let request = encode_bounded(
            &serde_json::json!({
                "schema_version":1,
                "operation":"runtime.authbus.human_text.verify.v1",
                "ingress":ingress,
            }),
            /*bound*/ 32 * 1024,
        )?;
        if request.len() > 32 * 1024 {
            return Err(AgentdFinalUseIssuerError::InvalidGrant);
        }
        self.provider.exchange_guarded(|stream, deadline| {
            let response: Response =
                serde_json::from_slice(&exchange_frame(stream, &request, deadline)?)
                    .map_err(|_| AgentdFinalUseIssuerError::MalformedResponse)?;
            if response.schema_version != 1
                || response.operation != "runtime.authbus.human_text.verified.v1"
                || response.ingress_sha256 != digest
                || !response.owner.validate()
                || response.owner.route.thread_id != ingress.body.thread_id
                || response.owner.route.spawn_generation != ingress.body.spawn_generation
            {
                return Err(AgentdFinalUseIssuerError::MalformedResponse);
            }
            Ok(response.owner)
        })
    }
}

#[derive(Serialize)]
struct ObjectiveSignRequest<'a> {
    schema_version: u32,
    operation: &'static str,
    body: &'a AuthBusObjectiveBody,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ObjectiveSignResponse {
    schema_version: u32,
    operation: String,
    ingress: AuthBusObjectiveIngress,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Response {
    schema_version: u32,
    operation: String,
    ingress_sha256: String,
    owner: TextOwnerReceipt,
}

/// Bound the complete current wire body, including optional frozen credit,
/// while encoding. The earlier string checks remain; this also avoids first
/// allocating an unbounded serialization for fields added after the old client.
fn encode_bounded(
    value: &impl Serialize,
    bound: usize,
) -> Result<Vec<u8>, AgentdFinalUseIssuerError> {
    struct BoundedJson {
        bytes: Vec<u8>,
        bound: usize,
    }
    impl Write for BoundedJson {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            if bytes.len() > self.bound.saturating_sub(self.bytes.len()) {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "original Root request exceeds its encoded bound",
                ));
            }
            self.bytes.extend_from_slice(bytes);
            Ok(bytes.len())
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }
    let mut output = BoundedJson {
        bytes: Vec::new(),
        bound,
    };
    serde_json::to_writer(&mut output, value)
        .map_err(|_| AgentdFinalUseIssuerError::InvalidGrant)?;
    Ok(output.bytes)
}

#[cfg(test)]
#[path = "root_authbus_client_tests.rs"]
mod tests;
