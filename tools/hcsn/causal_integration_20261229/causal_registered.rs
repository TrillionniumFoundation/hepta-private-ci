//! Unit test for the existing codex-hepta-neuron crate. No worker or effect calls.
use crate::cell_test_support::{checked, definition, id, input};
use crate::{
    CellEncodedInputV1, CellEncodingRequestV1, CellExecutionError, CellInferenceReadbackPortV1,
    CellInputEncoderV1, CellPartitionOwnerV1, CellStateOwnerV1, CellStepEntryV1,
    NeuronInferenceControlPort, NeuronModelError, NeuronRuntimeConfigV1, commit_cell_step,
    decide_cell, enter_cell_step, infer_cell_with_clock, recover_cell_inference,
};
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, build_neuron_feature_receipt_v1,
    verify_neuron_feature_receipt_v1,
};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation};
use serde::Deserialize;

const DATA: &[u8] = include_bytes!("readouts.json");
const PIN: &str = "297a88de9a61997330d10cc9908dfc3d721fc0df6757bf15cf2dc1aaffd96bc4";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    pin: String,
    manifest: String,
    encoder: String,
    weights: [String; 2],
    frames: [Frame; 4],
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    scores: [i64; 28],
    head: String,
    feature: String,
    model: String,
}

// Only the registered 28 scores plus the previous committed 8-channel forecast.
struct Physical(Vec<i64>);

impl Physical {
    fn bytes(&self) -> Vec<u8> {
        self.0.iter().flat_map(|x| x.to_be_bytes()).collect()
    }
}

impl CellInputEncoderV1 for Physical {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if self.0.len() != 36 || r.observation != self.bytes().as_slice() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: r.encoder_digest,
            feature_vector_q24: self.0.clone(),
            consumed_bytes: r.observation.len(),
            truncated_bytes: 0,
        })
    }
}

// The test is the only caller. The cost fields below are deterministic fixture data.
struct Replay<'a> {
    runtime: &'a NeuronRuntimeConfigV1,
    expected: &'a Physical,
    saved: Option<NeuronFeatureReceiptV1>,
    lose_reply: bool,
    reads: u32,
}

impl NeuronInferenceControlPort for Replay<'_> {
    fn execute_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let c = self.runtime;
        if self.saved.is_some()
            || r.generation != c.generation
            || r.model_id != c.model_id
            || r.encoder_digest != c.encoder_digest
            || r.weights_digest != c.weights_digest
            || r.head_digest != c.head_digest
            || r.expected_output_width != 8
            || r.feature_vector_q24 != self.expected.0
        {
            return Err(NeuronModelError::Rejected);
        }
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: c.model_id.clone(),
            model_manifest_digest: c.model_manifest_digest,
            weights_digest: c.weights_digest,
            tokenizer_digest: c.tokenizer_digest,
            preprocessor_digest: c.preprocessor_digest,
            quantization_digest: c.quantization_digest,
            runtime_digest: c.runtime_digest,
            device_digest: c.device_digest,
        };
        let observation = NeuronFeatureObservationV1 {
            encoder_digest: c.encoder_digest,
            head_digest: c.head_digest,
            drive_q24: r.feature_vector_q24[..8].to_vec(),
            prediction_q24: r.feature_vector_q24[28..].to_vec(),
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 4096,
            queue_age_micros: 3,
            latency_micros: 20,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt = checked(build_neuron_feature_receipt_v1(r, runtime, observation));
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        let mut wrong = r.clone();
        wrong.feature_vector_q24[8] ^= 1;
        assert!(verify_neuron_feature_receipt_v1(&wrong, &receipt).is_err());
        self.saved = Some(receipt.clone());
        if self.lose_reply {
            return Err(NeuronModelError::Indeterminate);
        }
        Ok(receipt)
    }
}

impl CellInferenceReadbackPortV1 for Replay<'_> {
    fn read_feature(
        &mut self,
        r: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        let saved = self.saved.as_ref().ok_or(NeuronModelError::Unavailable)?;
        verify_neuron_feature_receipt_v1(r, saved).map_err(|_| NeuronModelError::Rejected)?;
        Ok(Some(saved.clone()))
    }
}

#[test]
fn registered_physical_cell() {
    assert_eq!(Digest32::of_bytes(DATA).to_string(), PIN);
    let packets: [Packet; 4] = checked(serde_json::from_slice(DATA));
    for packet in packets {
        let mut previous = [0_i64; 8];
        for g in 0..2 {
            // New Sparse partition per generation. Only the delayed forecast carries across.
            let mut def = definition();
            def.bundle_digest = checked(packet.pin.parse());
            def.max_input_bytes = 36 * 8;
            def.native.width = 8;
            def.native.generation = checked(Generation::new(g as u64 + 1));
            def.native.model_digest = checked(packet.frames[2 * g].head.parse());
            def.runtime.generation = def.native.generation;
            def.runtime.calibration.generation = def.native.generation;
            def.runtime.native_config_digest = checked(def.native.digest());
            def.runtime.model_id = id("hcsn:projection");
            def.runtime.model_manifest_digest = checked(packet.manifest.parse());
            def.runtime.encoder_digest = checked(packet.encoder.parse());
            def.runtime.head_digest = def.native.model_digest;
            def.runtime.weights_digest = checked(packet.weights[g].parse());
            def.runtime.input_feature_dimension = 36;
            def.runtime.state_width = 8;
            let run = format!("registered:{}:{g}", packet.pin);
            let initial = input(&run);
            let mut owner = checked(CellPartitionOwnerV1::new(1, 2));
            checked(owner.admit(initial.scope.clone(), &def, initial.source_frontier, 1));
            let mut checkpoint = Digest32::ZERO;
            for t in 2 * g..2 * g + 2 {
                let frame = &packet.frames[t];
                assert_eq!(frame.head, def.runtime.head_digest.to_string());
                let mut values = frame.scores.to_vec();
                values.extend_from_slice(&previous);
                let encoder = Physical(values);
                let mut req = initial.clone();
                req.operation_id = id(&format!("physical:{t}"));
                let now = 10 + 10 * t as u64;
                req.monotonic_micros = now;
                req.observation = encoder.bytes();
                for candidate in &mut req.candidates {
                    candidate.allowed = candidate.candidate_id == id("abstain");
                }
                let mut stale = req.clone();
                stale.source_frontier = Digest32::ZERO;
                assert!(matches!(
                    enter_cell_step(&def, &owner, &encoder, stale, now),
                    Err(CellExecutionError::StaleSource)
                ));
                let entry = checked(enter_cell_step(&def, &owner, &encoder, req.clone(), now));
                let CellStepEntryV1::Ready(prepared) = entry else {
                    panic!("unexpected replay");
                };
                let mut port = Replay {
                    runtime: &def.runtime,
                    expected: &encoder,
                    saved: None,
                    lose_reply: t % 2 == 1,
                    reads: 0,
                };
                let mut clock = now;
                let result = infer_cell_with_clock(*prepared, &mut owner, &mut port, || {
                    clock += 1;
                    clock
                });
                let inferred = if port.lose_reply {
                    assert!(matches!(result, Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))));
                    assert!(matches!(
                        enter_cell_step(&def, &owner, &encoder, req.clone(), now + 3),
                        Err(CellExecutionError::InferencePending)
                    ));
                    checked(recover_cell_inference(
                        &def, &owner, &encoder, req.clone(), &mut port, now + 3,
                    ))
                } else {
                    checked(result)
                };
                assert_eq!(port.reads, if port.lose_reply { 1 } else { 0 });
                let Some(raw) = port.saved.as_ref() else { panic!("missing receipt") };
                assert_eq!(raw.output_digest.to_string(), frame.feature);
                let proposal = checked(decide_cell(inferred, now + 4));
                let receipt = checked(commit_cell_step(&mut owner, proposal, now + 5));
                assert_eq!(receipt.model_output_digest.to_string(), frame.model);
                assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
                assert_eq!(receipt.selected_candidate, id("abstain"));
                assert_eq!(receipt.cost.queue_age_micros, 4);
                assert_eq!(receipt.checkpoint_before, checkpoint);
                checkpoint = receipt.checkpoint_after;
                assert_ne!(checkpoint, Digest32::ZERO);
                assert_eq!(receipt.representation.drive_q24.as_slice(), &frame.scores[..8]);
                assert_eq!(receipt.representation.prediction_q24.as_slice(), previous.as_slice());
                assert!(checked(owner.pending_inference(&req.scope)).is_none());
                let retry = checked(enter_cell_step(&def, &owner, &encoder, req.clone(), now + 6));
                let CellStepEntryV1::Replayed(old) = retry else { panic!("redispatch") };
                assert_eq!(*old, receipt);
                req.observation[0] ^= 1;
                assert!(matches!(
                    enter_cell_step(&def, &owner, &encoder, req, now + 7),
                    Err(CellExecutionError::OperationConflict)
                ));
                // Advance only after the committed decision was read back.
                for (out, &score) in previous[..4].iter_mut().zip(&frame.scores[8..12]) {
                    *out = 2 * score - (1 << 24);
                }
                previous[4..].copy_from_slice(&frame.scores[4..8]);
            }
        }
    }
}
