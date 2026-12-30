//! Test-only source/model/issuer selection. Numerical observations come from the
//! original Worker and Q24 backend; this helper never builds an output receipt.

use super::*;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::AgentdSequenceReadoutBindingV1;
use codex_hepta_infer_worker_host::CellSequenceReaderV1;
use codex_hepta_infer_worker_host::CellSequenceReadoutV1;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::SequenceReaderHostConfigV1;
use codex_hepta_infer_worker_host::SequenceReaderHostV2;
use codex_hepta_infer_worker_host::SequenceReaderPlanContextV1;
use codex_hepta_infer_worker_host::SequenceReaderProviderV1;
use codex_hepta_infer_worker_host::SequenceReaderRuntimeV1;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantOutcomeV2;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantRequestV2;
use codex_hepta_infer_worker_host::final_use_authorizer::NeuronFeatureGrantResponseV2;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronHostResourceSampleV1;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::sync::OnceLock;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

pub(super) type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;

pub(super) fn runtime() -> SequenceReaderRuntimeV1 {
    static RUNTIME: OnceLock<SequenceReaderRuntimeV1> = OnceLock::new();
    RUNTIME
        .get_or_init(|| {
            let image = format!("/proc/{}/exe", std::process::id());
            let output = std::process::Command::new("sha256sum")
                .arg(image)
                .output()
                .unwrap();
            assert!(output.status.success());
            let text = String::from_utf8(output.stdout).unwrap();
            SequenceReaderRuntimeV1::bootstrap(
                text.split_whitespace().next().unwrap().parse().unwrap(),
            )
            .unwrap()
        })
        .clone()
}

pub(super) fn source_bytes(expires_at_ms: u64) -> Vec<u8> {
    serde_json::to_vec(&json!({
        "schema":"hepta.agentd.source.q24.v1", "rows":2, "width":2,
        "values_q24":[Q,0,0,Q], "mask":[1,1],
        "coordinates":[{"x":0,"y":0,"time_micros":0},{"x":0,"y":0,"time_micros":0}],
        "expires_at_ms":expires_at_ms
    }))
    .unwrap()
}

pub(super) struct SourceFixture {
    pub reader: SequenceReaderProviderV1,
    pub host: SequenceReaderHostV2,
    pub control: Arc<Mutex<DurableInferenceControl>>,
    pub attempt: File,
    pub binding: AgentdSequenceReadoutBindingV1,
    pub request: NeuronFeatureRequestV1,
    pub issuer_calls: Arc<AtomicUsize>,
    pub server: tokio::task::JoinHandle<Result<()>>,
}

fn file(root: &Path, name: &str) -> Result<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(root.join(name))?)
}

impl SourceFixture {
    pub(super) async fn new(
        root: &Path,
        identity: &AgentdIdentity,
        body: AuthBusObjectiveBody,
        source: Vec<u8>,
        ndu: Digest32,
    ) -> Result<Self> {
        std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
        let expiry = serde_json::from_slice::<serde_json::Value>(&source)?["expires_at_ms"]
            .as_u64()
            .unwrap();
        let envelope = decode_source_envelope_json_v1(body.source_envelope_json.as_bytes())?;
        let generation = Generation::new(identity.spawn_generation + 1)?;
        let source_identity = FeatureSequenceIdentityV3 {
            base: SharedFeatureIdentityV2 {
                principal_id: id(identity.agent_id.as_str()),
                purpose_id: id(&body.run_id),
                scope_id: id("scope:readout-fixture"),
                generation,
                authority_epoch: body.authority_epoch,
                encoder_digest: digest("encoder:fixture"),
                tokenizer_digest: digest("tokenizer:fixture"),
                preprocessor_digest: digest("preprocessor:fixture"),
                normalizer_digest: digest("normalizer:fixture"),
                quantization_digest: digest("q24:fixture"),
                source_frontier_digest: digest("source-frontier:fixture"),
                input_digest: Digest32::of_bytes(&source),
            },
            modality: FeatureModalityV3::Text,
            preprocessing_digest: digest("sequence-preprocess:fixture"),
            adapter_digest: digest("adapter:fixture"),
        };
        let sequence = Arc::new(ImmutableFeatureSequenceV3::build(
            source_identity.clone(),
            expiry,
            2,
            2,
            Arc::from(vec![Q, 0, 0, Q]),
            Arc::from(vec![1, 1]),
            Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
        )?);
        let artifact = serde_json::to_vec(&json!({
            "schema":"hepta.sequence-reader.head.v1", "cell_id":"reader:fixture",
            "encoder_digest":source_identity.base.encoder_digest.to_string(),
            "tokenizer_digest":source_identity.base.tokenizer_digest.to_string(),
            "normalizer_digest":source_identity.base.normalizer_digest.to_string(),
            "quantization_digest":source_identity.base.quantization_digest.to_string(),
            "preprocessing_digest":source_identity.preprocessing_digest.to_string(),
            "adapter_digest":source_identity.adapter_digest.to_string(), "modality":"text", "attention":"causal",
            "query_q24":[Q,0], "key_q24":[0,Q], "value_q24":[Q,0], "local_q24":[0,Q], "bias_q24":0
        }))?;
        let mut artifact_file = file(root, "selected-head.json")?;
        artifact_file.write_all(&artifact)?;
        artifact_file.sync_all()?;
        let reader = SequenceReaderProviderV1::bind(
            LoadedSequenceHeadV1::load(artifact_file, Digest32::of_bytes(&artifact))?,
            sequence,
            runtime(),
            SequenceReaderHostConfigV1 {
                model_id: id("model:readout-fixture"),
                maximum_attention_pairs: 3,
            },
        )?;
        let readout = CellSequenceReadoutV1::new(5, 0)?;
        let model = CellSequenceReaderV1::bind(
            &reader,
            readout.clone(),
            source_identity.base.source_frontier_digest,
        )?;
        let context = SequenceReaderPlanContextV1 {
            request_id: id(&format!("feature:{}", body.run_id)),
            worker_id: id("worker:readout-fixture"),
            reservation_id: id(&format!("reservation:{}", body.run_id)),
            deadline_unix_ms: expiry,
            scope_digest: envelope.principal_scope_digest,
            ndu_snapshot_digest: ndu,
        };
        let request = model.source_request(context.request_id.clone());
        let plan = model.freeze_cell_plan(&request, &context)?;
        let mut control = DurableInferenceControl::open(root.join("control"), 8)?;
        let now = now_ms()?;
        let submitted = control.submit(
            now,
            InferenceRequest {
                request_id: context.request_id.to_string(),
                principal_id: identity.agent_id.to_string(),
                model_digest: plan.runtime().model_manifest_digest.to_string(),
                payload_digest: neuron_feature_request_digest_v1(&request)?.to_string(),
                maximum_tokens: 1,
                deadline_ms: expiry,
                semantic_digest: plan.digest().to_string(),
            },
        )?;
        let reserved = control.reserve(
            now,
            context.request_id.as_str(),
            submitted.revision,
            Reservation {
                reservation_id: context.reservation_id.to_string(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: body.authority_epoch,
                valid_until_ms: expiry,
            },
        )?;
        control.assign(
            context.request_id.as_str(),
            reserved.revision,
            Assignment {
                worker_id: context.worker_id.to_string(),
                worker_generation: generation.get(),
                assignment_digest: digest("explicit fixture assignment").to_string(),
            },
        )?;
        let socket = root.join("feature.sock");
        let listener = tokio::net::UnixListener::bind(&socket)?;
        std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
        let signing = SigningKey::from_bytes(&[23; 32]);
        let authorizer = UnixFinalUseAuthorizer::from_config(FinalUseAuthorizerConfig {
            issuer_socket: socket,
            issuer_uid: rustix::process::geteuid().as_raw(),
            signer_id: "readout-test-issuer".into(),
            verifying_key: signing.verifying_key().to_bytes(),
            authority_state_dir: root.join("authority"),
            authority_epoch: body.authority_epoch,
            revocation_revision: 1,
            revoked_grant_ids: BTreeSet::new(),
            issuer_timeout_ms: 2_000,
            issuer_process_identity: None,
        })?;
        let metrics = NeuronMetricsGroupCommitWriterV1::open(
            file(root, "metrics")?,
            context.scope_digest,
            generation,
        )?;
        let host = authorizer.into_sequence_reader_host(
            context.worker_id.clone(),
            generation,
            context.scope_digest,
            metrics,
        )?;
        let attempt = file(root, "acquire")?;
        attempt.sync_all()?;
        File::open(root)?.sync_all()?;
        let issuer_calls = Arc::new(AtomicUsize::new(0));
        let calls = Arc::clone(&issuer_calls);
        let expected_plan = plan.digest();
        let server = tokio::spawn(async move {
            let (mut stream, _) = listener.accept().await?;
            calls.fetch_add(1, Ordering::SeqCst);
            let length = stream.read_u32().await? as usize;
            if length == 0 || length > 16_384 {
                return Err("invalid fixture request bound".into());
            }
            let mut bytes = vec![0; length];
            stream.read_exact(&mut bytes).await?;
            let proposal: NeuronFeatureGrantRequestV2 = serde_json::from_slice(&bytes)?;
            if proposal.validate()?.digest() != expected_plan {
                return Err("fixture issuer refuses a different selected plan".into());
            }
            let now = now_ms()?;
            let grant = FinalUseGrant {
                schema_version: 1,
                signer_id: "readout-test-issuer".into(),
                authority_epoch: proposal.proposal.authority_epoch,
                grant_id: "one-readout-test-use".into(),
                nonce: [97; 32],
                binding: proposal.binding.clone(),
                not_before_unix_ms: now.saturating_sub(1_000),
                expires_at_unix_ms: proposal.proposal.deadline_unix_ms.min(now + 30_000),
            };
            let signed = SignedFinalUseGrant {
                signature: signing.sign(&grant.signing_bytes()?).to_bytes().to_vec(),
                grant,
            };
            let response = NeuronFeatureGrantResponseV2 {
                schema_version: proposal.schema_version,
                operation: proposal.operation,
                plan_digest: proposal.plan_digest,
                revocations: FinalUseRevocations {
                    authority_epoch: proposal.proposal.authority_epoch,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
                result: NeuronFeatureGrantOutcomeV2::Granted {
                    grant: Box::new(signed),
                },
            };
            let bytes = serde_json::to_vec(&response)?;
            stream.write_u32(bytes.len().try_into()?).await?;
            stream.write_all(&bytes).await?;
            stream.flush().await?;
            Ok(())
        });
        Ok(Self {
            reader,
            host,
            control: Arc::new(Mutex::new(control)),
            attempt,
            binding: AgentdSequenceReadoutBindingV1 {
                body,
                source_bytes: source,
                readout,
                context,
                resources: NeuronHostResourceSampleV1::default(),
            },
            request,
            issuer_calls,
            server,
        })
    }
}
