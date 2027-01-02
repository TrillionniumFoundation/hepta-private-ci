//! Offline synthetic integration. No production plan, runtime selection or worker authorization.
//! Exercise the file loader, V3 sequence kernel and durable V1 numerical readback together.
use codex_hepta_infer_core as core_api;
use codex_hepta_infer_core::durable_control as dc;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::LoadedSequenceHeadV1;
use codex_hepta_infer_worker_host::model_worker::SequenceReadFenceV3;
use codex_hepta_infer_worker_host::model_worker::evaluate_sequence_heads_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fmt::Debug;
use std::io;
use std::io::Write;
use std::sync::Arc;

const Q: i64 = 1 << 24;
const CAPACITY: usize = 16;

fn checked<T, E: Debug>(result: Result<T, E>) -> io::Result<T> {
    result.map_err(|e| io::Error::other(format!("{e:?}")))
}

fn hash(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}

fn sequence(reversed: bool) -> io::Result<Arc<ImmutableFeatureSequenceV3>> {
    let id = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: checked(StableId::new("fixture"))?,
            purpose_id: checked(StableId::new("offline"))?,
            scope_id: checked(StableId::new("local"))?,
            generation: checked(Generation::new(1))?,
            authority_epoch: 1,
            encoder_digest: hash("encoder"),
            tokenizer_digest: hash("tokenizer"),
            normalizer_digest: hash("normalizer"),
            quantization_digest: hash("q24"),
            preprocessor_digest: hash("preprocessor"),
            source_frontier_digest: hash("frontier"),
            input_digest: hash(if reversed { "reverse" } else { "forward" }),
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: hash("text"),
        adapter_digest: hash("adapter"),
    };
    let mut rows = [[Q, 0], [0, Q], [Q / 2, -Q / 4]];
    if reversed {
        rows.reverse();
    }
    let feature = checked(ImmutableFeatureSequenceV3::build(
        id,
        1000,
        3,
        2,
        Arc::from(rows.concat()),
        Arc::from([1, 1, 1]),
        Arc::from([FeatureCoordinatesV3::default(); 3]),
    ))?;
    Ok(Arc::new(feature))
}

fn load(mode: &str) -> io::Result<LoadedSequenceHeadV1> {
    let data = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.sequence-reader.head.v1","cell_id":mode,
        "encoder_digest":hash("encoder").to_string(),
        "tokenizer_digest":hash("tokenizer").to_string(),
        "normalizer_digest":hash("normalizer").to_string(),
        "quantization_digest":hash("q24").to_string(),
        "preprocessing_digest":hash("text").to_string(),
        "adapter_digest":hash("adapter").to_string(),
        "attention":mode,"modality":"text",
        "query_q24":[Q,0],"key_q24":[0,Q],"value_q24":[Q,0],"local_q24":[0,Q],"bias_q24":0
    }))?;
    let expected = Digest32::of_bytes(&data);
    let mut file = tempfile::tempfile()?;
    file.write_all(&data)?;
    let loaded = checked(LoadedSequenceHeadV1::load(file, expected))?;
    assert_eq!(loaded.artifact_digest(), expected);
    Ok(loaded)
}

type Binding = (
    core_api::NeuronFeatureRequestV1,
    core_api::NeuronModelRuntimeTupleV1,
);

fn begin(
    control: &mut dc::DurableInferenceControl,
    seq: &ImmutableFeatureSequenceV3,
    head: &LoadedSequenceHeadV1,
    tag: &str,
) -> io::Result<Binding> {
    let id = format!("{tag}.{}", head.head().cell_id().as_str());
    let entry = seq.identity();
    let request = core_api::NeuronFeatureRequestV1 {
        request_id: checked(StableId::new(&id))?,
        generation: entry.base.generation,
        model_id: head.head().cell_id().clone(),
        encoder_digest: entry.base.encoder_digest,
        head_digest: head.head().digest(),
        weights_digest: head.head().digest(),
        input_digest: seq.content_digest(),
        feature_vector_q24: seq.values_q24().to_vec(),
        expected_output_width: 1,
    };
    // Local fixture identifiers. This is not the deployed sequence-provider binding.
    let runtime = core_api::NeuronModelRuntimeTupleV1 {
        model_id: request.model_id.clone(),
        model_manifest_digest: head.artifact_digest(),
        weights_digest: request.weights_digest,
        tokenizer_digest: entry.base.tokenizer_digest,
        preprocessor_digest: entry.preprocessing_digest,
        quantization_digest: entry.base.quantization_digest,
        runtime_digest: hash("offline.test"),
        device_digest: hash("fixture.cpu"),
    };
    let pending = checked(control.submit(
        1,
        dc::InferenceRequest {
            request_id: id.clone(),
            principal_id: "fixture".into(),
            model_digest: runtime.model_manifest_digest.to_string(),
            payload_digest:
                checked(core_api::neuron_feature_request_digest_v1(&request))?.to_string(),
            maximum_tokens: 1,
            deadline_ms: 1000,
            semantic_digest: hash(&id).to_string(),
        },
    ))?;
    let reserved = checked(control.reserve(
        1,
        &id,
        pending.revision,
        dc::Reservation {
            reservation_id: format!("r.{id}"),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: 1000,
        },
    ))?;
    checked(control.assign(
        &id,
        reserved.revision,
        dc::Assignment {
            worker_id: "local".into(),
            worker_generation: 1,
            assignment_digest: hash(&format!("a.{id}")).to_string(),
        },
    ))?;
    checked(control.begin_neuron_feature_request(1, request.clone(), runtime.clone()))?;
    Ok((request, runtime))
}

#[test]
fn sequence_files_to_q24_receipts_reopen_without_reexecution() -> io::Result<()> {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("control");
    let mut expected = Vec::new();
    {
        let mut control = checked(dc::DurableInferenceControl::open(&path, CAPACITY))?;
        let causal = load("causal")?;
        let other = load("bidirectional")?;
        let heads = [Arc::clone(causal.head()), Arc::clone(other.head())];
        for (tag, reverse, scores) in [
            ("forward", false, [7_482_431, 5_711_503]),
            ("reverse", true, [5_219_578, 5_711_503]),
        ] {
            let snapshot = sequence(reverse)?;
            let entries = [
                begin(&mut control, &snapshot, &causal, tag)?,
                begin(&mut control, &snapshot, &other, tag)?,
            ];
            let fence = SequenceReadFenceV3 {
                now_ms: 2,
                expected_identity: snapshot.identity().clone(),
                expected_content_digest: snapshot.content_digest(),
                maximum_attention_pairs: 15,
            };
            let batch = checked(evaluate_sequence_heads_v3(&fence, &snapshot, &heads))?;
            assert_eq!(batch.attention_pairs, 15);
            assert_eq!(batch.cells.len(), 2);
            assert_eq!(batch.feature_content_digest, snapshot.content_digest());
            for (((request, runtime), item), score) in
                entries.into_iter().zip(&batch.cells).zip(scores)
            {
                assert_eq!(item.cell_id, request.model_id);
                assert_eq!(item.head_digest, request.head_digest);
                assert_eq!(item.score_q24, score);
                let observation = core_api::NeuronFeatureObservationV1 {
                    encoder_digest: request.encoder_digest,
                    head_digest: item.head_digest,
                    drive_q24: vec![item.score_q24],
                    prediction_q24: vec![0],
                    // Synthetic counters here are not a measured process resource report.
                    observed_memory_bytes: 1024,
                    transient_allocation_bytes: 96,
                    queue_age_micros: 0,
                    latency_micros: 1,
                    status: core_api::NeuronFeatureTerminalStatusV1::Succeeded,
                };
                let receipt = checked(control.record_neuron_feature_observation(
                    &request,
                    runtime.clone(),
                    observation,
                ))?;
                checked(core_api::verify_neuron_feature_receipt_v1(
                    &request, &receipt,
                ))?;
                assert_eq!(receipt.drive_q24, [score]);
                expected.push((request, runtime, receipt));
            }
        }
    }
    let before = std::fs::read(&path)?;
    assert_eq!(expected.len(), 4);
    {
        let restored = checked(dc::DurableInferenceControl::open(&path, CAPACITY))?;
        for (request, runtime, receipt) in expected {
            let row = checked(restored.neuron_feature_request_record(&request))?
                .ok_or_else(|| io::Error::other("missing numerical receipt"))?;
            assert_eq!(row.request, request);
            assert_eq!(row.runtime, runtime);
            assert_eq!(row.receipt.as_ref(), Some(&receipt));
            checked(core_api::verify_neuron_feature_receipt_v1(
                &request, &receipt,
            ))?;
        }
    }
    assert_eq!(std::fs::read(&path)?, before);
    Ok(())
}
