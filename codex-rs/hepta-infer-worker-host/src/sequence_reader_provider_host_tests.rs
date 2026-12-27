use super::*;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_types::Generation;
use std::fs::File;
use std::io::Write;
use std::sync::OnceLock;

const Q: i64 = 1 << 24;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}
fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn runtime_profile() -> SequenceReaderRuntimeV1 {
    static PROFILE: OnceLock<SequenceReaderRuntimeV1> = OnceLock::new();
    PROFILE
        .get_or_init(|| {
            // Independent host-side selection from the actual process image,
            // using the standard Linux utility rather than self-validating
            // against the same Rust implementation twice.
            let image = format!("/proc/{}/exe", std::process::id());
            let metadata = std::fs::metadata(&image).expect("actual process image");
            assert!(metadata.is_file() && metadata.len() <= 2 * 1024 * 1024 * 1024);
            let output = std::process::Command::new("sha256sum")
                .arg(image)
                .output()
                .expect("Linux coreutils sha256sum");
            assert!(output.status.success());
            let text = String::from_utf8(output.stdout).expect("digest output");
            let digest = text
                .split_whitespace()
                .next()
                .expect("digest")
                .parse::<Digest32>()
                .expect("selected image digest");
            SequenceReaderRuntimeV1::bootstrap(digest).expect("independent host selection")
        })
        .clone()
}

fn identity(modality: FeatureModalityV3) -> FeatureSequenceIdentityV3 {
    FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: id("subject"),
            purpose_id: id("reader"),
            scope_id: id("scope"),
            generation: Generation::new(/*value*/ 1).expect("generation"),
            authority_epoch: 1,
            encoder_digest: d("encoder"),
            tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"),
            normalizer_digest: d("normalizer"),
            quantization_digest: d("q24"),
            source_frontier_digest: d("source-frontier"),
            input_digest: d("complete admitted source"),
        },
        modality,
        preprocessing_digest: d("sequence-preprocess"),
        adapter_digest: d("sequence-adapter"),
    }
}

fn artifact_bytes(identity: &FeatureSequenceIdentityV3, width: usize) -> Vec<u8> {
    let mut first = vec![0; width];
    first[0] = Q;
    let mut last = vec![0; width];
    last[width - 1] = Q;
    serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.sequence-reader.head.v1", "cell_id":"reader",
        "encoder_digest":identity.base.encoder_digest.to_string(),
        "tokenizer_digest":identity.base.tokenizer_digest.to_string(),
        "normalizer_digest":identity.base.normalizer_digest.to_string(),
        "quantization_digest":identity.base.quantization_digest.to_string(),
        "preprocessing_digest":identity.preprocessing_digest.to_string(),
        "adapter_digest":identity.adapter_digest.to_string(),
        "modality": match identity.modality { FeatureModalityV3::Text => "text", FeatureModalityV3::Video => "video", _ => panic!("test modality") },
        "attention":"causal", "query_q24":first, "key_q24":last,
        "value_q24":first, "local_q24":last, "bias_q24":0
    })).expect("real parameter artifact")
}

fn loaded(bytes: &[u8]) -> LoadedSequenceHeadV1 {
    let mut file = tempfile::tempfile().expect("artifact file");
    file.write_all(bytes).expect("artifact bytes");
    LoadedSequenceHeadV1::load(file, Digest32::of_bytes(bytes)).expect("selected head")
}

fn sequence(
    identity: FeatureSequenceIdentityV3,
    values: Vec<i64>,
    mask: Vec<u8>,
    coordinates: Vec<FeatureCoordinatesV3>,
    expiry: u64,
) -> Arc<ImmutableFeatureSequenceV3> {
    Arc::new(
        ImmutableFeatureSequenceV3::build(
            identity,
            expiry,
            mask.len(),
            values.len() / mask.len(),
            Arc::from(values),
            Arc::from(mask),
            Arc::from(coordinates),
        )
        .expect("immutable sequence"),
    )
}

fn provider(sequence: Arc<ImmutableFeatureSequenceV3>, cap: u64) -> SequenceReaderProviderV1 {
    let bytes = artifact_bytes(sequence.identity(), sequence.shape().1);
    SequenceReaderProviderV1::bind(
        loaded(&bytes),
        sequence,
        runtime_profile(),
        SequenceReaderHostConfigV1 {
            model_id: id("reader-model"),
            maximum_attention_pairs: cap,
        },
    )
    .expect("bind provider")
}

fn context(expiry: u64) -> SequenceReaderPlanContextV1 {
    SequenceReaderPlanContextV1 {
        request_id: id("request"),
        worker_id: id("worker"),
        reservation_id: id("reservation"),
        deadline_unix_ms: expiry,
        scope_digest: d("scope"),
        ndu_snapshot_digest: d("ndu"),
    }
}

fn bank_artifact_bytes(
    identity: &FeatureSequenceIdentityV3,
    width: usize,
    index: usize,
) -> Vec<u8> {
    let mut document: serde_json::Value =
        serde_json::from_slice(&artifact_bytes(identity, width)).expect("head document");
    document["cell_id"] = serde_json::json!(format!("head-{index}"));
    for projection in ["query_q24", "key_q24", "value_q24"] {
        document[projection] = serde_json::json!(vec![0_i64; width]);
    }
    let mut local = vec![0; width];
    local[0] = (index % 8 + 1) as i64 * Q / 8;
    document["local_q24"] = serde_json::json!(local);
    serde_json::to_vec(&document).expect("independent parameter head")
}

fn bank_provider(
    sequence: Arc<ImmutableFeatureSequenceV3>,
    order: &[usize],
    cap: u64,
) -> Result<SequenceReaderProviderV1, SequenceProviderErrorV1> {
    let artifacts = order
        .iter()
        .map(|index| {
            loaded(&bank_artifact_bytes(
                sequence.identity(),
                sequence.shape().1,
                *index,
            ))
        })
        .collect();
    SequenceReaderProviderV1::bind_head_bank(
        artifacts,
        sequence,
        runtime_profile(),
        SequenceReaderHostConfigV1 {
            model_id: id("reader-model"),
            maximum_attention_pairs: cap,
        },
    )
}

#[path = "sequence_reader_head_bank_v1_tests.rs"]
mod head_bank;

#[test]
fn actual_executable_selection_is_stable_and_source_fingerprint_is_not_an_executable_claim() {
    // An incorrect first selection must not poison the observed-image cache.
    assert_eq!(
        SequenceReaderRuntimeV1::bootstrap(d("unselected executable")),
        Err(crate::SequenceRuntimeErrorV1::ExecutableMismatch)
    );
    let original = runtime_profile();
    let again = SequenceReaderRuntimeV1::bootstrap(original.executable_digest())
        .expect("same actual image");
    assert_eq!(original, again);
    assert_ne!(original.executable_digest(), original.source_fingerprint());
    assert_eq!(
        SequenceReaderRuntimeV1::bootstrap(d("unselected executable")),
        Err(crate::SequenceRuntimeErrorV1::ExecutableMismatch)
    );
}

#[test]
fn original_mask_coordinates_expiry_and_work_cap_are_bound_to_actual_requests_and_plans() {
    let identity = identity(FeatureModalityV3::Video);
    let expiry = unix_ms().expect("clock") + 60_000;
    let base = sequence(
        identity.clone(),
        vec![Q, 0, 0, 0],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        expiry,
    );
    let original = provider(Arc::clone(&base), /*cap*/ 3);
    let mut coordinates = vec![FeatureCoordinatesV3::default(); 2];
    coordinates[1].x = 256;
    let variants = [
        provider(
            sequence(
                identity.clone(),
                vec![Q, 0, 0, 0],
                vec![1, 0],
                vec![FeatureCoordinatesV3::default(); 2],
                expiry,
            ),
            3,
        ),
        provider(
            sequence(
                identity.clone(),
                vec![Q, 0, 0, 0],
                vec![1, 1],
                coordinates,
                expiry,
            ),
            3,
        ),
        provider(
            sequence(
                identity,
                vec![Q, 0, 0, 0],
                vec![1, 1],
                vec![FeatureCoordinatesV3::default(); 2],
                expiry + 1,
            ),
            3,
        ),
        provider(base, /*cap*/ 4),
    ];
    let context = context(expiry);
    let original_plan = original.freeze_plan(&context).expect("plan");
    assert_eq!(original_plan.final_use_binding().subject_id, "subject");
    assert_eq!(original_plan.request(), &original.request(id("request")));
    for changed in variants {
        assert_ne!(original.source_binding(), changed.source_binding());
        assert_ne!(
            original_plan.final_use_binding(),
            changed
                .freeze_plan(&context)
                .expect("changed plan")
                .final_use_binding()
        );
    }
}

#[test]
fn complete_wire_limit_and_actual_attention_budget_are_checked_without_truncation() {
    let identity = identity(FeatureModalityV3::Text);
    let expiry = unix_ms().expect("clock") + 60_000;
    let exact = sequence(
        identity.clone(),
        vec![0; 512],
        vec![1; 256],
        vec![FeatureCoordinatesV3::default(); 256],
        expiry,
    );
    assert_eq!(
        provider(exact, /*cap*/ 32_896)
            .request(id("request"))
            .feature_vector_q24
            .len(),
        512
    );
    let large = sequence(
        identity.clone(),
        vec![0; 768],
        vec![1; 256],
        vec![FeatureCoordinatesV3::default(); 256],
        expiry,
    );
    assert!(matches!(
        SequenceReaderProviderV1::bind(
            loaded(&artifact_bytes(&identity, /*width*/ 3)),
            large,
            runtime_profile(),
            SequenceReaderHostConfigV1 {
                model_id: id("reader"),
                maximum_attention_pairs: 32_896
            }
        ),
        Err(SequenceProviderErrorV1::IncompatibleSource)
    ));
    let two = sequence(
        identity.clone(),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        expiry,
    );
    assert!(matches!(
        SequenceReaderProviderV1::bind(
            loaded(&artifact_bytes(&identity, /*width*/ 2)),
            two,
            runtime_profile(),
            SequenceReaderHostConfigV1 {
                model_id: id("reader"),
                maximum_attention_pairs: 2
            }
        ),
        Err(SequenceProviderErrorV1::WorkLimit)
    ));
}

#[test]
fn expiry_is_rechecked_before_arithmetic_and_host_plan_cannot_extend_it() {
    let source = sequence(
        identity(FeatureModalityV3::Text),
        vec![Q, 0, 0, Q],
        vec![1, 1],
        vec![FeatureCoordinatesV3::default(); 2],
        1,
    );
    let provider = provider(source, /*cap*/ 3);
    assert!(matches!(
        provider.freeze_plan(&context(/*expiry*/ 2)),
        Err(SequenceProviderErrorV1::InvalidPlan)
    ));
    let request = provider.request(id("request"));
    let runtime = provider.runtime().clone();
    let mut backend = SequenceReaderBackend {
        provider: &provider,
    };
    assert!(matches!(
        backend.execute_feature(&request, &runtime),
        Err(NeuronMicrobatchErrorV1::DeadlineExpired)
    ));
    let mut changed = request;
    changed.input_digest = d("other input");
    assert!(matches!(
        backend.execute_feature(&changed, &runtime),
        Err(NeuronMicrobatchErrorV1::BackendOutputMismatch)
    ));
}

#[path = "sequence_reader_provider_integration_tests.rs"]
mod integration;
