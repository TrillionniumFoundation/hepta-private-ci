//! Validate the complete public-trace model stream through production CellHeadV1.
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::io::{self};
const DIM: usize = 318;
type R<T> = Result<T, Box<dyn Error>>;

struct Pairs(Vec<u64>);
impl SharedEncoderDriver for Pairs {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let bits = r
            .input_features_q24
            .iter()
            .enumerate()
            .fold(0u64, |n, (i, x)| n | (u64::from(*x > 0) << i));
        let x: Vec<_> = self
            .0
            .iter()
            .map(|mask| i64::from(bits & mask == *mask) << 24)
            .collect();
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&x),
            feature_vector_q24: x,
        })
    }
}
fn next(s: &mut impl Read) -> io::Result<u64> {
    let mut data = [0; 8];
    s.read_exact(&mut data)?;
    Ok(u64::from_le_bytes(data))
}
fn main() -> R<()> {
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut output = io::BufWriter::new(io::stdout().lock());
    let ids = [StableId::new("first")?, StableId::new("second")?];
    for step in 1..=220u64 {
        let n = next(&mut input)?;
        assert!((1..=15607).contains(&n));
        assert_eq!(next(&mut input)?, step);
        let gen_id = Generation::new(step)?;
        let mut systems = Vec::new();
        let mut stamps = Vec::new();
        for _ in 0..2 {
            let masks = (0..DIM)
                .map(|_| next(&mut input))
                .collect::<io::Result<Vec<_>>>()?;
            assert!(masks.iter().all(|x| x.count_ones() <= 2 && *x >> 61 == 0));
            let mut schema = b"r13.pair61.v1".to_vec();
            for m in &masks {
                schema.extend(m.to_le_bytes());
            }
            let enc = Digest32::of_bytes(&schema);
            let owner = SharedEncoderOwnerV1::new(enc, gen_id, Pairs(masks))?;
            let mut heads = Vec::new();
            for (cell, w) in ids.iter().zip([14, 13]) {
                let weights = (0..(w + 2) * DIM)
                    .map(|_| next(&mut input).map(|x| x as i64))
                    .collect::<io::Result<Vec<_>>>()?;
                let bias = vec![0; w + 2];
                let sha =
                    canonical_cell_head_digest_v1(cell, gen_id, enc, DIM, w, &weights, &bias, 0);
                stamps.extend(sha.as_array());
                heads.push(CellHeadV1::new(
                    cell.clone(),
                    gen_id,
                    enc,
                    sha,
                    DIM,
                    w,
                    weights,
                    bias,
                    0,
                )?);
            }
            systems.push((enc, owner, heads));
        }
        output.write_all(Digest32::of_bytes(&stamps).as_array())?;
        for i in 0..n {
            let x = next(&mut input)?;
            assert!(x >> 61 == 0);
            let (enc, owner, heads) = &mut systems[((x >> 47) & 1) as usize];
            let bits: Vec<_> = (0..61).map(|j| (((x >> j) & 1) as i64) << 24).collect();
            let request = SharedEncoderRequestV1 {
                request_id: StableId::new(format!("input:{i}"))?,
                generation: gen_id,
                encoder_digest: *enc,
                input_digest: canonical_shared_encoder_input_digest_v1(&bits),
                input_features_q24: bits,
            };
            let batch = owner.encode_for_cells(&request, &ids)?;
            for head in heads {
                let out = head.evaluate(&batch)?;
                assert_eq!(
                    (out.value_q24, out.uncertainty_q24, out.abstain),
                    (0, 0, false)
                );
                for v in out.action_logits_q24.iter() {
                    output.write_all(&v.to_le_bytes())?;
                }
            }
        }
        output.flush()?;
    }
    assert_eq!(input.read(&mut [0])?, 0);
    Ok(())
}
