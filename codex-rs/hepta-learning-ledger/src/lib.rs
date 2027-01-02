//! Append-only causal learning facts with independent outcomes and revocation
//! lineage.
//!
//! The pure core owns no ambient I/O or execution authority. An opt-in durable
//! adapter writes only learning facts through a host-authorized file handle;
//! it grants no model, tool, network, selection, promotion or release authority.

#![forbid(unsafe_code)]

#[cfg(feature = "qualification-ack-only-recovery")]
mod ack_only_nonce;
#[cfg(feature = "qualification-ack-only-recovery")]
mod ack_only_recovery;
#[cfg(feature = "hia-native")]
mod append_transition_native;
mod causal_v2;
mod cell_split;
mod checkpoint;
#[cfg(feature = "hia-native")]
mod codec_transport;
mod dataset_receipt_v3;
mod dataset_records;
mod durable;
#[cfg(not(feature = "hia-native"))]
mod durable_codec;
#[cfg(feature = "hia-native")]
#[path = "durable_codec_native.rs"]
mod durable_codec;
mod durable_io;
mod durable_lock;
mod error;
mod input_reservation;
#[cfg(test)]
#[path = "input_reservation_tests.rs"]
mod input_reservation_tests;
mod journal;
mod ledger;
mod model;
mod procedure_evidence;
mod production;
mod protocol;
mod reserved_decision;
mod retrieval_assignment;
mod retrieval_preparation;
#[cfg(feature = "hia-native")]
mod retrieval_validation_native;
mod run_start;
mod segment_codec;
mod segments;
mod shadow;
mod signature_verification;
mod signed_evidence;
mod trust_distribution;
#[cfg(feature = "hia-native")]
mod validation_native;
#[cfg(all(test, feature = "hia-native"))]
#[path = "validation_native_recovery_tests.rs"]
mod validation_native_recovery_tests;
#[cfg(all(test, feature = "hia-native"))]
mod validation_native_test_support;
mod witness;

#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_nonce::AckOnlyGrantNonceJournalV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyCurrentRevocationCutV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyRecoveryError;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyRecoveryGrantV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyRecoveryProofV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyRootDelegationV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyRootPinV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlySourceEscrowV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::AckOnlyTestReceiptV1;
#[cfg(feature = "qualification-ack-only-recovery")]
pub use ack_only_recovery::reconcile_one_existing_ack_qualification;
pub use causal_v2::AuthenticatedOutcomeV1;
pub use causal_v2::AuthenticatedPrincipalV1;
pub use causal_v2::CandidateSetCompletenessReceiptV1;
pub use causal_v2::CausalV2Error;
pub use causal_v2::CreditAllocationBatchV1;
pub use causal_v2::CreditAllocationReceiptV1;
pub use causal_v2::CreditAllocationV1;
pub use causal_v2::DatasetFreezeRequestV1;
pub use causal_v2::DatasetSnapshotV2;
pub use causal_v2::OutcomeTerminalityV1;
pub use causal_v2::OutcomeWatermarkV1;
pub use causal_v2::finalize_credit_batch;
pub use causal_v2::freeze_dataset;
pub use causal_v2::validate_authenticated_outcome;
pub use causal_v2::validate_candidate_set_completeness;
pub use causal_v2::verify_independent_roles;
pub use cell_split::CellSplitLearningLedgerV1;
pub use cell_split::CellSplitLifecycleAppendReceiptV1;
pub use cell_split::CellSplitLifecycleRecordV1;
pub use checkpoint::LedgerCheckpointError;
pub use checkpoint::LedgerIndexCheckpointV1;
pub use checkpoint::LedgerIndexEntryV1;
pub use checkpoint::OutcomeHeadIndexV1;
pub use checkpoint::build_ledger_index_checkpoint;
pub use checkpoint::verify_ledger_index_checkpoint;
pub use dataset_receipt_v3::DatasetReceiptError;
pub use dataset_receipt_v3::DatasetSnapshotReceiptV3;
pub use dataset_receipt_v3::freeze_dataset_receipt_v3;
pub use dataset_receipt_v3::verify_dataset_snapshot_receipt_against_ledger_v3;
pub use dataset_receipt_v3::verify_dataset_snapshot_receipt_v3;
pub use durable::DurableLedger;
pub use durable::DurableLedgerError;
pub use durable::LedgerAnchor;
#[cfg(unix)]
pub use durable::LedgerReadOnlyCutV1;
#[cfg(unix)]
pub use durable::LedgerReadOnlyObservationV1;
pub use durable::LedgerRecovery;
#[cfg(unix)]
pub use durable::ReadOnlyLedgerViewV1;
#[cfg(unix)]
pub use durable::decode_readonly_ledger_data_v1;
#[cfg(unix)]
pub use durable::encode_readonly_ledger_data_v1;
pub use durable::inspect_ledger;
pub use error::LedgerError;
pub use input_reservation::AuthenticatedInputReservationRecordV1;
pub use input_reservation::InputReservationContextV1;
pub use journal::DurableLearningJournal;
pub use ledger::LearningLedger;
pub use model::AppendDisposition;
pub use model::AppendReceipt;
pub use model::AuthenticatedDecisionRecordV2;
pub use model::AuthenticatedOutcomeRecordV2;
pub use model::AuthenticatedOutcomeTerminality;
pub use model::CandidateSetCompleteness;
pub use model::CreditAllocationBatchRecordV2;
pub use model::CreditAllocationRecordV2;
pub use model::CreditAssignment;
pub use model::EpisodeDecision;
pub use model::LedgerEvent;
pub use model::LedgerRecord;
pub use model::LedgerSnapshot;
pub use model::OutcomeFinality;
pub use model::OutcomeObservation;
pub use model::PromptDeliveryLineageV1;
pub use model::PromptDeliveryObservation;
pub use model::RetrievalAssignmentFact;
pub use model::Revocation;
pub use model::UnlearningLineageEventV1;
pub use procedure_evidence::ProcedureArgumentV1;
pub use procedure_evidence::ProcedureArtifactV1;
pub use procedure_evidence::ProcedureCheckResultV1;
pub use procedure_evidence::ProcedureCheckV1;
pub use procedure_evidence::ProcedureEnvironmentV1;
pub use procedure_evidence::ProcedureExecutionEvidenceV1;
pub use procedure_evidence::ProcedureModelV1;
pub use procedure_evidence::ProcedureStepDispositionV1;
pub use procedure_evidence::ProcedureStepV1;
pub use procedure_evidence::ProcedureTraceStepV1;
pub use production::CommittedLearningAppendV1;
pub use production::CurrentAuthenticatedOutcomeV1;
pub use production::CurrentOutcomeHostClockV1;
pub use production::DatasetFreezePlanV2;
pub use production::DatasetHistoryReplayBoundsV1;
pub use production::FeedbackProjectionError;
pub use production::FeedbackReplayProfileV1;
pub use production::HistoricalAppendReceiptV1;
pub use production::HistoricalAppendStateV1;
pub use production::HistoricalRetrievalAssignmentV1;
pub use production::HistoricalRetrievalDatasetLineageV1;
pub use production::LedgerWriter;
pub use production::MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1;
pub use production::ProcedureQualificationProfileV1;
pub use production::ProductionDecisionV2;
pub use production::ProductionLedgerError;
pub use production::RetainedUnlearningLineageV1;
pub use production::RetrievalDatasetLineageReceiptV1;
pub use production::RetrievalDatasetRecordV1;
pub use production::RetrievalDatasetSourceV1;
pub use production::RetrievalOutcomeRelationRequestV1;
pub use production::TerminalFeedbackProjectionV1;
pub use production::TerminalFeedbackSampleV1;
pub use production::UnlearningLineagePreviewV1;
pub use production::UnlearningLineageReceiptV1;
pub use production::UnlearningLineageRequestV1;
pub use production::VerifiedProcedureExecutionV1;
pub use production::VerifiedRetrievalAssignmentV1;
pub use production::VerifiedRetrievalDatasetLineageV1;
pub use production::VerifiedRetrievalOutcomeRelationV1;
pub use production::candidate_ids_digest_v2;
pub use production::candidate_order_digest_v2;
pub use production::credit_batch_signing_payload_v2;
pub use production::dataset_freeze_signing_payload_v2;
pub use production::decision_signing_payload_v2;
pub use production::freeze_dataset_from_ledger;
pub use production::outcome_signing_payload_v2;
pub use production::sync_directory_handle;
pub use production::unlearning_signing_payload_v1;
pub use protocol::CreditAllocationV1 as CreditAllocationProtocolV1;
pub use protocol::CreditAssignmentReceiptV1;
pub use protocol::DatasetSnapshotV1;
pub use protocol::EpisodeTerminalityV1;
pub use protocol::LearningDecisionV1;
pub use protocol::LearningEpisodeV1;
pub use protocol::LearningProtocolError;
pub use protocol::OutcomeCensoringV1;
pub use protocol::OutcomeReceiptV1;
pub use protocol::OutcomeWatermarkProtocolV1;
pub use protocol::OutcomeWatermarkTerminalityV1;
pub use protocol::decode_credit_assignment_receipt_v1;
pub use protocol::decode_dataset_snapshot_v1;
pub use protocol::decode_learning_decision_v1;
pub use protocol::decode_learning_episode_v1;
pub use protocol::decode_outcome_receipt_v1;
pub use protocol::encode_credit_assignment_receipt_v1;
pub use protocol::encode_dataset_snapshot_v1;
pub use protocol::encode_learning_decision_v1;
pub use protocol::encode_learning_episode_v1;
pub use protocol::encode_outcome_receipt_v1;

// Authenticated reservations and the Decision profile that binds to them.
pub use production::FreshAcknowledgedInputReservationV1;
pub use production::InputReservationAppendOutcomeV1;
pub use production::ProductionInputReservationV1;
pub use production::ProductionReservedDecisionV3;
pub use production::input_reservation_signing_payload_v1;
pub use production::reserved_decision_signing_payload_v3;
pub use reserved_decision::AuthenticatedDecisionRecordV3;
pub use reserved_decision::DecisionReservationBindingV1;
pub use reserved_decision::input_reservation_context_digest_v1;

pub use retrieval_assignment::RetrievalAssignmentBridgeError;
pub use retrieval_assignment::retrieval_assignment_event;
pub use retrieval_assignment::retrieval_assignment_event_with_delivery;
pub use retrieval_assignment::retrieval_assignment_event_with_delivery_policy;
pub use retrieval_preparation::RetrievalPreparationFactV1;
pub use retrieval_preparation::retrieval_preparation_event_v1;
pub use run_start::DurableRunStartJournal;
#[cfg(unix)]
pub use run_start::OriginalRunStartPrefixV1;
#[cfg(unix)]
pub use run_start::ReadOnlyRunStartViewV1;
pub use run_start::RunStartAdmissionBindingV1;
pub use run_start::RunStartAnchor;
pub use run_start::RunStartAppendDisposition;
pub use run_start::RunStartAppendReceipt;
pub use run_start::RunStartAuthenticationV1;
pub use run_start::RunStartConflictRecordV1;
pub use run_start::RunStartJournal;
pub use run_start::RunStartObjectiveDispositionV1;
pub use run_start::RunStartPublication;
#[cfg(unix)]
pub use run_start::RunStartReadOnlyFrameV1;
#[cfg(unix)]
pub use run_start::RunStartReadOnlyPublicationV1;
pub use run_start::RunStartRecordV1;
pub use run_start::RunStartRecovery;
pub use run_start::RunStartSnapshotV1;
pub use run_start::RunStartStoreError;
#[cfg(unix)]
pub use run_start::observe_original_run_start_prefix_v1;
pub use segments::LedgerSegmentCheckpoint;
pub use segments::LedgerSegmentLimits;
pub use segments::MAX_LEDGER_SEGMENTS;
pub use segments::SegmentedLedger;
pub use segments::inspect_ledger_segments;
pub use shadow::ShadowAppendReceipt;
pub use shadow::ShadowDecisionArtifact;
pub use shadow::ShadowDecisionError;
pub use shadow::ShadowDecisionRequest;
pub use shadow::append_shadow_decision;
pub use shadow::canonical_candidate_set_digest;
pub use shadow::prepare_shadow_decision;
pub use signature_verification::LearningEvidenceSignatureContextV1;
pub use signature_verification::with_learning_evidence_signature_verification_scope;
pub use signed_evidence::LearningEvidenceRoleV1;
pub use signed_evidence::LearningEvidenceTrustV1;
pub use signed_evidence::LearningEvidenceVerifierV1;
pub use signed_evidence::SignedEvidenceError;
pub use signed_evidence::SignedLearningEvidenceV1;
pub use signed_evidence::TrustedLearningSignerV1;
pub use signed_evidence::VerifiedLearningEvidenceV1;
pub use signed_evidence::verify_signed_actor_separation;
pub use signed_evidence::verify_signed_independent_roles_v1;
pub use signed_evidence::verify_signed_role_separation;
pub use signed_evidence::verify_verified_role_separation;
pub use trust_distribution::ActivatedLearningTrustV1;
pub use trust_distribution::LearningTrustDistributionError;
pub use trust_distribution::LearningTrustDistributionV1;
pub use trust_distribution::LearningTrustRootV1;
pub use trust_distribution::SignedLearningTrustDistributionV1;
pub use trust_distribution::activate_learning_trust;
pub use witness::LedgerWitnessFrontier;
pub use witness::LedgerWitnessStore;

#[cfg(test)]
#[path = "cell_split_tests.rs"]
mod cell_split_tests;

#[cfg(test)]
#[path = "shadow_tests.rs"]
mod shadow_tests;

mod recovery_work;
pub use recovery_work::LedgerRecoveryWorkV1;
pub use recovery_work::measure_ledger_recovery_work;

mod calibration_cut;
pub use calibration_cut::CalibrationCutBindingV1;
pub use calibration_cut::calibration_cut_signing_payload_v1;

mod review_payload;
pub use review_payload::decode_review_payload_hex;
mod review_wire_primitives_v1;
pub use review_wire_primitives_v1::PrincipalWire;
mod review_transfer_v1;
pub use review_transfer_v1::FixedCalibrationCutV1;
pub use review_transfer_v1::FixedCalibrationPublicationV1;
pub use review_transfer_v1::ReviewDatasetWireV1;
pub use review_transfer_v1::ReviewEvidenceWireV1;
pub use review_transfer_v1::ReviewSignerWireV1;
pub use review_transfer_v1::ReviewTrustWireV1;

#[cfg(all(target_os = "linux", feature = "review-host"))]
mod review_host;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::run_local_calibration_review;

#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::NativeFrozenGeneratorRequestV1;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::admit_fixed_custody_program;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::execute_root_approved_frozen_generator;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::initialize_native_generator_key;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::observe_root_approved_frozen_generator;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::original_numeric_input_causes_v1;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::run_fixed_custody_evaluator;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::run_native_frozen_generator;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::run_native_generator;
#[cfg(all(target_os = "linux", feature = "review-host"))]
pub use review_host::sign_root_learning_unlearning_v1;

mod calibration_cycle;
pub use calibration_cycle::CalibrationCycleScopeV2;
pub use calibration_cycle::calibration_cycle_cut_signing_payload_v2;

mod review_cycle_transfer_v2;
pub use review_cycle_transfer_v2::CalibrationCycleScopeWireV2;
pub use review_cycle_transfer_v2::FixedCalibrationPublicationV2;

#[cfg(target_os = "linux")]
mod protected_review_files;
#[cfg(target_os = "linux")]
mod review_input;
#[cfg(target_os = "linux")]
pub use review_input::open_root_review_input;
#[cfg(target_os = "linux")]
pub use review_input::read_root_review_input;
