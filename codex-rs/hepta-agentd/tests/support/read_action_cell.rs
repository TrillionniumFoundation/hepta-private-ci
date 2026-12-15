//! Real Cell transitions and explicit local qualification credentials.

use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::*;
use codex_hepta_infer_core::*;
use codex_hepta_neuron::*;
use codex_hepta_operations::*;
use codex_hepta_types::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(super) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture ID")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn definition() -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: digest("head"),
        normalization_digest: digest("normalizer"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("model"),
        model_manifest_digest: digest("manifest"),
        encoder_digest: digest("encoder"),
        head_digest: native.model_digest,
        weights_digest: digest("weights"),
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest().expect("native config"),
        input_feature_dimension: 3,
        state_width: 5,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest("calibration"),
            ood_artifact_digest: digest("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1000,
            maximum_ece_ppm: 50_000,
            measured_false_acceptance_ppm: 1000,
            maximum_false_acceptance_ppm: 20_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: id("read-cell"),
        bundle_digest: digest("bundle"),
        state_schema_digest: digest("schema"),
        runtime,
        native,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("read-first-line"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("read-all-lines"),
                activation_index: 1,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 2,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 64,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}

struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let selected = usize::from(
            *request
                .observation
                .first()
                .ok_or(CellExecutionError::InvalidInput)?,
        );
        let mut features = vec![0; 3];
        *features
            .get_mut(selected)
            .ok_or(CellExecutionError::InvalidInput)? = Q;
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: features,
            consumed_bytes: 1,
            truncated_bytes: 0,
        })
    }
}

struct IdentityFeatureBackend;
impl NeuronInferenceControlPort for IdentityFeatureBackend {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        // Preserve the production minimum width and at-most-20% sparse activity.
        let mut drive = request.feature_vector_q24.clone();
        drive.resize(5, 0);
        Ok(build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: digest("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: digest("tokenizer"),
                preprocessor_digest: digest("preprocessor"),
                quantization_digest: digest("quantization"),
                runtime_digest: digest("runtime"),
                device_digest: digest("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: drive,
                prediction_q24: vec![0; 5],
                queue_age_micros: 3,
                latency_micros: 20,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .expect("bounded identity feature fixture"))
    }
}

pub(super) fn choice(
    name: &str,
    input: u8,
) -> TestResult<(CellPartitionOwnerV1, CellDecisionReceiptV1)> {
    let definition = definition();
    let scope = CellScopeV1 {
        agent_id: id("agent"),
        cell_id: definition.cell_id.clone(),
        run_id: id(name),
        principal_digest: digest("principal"),
    };
    let mut owner = CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 4,
    )?;
    owner.admit(
        scope.clone(),
        &definition,
        digest("frontier"),
        /*writer_epoch*/ 1,
    )?;
    let request = CellStepInputV1 {
        operation_id: id("choice"),
        scope,
        source_frontier: digest("frontier"),
        objective_digest: digest("objective"),
        ndu_snapshot_digest: digest("ndu"),
        monotonic_micros: 10,
        deadline_micros: 100,
        observation: vec![input],
        candidates: definition
            .candidates
            .iter()
            .map(|candidate| CellCandidateMaskV1 {
                candidate_id: candidate.candidate_id.clone(),
                allowed: true,
            })
            .collect(),
    };
    let prepared = prepare_cell_step(
        &definition,
        &owner,
        &Encoder,
        request,
        /*now_micros*/ 10,
    )?;
    let inferred = infer_cell(
        prepared,
        &mut owner,
        &mut IdentityFeatureBackend,
        /*now_micros*/ 11,
    )?;
    let proposed = decide_cell(inferred, /*now_micros*/ 12)?;
    let decision = commit_cell_step(&mut owner, proposed, /*now_micros*/ 13)?;
    Ok((owner, decision))
}

pub(super) async fn grant(
    directory: &Path,
    operations: &DurableOperationStore,
    intent: &DurableOperationIntentV1,
) -> TestResult<(FinalUseAuthority, SignedFinalUseGrant, DispatchClaim)> {
    std::fs::create_dir(directory)?;
    std::fs::set_permissions(directory, std::fs::Permissions::from_mode(0o700))?;
    let signer = SigningKey::from_bytes(&[47; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        directory,
        "read-security-owner".to_string(),
        signer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "read-security-owner".to_string(),
        authority_epoch: 9,
        grant_id: format!("grant:{}", intent.operation_id),
        nonce: intent.semantic_digest().into_array(),
        binding: intent.final_use_binding(),
        not_before_unix_ms: now.saturating_sub(1000),
        expires_at_unix_ms: now + 30_000,
    };
    let signature = signer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
    operations.prepare_intent(intent).await?;
    let claim = operations
        .claim_next(
            &intent.destination,
            &id("read-worker"),
            intent.owner_generation,
            Duration::from_secs(30),
        )
        .await?
        .ok_or("claim missing")?;
    Ok((authority, SignedFinalUseGrant { grant, signature }, claim))
}
