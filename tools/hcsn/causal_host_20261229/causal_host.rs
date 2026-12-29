//! Offline example for codex-hepta-neuron. Reads one pre-pinned packet from stdin.
#![forbid(unsafe_code)]

use std::error::Error;
use std::io::{self, Read};

use codex_hepta_neuron::{
    CellHeadV1, SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_cell_head_digest_v1,
    canonical_shared_encoder_feature_digest_v1, canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};

type Checked<T> = Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const RELEASE: &str = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2";

fn check(condition: bool, message: &'static str) -> Checked<()> {
    if condition { Ok(()) } else { Err(message.into()) }
}

struct Cursor<'a>(&'a [u8]);

impl Cursor<'_> {
    fn take<const N: usize>(&mut self) -> Checked<[u8; N]> {
        let (a, b) = self.0.split_at_checked(N).ok_or("short packet")?;
        self.0 = b;
        Ok(a.try_into()?)
    }

    fn digest(&mut self) -> Checked<Digest32> {
        Ok(Digest32::from_array(self.take()?))
    }

    fn q24(&mut self, count: usize, bound: f32) -> Checked<Vec<i64>> {
        let mut values = Vec::with_capacity(count);
        for _ in 0..count {
            let f = f32::from_be_bytes(self.take()?);
            check(f.is_finite() && f.abs() <= bound, "float domain")?;
            values.push((f64::from(f) * (Q as f64)).round_ties_even() as i64);
        }
        Ok(values)
    }
}

struct Recorded {
    request: SharedEncoderRequestV1,
    features: Option<Vec<i64>>,
}

impl SharedEncoderDriver for Recorded {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if request != &self.request {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let values = self.features.take().ok_or(SharedEncoderDriverError::Rejected)?;
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

fn consume(packet: &[u8], pin: Digest32) -> Checked<()> {
    check(Digest32::of_bytes(packet) == pin, "packet pin")?;
    let mut src = Cursor(packet);
    check(src.take::<8>()? == *b"HCSNCH01", "magic")?;
    let width = usize::try_from(u64::from_be_bytes(src.take()?))?;
    check(matches!(width, 192 | 1024 | 2048 | 2560), "width")?;
    let release = src.digest()?;
    let base = src.digest()?;
    let ci = src.digest()?;
    check(release.to_string() == RELEASE, "release")?;
    check(!base.is_zero() && !ci.is_zero() && base != ci, "model identity")?;
    let encoder = Digest32::of_bytes(&packet[..80]);
    let n = 28 * (width + 1);
    let matrices = [src.q24(n, 8.0)?, src.q24(n, 8.0)?];
    for j in 0..28 {
        let row = j * (width + 1)..(j + 1) * (width + 1);
        check((matrices[0][row.clone()] != matrices[1][row]) == (j == 8), "edit")?;
    }
    let mut cells = Vec::new();
    for name in ["perc", "mem", "pred", "ctrl", "verify", "act", "learn"] {
        cells.push(StableId::new(format!("cell:{name}"))?);
    }
    for tick in 0_usize..4 {
        let generation = Generation::new((tick / 2 + 1) as u64)?;
        let x = src.q24(32, 1.0)?;
        let h = src.q24(width, 8.0)?;
        let mut expected = Vec::with_capacity(28);
        for _ in 0..28 {
            expected.push(i64::from_be_bytes(src.take()?));
        }
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("execution:{pin}:{tick}"))?,
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&x),
            input_features_q24: x,
        };
        let driver = Recorded { request: request.clone(), features: Some(h) };
        let mut owner = SharedEncoderOwnerV1::new(encoder, generation, driver)?;
        let batch = owner.encode_for_cells(&request, &cells)?;
        check(owner.into_driver().features.is_none(), "driver count")?;
        check(batch.input_digest() == src.digest()?, "input")?;
        check(batch.feature_digest() == src.digest()?, "feature")?;
        let matrix = &matrices[tick / 2];
        for (index, cell) in cells.iter().enumerate() {
            let shared = batch.features_for_cell(cell).ok_or("unknown cell")?;
            check(std::ptr::eq(shared, batch.feature_vector_q24()), "feature sharing")?;
            let mut weights = vec![0_i64; 6 * width];
            let mut bias = vec![0_i64; 6];
            bias[5] = Q;
            for j in 0..4 {
                let start = (4 * index + j) * (width + 1);
                weights[j * width..(j + 1) * width].copy_from_slice(&matrix[start..start + width]);
                bias[j] = matrix[start + width];
            }
            let digest = canonical_cell_head_digest_v1(
                cell, generation, encoder, width, 4, &weights, &bias, 0,
            );
            check(src.digest()? == digest, "head")?;
            let head = CellHeadV1::new(
                cell.clone(), generation, encoder, digest, width, 4, weights, bias, 0,
            )?;
            let result = head.evaluate(&batch)?;
            check(result.action_logits_q24.as_ref() == &expected[4 * index..4 * index + 4], "scores")?;
            check(result.action_digest == src.digest()?, "action")?;
            check(result.value_q24 == 0 && result.uncertainty_q24 == Q && result.abstain, "policy")?;
        }
    }
    check(src.0.is_empty(), "trailing bytes")?;
    println!("verified {width} 4 28 112 64");
    Ok(())
}

fn main() -> Checked<()> {
    let pin: Digest32 = std::env::args().nth(1).ok_or("expected packet SHA-256")?.parse()?;
    let mut packet = Vec::new();
    io::stdin().lock().take(1 << 20).read_to_end(&mut packet)?;
    check(packet.len() < 1 << 20, "packet size")?;
    consume(&packet, pin)
}
