//! Replay precomputed features via a single real SharedEncoderOwnerV1 per model.
//! Local validation example. No calls to tools or production admission.
use codex_hepta_neuron::{
    CellHeadError, CellHeadV1, SharedEncoderDriver, SharedEncoderDriverError,
    SharedEncoderOutputV1, SharedEncoderOwnerV1, SharedEncoderRequestV1,
    canonical_cell_head_digest_v1, canonical_shared_encoder_feature_digest_v1,
    canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use std::cell::Cell;
use std::io::{self, Read, Write};
use std::rc::Rc;

struct Replay(Rc<Cell<usize>>);

impl SharedEncoderDriver for Replay {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0.set(self.0.get() + 1);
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

fn cell(i: usize) -> StableId {
    StableId::new(format!("cell:{i}")).unwrap()
}

fn head(
    i: usize,
    g: Generation,
    enc: Digest32,
    w: &[i64],
    bad: bool,
) -> Result<CellHeadV1, CellHeadError> {
    let mut weights = w.to_vec();
    assert_eq!(weights.len(), 15 * 64);
    weights.resize(17 * 64, 0);
    let bias = vec![0; 17];
    let d = canonical_cell_head_digest_v1(&cell(i), g, enc, 64, 15, &weights, &bias, 0);
    if bad {
        weights[0] ^= 1;
    }
    CellHeadV1::new(cell(i), g, enc, d, 64, 15, weights, bias, 0)
}

fn read(input: &mut impl Read, n: usize) -> io::Result<Vec<i64>> {
    let mut bytes = vec![0; 8 * n];
    input.read_exact(&mut bytes)?;
    Ok(bytes
        .chunks_exact(8)
        .map(|b| i64::from_le_bytes(b.try_into().unwrap()))
        .collect())
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut magic = [0; 8];
    input.read_exact(&mut magic)?;
    assert_eq!(&magic, b"MCELL001");
    let cells: Vec<_> = (0..4).map(cell).collect();
    for (model, rows) in [3504, 5704, 5704].into_iter().enumerate() {
        let mut length = [0; 4];
        input.read_exact(&mut length)?;
        assert_eq!(u32::from_le_bytes(length) as usize, rows);
        let enc = Digest32::of_bytes(if model == 0 {
            b"archived:unit-M"
        } else {
            b"archived:E5"
        });
        let g = Generation::new(1 + model as u64).unwrap();
        let stale = Generation::new(20 + model as u64).unwrap();
        let calls = Rc::new(Cell::new(0));
        let mut owner = SharedEncoderOwnerV1::new(enc, g, Replay(calls.clone())).unwrap();
        let w = read(&mut input, 60 * 64)?;
        let heads: Vec<_> = w
            .chunks_exact(15 * 64)
            .enumerate()
            .map(|(i, part)| head(i, g, enc, part, false).unwrap())
            .collect();
        for j in 0..rows {
            let x = read(&mut input, 64)?;
            let r = SharedEncoderRequestV1 {
                request_id: StableId::new(format!("execution:{model}-{j}")).unwrap(),
                generation: g,
                encoder_digest: enc,
                input_digest: canonical_shared_encoder_input_digest_v1(&x),
                input_features_q24: x,
            };
            let batch = owner.encode_for_cells(&r, &cells).unwrap();
            if j == 0 {
                let v = &w[..15 * 64];
                assert_eq!(
                    head(0, g, enc, v, true),
                    Err(CellHeadError::ParameterDigestMismatch)
                );
                for (h, reason) in [
                    (
                        head(0, stale, enc, v, false),
                        CellHeadError::GenerationMismatch,
                    ),
                    (
                        head(0, g, Digest32::of_bytes(b"other"), v, false),
                        CellHeadError::EncoderBindingMismatch,
                    ),
                    (head(4, g, enc, v, false), CellHeadError::CellNotInBatch),
                ] {
                    assert_eq!(h.unwrap().evaluate(&batch), Err(reason));
                }
            }
            let mut candidates = vec![];
            for (i, h) in heads.iter().enumerate() {
                let y = h.evaluate(&batch).unwrap();
                assert_eq!(y.cell_id, cells[i]);
                assert_eq!(y.head_digest, h.head_digest());
                assert_eq!((y.value_q24, y.uncertainty_q24, y.abstain), (0, 0, false));
                let a = &y.action_logits_q24;
                assert_eq!(a.len(), 15);
                let k = (0..15)
                    .max_by_key(|&k| (a[k], std::cmp::Reverse(k)))
                    .unwrap();
                candidates.push((a[k], std::cmp::Reverse(i * 15 + k)));
                for s in a.iter() {
                    out.write_all(&s.to_le_bytes())?;
                }
            }
            let (_, std::cmp::Reverse(best)) = candidates.into_iter().max().unwrap();
            out.write_all(&(best as i64).to_le_bytes())?;
        }
        assert_eq!(calls.get(), rows);
    }
    assert_eq!(input.read(&mut [0; 1])?, 0);
    out.flush()
}
