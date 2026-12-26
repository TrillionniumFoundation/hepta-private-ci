//! Test-only example for the three-crate isolated workspace. No effects.
#![forbid(unsafe_code)]

use std::error::Error;
use std::io;

use codex_hepta_neuron::AffineEditConstraintV1;
use codex_hepta_neuron::AffineEditGoalV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::FrozenAffineHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::WeightDecoderV1;
use codex_hepta_neuron::WeightEditBindingV1;
use codex_hepta_neuron::WeightOutputGroupV1;
use codex_hepta_neuron::WeightTargetV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::compile_affine_weight_edit_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

type ResultOf<T> = Result<T, Box<dyn Error>>;
const ONE: i64 = 1 << 24;

#[derive(Deserialize)]
struct Panel {
    g: Vec<usize>,
    y: Vec<u8>,
    orders: Vec<Vec<usize>>,
    x: Vec<Vec<Vec<i64>>>,
}

struct PassThrough(usize);

impl SharedEncoderDriver for PassThrough {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0 += 1;
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&req.input_features_q24),
            feature_vector_q24: req.input_features_q24.clone(),
        })
    }
}

#[derive(Serialize)]
struct ResultRow {
    dim: usize,
    order: usize,
    count: usize,
    n: usize,
    rank: usize,
    residual: f64,
    norm: f64,
    rejected: String,
    // Low bits give Q24 and floating decisions for edit and ridge in turn.
    // A high bit records numerical fallback. Per-row outputs stay local.
    decisions: Vec<u8>,
}

struct Features {
    raw: Vec<Vec<i64>>,
    x: Vec<Vec<f64>>,
    gram: Vec<Vec<f64>>,
    dim: usize,
    encoder: Digest32,
}

fn dot(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}

impl Features {
    fn new(raw: Vec<Vec<i64>>, dim: usize) -> Self {
        assert_eq!(raw.len(), 230);
        let x: Vec<Vec<f64>> = raw
            .iter()
            .map(|r| {
                assert_eq!(r.len(), dim);
                assert!(r.iter().all(|&v| (-8..=8).contains(&v)));
                r.iter().map(|&v| v as f64).chain([1.]).collect()
            })
            .collect();
        let gram = x
            .iter()
            .map(|a| x.iter().map(|b| dot(a, b)).collect())
            .collect();
        let encoder = Digest32::of_bytes(format!("cell-proj-v1/{dim}/crc32-top-sign").as_bytes());
        Self {
            raw,
            x,
            gram,
            dim,
            encoder,
        }
    }

    fn compile(&self, ids: &[usize], train_y: &[u8], out: &mut ResultRow) -> Vec<f64> {
        let width = self.dim + 1;
        let mut prior = vec![0.; 2 * width];
        prior[self.dim] = 0.5;
        prior[width + self.dim] = 0.5;
        let binding = WeightEditBindingV1 {
            checkpoint: Digest32::of_bytes(format!("neutral-Q-v1/{}", self.dim).as_bytes()),
            encoder: self.encoder,
            state_schema: Digest32::of_bytes(b"last-user-prev-assistant-v1"),
            decoder: Digest32::of_bytes(b"two-Q-values-tie-call-v1"),
            objective: Digest32::of_bytes(b"terminal-imitation-unit-reward-v1"),
        };
        let head = FrozenAffineHeadV1 {
            binding: binding.clone(),
            groups: vec![WeightOutputGroupV1 {
                target: WeightTargetV1::ContinuationQ,
                decoder: WeightDecoderV1::Affine,
                width: 2,
            }],
            feature_width: self.dim,
            parameters: prior.clone(),
        };
        let constraints: Vec<_> = ids
            .iter()
            .zip(train_y)
            .map(|(&i, &y)| {
                let v = f64::from(y);
                AffineEditConstraintV1 {
                    binding: binding.clone(),
                    features: self.x[i][..self.dim].to_vec(),
                    goal: AffineEditGoalV1::ReplaceOutputs(vec![1. - v, v]),
                }
            })
            .collect();
        match compile_affine_weight_edit_v1(&head, &constraints, /*maximum_delta_l2*/ 8.) {
            Ok(solution) => {
                out.rank = solution.rank;
                out.norm = solution.delta_l2;
                out.residual = solution.maximum_output_residual;
                solution.parameters
            }
            Err(reason) => {
                out.rejected = reason.to_string();
                prior
            }
        }
    }

    fn ridge(&self, ids: &[usize], train_y: &[u8]) -> Vec<f64> {
        let n = ids.len();
        let mut l = vec![vec![0.; n]; n];
        let mut a = vec![0.; n];
        for i in 0..n {
            for j in 0..=i {
                let v = self.gram[ids[i]][ids[j]] - dot(&l[i][..j], &l[j][..j]);
                l[i][j] = if i == j { (v + 4.).sqrt() } else { v / l[j][j] };
            }
            a[i] = (f64::from(train_y[i]) - 0.5 - dot(&l[i][..i], &a[..i])) / l[i][i];
        }
        for i in (0..n).rev() {
            let s: f64 = ((i + 1)..n).map(|j| l[j][i] * a[j]).sum();
            a[i] = (a[i] - s) / l[i][i];
        }
        let mut delta = vec![0.; self.dim + 1];
        for (&i, &v) in ids.iter().zip(&a) {
            for (d, x) in delta.iter_mut().zip(&self.x[i]) {
                *d += v * x;
            }
        }
        let mut params: Vec<_> = delta
            .iter()
            .map(|x| -x)
            .chain(delta.iter().copied())
            .collect();
        params[self.dim] += 0.5;
        params[2 * self.dim + 1] += 0.5;
        assert!(params.iter().all(|p| p.is_finite()));
        params
    }

    fn make_head(&self, id: &StableId, g: Generation, params: &[f64]) -> ResultOf<CellHeadV1> {
        let mut weights = vec![0; 4 * self.dim];
        let mut bias = vec![0, 0, 0, ONE];
        let quantize = |v: f64| (v * (ONE as f64)).round_ties_even() as i64;
        assert!(params.iter().all(|p| p.is_finite()));
        for (row, p) in params.chunks_exact(self.dim + 1).enumerate() {
            for (j, &v) in p[..self.dim].iter().enumerate() {
                weights[row * self.dim + j] = quantize(v);
            }
            bias[row] = quantize(p[self.dim]);
        }
        let digest = canonical_cell_head_digest_v1(
            id,
            g,
            self.encoder,
            self.dim,
            /*action_width*/ 2,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ 0,
        );
        Ok(CellHeadV1::new(
            id.clone(),
            g,
            self.encoder,
            digest,
            self.dim,
            /*action_width*/ 2,
            weights,
            bias,
            /*abstain_threshold_q24*/ 0,
        )?)
    }

    fn run(&self, ids: &[usize], y: &[u8], index: usize, count: usize) -> ResultOf<ResultRow> {
        let mut out = ResultRow {
            order: index,
            count,
            n: ids.len(),
            dim: self.dim,
            rank: 0,
            residual: 0.,
            norm: 0.,
            rejected: String::new(),
            decisions: Vec::new(),
        };
        let generation = Generation::new(1 + (index * 100 + count) as u64)?;
        let names = [StableId::new("edit")?, StableId::new("ridge")?];
        let params = [self.compile(ids, y, &mut out), self.ridge(ids, y)];
        let heads = [
            self.make_head(&names[0], generation, &params[0]),
            self.make_head(&names[1], generation, &params[1]),
        ];
        let mut driver = SharedEncoderOwnerV1::new(self.encoder, generation, PassThrough(0))?;
        for (i, raw) in self.raw.iter().enumerate() {
            let input: Vec<_> = raw.iter().map(|v| v * ONE).collect();
            let req = SharedEncoderRequestV1 {
                request_id: StableId::new(format!("eval:{index}:{count}:{i}"))?,
                generation,
                encoder_digest: self.encoder,
                input_digest: canonical_shared_encoder_input_digest_v1(&input),
                input_features_q24: input,
            };
            let shared = driver.encode_for_cells(&req, &names)?;
            if i == 0 {
                let mut stale = req.clone();
                stale.generation = Generation::new(generation.get() + 1)?;
                assert!(matches!(
                    driver.encode_for_cells(&stale, &names),
                    Err(codex_hepta_neuron::SharedEncoderError::GenerationMismatch)
                ));
            }
            let mut bits = 0;
            for (j, head) in heads.iter().enumerate() {
                let (left, right) = params[j].split_at(self.dim + 1);
                let continuous = dot(right, &self.x[i]) >= dot(left, &self.x[i]);
                let decision = match head {
                    Ok(h) => match h.evaluate(&shared) {
                        Ok(r) => {
                            assert!(r.abstain && r.uncertainty_q24 == ONE && r.value_q24 == 0);
                            assert_eq!(&r.cell_id, &names[j]);
                            r.action_logits_q24[1] >= r.action_logits_q24[0]
                        }
                        Err(codex_hepta_neuron::CellHeadError::OutputRangeViolation) => {
                            bits |= 1 << (4 + j);
                            true
                        }
                        Err(e) => return Err(e.into()),
                    },
                    Err(e) => {
                        if e.downcast_ref::<codex_hepta_neuron::CellHeadError>()
                            != Some(&codex_hepta_neuron::CellHeadError::ParameterRangeViolation)
                        {
                            return Err("unexpected head refusal".into());
                        }
                        bits |= 1 << (6 + j);
                        true
                    }
                };
                bits |= (u8::from(decision) | (u8::from(continuous) << 1)) << (2 * j);
            }
            out.decisions.push(bits);
        }
        assert_eq!(driver.into_driver().0, self.raw.len());
        Ok(out)
    }
}

fn main() -> ResultOf<()> {
    let panel: Panel = serde_json::from_reader(io::stdin().lock())?;
    assert_eq!(panel.orders.len(), 128);
    assert_eq!(panel.x.len(), 2);
    assert_eq!(panel.y.len(), 230);
    assert!(panel.y.iter().all(|&v| v <= 1));
    assert_eq!(panel.g.len(), 230);
    assert!(panel.g.iter().all(|&g| g < 78));
    let mut rows = Vec::new();
    for (raw, d) in panel.x.into_iter().zip([64, 256]) {
        let features = Features::new(raw, d);
        for (i, order) in panel.orders.iter().enumerate() {
            let mut check = order.clone();
            check.sort_unstable();
            assert!(check.into_iter().eq(0..78));
            for count in [8, 32, 64] {
                let ids: Vec<_> = order[..count]
                    .iter()
                    .flat_map(|g| {
                        panel
                            .g
                            .iter()
                            .enumerate()
                            .filter_map(move |(j, m)| (m == g).then_some(j))
                    })
                    .collect();
                let train_y: Vec<_> = ids.iter().map(|&j| panel.y[j]).collect();
                rows.push(features.run(&ids, &train_y, i, count)?);
            }
        }
    }
    serde_json::to_writer(io::stdout().lock(), &rows)?;
    Ok(())
}
