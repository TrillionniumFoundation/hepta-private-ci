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

pub(crate) struct RetainedCommittedObservation {
    pub(crate) receipt: String,
    pub(crate) operation_digest: Sha256Digest,
}

/// Decode an existing committed event after its journal chain was verified.
/// Its operation digest records the authority at observation time. It must not
/// be replaced by the digest of a later recovered owner or treated as a new
/// dispatch authorization.
pub(super) fn committed_terminal_observation(
    request: &ProductionDispatchRequest,
    payload: &str,
) -> Result<RetainedCommittedObservation, ProductionWriterError> {
    committed_terminal_observation_for_binding(
        &request.lease_id,
        &request.occurrence_key,
        &request.operation_destination_id,
        &request.operation_semantic_sha256,
        &request.payload_sha256,
        payload,
    )
}

/// Decode the original committed envelope against a selected, verified immutable
/// operation in the caller's snapshot. This constructs no dispatch authority.
pub(crate) fn committed_terminal_observation_for_binding(
    lease_id: &str,
    operation_id: &str,
    destination_id: &str,
    operation_semantic_sha256: &Sha256Digest,
    expected_payload_sha256: &Sha256Digest,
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
        || retained.lease_id != lease_id
        || retained.operation_id != operation_id
        || retained.destination_id != destination_id
        || &semantic != operation_semantic_sha256
        || &payload_sha256 != expected_payload_sha256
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

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RetainedApplicationJournalV1 {
    schema_version: u32,
    namespace: String,
    lease_id: String,
    operation_id: String,
    destination_id: String,
    operation_semantic_sha256: String,
    payload_sha256: String,
    operation_digest: String,
    observation: RetainedApplicationObservationV1,
}

#[derive(Deserialize)]
#[serde(tag = "disposition", rename_all = "snake_case", deny_unknown_fields)]
enum RetainedApplicationObservationV1 {
    Committed { receipt: String },
    NotApplied { reason: String },
}

/// The original retained application receipt lives inside the current typed
/// terminal envelope. Other source refusals are never fabricated into receipts.
pub(super) fn application_terminal_observation(
    request: &ProductionDispatchRequest,
    payload: &str,
) -> Result<(LocalReconcileOutcome, String), ProductionWriterError> {
    if payload.trim().is_empty() || payload.len() > 65_536 || payload.contains('\0') {
        return Err(ProductionWriterError::Invalid(
            "retained application observation exceeds the original event bounds".to_string(),
        ));
    }
    let retained: RetainedApplicationJournalV1 = serde_json::from_str(payload)
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
    let semantic = Sha256Digest::parse(&retained.operation_semantic_sha256)
        .map_err(ProductionWriterError::Invalid)?;
    let payload_sha256 =
        Sha256Digest::parse(&retained.payload_sha256).map_err(ProductionWriterError::Invalid)?;
    let historical_operation_digest =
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
            "retained application observation differs from the immutable operation".to_string(),
        ));
    }
    // The decoded historical digest remains an observation binding; it is not
    // compared with the recovered owner's fresh claim or issued as a grant.
    let _historical_operation_digest = historical_operation_digest;
    let (outcome, receipt) = match retained.observation {
        RetainedApplicationObservationV1::Committed { receipt } => {
            (LocalReconcileOutcome::Committed, receipt)
        }
        RetainedApplicationObservationV1::NotApplied { reason } => {
            (LocalReconcileOutcome::Rejected, reason)
        }
    };
    if receipt.trim().is_empty() || receipt.len() > 65_536 || receipt.contains('\0') {
        return Err(ProductionWriterError::Invalid(
            "retained application receipt exceeds the original observation bounds".to_string(),
        ));
    }
    Ok((outcome, receipt))
}

/// Distinguish the original typed envelope from the current raw application
/// receipt. An envelope marker always selects strict typed decoding; malformed
/// typed data must never fall back to the compatibility receipt parser.
pub(crate) fn is_typed_terminal_observation(payload: &str) -> Result<bool, ProductionWriterError> {
    if payload.trim().is_empty() || payload.len() > 65_536 || payload.contains('\0') {
        return Err(ProductionWriterError::Invalid(
            "retained terminal observation exceeds the original event bounds".to_string(),
        ));
    }
    let value: serde_json::Value = serde_json::from_str(payload)
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
    Ok(value.get("namespace").is_some() || value.get("observation").is_some())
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
