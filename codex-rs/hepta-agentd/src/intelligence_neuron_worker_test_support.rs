//! Real local Reader/Unix issuer/WAL/witness, with explicit test authority and
//! calibration selections. These fixtures install no product provider.
use super::*;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use std::collections::BTreeSet;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::OnceLock;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use worker::final_use_authorizer::FinalUseAuthorizerConfig;
use worker::final_use_authorizer::NeuronFeatureGrantOutcomeV2;
use worker::final_use_authorizer::NeuronFeatureGrantRequestV2;
use worker::final_use_authorizer::NeuronFeatureGrantResponseV2;
use worker::final_use_authorizer::UnixFinalUseAuthorizer;

pub fn file(root: &std::path::Path, name: &str) -> Result<std::fs::File> {
    let file = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(root.join(name))?;
    file.sync_all()?;
    std::fs::File::open(root)?.sync_all()?;
    Ok(file)
}

pub fn scope(objective: Digest32) -> neuron::JournalScope {
    neuron::JournalScope {
        scope_digest: Digest32::of_parts(&[
            b"hepta.neuron.subject-scope.v1",
            &7_u32.to_be_bytes(),
            b"subject",
        ]),
        objective_digest: objective,
    }
}

pub fn source(expiry: u64) -> Result<worker::SequenceReaderProviderV1> {
    static PROFILE: OnceLock<worker::SequenceReaderRuntimeV1> = OnceLock::new();
    let profile = PROFILE
        .get_or_init(|| {
            let image = format!("/proc/{}/exe", std::process::id());
            let out = std::process::Command::new("sha256sum")
                .arg(image)
                .output()
                .expect("actual image");
            assert!(out.status.success());
            let text = String::from_utf8(out.stdout).expect("image digest");
            let digest = text
                .split_whitespace()
                .next()
                .expect("digest")
                .parse()
                .expect("digest");
            worker::SequenceReaderRuntimeV1::bootstrap(digest).expect("actual executable profile")
        })
        .clone();
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: id("subject"),
            purpose_id: id("reader"),
            scope_id: id("scope"),
            generation: generation(1),
            authority_epoch: 1,
            encoder_digest: digest("encoder"),
            tokenizer_digest: digest("tokenizer"),
            preprocessor_digest: digest("preprocessor"),
            normalizer_digest: digest("normalizer"),
            quantization_digest: digest("q24"),
            source_frontier_digest: digest("frontier"),
            input_digest: digest("complete source"),
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: digest("sequence-preprocess"),
        adapter_digest: digest("sequence-adapter"),
    };
    let bytes = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.sequence-reader.head.v1", "cell_id":"reader",
        "encoder_digest":identity.base.encoder_digest.to_string(), "tokenizer_digest":identity.base.tokenizer_digest.to_string(),
        "normalizer_digest":identity.base.normalizer_digest.to_string(), "quantization_digest":identity.base.quantization_digest.to_string(),
        "preprocessing_digest":identity.preprocessing_digest.to_string(), "adapter_digest":identity.adapter_digest.to_string(),
        "modality":"text", "attention":"causal", "query_q24":[Q24,0], "key_q24":[0,Q24], "value_q24":[Q24,0], "local_q24":[0,Q24], "bias_q24":0
    }))?;
    let mut artifact = tempfile::tempfile()?;
    artifact.write_all(&bytes)?;
    let artifact = worker::LoadedSequenceHeadV1::load(artifact, Digest32::of_bytes(&bytes))?;
    let sequence = Arc::new(ImmutableFeatureSequenceV3::build(
        identity,
        expiry,
        /*rows*/ 2,
        /*width*/ 2,
        Arc::from(vec![Q24, 0, 0, Q24]),
        Arc::from(vec![1, 1]),
        Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
    )?);
    Ok(worker::SequenceReaderProviderV1::bind(
        artifact,
        sequence,
        profile,
        worker::SequenceReaderHostConfigV1 {
            model_id: id("reader-model"),
            maximum_attention_pairs: 3,
        },
    )?)
}

#[derive(Clone, Copy)]
pub enum ResourceProfile {
    Functional,
    RejectAllocation,
}

pub fn owner(
    root: &std::path::Path,
    reader: &worker::CellSequenceReaderV1<'_>,
    objective: Digest32,
    name: &str,
    resources: ResourceProfile,
) -> Result<worker::SequenceNeuronOwnerV1<neuron::FileAnchorWitnessStore>> {
    let native = neuron::SparseConfig {
        model_digest: reader.head_digest(),
        normalization_digest: digest("normalizer"),
        generation: generation(1),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q24 / 2,
        inhibition_gain_q24: Q24,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q24 / 8,
        threshold_rate_q24: Q24 / 8,
        threshold_min_q24: -Q24,
        threshold_max_q24: Q24,
        eligibility_decay_q24: Q24 / 2,
    };
    let selected = reader.runtime();
    let config = neuron::NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: generation(1),
        model_id: selected.model_id.clone(),
        model_manifest_digest: selected.model_manifest_digest,
        encoder_digest: digest("encoder"),
        head_digest: reader.head_digest(),
        weights_digest: selected.weights_digest,
        tokenizer_digest: selected.tokenizer_digest,
        preprocessor_digest: selected.preprocessor_digest,
        quantization_digest: selected.quantization_digest,
        runtime_digest: selected.runtime_digest,
        device_digest: selected.device_digest,
        normalization_digest: native.normalization_digest,
        native_config_digest: native.digest()?,
        input_feature_dimension: 4,
        state_width: 5,
        modulator_dimension: 1,
        calibration: neuron::NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest("fixture calibration"),
            ood_artifact_digest: digest("fixture ood"),
            generation: generation(1),
            valid_from_sequence: 1,
            expires_after_sequence: 32,
            zero_confidence_error_q24: 16 * Q24,
            maximum_in_domain_error_q24: 8 * Q24,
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
        // This functional fixture allows the original 30s neural window, not a
        // production latency qualification. Allocation rejection is exercised
        // separately with the real worker's nonzero allocation receipt.
        resource_envelope: neuron::NeuronResourceEnvelopeV1 {
            p95_latency_micros: 15_000_000,
            p99_latency_micros: 30_000_000,
            transient_allocation_bytes: match resources {
                ResourceProfile::Functional => 1_000_000,
                ResourceProfile::RejectAllocation => 1,
            },
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    let witness = neuron::FileAnchorWitnessStore::open(
        file(root, &format!("{name}-witness"))?,
        scope(objective),
        generation(1),
        /*max_records*/ 32,
    )?;
    let runtime = neuron::NeuronRuntime::bootstrap_bound_v2(
        file(root, &format!("{name}-journal"))?,
        file(root, &format!("{name}-binding"))?,
        scope(objective),
        /*max_records*/ 32,
        neuron::NeuronRuntimeBindingV2::new(native, config)?,
        witness,
    )?;
    Ok(worker::SequenceNeuronOwnerV1::new(runtime)?)
}

pub fn tick(input: &CanonicalPortInputV1, body: u64) -> neuron::NeuronTickInputV1 {
    let values = vec![Q24, 0, 0, Q24];
    neuron::NeuronTickInputV1 {
        tick_id: id("request"),
        subject_id: id("subject"),
        logical_sequence: 1,
        monotonic_time_micros: 10,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: neuron::canonical_feature_vector_digest_v1(&values),
        feature_vector_q24: values,
        objective_digest: input.objective_digest,
        ndu_snapshot_digest: input.predecessor_digest,
        body_generation: Some(body),
        modulator_digest: None,
    }
}

pub fn assign(
    control: &mut DurableInferenceControl,
    plan: &worker::neuron_microbatch::NeuronFeaturePlanV2,
    context: &worker::SequenceReaderPlanContextV1,
) -> Result<()> {
    let submitted = control.submit(
        wall_clock_ms()?,
        InferenceRequest {
            request_id: context.request_id.to_string(),
            principal_id: "subject".into(),
            model_digest: plan.runtime().model_manifest_digest.to_string(),
            payload_digest: neuron_feature_request_digest_v1(plan.request())?.to_string(),
            maximum_tokens: 1,
            deadline_ms: context.deadline_unix_ms,
            semantic_digest: plan.digest().to_string(),
        },
    )?;
    let reserved = control.reserve(
        wall_clock_ms()?,
        context.request_id.as_str(),
        submitted.revision,
        Reservation {
            reservation_id: context.reservation_id.to_string(),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: context.deadline_unix_ms,
        },
    )?;
    control.assign(
        context.request_id.as_str(),
        reserved.revision,
        Assignment {
            worker_id: context.worker_id.to_string(),
            worker_generation: 1,
            assignment_digest: digest("fixture assignment").to_string(),
        },
    )?;
    Ok(())
}

pub async fn transport(
    root: &std::path::Path,
    context: &worker::SequenceReaderPlanContextV1,
) -> Result<(
    worker::SequenceReaderHostV2,
    tokio::task::JoinHandle<Result<Digest32>>,
)> {
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    let socket = root.join("feature.sock");
    let listener = tokio::net::UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    let signing = SigningKey::from_bytes(&[23; 32]);
    let authorizer = UnixFinalUseAuthorizer::from_config(FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: root.metadata()?.uid(),
        signer_id: "test.issuer".into(),
        verifying_key: signing.verifying_key().to_bytes(),
        authority_state_dir: root.join("final-use-authority"),
        authority_epoch: 1,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2000,
        issuer_process_identity: None,
    })?;
    let metrics = neuron::NeuronMetricsGroupCommitWriterV1::open(
        file(root, "metrics")?,
        context.scope_digest,
        generation(1),
    )?;
    let host = authorizer.into_sequence_reader_host(
        context.worker_id.clone(),
        generation(1),
        context.scope_digest,
        metrics,
    )?;
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await?;
        let size = usize::try_from(stream.read_u32().await?)?;
        if size == 0 || size > 16 * 1024 {
            return Err("frame bound".into());
        }
        let mut bytes = vec![0; size];
        stream.read_exact(&mut bytes).await?;
        let request: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
        let plan_digest = request.validate()?.digest();
        let now = wall_clock_ms()?;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "test.issuer".into(),
            authority_epoch: 1,
            grant_id: "test.feature-grant".into(),
            nonce: [97; 32],
            binding: request.binding.clone(),
            not_before_unix_ms: now.saturating_sub(1000),
            expires_at_unix_ms: request.proposal.deadline_unix_ms.min(now + 30_000),
        };
        let signature = signing.sign(&grant.signing_bytes()?).to_bytes().to_vec();
        let response = NeuronFeatureGrantResponseV2 {
            schema_version: request.schema_version,
            operation: request.operation,
            plan_digest: request.plan_digest,
            revocations: FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            result: NeuronFeatureGrantOutcomeV2::Granted {
                grant: Box::new(SignedFinalUseGrant { grant, signature }),
            },
        };
        let bytes = serde_json::to_vec(&response)?;
        stream.write_u32(u32::try_from(bytes.len())?).await?;
        stream.write_all(&bytes).await?;
        stream.flush().await?;
        Ok(plan_digest)
    });
    Ok((host, server))
}
