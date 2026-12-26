//! Evaluate the frozen 21-64-4 distilled planner on 1024 * 16 * 3 states.
//! Input and output are bounded little-endian signed Q24 records.
use std::error::Error;
use std::io;
use std::io::Read;
use std::io::Write;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const Q: i64 = 1 << 24;
const ROWS: usize = 1024 * 16 * 3;
const N: usize = 21;
const H: usize = 64;
const PARAMS: usize = H * (N + 1) + 4 * (H + 1);
const BYTES: usize = 8 * (PARAMS + N * ROWS);

struct Encoder<'a> {
    weights: &'a [i64],
    bias: &'a [i64],
}

impl SharedEncoderDriver for Encoder<'_> {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if req.input_features_q24.len() != N {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mut features = Vec::with_capacity(H);
        for (w, b) in self.weights.chunks_exact(N).zip(self.bias) {
            // Bounds on both operands imply |acc| <= (21*64+8)*Q^2.
            let mut acc = i128::from(*b) * i128::from(Q);
            for (x, y) in req.input_features_q24.iter().zip(w) {
                acc += i128::from(*x) * i128::from(*y);
            }
            let relu = acc.max(0) / i128::from(Q);
            features.push(i64::try_from(relu).map_err(|_| SharedEncoderDriverError::Rejected)?);
        }
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut raw = Vec::new();
    io::stdin().take(BYTES as u64 + 1).read_to_end(&mut raw)?;
    if raw.len() != BYTES {
        return Err("invalid state or network size".into());
    }
    let mut words = Vec::with_capacity(BYTES / 8);
    for chunk in raw.chunks_exact(8) {
        let x = i64::from_le_bytes(chunk.try_into()?);
        if !(-8 * Q..=8 * Q).contains(&x) {
            return Err("Q24 input out of range".into());
        }
        words.push(x);
    }
    let (ab, rest) = words.split_at(H * (N + 1));
    let (cd, inputs) = rest.split_at(4 * (H + 1));
    let (weights, bias) = ab.split_at(H * N);
    let encoder = Digest32::of_parts(&[b"ndu.critic.relu21x64.q24.le.v1\0", &raw[..8 * ab.len()]]);
    let generation = Generation::new(/*value*/ 1)?;
    let cell = StableId::new("cell:distilled-output-critic")?;
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, Encoder { weights, bias })?;
    // [STOP=0, gain_text, gain_audio, gain_image, gain_video, value=0, uncertainty=0].
    // Positive scaling by ten is common to every gain. No learned uncertainty.
    let mut w = vec![0; 7 * H];
    let mut b = vec![0; 7];
    w[H..5 * H].copy_from_slice(&cd[..4 * H]);
    b[1..5].copy_from_slice(&cd[4 * H..]);
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, H, /*action_width*/ 5, &w, &b,
        /*abstain_threshold_q24*/ 0,
    );
    let head = CellHeadV1::new(
        cell.clone(),
        generation,
        encoder,
        digest,
        H,
        /*action_width*/ 5,
        w,
        b,
        /*abstain_threshold_q24*/ 0,
    )?;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for (index, features) in inputs.chunks_exact(N).enumerate() {
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("execution:critic-{index}"))?,
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(features),
            input_features_q24: features.to_vec(),
        };
        let batch = owner.encode_for_cells(&request, std::slice::from_ref(&cell))?;
        let result = head.evaluate(&batch)?;
        if result.abstain {
            return Err("unexpected abstention".into());
        }
        let scores = &result.action_logits_q24;
        let mut best = 0;
        for i in 1..scores.len() {
            out.write_all(&scores[i].to_le_bytes())?;
            if scores[i] > scores[best] {
                best = i;
            }
        }
        out.write_all(&(best as i64).to_le_bytes())?;
    }
    out.flush()?;
    eprintln!("{encoder} {digest}");
    Ok(())
}
