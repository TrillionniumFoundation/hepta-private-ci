//! Destination observations retained by the original production writer.
//!
//! Reconciliation must not reduce a destination receipt to a bare state flag.
//! The existing event binds this payload to its owner, generation and fence;
//! the immutable operation/outbox pair retains the original request bytes.
//! Retaining an observation does not independently verify the destination or
//! authorize history retirement, redispatch or another external effect.

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

use super::ProductionDispatchRequest;
use super::ProductionDurableWriter;
use super::ProductionOutcomeReceipt;
use super::ProductionWriterError;
use crate::LocalReconcileOutcome;

#[derive(Serialize)]
#[serde(tag = "disposition", rename_all = "snake_case")]
pub(super) enum TerminalObservation<'a> {
    Committed { receipt: &'a str },
    NotApplied { reason: &'a str },
    Rejected { reason: &'a str },
    Quarantined { reason: &'a str },
}

#[derive(Serialize)]
struct TerminalJournalV1<'a> {
    schema_version: u32,
    namespace: &'static str,
    lease_id: &'a str,
    operation_id: &'a str,
    destination_id: &'a str,
    operation_semantic_sha256: &'a Sha256Digest,
    payload_sha256: &'a Sha256Digest,
    operation_digest: &'a Sha256Digest,
    observation: TerminalObservation<'a>,
}

pub(super) fn encode_terminal_observation(
    request: &ProductionDispatchRequest,
    observation: TerminalObservation<'_>,
) -> Result<(LocalReconcileOutcome, String), ProductionWriterError> {
    let (outcome, detail) = match &observation {
        TerminalObservation::Committed { receipt } => (LocalReconcileOutcome::Committed, *receipt),
        TerminalObservation::NotApplied { reason }
        | TerminalObservation::Rejected { reason }
        | TerminalObservation::Quarantined { reason } => (LocalReconcileOutcome::Rejected, *reason),
    };
    if detail.trim().is_empty() || detail.len() > 65_536 || detail.contains('\0') {
        return Err(ProductionWriterError::Invalid(
            "terminal observation must contain 1..=65536 non-NUL bytes".to_string(),
        ));
    }
    let payload = serde_json::to_string(&TerminalJournalV1 {
        schema_version: 1,
        namespace: "production_terminal_observation",
        lease_id: &request.lease_id,
        operation_id: &request.occurrence_key,
        destination_id: &request.operation_destination_id,
        operation_semantic_sha256: &request.operation_semantic_sha256,
        payload_sha256: &request.payload_sha256,
        operation_digest: &request.operation_digest,
        observation,
    })
    .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
    Ok((outcome, payload))
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RetainedTerminalJournalV1 {
    schema_version: u32,
    namespace: String,
    lease_id: String,
    operation_id: String,
    destination_id: String,
    operation_semantic_sha256: String,
    payload_sha256: String,
    operation_digest: String,
    observation: RetainedCommittedObservationV1,
}

#[derive(Deserialize)]
#[serde(tag = "disposition", rename_all = "snake_case", deny_unknown_fields)]
enum RetainedCommittedObservationV1 {
    Committed { receipt: String },
}

pub(super) struct RetainedCommittedObservation {
    pub(super) receipt: String,
    pub(super) operation_digest: Sha256Digest,
}

/// Decode an existing committed event after its journal chain was verified.
/// Its operation digest records the authority at observation time. It must not
/// be replaced by the digest of a later recovered owner or treated as a new
/// dispatch authorization.
pub(super) fn committed_terminal_observation(
    request: &ProductionDispatchRequest,
    payload: &str,
) -> Result<RetainedCommittedObservation, ProductionWriterError> {
    if payload.trim().is_empty() || payload.len() > 65_536 || payload.contains('\0') {
        return Err(ProductionWriterError::Invalid(
            "retained terminal observation exceeds the original event bounds".to_string(),
        ));
    }
    let retained: RetainedTerminalJournalV1 = serde_json::from_str(payload)
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
    let semantic = Sha256Digest::parse(&retained.operation_semantic_sha256)
        .map_err(ProductionWriterError::Invalid)?;
    let payload_sha256 =
        Sha256Digest::parse(&retained.payload_sha256).map_err(ProductionWriterError::Invalid)?;
    let operation_digest =
        Sha256Digest::parse(&retained.operation_digest).map_err(ProductionWriterError::Invalid)?;
    if retained.schema_version != 1
        || retained.namespace != "production_terminal_observation"
        || retained.lease_id != request.lease_id
        || retained.operation_id != request.occurrence_key
        || retained.destination_id != request.operation_destination_id
        || semantic != request.operation_semantic_sha256
        || payload_sha256 != request.payload_sha256
    {
        return Err(ProductionWriterError::Invalid(
            "retained terminal observation differs from the immutable operation".to_string(),
        ));
    }
    let RetainedCommittedObservationV1::Committed { receipt } = retained.observation;
    if receipt.trim().is_empty() || receipt.len() > 65_536 || receipt.contains('\0') {
        return Err(ProductionWriterError::Invalid(
            "retained terminal receipt exceeds the original observation bounds".to_string(),
        ));
    }
    Ok(RetainedCommittedObservation {
        receipt,
        operation_digest,
    })
}

impl ProductionDurableWriter {
    pub(super) async fn reconcile_terminal_observation(
        &self,
        request: &ProductionDispatchRequest,
        observation: TerminalObservation<'_>,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        // Revalidate after the observer/target future, before the owning
        // transaction checks the current lease and predecessor fence again.
        self.verify_authority().await?;
        let (outcome, payload) = encode_terminal_observation(request, observation)?;
        // The complete encoded payload, including escaping and bindings, must
        // fit the original 64 KiB event limit. Failure leaves the occurrence
        // indeterminate; no terminal event is committed without its receipt.
        Ok(self
            .lease
            .reconcile_with_payload(request.occurrence_key.clone(), outcome, payload)
            .await?
            .into())
    }
}
