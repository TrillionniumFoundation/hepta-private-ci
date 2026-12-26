//! Exercise the repository affine editor on signed, terminal, one-step values.
//! No model writes. The inputs contain training rows and old Q24 parameters only.
use std::error::Error;
use std::io::Read;

use codex_hepta_neuron::AffineEditConstraintV1;
use codex_hepta_neuron::AffineEditGoalV1;
use codex_hepta_neuron::CompiledAffineEditV1;
use codex_hepta_neuron::FrozenAffineHeadV1;
use codex_hepta_neuron::WeightDecoderV1;
use codex_hepta_neuron::WeightEditBindingV1;
use codex_hepta_neuron::WeightEditErrorV1;
use codex_hepta_neuron::WeightOutputGroupV1;
use codex_hepta_neuron::WeightTargetV1;
use codex_hepta_neuron::compile_affine_weight_edit_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use serde_json::json;

type Outcome<T> = Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const WIDTH: usize = 24;
type Weights = [i64; WIDTH];

fn take<const N: usize>(data: &mut &[u8]) -> Outcome<[u8; N]> {
    let mut buf = [0; N];
    data.read_exact(&mut buf)?;
    Ok(buf)
}

fn head(data: &mut &[u8]) -> Outcome<(Weights, FrozenAffineHeadV1)> {
    let bytes = take::<96>(data)?;
    let mut w = [0_i64; WIDTH];
    for (v, word) in w.iter_mut().zip(bytes.chunks_exact(4)) {
        *v = i64::from(i32::from_le_bytes(word.try_into()?));
        assert!(v.abs() <= 8 * Q);
    }
    let mut parameters = vec![0.; WIDTH];
    parameters.extend(w.iter().map(|&z| z as f64 / Q as f64));
    let h = FrozenAffineHeadV1 {
        binding: WeightEditBindingV1 {
            checkpoint: Digest32::of_bytes(&bytes),
            encoder: Digest32::of_bytes(b"public.binary.identity.v1"),
            state_schema: Digest32::of_bytes(b"bridge.shared.23.no-bias.v1"),
            decoder: Digest32::of_bytes(b"reply-first.affine.signed.greater-than-zero"),
            objective: Digest32::of_bytes(b"one-step.terminal.reply-zero.tool-signed.v1"),
        },
        groups: vec![WeightOutputGroupV1 {
            target: WeightTargetV1::ContinuationQ,
            decoder: WeightDecoderV1::Affine,
            width: 2,
        }],
        feature_width: WIDTH - 1,
        parameters,
    };
    Ok((w, h))
}

fn read_rows(data: &mut &[u8], h: &FrozenAffineHeadV1) -> Outcome<Vec<AffineEditConstraintV1>> {
    let mut rows = Vec::new();
    for i in 0..192 {
        let b = take::<3>(data)?;
        let positive = b[2] & 128 != 0;
        let features = (0..23)
            .map(|k| f64::from((b[k / 8] >> (k % 8)) & 1))
            .collect();
        let goal = if i < 64 {
            assert!(positive);
            AffineEditGoalV1::PreserveOutputs
        } else {
            AffineEditGoalV1::ReplaceOutputs(vec![0., if positive { 1. } else { -1. }])
        };
        rows.push(AffineEditConstraintV1 {
            binding: h.binding.clone(),
            features,
            goal,
        });
    }
    Ok(rows)
}

fn verify(
    w: &Weights,
    rows: &[AffineEditConstraintV1],
    edit: &CompiledAffineEditV1,
) -> (char, Weights) {
    assert_eq!(edit.parameters.len(), 2 * WIDTH);
    assert!(edit.parameters[..WIDTH].iter().all(|&v| v == 0.));
    assert!(
        edit.parameters[WIDTH..]
            .iter()
            .all(|&v| v.is_finite() && v.abs() <= 10.)
    );
    let q: Weights =
        std::array::from_fn(|j| (edit.parameters[WIDTH + j] * Q as f64).round_ties_even() as i64);
    let norm: i128 = w
        .iter()
        .zip(&q)
        .map(|(a, b)| i128::from(b - a).pow(2))
        .sum();
    if norm > i128::from(Q).pow(2) {
        return ('Q', *w);
    }
    for row in rows {
        let dot = |v: &Weights| {
            v[23]
                + v.iter()
                    .zip(&row.features)
                    .map(|(a, &x)| a * (x as i64))
                    .sum::<i64>()
        };
        let expected = match &row.goal {
            AffineEditGoalV1::PreserveOutputs => dot(w),
            AffineEditGoalV1::ReplaceOutputs(r) => (r[1] as i64) * Q,
        };
        if dot(&q) != expected {
            return ('R', *w);
        }
    }
    let hi = q[23] + q[..23].iter().filter(|&&x| x > 0).sum::<i64>();
    let lo = q[23] + q[..23].iter().filter(|&&x| x < 0).sum::<i64>();
    if hi > 8 * Q || lo < -8 * Q || q.iter().any(|x| x.abs() > 8 * Q) {
        return ('B', *w);
    }
    (if q == *w { 'I' } else { 'A' }, q)
}

#[derive(Default)]
struct Report {
    status: String,
    wide: String,
    changes: Vec<(usize, Weights)>,
    active: Digest32Builder,
    peak: f64,
    norms: Vec<(usize, usize, f64)>,
}

impl Report {
    fn edit(
        &mut self,
        h: &FrozenAffineHeadV1,
        w: &Weights,
        rows: &[AffineEditConstraintV1],
    ) -> Outcome<()> {
        let wide = compile_affine_weight_edit_v1(h, rows, 1e30);
        let bounded = compile_affine_weight_edit_v1(h, rows, 1.);
        let index = self.status.len();
        match &wide {
            Ok(edit) => {
                self.peak = self.peak.max(edit.maximum_output_residual);
                self.norms.push((index, edit.rank, edit.delta_l2));
                self.wide.push('Y');
            }
            Err(WeightEditErrorV1::ConflictingTargets) => self.wide.push('C'),
            Err(WeightEditErrorV1::NumericallyUnresolved) => self.wide.push('D'),
            Err(e) => return Err(e.clone().into()),
        }
        let (code, q) = match bounded {
            Ok(edit) => {
                assert_eq!(&edit.parameters, &wide?.parameters);
                verify(w, rows, &edit)
            }
            Err(WeightEditErrorV1::ConflictingTargets) => ('C', *w),
            Err(WeightEditErrorV1::NumericallyUnresolved) => ('D', *w),
            Err(WeightEditErrorV1::TrustRegion) => ('T', *w),
            Err(e) => return Err(e.into()),
        };
        self.status.push(code);
        if code == 'A' {
            self.changes.push((index, q));
        }
        for x in q {
            self.active.update(&x.to_le_bytes());
        }
        Ok(())
    }
}

fn main() -> Outcome<()> {
    let packet = std::fs::read("evidence.dat")?;
    let mut data = packet.as_slice();
    assert_eq!(&take::<4>(&mut data)?, b"HED1");
    let mut report = Report::default();
    for _ in 0..60 {
        let (w, h) = head(&mut data)?;
        let full = read_rows(&mut data, &h)?;
        for a in [0, 4, 16, 64] {
            for n in [1, 8, 32, 128] {
                let mut rows = full[..a].to_vec();
                rows.extend_from_slice(&full[64..64 + n]);
                report.edit(&h, &w, &rows)?;
            }
        }
    }
    assert!(data.is_empty());
    let r = json!({
        "packet":Digest32::of_bytes(&packet).to_string(),
        "codes":report.status,
        "wide":report.wide,
        "changes":report.changes,
        "peak":report.peak,
        "norms":report.norms,
        "active":report.active.finish().to_string(),
    });
    println!("{r}");
    Ok(())
}
