//! Actual existing CPU Q24 Sequence Reader qualification under the adapter.
//! The signing fixture is not a deployed issuer; this does not run an Encoder,
//! establish a Cell/Circuit lease, or connect ordinary Agentd startup.

#[cfg(unix)]
#[path = "neuron_feature_issuer_integration_tests.rs"]
mod issuer_integration;

use super::*;
use crate::model_worker::SequenceAttentionPolicyV3;
use crate::model_worker::SequenceCellHeadV3;
use crate::model_worker::SequenceHeadBindingV3;
use crate::model_worker::SequenceHeadParametersV3;
use crate::model_worker::SequenceReadFenceV3;
use crate::model_worker::evaluate_sequence_heads_v3;
use crate::tests::FixtureValue as _;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;

struct SequenceBackend {
    sequence: Arc<ImmutableFeatureSequenceV3>,
    head: Arc<SequenceCellHeadV3>,
    runtime: NeuronModelRuntimeTupleV1,
    calls: u64,
}

impl NeuronFeatureBackendV2 for SequenceBackend {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1> {
        if selected != &self.runtime
            || request.input_digest != self.sequence.content_digest()
            || request.head_digest != self.head.digest()
            || request.weights_digest != self.head.digest()
            || request.feature_vector_q24 != self.sequence.values_q24()
        {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        self.calls += 1;
        let began = std::time::Instant::now();
        let result = evaluate_sequence_heads_v3(
            &SequenceReadFenceV3 {
                now_ms: system_unix_ms()?,
                expected_identity: self.sequence.identity().clone(),
                expected_content_digest: self.sequence.content_digest(),
                maximum_attention_pairs: 3,
            },
            &self.sequence,
            std::slice::from_ref(&self.head),
        )
        .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        assert_eq!(result.attention_pairs, 3);
        assert!(!result.authority.grants_any());
        // Known immutable parameter/input payload footprint, not process RSS.
        // The enclosing host resource sample remains unavailable in this test.
        let payload_bytes = self.head.parameter_count() * std::mem::size_of::<i64>()
            + std::mem::size_of_val(self.sequence.values_q24());
        Ok(NeuronFeatureObservedV2 {
            runtime: self.runtime.clone(),
            observation: NeuronFeatureObservationV1 {
                encoder_digest: self.sequence.identity().base.encoder_digest,
                head_digest: result.cells[0].head_digest,
                drive_q24: vec![result.cells[0].score_q24],
                prediction_q24: vec![0],
                observed_memory_bytes: payload_bytes as u64,
                // Four per-row i64 scratch vectors in this existing reference kernel.
                transient_allocation_bytes: (4
                    * self.sequence.shape().0
                    * std::mem::size_of::<i64>())
                    as u64,
                queue_age_micros: 0,
                latency_micros: u64::try_from(began.elapsed().as_micros()).fixture_value("latency"),
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        })
    }
}

fn sequence_fixture(values: Vec<i64>) -> (Fixture, SequenceBackend) {
    let mut fixture = Fixture::new();
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: id("subject"),
            purpose_id: id("reader-qualification"),
            scope_id: id("scope"),
            generation: generation(),
            authority_epoch: 1,
            encoder_digest: d("encoder"),
            tokenizer_digest: d("tokenizer"),
            preprocessor_digest: d("preprocessor"),
            normalizer_digest: d("normalizer"),
            quantization_digest: d("q24"),
            source_frontier_digest: d("reader-source"),
            input_digest: Digest32::of_bytes(
                &values
                    .iter()
                    .flat_map(|value| value.to_be_bytes())
                    .collect::<Vec<_>>(),
            ),
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: d("sequence-preprocess"),
        adapter_digest: d("sequence-adapter"),
    };
    let sequence = Arc::new(
        ImmutableFeatureSequenceV3::build(
            identity.clone(),
            fixture.now + 60_000,
            /*rows*/ 2,
            /*width*/ 2,
            Arc::from(values),
            Arc::from(vec![1, 1]),
            Arc::from(vec![FeatureCoordinatesV3::default(); 2]),
        )
        .fixture_value("actual immutable sequence"),
    );
    let head = Arc::new(
        SequenceCellHeadV3::new(
            SequenceHeadBindingV3 {
                cell_id: id("reader"),
                encoder_digest: identity.base.encoder_digest,
                tokenizer_digest: identity.base.tokenizer_digest,
                normalizer_digest: identity.base.normalizer_digest,
                quantization_digest: identity.base.quantization_digest,
                preprocessing_digest: identity.preprocessing_digest,
                adapter_digest: identity.adapter_digest,
                modality: identity.modality,
                attention: SequenceAttentionPolicyV3::Causal,
            },
            SequenceHeadParametersV3 {
                query_q24: vec![Q, 0],
                key_q24: vec![0, Q],
                value_q24: vec![Q, 0],
                local_q24: vec![0, Q],
                bias_q24: 0,
            },
        )
        .fixture_value("actual Reader head"),
    );
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: id("sequence-reader"),
        model_manifest_digest: d("sequence-reader-cpu-q24-v3"),
        weights_digest: head.digest(),
        tokenizer_digest: identity.base.tokenizer_digest,
        preprocessor_digest: identity.preprocessing_digest,
        quantization_digest: identity.base.quantization_digest,
        runtime_digest: d("evaluate-sequence-heads-v3"),
        device_digest: d("portable-cpu-q24"),
    };
    let request = NeuronFeatureRequestV1 {
        request_id: id("request"),
        generation: generation(),
        model_id: runtime.model_id.clone(),
        encoder_digest: identity.base.encoder_digest,
        head_digest: head.digest(),
        weights_digest: head.digest(),
        input_digest: sequence.content_digest(),
        feature_vector_q24: sequence.values_q24().to_vec(),
        expected_output_width: 1,
    };
    let mut frozen_identity = fixture.plan.plan.snapshot.identity().clone();
    frozen_identity.source_digest = Digest32::of_parts(&[
        identity
            .digest()
            .fixture_value("identity digest")
            .as_array(),
        sequence.content_digest().as_array(),
    ]);
    let snapshot = Arc::new(
        NeuronFrozenFeatureV1::freeze(frozen_identity, request.feature_vector_q24.clone())
            .fixture_value("source binding"),
    );
    fixture.plan = NeuronFeaturePlanV2::freeze(
        id("worker"),
        snapshot,
        fixture.now + 60_000,
        id("reservation"),
        request,
        runtime.clone(),
    )
    .fixture_value("full frozen plan");
    (
        fixture,
        SequenceBackend {
            sequence,
            head,
            runtime,
            calls: 0,
        },
    )
}

#[test]
fn existing_sequence_reader_runs_under_final_use_and_recovers_exact_order_sensitive_values() {
    for (values, expected) in [
        (vec![Q, 0, 0, Q], 10_485_760),
        (vec![0, Q, Q, 0], 5_592_405),
    ] {
        let (fixture, mut backend) = sequence_fixture(values);
        let authority = fixture.authority();
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        fixture.assign(&mut control);
        let signed = fixture.signed(fixture.plan.final_use_binding());
        let receipt = fixture
            .run(&mut control, &mut worker, &mut backend, &signed)
            .fixture_value("existing numerical backend");
        assert_eq!(receipt.drive_q24, vec![expected]);
        assert_eq!(receipt.runtime_tuple, backend.runtime);
        assert_eq!(backend.calls, 1);
        assert!(!receipt.authority.grants_any());
        drop(worker);
        drop(control);
        drop(authority);
        let before = fs::read(fixture.root.path().join("control")).fixture_value("control bytes");
        let metric_before =
            fs::read(fixture.root.path().join("metrics")).fixture_value("metrics bytes");
        let authority = fixture.authority();
        let mut worker = fixture.worker(&authority);
        let mut control = fixture.control();
        assert_eq!(
            recover_neuron_feature_v2(&control, &worker, &fixture.plan)
                .fixture_value("joint readback"),
            Some(receipt)
        );
        assert_eq!(
            fixture.run(&mut control, &mut worker, &mut backend, &signed),
            Err(NeuronFeatureControlErrorV2::ReconcileOnly)
        );
        assert_eq!(backend.calls, 1);
        drop(worker);
        drop(control);
        assert_eq!(
            fs::read(fixture.root.path().join("control")).fixture_value("control bytes"),
            before
        );
        assert_eq!(
            fs::read(fixture.root.path().join("metrics")).fixture_value("metrics bytes"),
            metric_before
        );
    }
}

#[test]
fn sequence_receipts_preserve_order_through_two_clean_reopens() {
    let cases = [([Q, 0, 0, Q], 10_485_760), ([0, Q, Q, 0], 5_592_405)];
    for (input, expected) in cases {
        let (fixture, mut backend) = sequence_fixture(input.to_vec());
        let receipt = recover_after_two_clean_reopens(&fixture, &mut backend);
        assert_eq!(backend.calls, 1);
        assert_eq!(receipt.runtime_tuple, backend.runtime);
        assert_eq!(receipt.drive_q24, vec![expected]);
    }
}
