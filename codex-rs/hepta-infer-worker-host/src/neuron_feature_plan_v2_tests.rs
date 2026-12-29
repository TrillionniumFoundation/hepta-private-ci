use super::super::NeuronSnapshotIdentityV1;
use super::*;
use crate::tests::FixtureValue as _;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_types::Generation;
use std::str::FromStr;

const Q: i64 = 1 << 24;

fn id(name: &str) -> StableId {
    StableId::new(name).fixture_value("id")
}

fn d(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}

fn snapshot() -> Arc<NeuronFrozenFeatureV1> {
    Arc::new(
        NeuronFrozenFeatureV1::freeze(
            NeuronSnapshotIdentityV1 {
                subject_id: id("subject"),
                scope_digest: d("scope"),
                ndu_snapshot_digest: d("ndu"),
                generation: Generation::new(/*value*/ 3).fixture_value("generation"),
                authority_epoch: 7,
                encoder_digest: d("encoder"),
                tokenizer_digest: d("tokenizer"),
                normalizer_digest: d("normalizer"),
                source_digest: d("source"),
            },
            vec![Q, -Q / 2],
        )
        .fixture_value("frozen source"),
    )
}

fn request() -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: id("request"),
        generation: Generation::new(/*value*/ 3).fixture_value("generation"),
        model_id: id("model"),
        encoder_digest: d("encoder"),
        head_digest: d("head"),
        weights_digest: d("weights"),
        input_digest: d("input"),
        feature_vector_q24: vec![Q, -Q / 2],
        expected_output_width: 2,
    }
}

fn runtime() -> NeuronModelRuntimeTupleV1 {
    NeuronModelRuntimeTupleV1 {
        model_id: id("model"),
        model_manifest_digest: d("manifest"),
        weights_digest: d("weights"),
        tokenizer_digest: d("model-tokenizer"),
        preprocessor_digest: d("model-preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
    }
}

fn plan(
    request: NeuronFeatureRequestV1,
    runtime: NeuronModelRuntimeTupleV1,
) -> NeuronFeaturePlanV2 {
    NeuronFeaturePlanV2::freeze(
        id("worker"),
        snapshot(),
        /*deadline_unix_ms*/ 9000,
        id("reservation"),
        request,
        runtime,
    )
    .fixture_value("complete feature plan")
}

#[test]
fn legacy_plan_and_final_use_binding_keep_their_pre_v2_canonical_bytes() {
    let legacy = NeuronMicrobatchPlanV1::freeze(
        id("worker"),
        snapshot(),
        /*deadline_unix_ms*/ 9000,
        vec![NeuronBatchHeadV1 {
            request_id: id("request"),
            reservation_id: id("reservation"),
            head_digest: d("head"),
            expected_width: 2,
        }],
    )
    .fixture_value("legacy plan");
    let hex = |value: &str| {
        Digest32::from_str(value)
            .fixture_value("canonical fixture")
            .into_array()
    };
    assert_eq!(
        legacy.final_use_binding(),
        FinalUseBinding {
            subject_id: "subject".into(),
            destination_id: "neuron.microbatch.worker.v1".into(),
            request_sha256: hex("e96bcfae8a59f737fa67c353d5dac50e5c1de7ddcd728f88ba26ce0666ba5c62"),
            scope_sha256: hex("2cee0a467af91262800daecf46bed207815b02625c9b5746c13207b63af82ce5"),
            payload_sha256: hex("7c3252dae623120a16e1f156414fa5ff6fddd2147e7ba29ad6d4bc2c6d0aee98"),
        }
    );
    let complete = plan(request(), runtime());
    assert_ne!(complete.digest(), legacy.digest());
    assert_ne!(
        complete.final_use_binding().scope_sha256,
        legacy.final_use_binding().scope_sha256
    );
    assert_eq!(
        complete.final_use_binding().destination_id,
        "neuron.feature.worker.v2"
    );
    assert_eq!(
        complete.final_use_binding(),
        plan(request(), runtime()).final_use_binding()
    );
}

#[test]
fn every_previously_omitted_request_or_runtime_identity_changes_the_binding() {
    let original = plan(request(), runtime()).final_use_binding();
    let mut changed_input = request();
    changed_input.input_digest = d("different-input");
    assert_ne!(plan(changed_input, runtime()).final_use_binding(), original);
    let mut changed_model = request();
    let mut changed_runtime = runtime();
    changed_model.model_id = id("different-model");
    changed_runtime.model_id = changed_model.model_id.clone();
    assert_ne!(
        plan(changed_model, changed_runtime).final_use_binding(),
        original
    );
    for field in 0..7 {
        let mut req = request();
        let mut selected = runtime();
        let digest = d("different-component");
        match field {
            0 => selected.model_manifest_digest = digest,
            1 => {
                selected.weights_digest = digest;
                req.weights_digest = digest;
            }
            2 => selected.tokenizer_digest = digest,
            3 => selected.preprocessor_digest = digest,
            4 => selected.quantization_digest = digest,
            5 => selected.runtime_digest = digest,
            6 => selected.device_digest = digest,
            _ => unreachable!("seven tuple components"),
        }
        assert_ne!(
            plan(req, selected).final_use_binding(),
            original,
            "component {field}"
        );
    }
}

#[test]
fn inconsistent_request_source_or_selected_runtime_cannot_form_a_complete_plan() {
    let freeze = |req, selected| {
        NeuronFeaturePlanV2::freeze(
            id("worker"),
            snapshot(),
            /*deadline_unix_ms*/ 9000,
            id("reservation"),
            req,
            selected,
        )
    };
    let mut req = request();
    req.generation = Generation::new(/*value*/ 4).fixture_value("generation");
    assert!(matches!(
        freeze(req, runtime()),
        Err(NeuronMicrobatchErrorV1::GenerationMismatch)
    ));
    let mut req = request();
    req.feature_vector_q24[0] += 1;
    assert!(matches!(
        freeze(req, runtime()),
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));
    let mut req = request();
    req.encoder_digest = d("other-encoder");
    assert!(matches!(
        freeze(req, runtime()),
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));
    let mut selected = runtime();
    selected.weights_digest = d("other-weights");
    assert!(matches!(
        freeze(request(), selected),
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));
    let mut selected = runtime();
    selected.device_digest = Digest32::ZERO;
    assert!(matches!(
        freeze(request(), selected),
        Err(NeuronMicrobatchErrorV1::InvalidPlan)
    ));
}

#[test]
fn pre_execution_runtime_identity_matches_a_real_numerical_receipt() {
    let request = request();
    let runtime = runtime();
    let expected = neuron_feature_runtime_tuple_digest_v1(&(&request).into(), &runtime)
        .fixture_value("pre-execution identity");
    let observation = NeuronFeatureObservationV1 {
        encoder_digest: request.encoder_digest,
        head_digest: request.head_digest,
        drive_q24: request
            .feature_vector_q24
            .iter()
            .map(|value| value / 2)
            .collect(),
        prediction_q24: vec![0; 2],
        observed_memory_bytes: 4096,
        transient_allocation_bytes: 64,
        queue_age_micros: 3,
        latency_micros: 9,
        status: NeuronFeatureTerminalStatusV1::Succeeded,
    };
    let receipt =
        build_neuron_feature_receipt_v1(&request, runtime, observation).fixture_value("receipt");
    assert_eq!(receipt.runtime_tuple_digest, expected);
    assert_eq!(receipt.drive_q24, vec![Q / 2, -Q / 4]);
    assert!(!receipt.authority.grants_any());
}
