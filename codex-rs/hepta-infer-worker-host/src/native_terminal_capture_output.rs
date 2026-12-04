//! Stable process reporting keeps physical success distinct from learning
//! acknowledgement. No status claims an evaluation, training or useful work.

use serde_json::Value;
use serde_json::json;

use super::*;

impl NativeDurableCaptureV1 {
    pub fn process_status(&self) -> Value {
        match self {
            Self::ConfigurationMissing => json!({"state":"configuration_missing"}),
            Self::NoAttempt { reason } => json!({"state":"no_attempt", "reason":reason}),
            Self::JournalUnavailable { attempt_id, reason } => {
                json!({"state":"journal_unavailable", "attempt_id":attempt_id, "reason":reason})
            }
            Self::Pending { attempt_id, reason } => {
                json!({"state":"pending", "attempt_id":attempt_id, "reason":reason})
            }
            Self::SignedIntentStored { attempt_id, reason } => {
                json!({"state":"signed_intent_stored", "attempt_id":attempt_id, "reason":reason})
            }
            Self::NoReceiptObserved { attempt_id } => {
                json!({"state":"no_receipt_observed", "attempt_id":attempt_id})
            }
            Self::KnownCommit {
                attempt_id,
                recovery,
            } => {
                json!({"state":"known_commit", "attempt_id":attempt_id, "receipt":receipt_status(recovery)})
            }
            Self::HistoricalOutcomeReceipt {
                attempt_id,
                recovery,
            } => {
                json!({"state":"historical_outcome_receipt", "attempt_id":attempt_id, "receipt":receipt_status(recovery)})
            }
        }
    }
}

fn receipt_status(value: &SharedTerminalRuntimeRecoveryV1) -> Value {
    match value {
        SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(value) => {
            json!({"state":"witness_acknowledged", "sequence":value.sequence.get(), "event_digest":value.event_digest.to_string(), "chain_digest":value.chain_digest.to_string()})
        }
        SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(value) => {
            json!({"state":"ledger_committed_unacknowledged", "sequence":value.sequence.get(), "event_digest":value.event_digest.to_string(), "chain_digest":value.chain_digest.to_string()})
        }
        SharedTerminalRuntimeRecoveryV1::HistoricalAppend(value) => json!({
            "historical_state":format!("{:?}", value.state),
            "ledger_binding_digest":value.ledger_binding_digest.to_string(),
            "sequence":value.append.sequence.get(), "event_digest":value.append.event_digest.to_string(),
            "chain_digest":value.append.chain_digest.to_string(), "witness_sequence":value.witness.anchor.sequence,
        }),
        SharedTerminalRuntimeRecoveryV1::PublicationAcknowledged(_) => {
            json!({"state":"unexpected_publication_receipt"})
        }
    }
}
