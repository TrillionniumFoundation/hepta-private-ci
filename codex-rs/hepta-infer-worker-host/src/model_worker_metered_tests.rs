use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::*;
use crate::model_worker::DriverRunObservation;
use crate::model_worker::ModelDriver;
use crate::model_worker::ModelManifest;
use crate::model_worker::ResourceGrant;
use crate::model_worker::WorkerRequest;
use crate::model_worker::canonical_neuron_feature_payload_digest;

const Q: i64 = 1 << 24;

/// A deterministic declared-count fixture, not a real model or physical meter.
struct ObservedFeatureDriver {
    calls: Arc<AtomicUsize>,
}

impl ModelDriver for ObservedFeatureDriver {
    fn load(&mut self, _manifest: &ModelManifest) -> Result<DriverModelHandle, Error> {
        Ok(DriverModelHandle {
            opaque_id: "metered-fixture-handle".to_owned(),
            observed_memory_bytes: 4096,
        })
    }

    fn run(
        &mut self,
        _handle: &DriverModelHandle,
        _request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error> {
        Err(Error::FeatureContract)
    }

    fn unload(&mut self, _handle: DriverModelHandle) -> Result<(), Error> {
        Ok(())
    }
}

impl NeuronFeatureDriver for ObservedFeatureDriver {
    fn run_neuron_features(
        &mut self,
        _handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(DriverNeuronFeatureObservation {
            terminal_observed: true,
            succeeded: true,
            encoder_digest: request.encoder_digest.clone(),
            head_digest: request.head_digest.clone(),
            drive_q24: vec![Q; request.expected_output_width],
            prediction_q24: vec![0; request.expected_output_width],
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 2048,
            queue_age_micros: 7,
            latency_micros: 20,
        })
    }
}

impl MeteredNeuronFeatureDriver for ObservedFeatureDriver {
    fn run_neuron_features_metered(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverMeteredNeuronFeatureObservation, Error> {
        let feature = self.run_neuron_features(handle, request)?;
        Ok(DriverMeteredNeuronFeatureObservation {
            feature,
            consumed_tokens: 4,
        })
    }
}

fn loaded_worker(calls: Arc<AtomicUsize>) -> InferenceWorker<ObservedFeatureDriver> {
    let mut worker = InferenceWorker::new(
        /*now_ms*/ 100,
        "worker.metered".to_owned(),
        /*generation*/ 3,
        ResourceGrant {
            grant_id: "grant.metered".to_owned(),
            authority_epoch: 2,
            generation: 3,
            expires_at_ms: 10_000,
            revoked: false,
            maximum_models: 2,
            maximum_active_requests: 4,
            maximum_memory_bytes: 8192,
            semantic_digest: "1".repeat(/*n*/ 64),
        },
        ObservedFeatureDriver { calls },
    )
    .expect("ordinary fixture worker");
    worker
        .load_model(
            /*now_ms*/ 100,
            ModelManifest {
                model_id: "model.metered".to_owned(),
                model_digest: "2".repeat(/*n*/ 64),
                weights_digest: "3".repeat(/*n*/ 64),
                tokenizer_digest: "4".repeat(/*n*/ 64),
                preprocessor_digest: "5".repeat(/*n*/ 64),
                quantization_digest: "6".repeat(/*n*/ 64),
                runtime_digest: "7".repeat(/*n*/ 64),
                device_digest: "8".repeat(/*n*/ 64),
                maximum_tokens: 128,
            },
        )
        .expect("ordinary fixture load");
    worker
}

#[test]
fn observed_meter_preserves_exact_current_receipt_and_driver_count() {
    let plain_calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let metered_calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let mut plain = loaded_worker(Arc::clone(&plain_calls));
    let mut metered = loaded_worker(Arc::clone(&metered_calls));
    let mut request = NeuronFeatureRequest {
        authorization: WorkerRequest {
            request_id: "request.metered".to_owned(),
            reservation_id: "reservation.metered".to_owned(),
            model_digest: "2".repeat(/*n*/ 64),
            payload_digest: "e".repeat(/*n*/ 64),
            maximum_tokens: 64,
            deadline_ms: 9000,
            lease_payload_digest: "e".repeat(/*n*/ 64),
            reservation_model_digest: "2".repeat(/*n*/ 64),
            reservation_maximum_tokens: 64,
            cancelled: false,
        },
        encoder_digest: "a".repeat(/*n*/ 64),
        head_digest: "b".repeat(/*n*/ 64),
        weights_digest: "3".repeat(/*n*/ 64),
        input_digest: "c".repeat(/*n*/ 64),
        feature_vector_q24: vec![Q / 4, -(Q / 8)],
        expected_output_width: 2,
    };
    let payload = canonical_neuron_feature_payload_digest(&request);
    request.authorization.payload_digest = payload.clone();
    request.authorization.lease_payload_digest = payload;
    let expected_receipt = plain
        .run_neuron_features_receipt(/*now_ms*/ 100, "model.metered", request.clone())
        .expect("ordinary unmetered reference");
    let actual = metered
        .run_neuron_features_receipt_metered(/*now_ms*/ 100, "model.metered", request)
        .expect("ordinary observed meter");
    let mut expected_diagnostic = NeuronObservedTokenDiagnosticV1 {
        request_id: "request.metered".to_owned(),
        reservation_id: "reservation.metered".to_owned(),
        worker_id: "worker.metered".to_owned(),
        worker_generation: 3,
        request_digest: expected_receipt.request_digest,
        receipt_digest: expected_receipt.receipt_digest,
        status: NeuronFeatureTerminalStatusV1::Succeeded,
        consumed_tokens: 4,
        diagnostic_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    expected_diagnostic.diagnostic_digest = expected_diagnostic.computed_digest();
    assert_eq!(
        actual,
        NeuronFeatureMeteredReceiptV1 {
            receipt: expected_receipt,
            diagnostic: Some(expected_diagnostic),
        }
    );
    assert!(
        actual
            .diagnostic
            .as_ref()
            .is_some_and(NeuronObservedTokenDiagnosticV1::validate_integrity)
    );
    assert_eq!(
        (
            plain_calls.load(Ordering::SeqCst),
            metered_calls.load(Ordering::SeqCst),
        ),
        (1, 1)
    );
}
