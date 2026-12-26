#![forbid(unsafe_code)]

mod authbus_crypto_profile;
mod authbus_issuer_floor;
mod authbus_outbox;
mod authbus_outbox_record;
mod authbus_outbox_worker;
mod authbus_owner_policy;
mod authbus_recovery;
mod authbus_store;
mod authbus_time;
mod canonical;
mod execution_complete_v1;
mod execution_entry_deny_v1;
mod execution_preparation_v1;
mod frontier_v2;
mod governance_store;
mod governance_validation;
mod historical;
mod identity_assignment;
pub mod metrics_group_commit;
pub mod metrics_sink;
mod provider_claim;
mod provider_effect_store;
mod provider_insert;
mod provider_record;
mod provider_store;
mod qualification;
mod recovery_frontier;
mod recovery_frontier_v3;
mod recovery_effect_frontier;
mod recovery_invocation_frontier;
mod recovery_invocation_schema;
mod schema_validation;
mod store;
mod summary;
mod verify1_checker;
mod verify1_report;

pub use verify1_checker::Verify1FixtureGoal;
pub use verify1_checker::check_verify1_sqlite;
pub use verify1_report::Verify1CalibrationReport;
pub use verify1_report::Verify1ModelIdentity;
pub use verify1_report::Verify1Record;
pub use verify1_report::Verify1RiskPrediction;
pub use verify1_report::Verify1Scope;
pub use verify1_report::Verify1Verdict;
pub use verify1_report::Verify1VerificationReceipt;
pub use verify1_report::parse_verify1_payload;
pub use verify1_report::verify1_receipt_payload;

#[cfg(test)]
#[path = "verify1_report_tests.rs"]
mod verify1_report_tests;

#[cfg(test)]
#[path = "verify1_checker_tests.rs"]
mod verify1_checker_tests;

pub use authbus_outbox_record::AUTHBUS_OUTBOX_MAX_ACTIVE_PER_ISSUER;
pub use authbus_outbox_record::AUTHBUS_OUTBOX_MAX_ATTEMPTS;
pub use authbus_outbox_record::AUTHBUS_OUTBOX_MAX_LEASE_MS;
pub use authbus_outbox_record::AUTHBUS_OUTBOX_MAX_PAYLOAD_BYTES;
pub use authbus_outbox_record::AUTHBUS_OUTBOX_MAX_ROWS;
pub use authbus_outbox_record::AuthBusClaimRequest;
pub use authbus_outbox_record::AuthBusDelivery;
pub use authbus_outbox_record::AuthBusDeliveryState;
pub use authbus_outbox_record::AuthBusDeliveryStatus;
pub use authbus_outbox_record::AuthBusLease;
pub use authbus_outbox_record::AuthBusOutboxError;
pub use authbus_outbox_record::AuthBusRetainedDelivery;
pub use authbus_recovery::AuthBusRecoveryError;
pub use authbus_recovery::ReplayCheckpoint;
pub use authbus_store::AuthBusAdmissionError;
pub use authbus_time::AuthBusTimeFloor;
pub use execution_complete_v1::RecoveredExecutionPreparationV1;
pub use execution_entry_deny_v1::EXECUTION_EFFECT_ENTRY_P2B_PERMITTED;
pub use execution_entry_deny_v1::ExecutionEffectEntryAuditV1;
pub use execution_entry_deny_v1::ExecutionEffectEntryDeniedV1;
pub use execution_preparation_v1::EXECUTION_PREPARE_P2A_EXECUTE_ALLOWED;
pub use execution_preparation_v1::EXECUTION_PREPARE_P2A_FINAL_USE_AUTHORITY;
pub use execution_preparation_v1::EXECUTION_PREPARE_P2A_PRODUCTION_CALLER;
pub use execution_preparation_v1::ExecutionPreparationReadbackStatusV1;
pub use execution_preparation_v1::ExecutionPreparationReadbackV1;
pub use execution_preparation_v1::ExecutionPreparationReceiptV1;
pub use frontier_v2::EVIDENCE_RECOVERY_FRONTIER_V2_MAX_SIGNATURES;
pub use frontier_v2::EVIDENCE_RECOVERY_FRONTIER_V2_SCHEMA_VERSION;
pub use frontier_v2::EvidenceRecoveryFrontierSignatureV2;
pub use frontier_v2::EvidenceRecoveryFrontierV2;
pub use frontier_v2::evidence_recovery_frontier_v2_sha256;
pub use frontier_v2::evidence_recovery_frontier_v2_signing_bytes;
pub use frontier_v2::evidence_recovery_ledger_root_v2;
pub use historical::HISTORICAL_EVIDENCE_SCHEMA_VERSION;
pub use historical::HistoricalEvidenceFamily;
pub use historical::HistoricalEvidenceRecord;
pub use historical::HistoricalEvidenceSelector;
pub use historical::HistoricalEvidenceState;
pub use historical::historical_record_sha256;
pub use provider_claim::ProviderBindingState;
pub use provider_claim::ProviderIntentClaimDisposition;
pub use provider_effect_store::PROVIDER_EFFECT_QUALIFICATION_EXTERNAL_EFFECTS;
pub use provider_effect_store::PROVIDER_EFFECT_QUALIFICATION_NAMESPACE;
pub use provider_effect_store::PROVIDER_EFFECT_QUALIFICATION_PRODUCTION_CALLER;
pub use provider_effect_store::ProviderEffectQualificationDispatchReceipt;
pub use provider_effect_store::StoredProviderEffect;
pub use provider_effect_store::StoredProviderEffectAck;
pub use provider_effect_store::StoredProviderEffectIntent;
pub use provider_effect_store::StoredProviderEffectUncertainty;
pub use provider_store::ProviderTurnEvidenceSnapshot;
pub use provider_store::StoredProviderAttemptEvidence;
pub use provider_store::StoredProviderIntent;
pub use provider_store::StoredProviderReceipt;
pub use qualification::EvidenceCandidateV1;
pub use qualification::EvidenceClaimClassV1;
pub use qualification::EvidenceDispositionV1;
pub use qualification::EvidenceId;
pub use qualification::EvidenceIssuerRoleV1;
pub use qualification::EvidenceIssuerTrustBindingV1;
pub use qualification::EvidenceReceiptKindV1;
pub use qualification::EvidenceReferenceV1;
pub use qualification::IndependentDecisionReceiptV1;
pub use qualification::IndependentDecisionRoleV1;
pub use qualification::IndependentDecisionV1;
pub use qualification::QUALIFICATION_EVIDENCE_MAX_ASSETS;
pub use qualification::QUALIFICATION_EVIDENCE_MAX_CHAIN_EDGES;
pub use qualification::QUALIFICATION_EVIDENCE_MAX_QUERY_RESULTS;
pub use qualification::QUALIFICATION_EVIDENCE_MAX_RECEIPT_BYTES;
pub use qualification::QUALIFICATION_EVIDENCE_SCHEMA_VERSION;
pub use qualification::QualificationEvidenceEnvelopeV1;
pub use qualification::QualificationEvidenceStore;
pub use qualification::VerifyChainRequestV1;
pub use qualification::evidence_set_digest;
pub use qualification::qualification_append_scope_digest;
pub use qualification::qualification_envelope_bytes;
pub use qualification::qualification_subject;
pub use recovery_frontier::EVIDENCE_DATABASE_LINEAGE;
pub use recovery_frontier::EvidenceRecoverySnapshotV1;
pub use recovery_frontier_v3::EvidenceRecoverySnapshotV3;
pub use store::AppendDisposition;
pub use store::HeptaEvidenceStore;
pub use store::StoredActionEvidence;
pub use store::StoredReceipt;
pub use summary::EvidenceSummary;
pub use summary::GovernanceEvidenceSummary;
pub use summary::ProviderEvidenceSummary;

#[derive(Debug, thiserror::Error)]
pub enum EvidenceError {
    #[error("failed to serialize governance evidence: {0}")]
    Serialization(String),
    #[error("governance evidence backend is unavailable: {0}")]
    Unavailable(String),
    #[error("governance evidence identity conflict for {record_id}")]
    IdempotencyConflict { record_id: String },
    #[error("invalid governance evidence record: {0}")]
    InvalidRecord(String),
    #[error("governance evidence is corrupt: {0}")]
    Corrupt(String),
}

#[cfg(test)]
#[path = "tests.rs"]
mod tests;

#[cfg(test)]
#[path = "provider_tests.rs"]
mod provider_tests;

#[cfg(test)]
#[path = "provider_claim_tests.rs"]
mod provider_claim_tests;

#[cfg(test)]
#[path = "provider_turn_tests.rs"]
mod provider_turn_tests;

#[cfg(test)]
#[path = "provider_effect_tests.rs"]
mod provider_effect_tests;

#[cfg(test)]
#[path = "summary_tests.rs"]
mod summary_tests;

#[cfg(test)]
#[path = "historical_tests.rs"]
mod historical_tests;

#[cfg(test)]
#[path = "authbus_outbox_tests.rs"]
mod authbus_outbox_tests;

#[cfg(test)]
#[path = "authbus_outbox_quarantine_tests.rs"]
mod authbus_outbox_quarantine_tests;

#[cfg(test)]
#[path = "qualification_tests.rs"]
mod qualification_tests;

#[cfg(test)]
#[path = "authbus_profile_compat_tests.rs"]
mod authbus_profile_compat_tests;

#[cfg(test)]
#[path = "execution_preparation_v1_tests.rs"]
mod execution_preparation_v1_tests;

#[cfg(test)]
#[path = "execution_complete_v1_tests.rs"]
mod execution_complete_v1_tests;

#[cfg(test)]
#[path = "execution_entry_deny_v1_tests.rs"]
mod execution_entry_deny_v1_tests;

#[cfg(test)]
#[path = "recovery_effect_frontier_tests.rs"]
mod recovery_effect_frontier_tests;

#[cfg(test)]
#[path = "recovery_invocation_frontier_tests.rs"]
mod recovery_invocation_frontier_tests;

#[cfg(test)]
#[path = "recovery_invocation_schema_tests.rs"]
mod recovery_invocation_schema_tests;
