//! Arithmetic parity rehearsal. Uses only isolated synthetic encoder identities and frozen vectors.
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;

struct Replay;
impl SharedEncoderDriver for Replay {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

fn numbers(v: &Value) -> Vec<i64> {
    v.as_array()
        .expect("array")
        .iter()
        .map(|x| x.as_i64().expect("integer"))
        .collect()
}

fn main() {
    let mut count = 0;
    let mut words = 0;
    for (index, source) in [
        include_str!("../gate.json"),
        include_str!("../start.json"),
        include_str!("../next0.json"),
        include_str!("../next1.json"),
        include_str!("../start_alt.json"),
    ]
    .iter()
    .enumerate()
    {
        let z: Value = serde_json::from_str(source).expect("fixture");
        let mut weights = numbers(&z["weights"]);
        let n = z["cols"].as_u64().expect("columns") as usize;
        let m = z["actions"].as_u64().expect("actions") as usize;
        assert_eq!(n, 512);
        assert_eq!(weights.len(), (m + 2) * (n + 1));
        let bias = weights.split_off((m + 2) * n);
        let id = StableId::new(&format!("cell:{index}")[..]).expect("id");
        let generation = Generation::new(1).expect("generation");
        let encoder = Digest32::of_bytes(format!("isolated-head-{index}").as_bytes());
        let mut owner = SharedEncoderOwnerV1::new(encoder, generation, Replay).expect("owner");
        let digest =
            canonical_cell_head_digest_v1(&id, generation, encoder, n, m, &weights, &bias, 0);
        let head = CellHeadV1::new(
            id.clone(),
            generation,
            encoder,
            digest,
            n,
            m,
            weights,
            bias,
            0,
        )
        .expect("head");
        for (i, case) in z["cases"].as_array().expect("cases").iter().enumerate() {
            let x = numbers(&case["features"]);
            let req = SharedEncoderRequestV1 {
                request_id: StableId::new(&format!("execution:{index}-{i}")[..]).expect("request"),
                generation,
                encoder_digest: encoder,
                input_digest: canonical_shared_encoder_input_digest_v1(&x),
                input_features_q24: x,
            };
            let batch = owner
                .encode_for_cells(&req, std::slice::from_ref(&id))
                .expect("shared features");
            let result = head.evaluate(&batch).expect("affine");
            assert_eq!(
                result.action_logits_q24.as_ref(),
                numbers(&case["expected"]).as_slice()
            );
            assert_eq!(result.value_q24, 0);
            assert_eq!(result.uncertainty_q24, 0);
            assert!(!result.abstain);
            count += 1;
            words += m;
        }
    }
    assert_eq!((count, words), (20, 260));
    println!("Matched 20 CellHeadV1 cases and 260 action scores.");
}
