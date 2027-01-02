//! Existing Selector evidence purpose only. No execute, attest or write route.
//! Each request rereads the original Selector and its live task/Trainer peers.

use codex_hepta_contracts::HostAuthorityPeerChannel;
use codex_hepta_contracts::HostIssuerTransportError;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_types::Digest32;

use super::super::evidence_wire;
use super::Error;
use super::OriginalCircuitSelectionCommandOwnerV1;
use super::now;
use super::wire;
use crate::OriginalCircuitSelectionReceiptOwnerV1;
use crate::OriginalCircuitSelectionRemoteSourcesV1;

impl<W: AnchorWitnessStore + Send + 'static> OriginalCircuitSelectionCommandOwnerV1<W> {
    pub(super) fn serve_evidence_channel(
        &self,
        channel: &mut HostAuthorityPeerChannel,
    ) -> Result<u64, Error> {
        for request_id in 1..=128_u64 {
            if !channel.exchange(|bytes| {
                self.evidence_response(bytes, request_id)
                    .map_err(|_| HostIssuerTransportError::InvalidRequest)
            })? {
                return Ok(request_id - 1);
            }
        }
        Err(Error::Unavailable)
    }

    fn evidence_response(&self, bytes: &[u8], request_id: u64) -> Result<Vec<u8>, Error> {
        let started_at = now()?;
        let request: evidence_wire::Request = serde_json::from_slice(bytes)?;
        let snapshot_head: Digest32 = request
            .snapshot_head
            .parse()
            .map_err(|_| Error::Binding("original Selector evidence correlation head"))?;
        if request.schema != 1
            || request.operation != evidence_wire::OPERATION
            || request.request_id != request_id
            || !(1..=128).contains(&request_id)
            || request.binding != self.initial_head.to_string()
            || request.operation_id != self.context.training.request.operation_id.as_str()
            || request.actor_id != self.context.training.owners.selector.as_str()
            || request.predecessor != self.context.training.head_digest.to_string()
            || snapshot_head.is_zero()
            || request.snapshot_head != snapshot_head.to_string()
        {
            return Err(Error::Binding("original Selector evidence request"));
        }
        let mut signature_context =
            codex_hepta_learning_ledger::LearningEvidenceSignatureContextV1::new();
        signature_context.run(|| self.require_current_context(started_at))?;
        let (receipt, signed) = {
            let mut owner = self.owner.try_lock().map_err(|_| Error::Busy)?;
            let original: &mut OriginalCircuitSelectionReceiptOwnerV1<W> = &mut owner;
            self.runtime.block_on(signature_context.run_future(
                OriginalCircuitSelectionReceiptOwnerV1::readback_remote(
                    original,
                    OriginalCircuitSelectionRemoteSourcesV1 {
                        snapshot: &self.context.training,
                        live: &self.live,
                        trainer: &self.trainer,
                    },
                ),
            ))?
        };
        // The owner guard and block_on have ended. Reuse only this request's
        // positive equations; every original final live check still executes.
        // run_future restored the previous TLS slot before each suspension.
        signature_context.run(|| {
            let current = now()?;
            if current < started_at {
                return Err(Error::Binding(
                    "original Selector evidence clock moved backwards",
                ));
            }
            self.require_current_context(current)?;
            let original = wire::authenticate_receipt(&self.context, receipt, signed, current)?;
            if request.receipt_digest != original.attestation.payload_digest.to_string() {
                return Err(Error::Binding("exact original Selector receipt digest"));
            }
            // snapshot_head is correlation only. The server reads its fixed actual
            // original owner, never a caller snapshot or future Selection result.
            let response = evidence_wire::Response {
                schema: 1,
                operation: request.operation,
                request_id: request.request_id,
                binding: request.binding,
                snapshot_head: request.snapshot_head,
                receipt_digest: request.receipt_digest,
                evidence: evidence_wire::Evidence::from_original(&original.attestation),
            };
            Ok(serde_json::to_vec(&response)?)
        })
    }
}
