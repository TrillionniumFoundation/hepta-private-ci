//! Real Sequence provider, FinalUse, inference.control and metrics WALs.
//! Source and scope/NDU selections are explicit qualification-host inputs;
//! this is not a production Cell/Circuit source admission or default route.

use std::collections::BTreeSet;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::OnceLock;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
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
use codex_hepta_infer_worker_host::SequenceReaderDispatchV1;
use codex_hepta_infer_worker_host::SequenceReaderHostConfigV1;
use codex_hepta_infer_worker_host::SequenceReaderPlanContextV1;
use codex_hepta_infer_worker_host::SequenceReaderProviderV1;
use codex_hepta_infer_worker_host::SequenceReaderRuntimeV1;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronHostResourceSampleV1;
use codex_hepta_infer_worker_host::neuron_microbatch::NeuronMicrobatchWorkerV1;
use codex_hepta_infer_worker_host::neuron_microbatch::recover_neuron_feature_v2;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::super::native;
use super::super::publication::PublishedContextArtifact;
use super::selection;
use super::selection::IndependentSelectionFixture;

#[derive(Debug)]
pub(super) struct WorkerRead {
    pub request: NeuronFeatureRequestV1,
    pub receipt: NeuronFeatureReceiptV1,
}

pub(super) fn run_selected(
    fixture: &native::Fixture,
    published: &PublishedContextArtifact,
    selected: &IndependentSelectionFixture,
    root: &Path,
) -> selection::TestResult<WorkerRead> {
    let (full, loaded) = selection::load(fixture, published, selected)?;
    let generation = full.generation;
    let expires_at = selected.signed.expires_at.min(full.expires_at);
    let context = SequenceReaderPlanContextV1 {
        request_id: native::id(&format!("parameter-next-request-{}", generation.get())),
        worker_id: native::id("parameter-native-worker"),
        reservation_id: native::id(&format!("parameter-reservation-{}", generation.get())),
        deadline_unix_ms: expires_at,
        scope_digest: native::digest("parameter-adoption-fixture-scope"),
        ndu_snapshot_digest: native::digest("parameter-adoption-fixture-frozen-ndu"),
    };
    let reader = SequenceReaderProviderV1::bind(
        loaded,
        source(generation, expires_at),
        runtime_profile(),
        SequenceReaderHostConfigV1 {
            model_id: full.artifact_id.clone(),
            maximum_attention_pairs: 1,
        },
    )
    .expect("unchanged provider checks the source/head binding");
    let plan = reader
        .freeze_plan(&context)
        .expect("actual complete feature plan");
    assert_eq!(plan.request().generation, full.generation);
    assert_eq!(plan.runtime().weights_digest, full.bytes_digest);
    // Selection remains independently required immediately before this test
    // host hands the plan to the existing reservation and FinalUse owners.
    let owner = &fixture.owner.as_ref().expect("native owner").artifacts;
    let verifier = selected.verifier();
    selection::checked_current(
        owner,
        &verifier,
        &selected.signed,
        &full,
        native::owners::now_ms().expect("fresh clock"),
    )?;
    let now = native::owners::now_ms().expect("actual provider host clock");
    std::fs::create_dir_all(root).expect("only this test's inference owner root");
    let key = SigningKey::from_bytes(&[37; 32]);
    let authority = open_authority(root, &key);
    let mut worker = open_worker(root, generation, &context, &authority);
    let mut control = DurableInferenceControl::open(root.join("control"), /*capacity*/ 8)
        .expect("original durable inference control");
    let submitted = control
        .submit(
            now,
            InferenceRequest {
                request_id: context.request_id.to_string(),
                principal_id: "parameter-native-principal".into(),
                model_digest: plan.runtime().model_manifest_digest.to_string(),
                payload_digest: neuron_feature_request_digest_v1(plan.request())
                    .expect("original request digest")
                    .to_string(),
                maximum_tokens: 1,
                deadline_ms: expires_at,
                semantic_digest: plan.digest().to_string(),
            },
        )
        .expect("actual submitted request");
    let reserved = control
        .reserve(
            now,
            context.request_id.as_str(),
            submitted.revision,
            Reservation {
                reservation_id: context.reservation_id.to_string(),
                quota_units: 1,
                maximum_tokens: 1,
                authority_epoch: 1,
                valid_until_ms: expires_at,
            },
        )
        .expect("actual reserved request");
    control
        .assign(
            context.request_id.as_str(),
            reserved.revision,
            Assignment {
                worker_id: context.worker_id.to_string(),
                worker_generation: generation.get(),
                assignment_digest: native::digest(&format!(
                    "parameter-assignment-{}",
                    generation.get()
                ))
                .to_string(),
            },
        )
        .expect("original generation-bound worker assignment");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "parameter.native.final-use".into(),
        authority_epoch: 1,
        grant_id: format!("parameter-feature-use-{}", generation.get()),
        nonce: [u8::try_from(generation.get()).expect("two qualification generations"); 32],
        binding: plan.final_use_binding(),
        not_before_unix_ms: now.saturating_sub(1000),
        expires_at_unix_ms: expires_at,
    };
    let signed = SignedFinalUseGrant {
        signature: key
            .sign(&grant.signing_bytes().expect("original grant preimage"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    // File work and reservation may wait: reacquire the original CURRENT and
    // live selector again. No cached materialization/selection receipt grants
    // this dispatch; the actual worker separately consumes the FinalUse grant.
    selection::checked_current(
        owner,
        &verifier,
        &selected.signed,
        &full,
        native::owners::now_ms().expect("dispatch clock"),
    )?;
    let receipt = reader
        .run_authorized(SequenceReaderDispatchV1 {
            worker: &mut worker,
            control: &mut control,
            context: &context,
            signed: &signed,
            resources: NeuronHostResourceSampleV1::default(),
        })
        .expect("actual FinalUse consumption and original worker arithmetic");
    selection::checked_current(
        owner,
        &verifier,
        &selected.signed,
        &full,
        native::owners::now_ms().expect("receipt clock"),
    )?;
    assert_eq!(
        (
            reader.artifact_digest(),
            receipt.head_digest,
            receipt.runtime_tuple.weights_digest
        ),
        (full.bytes_digest, full.bytes_digest, full.bytes_digest),
    );
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let request = plan.request().clone();
    drop(worker);
    drop(control);
    drop(authority);
    let authority = open_authority(root, &key);
    let worker = open_worker(root, generation, &context, &authority);
    let control = DurableInferenceControl::open(root.join("control"), /*capacity*/ 8)
        .expect("reopen same inference.control WAL");
    assert_eq!(
        recover_neuron_feature_v2(&control, &worker, &plan).expect("original cross-WAL recovery"),
        Some(receipt.clone()),
    );
    Ok(WorkerRead { request, receipt })
}

fn open_authority(root: &Path, key: &SigningKey) -> FinalUseAuthority {
    FinalUseAuthority::open_state_dir(
        &root.join("authority"),
        "parameter.native.final-use".into(),
        key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("original independent FinalUse verifier and durable nonce store")
}

fn open_worker(
    root: &Path,
    generation: Generation,
    context: &SequenceReaderPlanContextV1,
    authority: &FinalUseAuthority,
) -> NeuronMicrobatchWorkerV1 {
    let metrics = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(root.join(format!("metrics-generation-{}", generation.get())))
        .expect("original generation-specific metrics WAL");
    NeuronMicrobatchWorkerV1::new_authorized(
        context.worker_id.clone(),
        generation,
        context.scope_digest,
        NeuronMetricsGroupCommitWriterV1::open(metrics, context.scope_digest, generation)
            .expect("original metrics writer"),
        authority.clone(),
    )
    .expect("original authorized worker")
}

fn source(generation: Generation, expires_at: u64) -> Arc<ImmutableFeatureSequenceV3> {
    Arc::new(
        ImmutableFeatureSequenceV3::build(
            FeatureSequenceIdentityV3 {
                base: SharedFeatureIdentityV2 {
                    principal_id: native::id("parameter-native-principal"),
                    purpose_id: native::id("parameter-native-numerical-qualification"),
                    scope_id: native::id("parameter-native-scope"),
                    generation,
                    authority_epoch: 1,
                    encoder_digest: native::digest("encoder"),
                    tokenizer_digest: native::digest("tokenizer"),
                    preprocessor_digest: native::digest("preprocessor"),
                    normalizer_digest: native::digest("normalizer"),
                    quantization_digest: native::digest("quantization"),
                    source_frontier_digest: native::digest("parameter-native-numerical-source"),
                    input_digest: native::digest("parameter-native-numerical-input"),
                },
                modality: FeatureModalityV3::Text,
                preprocessing_digest: native::digest("preprocessor"),
                adapter_digest: native::digest("parameter-native-sequence-adapter"),
            },
            expires_at,
            /*rows*/ 1,
            /*width*/ 2,
            Arc::from(vec![0_i64, 0]),
            Arc::from(vec![1]),
            Arc::from(vec![FeatureCoordinatesV3::default()]),
        )
        .expect("same frozen synthetic input, explicitly rebound to selected generation"),
    )
}

fn runtime_profile() -> SequenceReaderRuntimeV1 {
    static PROFILE: OnceLock<SequenceReaderRuntimeV1> = OnceLock::new();
    PROFILE
        .get_or_init(|| {
            // Same original Linux host qualification strategy: independent
            // sha256sum of this running image, then the real bounded bootstrap.
            let image = format!("/proc/{}/exe", std::process::id());
            let metadata = std::fs::metadata(&image).expect("actual executable");
            assert!(metadata.is_file() && metadata.len() <= 2 * 1024 * 1024 * 1024);
            let output = std::process::Command::new("sha256sum")
                .arg(image)
                .output()
                .expect("original Linux qualification tool");
            assert!(output.status.success());
            let digest = String::from_utf8(output.stdout)
                .expect("hash output")
                .split_whitespace()
                .next()
                .expect("digest")
                .parse::<Digest32>()
                .expect("independently selected executable digest");
            SequenceReaderRuntimeV1::bootstrap(digest).expect("original executable bootstrap")
        })
        .clone()
}
