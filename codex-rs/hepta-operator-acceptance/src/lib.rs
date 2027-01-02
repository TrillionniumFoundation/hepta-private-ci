#[cfg(unix)]
mod cell_split_artifact_cas;
#[cfg(unix)]
mod cell_split_child_state_cas;
#[cfg(unix)]
mod cell_split_cns_cutover;
#[cfg(unix)]
mod cell_split_effect_rpc;
#[cfg(unix)]
mod cell_split_effect_service;
#[cfg(unix)]
mod cell_split_execution_cli;
mod cell_split_execution_owner;
mod cell_split_local_runtime;
#[cfg(unix)]
mod cell_split_monotonic_rpc;
mod cell_split_observer_join;
#[cfg(unix)]
mod cell_split_observer_minimum;
mod cell_split_production_contract;
mod cell_split_production_runtime;
mod cell_split_production_steps;
#[cfg(unix)]
mod cell_split_supervisor_fence;
mod cell_split_target_host;
mod cell_split_target_host_evidence;
mod cell_split_target_host_runtime;
mod ceremony;
mod durable;
mod evidence;
mod g5_trust;
mod manifest_inventory;
mod model;
mod preflight;
mod qualification_evidence;
mod qualification_runs;
mod receipt_store;
mod sshsig;
mod trust;

use serde::Deserialize;
use serde::Serialize;
use std::path::Path;
use thiserror::Error;

use ceremony::ValidatedRoots;
use ceremony::nonce_shape;
use ceremony::path_present;
use ceremony::path_string;
use ceremony::random_hex;
use ceremony::reject_existing;
use ceremony::trusted_time;
use durable::canonical_json;
use durable::lock_existing_sidecar;
use durable::lock_sidecar;
use durable::secure_read;
use durable::sha256;
use durable::write_private_atomic_replace;
use durable::write_private_new;
use evidence::EvidenceBinding;
use evidence::load_evidence;
use model::AcceptanceChallenge;
use model::AuthorityBoundary;
use model::ExcludedGates;
use model::OperatorBinding;
use receipt_store::persist_final_acceptance;
use receipt_store::read_canonical;
use receipt_store::verify_stored_acceptance;
use trust::SIGNATURE_ALGORITHM;
use trust::SSHSIG_NAMESPACE;
use trust::TRUST_POLICY_SCOPE;
use trust::TrustAnchor;
use trust::TrustInputs;

#[cfg(unix)]
pub use cell_split_artifact_cas::CellSplitArtifactCasErrorV1;
#[cfg(unix)]
pub use cell_split_artifact_cas::CellSplitArtifactCasOwnerV1;
#[cfg(unix)]
pub use cell_split_artifact_cas::CellSplitCasFinalUsePortV1;
#[cfg(unix)]
pub use cell_split_child_state_cas::CellSplitChildStateCasErrorV1;
#[cfg(unix)]
pub use cell_split_child_state_cas::CellSplitChildStateCasOwnerV1;
#[cfg(unix)]
pub use cell_split_child_state_cas::CellSplitMigrationAuthorityPortV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CELL_SPLIT_CNS_RUNTIME_ATTESTATION_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsCutoverErrorV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsCutoverOwnerV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsLiveRouteV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsRouteBindingV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsRuntimeAttestationV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsRuntimeCommitV1;
#[cfg(unix)]
pub use cell_split_cns_cutover::CellSplitCnsRuntimePortV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CELL_SPLIT_EFFECT_READBACK_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CELL_SPLIT_EFFECT_RPC_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CellSplitEffectReadbackV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CellSplitEffectRpcActionV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CellSplitEffectRpcErrorV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CellSplitEffectRpcRequestV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CellSplitEffectRpcResponseV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::CellSplitUnixEffectPortV1;
#[cfg(unix)]
pub use cell_split_effect_rpc::cell_split_effect_readback_signing_payload_v1;
#[cfg(unix)]
pub use cell_split_effect_service::CellSplitDurableEffectBackendV1;
#[cfg(unix)]
pub use cell_split_effect_service::CellSplitEffectServiceV1;
#[cfg(unix)]
pub use cell_split_effect_service::CellSplitOwnedEffectV1;
#[cfg(unix)]
pub use cell_split_execution_cli::CellSplitExecutionCliOutcomeV1;
#[cfg(unix)]
pub use cell_split_execution_cli::run_pinned_cell_split_execution_v1;
#[cfg(unix)]
pub use cell_split_execution_cli::run_pinned_cell_split_execution_with_admission_and_metrics_v1;
#[cfg(unix)]
pub use cell_split_execution_cli::run_pinned_cell_split_execution_with_admission_v1;
#[cfg(unix)]
pub use cell_split_execution_cli::run_pinned_cell_split_reconcile_only_v1;
pub use cell_split_execution_owner::CellSplitExecutionErrorV1;
pub use cell_split_execution_owner::CellSplitExecutionIntentV1;
pub use cell_split_execution_owner::CellSplitExecutionOwnerV1;
pub use cell_split_execution_owner::CellSplitExecutionPlanV1;
pub use cell_split_execution_owner::CellSplitExecutionPortV1;
pub use cell_split_execution_owner::CellSplitExecutionReceiptV1;
pub use cell_split_execution_owner::CellSplitExecutionStepV1;
pub use cell_split_execution_owner::CellSplitExecutionTranscriptV1;
pub use cell_split_execution_owner::CellSplitMetricsAcknowledgedStepV1;
pub use cell_split_execution_owner::CellSplitOwnerTrustV1;
pub use cell_split_execution_owner::CellSplitVerifiedMetricsLedgerV1;
pub use cell_split_execution_owner::cell_split_execution_receipt_digest_v1;
pub use cell_split_execution_owner::cell_split_execution_signing_payload_v1;
pub use cell_split_execution_owner::verify_cell_split_cns_step_receipt_v1;
pub use cell_split_execution_owner::verify_cell_split_execution_transcript_signatures_v1;
pub use cell_split_local_runtime::CELL_SPLIT_LOCAL_TARGET_HOST_RUNTIME_SCHEMA_V1;
pub use cell_split_local_runtime::LocalCellSplitTargetHostRuntimeErrorV1;
pub use cell_split_local_runtime::LocalCellSplitTargetHostRuntimeV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CELL_SPLIT_MONOTONIC_CUSTODY_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CELL_SPLIT_MONOTONIC_RPC_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicAuthoritativeRegistryV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicCustodyProofV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicDurableFrontierV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicRpcErrorV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicRpcRequestV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicRpcResponseV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitMonotonicRpcServiceV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::CellSplitSupervisorMonotonicUnixPortV1;
#[cfg(unix)]
pub use cell_split_monotonic_rpc::cell_split_monotonic_custody_signing_payload_v1;
pub use cell_split_observer_join::CELL_SPLIT_EVIDENCE_RETENTION_SCHEMA_V1;
pub use cell_split_observer_join::CELL_SPLIT_OBSERVER_JOIN_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_observer_join::CellSplitEvidenceMetricBindingV1;
#[cfg(unix)]
pub use cell_split_observer_join::CellSplitEvidenceObserverReceiptV1;
#[cfg(unix)]
pub use cell_split_observer_join::CellSplitEvidenceRetentionReadPortV1;
#[cfg(unix)]
pub use cell_split_observer_join::CellSplitEvidenceRetentionReadbackV1;
#[cfg(unix)]
pub use cell_split_observer_join::CellSplitObserverDeepReceiptV1;
pub use cell_split_observer_join::CellSplitObserverJoinErrorV1;
pub use cell_split_observer_join::CellSplitObserverJoinPayloadV1;
pub use cell_split_observer_join::CellSplitObserverJoinReceiptV1;
#[cfg(unix)]
pub use cell_split_observer_join::CellSplitObserverOriginalRuntimeTrustV1;
pub use cell_split_observer_join::CellSplitSignedObserverJoinV1;
#[cfg(unix)]
pub use cell_split_observer_join::cell_split_evidence_retention_signing_payload_v1;
pub use cell_split_observer_join::cell_split_observer_join_payload_v1;
pub use cell_split_observer_join::cell_split_observer_join_signing_payload_v1;
#[cfg(unix)]
pub use cell_split_observer_join::cell_split_supervisor_minimum_signing_payload_v1;
#[cfg(unix)]
pub use cell_split_observer_join::verify_cell_split_evidence_retention_join_v1;
#[cfg(unix)]
pub use cell_split_observer_join::verify_cell_split_observer_join_deep_v1;
#[cfg(unix)]
pub use cell_split_observer_join::verify_cell_split_observer_join_v1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CELL_SPLIT_SUPERVISOR_MONOTONIC_FRONTIER_SCHEMA_V1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMinimumAdmissionPortV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMinimumErrorV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMinimumFileStoreV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMinimumOnlinePortV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMinimumReadbackV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMinimumSubjectV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMonotonicFrontierPortV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::CellSplitSupervisorMonotonicFrontierV1;
#[cfg(unix)]
pub use cell_split_observer_minimum::cell_split_supervisor_minimum_readback_signing_payload_v1;
#[cfg(unix)]
pub use cell_split_observer_minimum::cell_split_supervisor_monotonic_frontier_signing_payload_v1;
#[cfg(unix)]
pub use cell_split_observer_minimum::verify_cell_split_supervisor_minimum_online_v1;
#[cfg(unix)]
pub use cell_split_observer_minimum::verify_cell_split_supervisor_monotonic_frontier_v1;
pub use cell_split_production_runtime::ArtifactCasRegistryPacketV1;
pub use cell_split_production_runtime::ArtifactOwnerHandleV1;
pub use cell_split_production_runtime::BaselinePacketV1;
pub use cell_split_production_runtime::CELL_SPLIT_PRODUCTION_RUNTIME_SCHEMA_V1;
pub use cell_split_production_runtime::CELL_SPLIT_PRODUCTION_RUNTIME_SCHEMA_V2;
pub use cell_split_production_runtime::CellSplitProductionBlockedPacketV1;
pub use cell_split_production_runtime::CellSplitProductionLifecycleReceiptV1;
pub use cell_split_production_runtime::CellSplitProductionLifecycleStepV1;
pub use cell_split_production_runtime::CellSplitProductionPacketV1;
pub use cell_split_production_runtime::CellSplitTargetHostRuntimeErrorV1;
pub use cell_split_production_runtime::CnsDispatchPacketV1;
pub use cell_split_production_runtime::CnsRouteOwnerHandleV1;
pub use cell_split_production_runtime::EvidenceSigningOwnerHandleV1;
pub use cell_split_production_runtime::FaultInjectorOwnerHandleV1;
pub use cell_split_production_runtime::FutureWindowEvaluatorOwnerHandleV1;
pub use cell_split_production_runtime::FutureWindowObserverPacketV1;
pub use cell_split_production_runtime::HardwareAttestationOwnerHandleV1;
pub use cell_split_production_runtime::HostTelemetryOwnerHandleV1;
pub use cell_split_production_runtime::IndependentEvaluatorReceiptPacketV1;
pub use cell_split_production_runtime::LearningLedgerOwnerHandleV1;
pub use cell_split_production_runtime::LearningLedgerWitnessFrontierPacketV1;
pub use cell_split_production_runtime::ProductionCanonicalPacketVerificationReceiptV1;
pub use cell_split_production_runtime::ProductionCanonicalPacketVerifierOwnerHandleV1;
pub use cell_split_production_runtime::ProductionExternalErrorV1;
pub use cell_split_production_runtime::ProductionFutureWindowReceiptV1;
pub use cell_split_production_runtime::ProductionHardwareAttestationReceiptV1;
pub use cell_split_production_runtime::ProductionIndependentVerificationReceiptV1;
pub use cell_split_production_runtime::ProductionLedgerReplayReceiptV1;
pub use cell_split_production_runtime::ProductionOwnerBindingV1;
pub use cell_split_production_runtime::ProductionOwnerOperationReceiptV1;
pub use cell_split_production_runtime::ProductionOwnerRequestV1;
pub use cell_split_production_runtime::ProductionResourceMeasurementV1;
pub use cell_split_production_runtime::ProductionResourceSamplesPacketV1;
pub use cell_split_production_runtime::ProductionSigningReceiptV1;
pub use cell_split_production_runtime::ProductionTargetHostRuntime;
pub use cell_split_production_runtime::ProductionTargetHostRuntimeConfig;
pub use cell_split_production_runtime::ProductionTaskFlowReplayReceiptV1;
pub use cell_split_production_runtime::ProductionTransientReceiptPacketV1;
pub use cell_split_production_runtime::RestartPowerLossRollbackTombstonePacketV1;
pub use cell_split_production_runtime::RouteFenceRestartReplayPacketV1;
pub use cell_split_production_runtime::SignedTargetHostEvidencePacketV1;
pub use cell_split_production_runtime::TaskFlowEventChainPacketV1;
pub use cell_split_production_runtime::TaskFlowOwnerHandleV1;
pub use cell_split_production_runtime::TombstoneOwnerHandleV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorCommitV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorFenceBindingV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorFenceErrorV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorFenceOwnerV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorLiveFenceV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorPhaseV1;
#[cfg(unix)]
pub use cell_split_supervisor_fence::CellSplitSupervisorRuntimePortV1;
pub use cell_split_target_host::CellSplitQualificationOriginV1;
pub use cell_split_target_host::CellSplitQualificationStateV1;
pub use cell_split_target_host::CellSplitTargetHostErrorV1;
pub use cell_split_target_host::CellSplitTargetHostGatesV1;
pub use cell_split_target_host::CellSplitTargetHostHarnessV1;
pub use cell_split_target_host::CellSplitTargetHostQualificationReportV1;
pub use cell_split_target_host_evidence::CELL_SPLIT_SIGNED_TARGET_HOST_EVIDENCE_SCHEMA_V1;
pub use cell_split_target_host_evidence::CELL_SPLIT_TARGET_HOST_EVIDENCE_SCHEMA_V1;
pub use cell_split_target_host_evidence::CELL_SPLIT_TARGET_HOST_EVIDENCE_SIGNATURE_ALGORITHM_V1;
pub use cell_split_target_host_evidence::CELL_SPLIT_TARGET_HOST_EVIDENCE_STORE_SCHEMA_V1;
pub use cell_split_target_host_evidence::CELL_SPLIT_TARGET_HOST_TRUST_POLICY_SCHEMA_V1;
pub use cell_split_target_host_evidence::CellSplitSignedTargetHostEvidenceV1;
pub use cell_split_target_host_evidence::CellSplitTargetHardwareV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEventKindV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEventV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceAdapterV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceErrorV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceRecorderV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceStoreV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceTrustPolicyFileV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceTrustPolicyV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostEvidenceV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostProductionReceiptV1;
pub use cell_split_target_host_evidence::CellSplitTargetHostSignatureV1;
pub use cell_split_target_host_evidence::CellSplitTargetResourceSampleV1;
pub use cell_split_target_host_evidence::verify_cell_split_target_host_evidence;
pub use cell_split_target_host_evidence::verify_cell_split_target_host_evidence_json;
pub use cell_split_target_host_runtime::CELL_SPLIT_TARGET_HOST_LIFECYCLE_SCHEMA_V1;
pub use cell_split_target_host_runtime::CellSplitTargetHostLifecycleErrorV1;
pub use cell_split_target_host_runtime::CellSplitTargetHostLifecycleRunnerV1;
pub use cell_split_target_host_runtime::CellSplitTargetHostMeasurementV1;
pub use cell_split_target_host_runtime::CellSplitTargetHostOperationReceiptV1;
pub use cell_split_target_host_runtime::CellSplitTargetHostRuntimeV1;
pub use g5_trust::G5_ASSESSMENT_SCHEMA;
pub use g5_trust::G5_CHALLENGE_SCHEMA;
pub use g5_trust::G5_CHALLENGE_SCOPE;
pub use g5_trust::G5_REVOCATION_SCHEMA;
pub use g5_trust::G5_TRUST_POLICY_SCHEMA;
pub use g5_trust::G5_TRUST_POLICY_SCOPE;
pub use g5_trust::G5AssessRequest;
pub use g5_trust::G5Assessment;
pub use g5_trust::G5AssessmentResult;
pub use g5_trust::G5AuthorityBoundary;
pub use g5_trust::G5EvidenceBinding;
pub use g5_trust::G5HeadBinding;
pub use g5_trust::G5PrepareRequest;
pub use g5_trust::G5PreparedChallenge;
pub use g5_trust::G5RevocationState;
pub use g5_trust::G5SignatureInput;
pub use g5_trust::G5TrustBinding;
pub use g5_trust::G5TrustInputs;
pub use g5_trust::G5TrustPolicy;
pub use g5_trust::assess_g5_challenge;
pub use g5_trust::prepare_g5_challenge;
pub use model::PreparedChallenge;
pub use model::SealedAcceptance;
pub use preflight::require_formal_environment;

const CHALLENGE_SCHEMA: &str = "hepta_operator_acceptance_v1";
const RECEIPT_SCHEMA: &str = "hepta_operator_acceptance_receipt_v1";
const CLAIM_SCHEMA: &str = "hepta_operator_acceptance_nonce_claim_v1";
const WATERMARK_SCHEMA: &str = "hepta_operator_acceptance_time_watermark_v1";
const ACCEPTANCE_SCOPE: &str = "qualification_evidence_only";
const DECISION: &str = "accept";
const DECLARATION: &str = "Accept only the exact qualification evidence and signed exclusions. This grants no authority for Enforce, promotion, outbound, or retirement. V1 applies no local KRL; the externally pinned policy owner remains responsible for key validity and revocation.";
const CHALLENGE_FILE: &str = "operator-acceptance-challenge.json";
const CLAIM_FILE: &str = "operator-acceptance-nonce-claim.json";
const RECEIPT_FILE: &str = "operator-acceptance-receipt.json";
const WATERMARK_FILE: &str = "operator-acceptance-time-watermark.json";
const DEFAULT_CHALLENGE_LIFETIME_SECONDS: u64 = 900;

#[derive(Debug, Error)]
pub enum AcceptanceError {
    #[error("operator acceptance rejected: {0}")]
    Invalid(String),
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error("operator acceptance serialization failed: {0}")]
    Serialization(String),
}

pub struct PrepareRequest<'a> {
    pub allowed_signers_path: &'a Path,
    pub externally_pinned_trust_policy_sha256: &'a str,
    pub product_audit_root: &'a Path,
    pub qualification_root: &'a Path,
    pub sidecar_root: &'a Path,
    pub trust_policy_path: &'a Path,
}

pub struct VerifyRequest<'a> {
    pub allowed_signers_path: &'a Path,
    pub externally_pinned_trust_policy_sha256: &'a str,
    pub product_audit_root: &'a Path,
    pub qualification_root: &'a Path,
    pub sidecar_root: &'a Path,
    pub signature_path: &'a Path,
    pub trust_policy_path: &'a Path,
}

pub struct ReadReceiptRequest<'a> {
    pub allowed_signers_path: &'a Path,
    pub externally_pinned_trust_policy_sha256: &'a str,
    pub product_audit_root: &'a Path,
    pub qualification_root: &'a Path,
    pub sidecar_root: &'a Path,
    pub trust_policy_path: &'a Path,
}

pub fn prepare(request: PrepareRequest<'_>) -> Result<PreparedChallenge, AcceptanceError> {
    require_formal_environment()?;
    let roots = ValidatedRoots::load(
        request.qualification_root,
        request.product_audit_root,
        request.sidecar_root,
        request.allowed_signers_path,
        request.trust_policy_path,
    )?;
    let _lock = lock_sidecar(&roots.sidecar)?;
    reject_existing(&roots.sidecar.join(CHALLENGE_FILE), "challenge")?;
    reject_existing(&roots.sidecar.join(CLAIM_FILE), "nonce claim")?;
    reject_existing(&roots.sidecar.join(RECEIPT_FILE), "acceptance receipt")?;

    let evidence = load_evidence(&roots.qualification, &roots.product_audit)?;
    let trust = load_trust(&request, &roots)?;
    let issued_at = trusted_time()?;
    advance_time_watermark(
        &roots.sidecar,
        issued_at,
        request.externally_pinned_trust_policy_sha256,
    )?;
    let lifetime = DEFAULT_CHALLENGE_LIFETIME_SECONDS.min(trust.binding.maximum_lifetime_seconds);
    let expires_at = issued_at
        .checked_add(lifetime)
        .ok_or_else(|| invalid("challenge expiration overflows trusted time"))?;
    let challenge = AcceptanceChallenge {
        automatic_transition: false,
        authority: AuthorityBoundary::evidence_acceptance_only(),
        candidate: evidence.candidate.clone(),
        decision: DECISION.to_string(),
        declaration: DECLARATION.to_string(),
        expires_at_unix_seconds: expires_at,
        excluded_gates: ExcludedGates::none_run(),
        frozen_product: evidence.frozen_product.clone(),
        issued_at_unix_seconds: issued_at,
        namespace: SSHSIG_NAMESPACE.to_string(),
        nonce: random_hex::<32>()?,
        not_before_unix_seconds: issued_at,
        operator: trust.binding.clone(),
        oracle: evidence.oracle.clone(),
        qualification_receipt: evidence.qualification_receipt.clone(),
        schema: CHALLENGE_SCHEMA.to_string(),
        schema_version: 1,
        scope: ACCEPTANCE_SCOPE.to_string(),
        signature_algorithm: SIGNATURE_ALGORITHM.to_string(),
    };
    validate_challenge(&challenge, &evidence, &trust.binding)?;
    let bytes = canonical_json(&challenge)?;
    let digest = sha256(&bytes);
    let path = roots.sidecar.join(CHALLENGE_FILE);
    write_private_new(&path, &bytes)?;
    Ok(PreparedChallenge {
        challenge_path: path_string(&path)?,
        challenge_sha256: digest,
        expires_at_unix_seconds: expires_at,
    })
}

pub fn verify_and_seal(request: VerifyRequest<'_>) -> Result<SealedAcceptance, AcceptanceError> {
    require_formal_environment()?;
    let roots = ValidatedRoots::load(
        request.qualification_root,
        request.product_audit_root,
        request.sidecar_root,
        request.allowed_signers_path,
        request.trust_policy_path,
    )?;
    let _lock = lock_sidecar(&roots.sidecar)?;
    let first_time = trusted_time()?;
    advance_time_watermark(
        &roots.sidecar,
        first_time,
        request.externally_pinned_trust_policy_sha256,
    )?;

    let evidence = load_evidence(&roots.qualification, &roots.product_audit)?;
    let trust = load_trust_for_verify(&request, &roots)?;
    let challenge_path = roots.sidecar.join(CHALLENGE_FILE);
    let (challenge, challenge_bytes) =
        read_canonical::<AcceptanceChallenge>(&challenge_path, "acceptance challenge")?;
    validate_challenge(&challenge, &evidence, &trust.binding)?;
    let challenge_sha256 = sha256(&challenge_bytes);
    let receipt_path = roots.sidecar.join(RECEIPT_FILE);
    let claim_path = roots.sidecar.join(CLAIM_FILE);

    if path_present(&receipt_path)? {
        return verify_stored_acceptance(
            &receipt_path,
            &claim_path,
            &challenge,
            &challenge_bytes,
            &challenge_sha256,
            &trust,
        );
    }
    if path_present(&claim_path)? {
        return Err(invalid(
            "nonce was durably claimed but no PASS receipt exists; fail closed",
        ));
    }
    validate_time_window(&challenge, first_time)?;

    let verified = trust.verify(&challenge_bytes, request.signature_path)?;
    let trust_after = load_trust_for_verify(&request, &roots)?;
    if trust_after.binding != trust.binding {
        return Err(invalid("external trust policy changed during verification"));
    }
    let evidence_after = load_evidence(&roots.qualification, &roots.product_audit)?;
    if evidence_after != evidence {
        return Err(invalid(
            "frozen evidence changed during signature verification",
        ));
    }
    if secure_read(&challenge_path, durable::MAX_SMALL_FILE_BYTES)? != challenge_bytes {
        return Err(invalid(
            "canonical challenge changed during signature verification",
        ));
    }
    let accepted_at = trusted_time()?;
    advance_time_watermark(
        &roots.sidecar,
        accepted_at,
        request.externally_pinned_trust_policy_sha256,
    )?;
    persist_final_acceptance(
        &receipt_path,
        &claim_path,
        &challenge,
        &challenge_sha256,
        &trust.binding,
        &verified,
        accepted_at,
    )
}

pub fn verify_receipt(
    request: ReadReceiptRequest<'_>,
) -> Result<SealedAcceptance, AcceptanceError> {
    require_formal_environment()?;
    let roots = ValidatedRoots::load(
        request.qualification_root,
        request.product_audit_root,
        request.sidecar_root,
        request.allowed_signers_path,
        request.trust_policy_path,
    )?;
    let _lock = lock_existing_sidecar(&roots.sidecar)?;
    let evidence = load_evidence(&roots.qualification, &roots.product_audit)?;
    let trust = TrustAnchor::load(TrustInputs {
        acceptance_store_root: &roots.sidecar,
        allowed_signers_path: &roots.allowed_signers,
        externally_pinned_trust_policy_sha256: request.externally_pinned_trust_policy_sha256,
        trust_policy_path: &roots.trust_policy,
    })?;
    let challenge_path = roots.sidecar.join(CHALLENGE_FILE);
    let (challenge, challenge_bytes) =
        read_canonical::<AcceptanceChallenge>(&challenge_path, "acceptance challenge")?;
    validate_challenge(&challenge, &evidence, &trust.binding)?;
    let challenge_sha256 = sha256(&challenge_bytes);
    verify_stored_acceptance(
        &roots.sidecar.join(RECEIPT_FILE),
        &roots.sidecar.join(CLAIM_FILE),
        &challenge,
        &challenge_bytes,
        &challenge_sha256,
        &trust,
    )
}

fn load_trust(
    request: &PrepareRequest<'_>,
    roots: &ValidatedRoots,
) -> Result<TrustAnchor, AcceptanceError> {
    TrustAnchor::load(TrustInputs {
        acceptance_store_root: &roots.sidecar,
        allowed_signers_path: &roots.allowed_signers,
        externally_pinned_trust_policy_sha256: request.externally_pinned_trust_policy_sha256,
        trust_policy_path: &roots.trust_policy,
    })
}

fn load_trust_for_verify(
    request: &VerifyRequest<'_>,
    roots: &ValidatedRoots,
) -> Result<TrustAnchor, AcceptanceError> {
    TrustAnchor::load(TrustInputs {
        acceptance_store_root: &roots.sidecar,
        allowed_signers_path: &roots.allowed_signers,
        externally_pinned_trust_policy_sha256: request.externally_pinned_trust_policy_sha256,
        trust_policy_path: &roots.trust_policy,
    })
}

fn validate_challenge(
    challenge: &AcceptanceChallenge,
    evidence: &EvidenceBinding,
    operator: &OperatorBinding,
) -> Result<(), AcceptanceError> {
    if challenge.schema != CHALLENGE_SCHEMA
        || challenge.schema_version != 1
        || challenge.namespace != SSHSIG_NAMESPACE
        || challenge.signature_algorithm != SIGNATURE_ALGORITHM
        || challenge.scope != ACCEPTANCE_SCOPE
        || challenge.decision != DECISION
        || challenge.declaration != DECLARATION
        || challenge.automatic_transition
        || challenge.authority != AuthorityBoundary::evidence_acceptance_only()
        || challenge.excluded_gates != ExcludedGates::none_run()
        || challenge.candidate != evidence.candidate
        || challenge.frozen_product != evidence.frozen_product
        || challenge.oracle != evidence.oracle
        || challenge.qualification_receipt != evidence.qualification_receipt
        || challenge.operator != *operator
        || challenge.operator.trust_policy_scope != TRUST_POLICY_SCOPE
    {
        return Err(invalid(
            "challenge differs from the exact evidence-acceptance boundary",
        ));
    }
    if !nonce_shape(&challenge.nonce)
        || challenge.issued_at_unix_seconds == 0
        || challenge.not_before_unix_seconds != challenge.issued_at_unix_seconds
        || challenge.expires_at_unix_seconds <= challenge.issued_at_unix_seconds
    {
        return Err(invalid("challenge nonce or validity interval is malformed"));
    }
    let lifetime = challenge
        .expires_at_unix_seconds
        .checked_sub(challenge.issued_at_unix_seconds)
        .ok_or_else(|| invalid("challenge validity interval underflow"))?;
    if lifetime > DEFAULT_CHALLENGE_LIFETIME_SECONDS || lifetime > operator.maximum_lifetime_seconds
    {
        return Err(invalid("challenge lifetime exceeds the external policy"));
    }
    Ok(())
}

fn validate_time_window(
    challenge: &AcceptanceChallenge,
    trusted_now: u64,
) -> Result<(), AcceptanceError> {
    if trusted_now < challenge.not_before_unix_seconds
        || trusted_now < challenge.issued_at_unix_seconds
        || trusted_now >= challenge.expires_at_unix_seconds
    {
        return Err(invalid(
            "trusted host time is outside the signed validity window",
        ));
    }
    Ok(())
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct TimeWatermark {
    last_observed_unix_seconds: u64,
    schema: String,
    schema_version: u32,
    trust_policy_sha256: String,
}

fn advance_time_watermark(
    sidecar: &Path,
    observed: u64,
    trust_policy_sha256: &str,
) -> Result<(), AcceptanceError> {
    let path = sidecar.join(WATERMARK_FILE);
    if path_present(&path)? {
        let (stored, _) = read_canonical::<TimeWatermark>(&path, "trusted-time watermark")?;
        if stored.schema != WATERMARK_SCHEMA
            || stored.schema_version != 1
            || stored.trust_policy_sha256 != trust_policy_sha256
        {
            return Err(invalid(
                "trusted-time watermark has a different policy scope",
            ));
        }
        if observed < stored.last_observed_unix_seconds {
            return Err(invalid(
                "trusted host clock moved behind its durable watermark",
            ));
        }
    }
    let watermark = TimeWatermark {
        last_observed_unix_seconds: observed,
        schema: WATERMARK_SCHEMA.to_string(),
        schema_version: 1,
        trust_policy_sha256: trust_policy_sha256.to_string(),
    };
    let temporary = sidecar.join(format!(
        ".operator-acceptance-watermark-{}.tmp",
        random_hex::<16>()?
    ));
    write_private_atomic_replace(&path, &temporary, &canonical_json(&watermark)?)
}

fn invalid(message: impl Into<String>) -> AcceptanceError {
    AcceptanceError::Invalid(message.into())
}

#[cfg(test)]
mod test_support;

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;
