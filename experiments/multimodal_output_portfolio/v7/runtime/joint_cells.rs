//! Numerical replay for joint.py Process tensors. No media or checkpoint loading.
#![forbid(unsafe_code)]
use codex_hepta_neuron::{
    CellHeadV1, ModalityInputV1, ModalityProjectorV1, MultimodalStemProjectionV1,
    MultimodalStemRequestV1, SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_cell_head_digest_v1,
    canonical_modality_projector_digest_v1, canonical_multimodal_source_digest_v1,
    canonical_shared_encoder_feature_digest_v1, canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use std::error::Error;
use std::io::{self, Read, Write};

type ResultOf<T> = Result<T, Box<dyn Error>>;
const Q: f64 = 16777216.;
const BATCH: usize = 32;
const IN: usize = 4868;
const OUT: usize = 4880;
const WIDTH: usize = 32;
const PARTS: [usize; 4] = [4, 1024, 768, 3072];
const PARAMS: usize =
    (IN + 1) * WIDTH + 2 * WIDTH + (17 + 65 + 65) * WIDTH + OUT * (WIDTH + 1) + 36 + 2;

fn quant(x: f64) -> i64 {
    (x * Q).round_ties_even() as i64
}

fn take<'a>(p: &mut &'a [f64], n: usize) -> &'a [f64] {
    let (block, rest) = p.split_at(n);
    *p = rest;
    block
}

fn affine(x: &[f64], params: &[f64]) -> Vec<f64> {
    let (w, b) = params.split_at(params.len() / (x.len() + 1) * x.len());
    w.chunks_exact(x.len())
        .zip(b)
        .map(|(row, bias)| bias + row.iter().zip(x).map(|(w, u)| w * u).sum::<f64>())
        .collect()
}

#[derive(Clone)]
struct State {
    z: Vec<f64>,
    v: Vec<f64>,
    h: Vec<f64>,
}

fn step(state: &State, law: &[f64], net: &[f64]) -> State {
    let mut x = state.z.clone();
    x.extend(affine(law, &net[..17 * WIDTH]).into_iter().map(f64::tanh));
    let drift = affine(&x, &net[17 * WIDTH..82 * WIDTH]);
    let content = affine(&x, &net[82 * WIDTH..]);
    let mut result = state.clone();
    for j in 0..WIDTH {
        let u = 0.65 * state.v[j] + drift[j].tanh() - 0.12 * state.h[j];
        let e = 1. / (1. + (-5. * (u - 0.35)).exp());
        result.z[j] += 0.45 * (0.25 + 0.75 * e) * (content[j].tanh() - state.z[j]);
        result.v[j] = (1. - e) * u;
        result.h[j] = 0.8 * state.h[j] + e;
    }
    result
}

// The nonlinear update is a host-side smooth rule. The owner binds the resulting
// shared state once, and all 305 readouts consume its identical feature slice.
struct Latent;
impl SharedEncoderDriver for Latent {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if r.input_features_q24.len() != WIDTH {
            return Err(SharedEncoderDriverError::Rejected);
        }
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

fn stem(g: Generation, w: &[f64], b: &[f64]) -> ResultOf<MultimodalStemProjectionV1> {
    let mut blocks = Vec::new();
    let mut offset = 0;
    for (slot, dim) in PARTS.into_iter().enumerate() {
        let id = StableId::new(format!("modality:joint-{slot}"))?;
        let weights: Vec<i64> = w
            .chunks_exact(IN)
            .flat_map(|row| row[offset..offset + dim].iter().copied().map(quant))
            .collect();
        let bias = if slot == 0 {
            b.iter().copied().map(quant).collect()
        } else {
            vec![0; WIDTH]
        };
        let d = canonical_modality_projector_digest_v1(&id, g, dim, WIDTH, &weights, &bias);
        blocks.push(ModalityProjectorV1::new(
            id, g, d, dim, WIDTH, weights, bias,
        )?);
        offset += dim;
    }
    Ok(MultimodalStemProjectionV1::new(g, blocks)?)
}

fn heads(g: Generation, enc: Digest32, w: &[f64], b: &[f64]) -> ResultOf<Vec<CellHeadV1>> {
    let mut cells = Vec::new();
    for (k, rows) in w.chunks_exact(16 * WIDTH).enumerate() {
        let id = StableId::new(format!("cell:joint-{k}"))?;
        let mut weights: Vec<i64> = rows.iter().copied().map(quant).collect();
        let mut bias: Vec<i64> = b[16 * k..16 * k + 16].iter().copied().map(quant).collect();
        weights.resize(18 * WIDTH, 0);
        bias.resize(18, 0);
        let d = canonical_cell_head_digest_v1(&id, g, enc, WIDTH, 16, &weights, &bias, 0);
        cells.push(CellHeadV1::new(id, g, enc, d, WIDTH, 16, weights, bias, 0)?);
    }
    Ok(cells)
}

fn decode(raw: &[f64], p: &[f64], im: &[f64], temp: f64) -> Vec<f64> {
    let t = (std::f64::consts::LN_2 * temp.tanh()).exp();
    let mut out: Vec<_> = p
        .iter()
        .zip(raw)
        .map(|(&x, r)| x.max(1e-9).ln() / t + 0.6 * r)
        .collect();
    let top = out.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let norm: f64 = out.iter().map(|x| (x - top).exp()).sum();
    for x in &mut out {
        *x = (*x - top).exp() / norm;
    }
    out.extend(raw[16..1040].iter().map(|x| 0.25 * x.tanh()));
    out.extend(
        raw[1040..]
            .iter()
            .zip(im.iter().cycle())
            .map(|(x, y)| (y + 0.06 * x.tanh()).clamp(0., 1.)),
    );
    out
}

fn main() -> ResultOf<()> {
    // Recover the unscaled affine output before applying the original LayerNorm
    // epsilon. Restore head logits before activation as well. Both affine maps use
    // quarter-scale weights and biases in the trained checkpoint profile.
    let args: Vec<_> = std::env::args().skip(1).collect();
    let affine_scale = match args.as_slice() {
        [] => 1.0,
        [option] if option == "--quarter-affine" => 4.0,
        _ => return Err("unknown replay profile".into()),
    };
    let expected = 8 * (PARAMS + BATCH * (IN + 32));
    let mut bytes = Vec::new();
    io::stdin()
        .take(expected as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() != expected {
        return Err("invalid length".into());
    }
    let mut words = Vec::new();
    for block in bytes.chunks_exact(8) {
        let v = f64::from_le_bytes(block.try_into()?);
        if !(-8.0..=8.0).contains(&v) {
            return Err("invalid magnitude".into());
        }
        words.push(v);
    }
    let mut src = words.as_slice();
    let g = Generation::new(1)?;
    let enc = Digest32::of_parts(&[
        b"joint.cells.replay.v2\0",
        &f64::to_le_bytes(affine_scale),
        &bytes[..8 * PARAMS],
    ]);
    let proj = stem(g, take(&mut src, IN * WIDTH), take(&mut src, WIDTH))?;
    let scale = take(&mut src, WIDTH);
    let shift = take(&mut src, WIDTH);
    let rec = take(&mut src, 147 * WIDTH);
    let cells = heads(g, enc, take(&mut src, OUT * WIDTH), take(&mut src, OUT))?;
    let ids: Vec<_> = cells.iter().map(|c| c.cell_id().clone()).collect();
    let route = take(&mut src, 36);
    let temp = take(&mut src, 2);
    let mut owner = SharedEncoderOwnerV1::new(enc, g, Latent)?;
    let mut output = Vec::<f64>::new();
    let mut scores = Vec::with_capacity(BATCH);
    for item in 0..BATCH {
        let mut features = take(&mut src, IN);
        let image = &features[1028..1796];
        let early = take(&mut src, 16);
        let late = take(&mut src, 16);
        for p in [early, late] {
            if p.iter().any(|&x| x < 0.) || (p.iter().sum::<f64>() - 1.).abs() > 1e-8 {
                return Err("bad posterior".into());
            }
        }
        let inputs: Vec<_> = proj
            .projectors()
            .iter()
            .map(|block| ModalityInputV1 {
                modality_id: block.modality_id().clone(),
                features_q24: take(&mut features, block.input_width())
                    .iter()
                    .copied()
                    .map(quant)
                    .collect(),
            })
            .collect();
        let artifact = proj.project(&MultimodalStemRequestV1 {
            generation: g,
            source_digest: canonical_multimodal_source_digest_v1(&inputs),
            modality_manifest_digest: proj.manifest_digest(),
            inputs,
        })?;
        if artifact.missing_mask() != 0 {
            return Err("missing modality".into());
        }
        let stem = artifact.feature_vector_q24();
        let mut z: Vec<f64> = (0..WIDTH)
            .map(|i| (0..4).map(|m| stem[m * WIDTH + i]).sum::<i64>() as f64 * affine_scale / Q)
            .collect();
        output.extend(&z);
        let mean = z.iter().sum::<f64>() / 32.;
        let var = z.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / 32.;
        for i in 0..WIDTH {
            z[i] = ((z[i] - mean) / (var + 1e-5).sqrt() * scale[i] + shift[i]).tanh();
        }
        output.extend(&z);
        let first = step(
            &State {
                z,
                v: vec![0.; WIDTH],
                h: vec![0.; WIDTH],
            },
            early,
            rec,
        );
        output.extend(&first.z);
        let mut route_input = first.z.clone();
        let mut top = early.to_vec();
        top.sort_by(|a, b| b.total_cmp(a));
        route_input.extend(&top[..2]);
        route_input.push(-early.iter().map(|x| x * x.max(1e-30).ln()).sum::<f64>());
        let score = 6. * (affine(&route_input, route)[0] / 3.).tanh();
        scores.push(score);
        output.extend([score, 0.]); // fill quota probability after the complete batch
        for (index, p) in [early, late].into_iter().enumerate() {
            let latent = step(&first, p, rec).z;
            let features: Vec<_> = latent.iter().copied().map(quant).collect();
            let batch = owner.encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: StableId::new(format!("execution:joint-{item}-{index}"))?,
                    generation: g,
                    encoder_digest: enc,
                    input_digest: canonical_shared_encoder_input_digest_v1(&features),
                    input_features_q24: features,
                },
                &ids,
            )?;
            let mut raw = Vec::with_capacity(OUT);
            for cell in &cells {
                let r = cell.evaluate(&batch)?;
                if r.abstain {
                    return Err("unexpected abstention".into());
                }
                raw.extend(
                    r.action_logits_q24
                        .iter()
                        .map(|x| *x as f64 * affine_scale / Q),
                );
            }
            output.extend(batch.feature_vector_q24().iter().map(|x| *x as f64 / Q));
            output.extend(&raw);
            output.extend(decode(&raw, p, image, temp[index]));
        }
    }
    // The quota sees only early scores. Both potential outcomes were collected
    // above for counterfactual testing, never as inputs to the router.
    let mut lo = scores.iter().copied().fold(f64::INFINITY, f64::min) - 45.;
    let mut hi = scores.iter().copied().fold(f64::NEG_INFINITY, f64::max) + 45.;
    let mut quota = [0.; BATCH];
    for _ in 0..60 {
        let mid = 0.5 * (lo + hi);
        for (q, score) in quota.iter_mut().zip(&scores) {
            *q = 1. / (1. + (mid - score).exp());
        }
        if quota.iter().sum::<f64>() > 16. {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    if (quota.iter().sum::<f64>() - 16.).abs() >= 1e-10 {
        return Err("invalid quota".into());
    }
    for (row, q) in output
        .chunks_exact_mut(98 + 2 * (WIDTH + 2 * OUT))
        .zip(quota)
    {
        row[97] = q;
    }
    let mut stream = io::BufWriter::new(io::stdout().lock());
    for value in output {
        stream.write_all(&value.to_le_bytes())?;
    }
    stream.flush()?;
    Ok(())
}
