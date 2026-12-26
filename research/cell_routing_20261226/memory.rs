//! Separately compare retention, reversal, and actual rebuild.
use super::*;

#[derive(Serialize)]
struct Trial {
    index: usize,
    jumps: Vec<f64>,
    ranks: Vec<usize>,
    residuals: Vec<f64>,
    distance_joint: Vec<f64>,
    distance_rebuilt: Vec<f64>,
    drift_first: Vec<f64>,
    drift_second: Vec<f64>,
    decisions: Vec<u16>,
}

fn distance(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).fold(0.0, |s: f64, (x, y)| s.hypot(x - y))
}

fn undo(weights: &[f64], first: &[f64], base: &[f64]) -> Vec<f64> {
    weights
        .iter()
        .zip(first)
        .zip(base)
        .map(|((&w, &a), &b)| w - (a - b))
        .collect()
}

fn quantized(weights: &[f64]) -> Vec<f64> {
    weights
        .iter()
        .map(|x| (x * ONE as f64).round_ties_even() / ONE as f64)
        .collect()
}

struct Labels {
    ids: Vec<usize>,
    truth: Vec<u8>,
}

impl Labels {
    fn concat(&self, other: &Labels) -> Self {
        Self {
            ids: [self.ids.as_slice(), other.ids.as_slice()].concat(),
            truth: [self.truth.as_slice(), other.truth.as_slice()].concat(),
        }
    }
}

struct Experiment<'a> {
    features: &'a Features,
    jumps: Vec<f64>,
    residuals: Vec<f64>,
    ranks: Vec<usize>,
}

impl Experiment<'_> {
    fn edit(&mut self, weights: &[f64], keep: &[usize], new: &Labels) -> ResultOf<Vec<f64>> {
        let f = self.features;
        let mut source = b"terminal-two-action-head-v1".to_vec();
        for v in weights {
            source.extend_from_slice(&v.to_bits().to_le_bytes());
        }
        let binding = WeightEditBindingV1 {
            checkpoint: Digest32::of_bytes(&source),
            encoder: f.encoder,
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
            feature_width: f.dim,
            parameters: weights.to_vec(),
        };
        let mut rows = Vec::new();
        for &i in keep {
            rows.push(AffineEditConstraintV1 {
                binding: binding.clone(),
                features: f.x[i][..f.dim].to_vec(),
                goal: AffineEditGoalV1::PreserveOutputs,
            });
        }
        for (&i, &y) in new.ids.iter().zip(&new.truth) {
            let v = f64::from(y);
            rows.push(AffineEditConstraintV1 {
                binding: binding.clone(),
                features: f.x[i][..f.dim].to_vec(),
                goal: AffineEditGoalV1::ReplaceOutputs(vec![1. - v, v]),
            });
        }
        let out = compile_affine_weight_edit_v1(&head, &rows, /*maximum_delta_l2*/ 8.)?;
        self.jumps.push(out.delta_l2);
        self.ranks.push(out.rank);
        self.residuals.push(out.maximum_output_residual);
        Ok(out.parameters)
    }

    fn error(&self, weights: &[f64], data: &Labels) -> f64 {
        let (w0, w1) = weights.split_at(self.features.dim + 1);
        data.ids.iter().zip(&data.truth).fold(0., |err, (&i, &y)| {
            let v = f64::from(y);
            let x = &self.features.x[i];
            err.max((dot(w0, x) - (1. - v)).abs())
                .max((dot(w1, x) - v).abs())
        })
    }

    fn evaluate(&self, all: &[&[f64]], index: usize) -> ResultOf<Vec<u16>> {
        let f = self.features;
        let generation = Generation::new(10000 + index as u64)?;
        let ids = (0..all.len())
            .map(|j| StableId::new(format!("variant:{j}")))
            .collect::<Result<Vec<_>, _>>()?;
        let heads = ids
            .iter()
            .zip(all)
            .map(|(id, p)| f.make_head(id, generation, p))
            .collect::<ResultOf<Vec<_>>>()?;
        let mut owner = SharedEncoderOwnerV1::new(f.encoder, generation, PassThrough(0))?;
        let mut out = Vec::new();
        for (i, r) in f.raw.iter().enumerate() {
            let input: Vec<_> = r.iter().map(|x| x * ONE).collect();
            let request = SharedEncoderRequestV1 {
                request_id: StableId::new(format!("retain:{index}:{i}"))?,
                generation,
                encoder_digest: f.encoder,
                input_digest: canonical_shared_encoder_input_digest_v1(&input),
                input_features_q24: input,
            };
            let batch = owner.encode_for_cells(&request, &ids)?;
            let mut flags = 0;
            for (j, h) in heads.iter().enumerate() {
                let result = h.evaluate(&batch)?;
                assert!(result.abstain && result.value_q24 == 0 && result.uncertainty_q24 == ONE);
                flags |= u16::from(result.action_logits_q24[1] >= result.action_logits_q24[0]) << j;
            }
            out.push(flags);
        }
        assert_eq!(owner.into_driver().0, f.raw.len());
        Ok(out)
    }

    fn trial(mut self, index: usize, a: &Labels, b: &Labels) -> ResultOf<Trial> {
        let dim = self.features.dim;
        let mut prior = vec![0.; 2 * (dim + 1)];
        prior[dim] = 0.5;
        prior[2 * dim + 1] = 0.5;
        let first = self.edit(&prior, &[], a)?;
        let rebuilt = self.edit(&prior, &[], b)?;
        let joint = self.edit(&prior, &[], &a.concat(b))?;
        let recent = self.edit(&first, &[], b)?;
        let preserve = self.edit(&first, &a.ids, b)?;
        let reverse_recent = self.edit(&rebuilt, &[], a)?;
        let reverse_preserve = self.edit(&rebuilt, &b.ids, a)?;
        let rounded = self.edit(&quantized(&first), &a.ids, b)?;
        let sub_joint = undo(&joint, &first, &prior);
        let sub_recent = undo(&recent, &first, &prior);
        let sub_preserve = undo(&preserve, &first, &prior);
        let all: [&[f64]; 11] = [
            &first,
            &rebuilt,
            &joint,
            &recent,
            &preserve,
            &reverse_recent,
            &reverse_preserve,
            &rounded,
            &sub_joint,
            &sub_recent,
            &sub_preserve,
        ];
        let decisions = self.evaluate(&all, index)?;
        Ok(Trial {
            index,
            decisions,
            distance_joint: all.iter().map(|p| distance(p, &joint)).collect(),
            distance_rebuilt: all.iter().map(|p| distance(p, &rebuilt)).collect(),
            drift_first: all.iter().map(|p| self.error(p, a)).collect(),
            drift_second: all.iter().map(|p| self.error(p, b)).collect(),
            jumps: self.jumps,
            residuals: self.residuals,
            ranks: self.ranks,
        })
    }
}

pub(super) fn run() -> ResultOf<()> {
    let mut panel: Panel = serde_json::from_reader(io::stdin().lock())?;
    assert_eq!(panel.x.len(), 2);
    let features = Features::new(panel.x.remove(1), /*dim*/ 256);
    assert_eq!(panel.g.len(), 230);
    assert_eq!(panel.y.len(), 230);
    assert!(panel.y.iter().all(|&v| v <= 1));
    assert!(panel.g.iter().all(|&v| v < 78));
    assert_eq!(panel.orders.len(), 128);
    let extract = |groups: &[usize]| {
        let ids: Vec<_> = groups
            .iter()
            .flat_map(|key| {
                panel
                    .g
                    .iter()
                    .enumerate()
                    .filter_map(move |(i, g)| (g == key).then_some(i))
            })
            .collect();
        let truth = ids.iter().map(|&i| panel.y[i]).collect();
        Labels { ids, truth }
    };
    let mut trials = Vec::new();
    for (index, order) in panel.orders.iter().enumerate() {
        let mut check = order.clone();
        check.sort_unstable();
        assert!(check.into_iter().eq(0..78));
        let a = extract(&order[..8]);
        let b = extract(&order[8..32]);
        let pipeline = Experiment {
            features: &features,
            jumps: Vec::new(),
            residuals: Vec::new(),
            ranks: Vec::new(),
        };
        let row = pipeline.trial(index, &a, &b).map_err(|e| e.to_string());
        trials.push(row);
    }
    serde_json::to_writer(io::stdout().lock(), &trials)?;
    Ok(())
}
