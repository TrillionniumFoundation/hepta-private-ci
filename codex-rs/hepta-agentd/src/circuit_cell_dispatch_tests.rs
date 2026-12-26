use super::GuardedCellDispatchV1;
use crate::CircuitCellTimeV1;
use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
use codex_hepta_neuron::NeuronFeatureReceiptV1;
use codex_hepta_neuron::NeuronFeatureRequestV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::cell::Cell;

#[derive(Default)]
struct RecordingPort {
    owned_calls: usize,
    borrowed_calls: usize,
    feature_pointer: Option<usize>,
}

impl NeuronInferenceControlPort for RecordingPort {
    fn execute_feature(
        &mut self,
        _request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.owned_calls += 1;
        Err(NeuronModelError::Rejected)
    }

    fn execute_feature_view(
        &mut self,
        request: &NeuronFeatureRequestViewV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.borrowed_calls += 1;
        self.feature_pointer = Some(request.feature_vector_q24.as_ptr() as usize);
        Err(NeuronModelError::Indeterminate)
    }
}

fn request() -> NeuronFeatureRequestV1 {
    NeuronFeatureRequestV1 {
        request_id: StableId::new("circuit.borrowed.feature").expect("request id"),
        generation: Generation::new(/*value*/ 1).expect("generation"),
        model_id: StableId::new("circuit.borrowed.model").expect("model id"),
        encoder_digest: Digest32::of_bytes(b"encoder"),
        head_digest: Digest32::of_bytes(b"head"),
        weights_digest: Digest32::of_bytes(b"weights"),
        input_digest: Digest32::of_bytes(b"input"),
        feature_vector_q24: vec![1 << 20, -(1 << 19)],
        expected_output_width: 1,
    }
}

#[test]
fn borrowed_dispatch_preserves_the_input_view_and_backend_outcome() {
    let request = request();
    let view = NeuronFeatureRequestViewV1::from(&request);
    let mut port = RecordingPort::default();
    let clock_calls = Cell::new(0);
    let now = CircuitCellTimeV1 {
        circuit_millis: 20,
        cell_micros: 30,
    };
    let mut clock = || {
        clock_calls.set(clock_calls.get() + 1);
        now
    };
    {
        let mut dispatch = GuardedCellDispatchV1::new(
            &mut port, &mut clock, now, /*circuit_deadline_ms*/ 21,
            /*cell_deadline_micros*/ 31,
        );
        assert_eq!(
            dispatch.execute_feature_view(&view),
            Err(NeuronModelError::Indeterminate)
        );
        assert_eq!(dispatch.observed_at(), Some(now));
    }
    assert_eq!(clock_calls.get(), 1);
    assert_eq!(
        (port.owned_calls, port.borrowed_calls, port.feature_pointer),
        (0, 1, Some(request.feature_vector_q24.as_ptr() as usize))
    );
}

#[test]
fn borrowed_dispatch_rejects_rewound_or_expired_clocks_before_model_contact() {
    let request = request();
    let view = NeuronFeatureRequestViewV1::from(&request);
    let not_before = CircuitCellTimeV1 {
        circuit_millis: 20,
        cell_micros: 30,
    };
    for now in [
        CircuitCellTimeV1 {
            circuit_millis: 19,
            cell_micros: 30,
        },
        CircuitCellTimeV1 {
            circuit_millis: 20,
            cell_micros: 29,
        },
        CircuitCellTimeV1 {
            circuit_millis: 21,
            cell_micros: 30,
        },
        CircuitCellTimeV1 {
            circuit_millis: 20,
            cell_micros: 31,
        },
    ] {
        let mut port = RecordingPort::default();
        let clock_calls = Cell::new(0);
        let mut clock = || {
            clock_calls.set(clock_calls.get() + 1);
            now
        };
        {
            let mut dispatch = GuardedCellDispatchV1::new(
                &mut port, &mut clock, not_before, /*circuit_deadline_ms*/ 21,
                /*cell_deadline_micros*/ 31,
            );
            assert_eq!(
                dispatch.execute_feature_view(&view),
                Err(NeuronModelError::Rejected)
            );
            assert_eq!(dispatch.observed_at(), None);
        }
        assert_eq!(clock_calls.get(), 1);
        assert_eq!(
            (port.owned_calls, port.borrowed_calls, port.feature_pointer),
            (0, 0, None)
        );
    }
}
