//! Fit from public binary projections and call the unmodified Hepta Cell APIs.
//! In-memory research replay only. No teacher access or tool invocation.
use std::collections::BTreeSet;
use std::error::Error;
use std::io::Read;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::HeadLearningErrorV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::json;

type Checked<T> = Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const N: usize = 24;
const D: usize = N - 1;
type Vector = [f64; N];
type Matrix = [Vector; N];

#[derive(Default)]
struct Identity(usize);

impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0 += 1;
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

fn contract() -> Checked<HeadLearningContractV1> {
    Ok(HeadLearningContractV1 {
        encoder_digest: Digest32::of_bytes(b"public.binary.identity.v1"),
        feature_schema_digest: Digest32::of_bytes(b"bridge.shared.23.no-bias.v1"),
        normalization_digest: Digest32::of_bytes(b"binary.0-or-1.q24"),
        target_units_digest: Digest32::of_bytes(b"reply:0,tool:signed-indicator.q24"),
        objective_digest: Digest32::of_bytes(b"sum.unit.squared.error"),
        prior_digest: Digest32::of_bytes(b"unregularized.sufficient.statistics"),
        generation: Generation::new(1)?,
        feature_width: D,
        action_ids: vec![StableId::new("reply")?, StableId::new("tool")?],
    })
}

fn take<const K: usize>(data: &mut &[u8]) -> Checked<[u8; K]> {
    let mut b = [0; K];
    data.read_exact(&mut b)?;
    Ok(b)
}

fn length(data: &mut &[u8]) -> Checked<usize> {
    let n = usize::try_from(u32::from_le_bytes(take(data)?))?;
    if !(128..65536).contains(&n) {
        return Err("size".into());
    }
    Ok(n)
}

fn vector(mask: [u8; 3]) -> Vec<i64> {
    (0..D)
        .map(|i| Q * i64::from((mask[i / 8] >> (i % 8)) & 1))
        .collect()
}

struct Panel {
    schema: u8,
    full: HeadStatisticsV1,
    prefix: HeadStatisticsV1,
    test: Vec<[u8; 3]>,
}

fn unit(x: i128) -> i64 {
    let scale = 1_i128 << 48;
    assert_eq!(x % scale, 0);
    (x / scale) as i64
}

fn panel(
    data: &mut &[u8],
    c: &HeadLearningContractV1,
    stats: &mut Digest32Builder,
    seen: &mut BTreeSet<u32>,
) -> Checked<Panel> {
    let [schema] = take(data)?;
    assert!(schema < 3);
    let mut rows = Vec::new();
    for _ in 0..length(data)? {
        let bits = take::<3>(data)?;
        let raw = take(data)?;
        let ordinal = u32::from_le_bytes(raw);
        assert!(ordinal > 0);
        seen.insert(ordinal);
        rows.push(HeadTrainingRowV1 {
            sample_id: Digest32::of_parts(&[b"public.ordinal.v1", &raw]),
            features_q24: vector(bits),
            targets_q24: vec![0, if bits[2] & 128 == 0 { -Q } else { Q }],
        });
    }
    let full = HeadStatisticsV1::from_rows(c.clone(), &rows)?;
    let prefix = HeadStatisticsV1::from_rows(c.clone(), &rows[..128])?;
    let a = HeadStatisticsV1::from_rows(c.clone(), &rows[..64])?;
    let b = HeadStatisticsV1::from_rows(c.clone(), &rows[64..128])?;
    assert_eq!(a.merge_exact(&b)?, prefix);
    assert_eq!(
        full.merge_exact(&prefix),
        Err(HeadLearningErrorV1::DuplicateSample)
    );
    for m in [&full, &prefix] {
        for &v in m.gram_q48().iter().chain(m.rhs_q48()) {
            stats.update(&unit(v).to_le_bytes());
        }
    }
    let mut test = Vec::new();
    for _ in 0..length(data)? {
        let bits = take::<3>(data)?;
        assert!(bits[2] & 128 != 0);
        test.push(bits);
    }
    Ok(Panel {
        schema,
        full,
        prefix,
        test,
    })
}

// Positive definite by construction (4I + a sum of PSD Gram matrices).
fn solve(a: Matrix, mut b: Vector) -> Vector {
    let mut l = [[0.; N]; N];
    for i in 0..N {
        for j in 0..=i {
            let dot: f64 = l[i][..j].iter().zip(&l[j][..j]).map(|(u, v)| u * v).sum();
            let t = a[i][j] - dot;
            l[i][j] = if i == j {
                assert!(t > 0.);
                t.sqrt()
            } else {
                t / l[j][j]
            };
        }
        let lower: f64 = l[i][..i].iter().zip(&b[..i]).map(|(u, v)| u * v).sum();
        b[i] = (b[i] - lower) / l[i][i];
    }
    for i in (0..N).rev() {
        let upper: f64 = l[i + 1..]
            .iter()
            .zip(&b[i + 1..])
            .map(|(r, v)| r[i] * v)
            .sum();
        b[i] = (b[i] - upper) / l[i][i];
    }
    b
}

fn gram(m: &HeadStatisticsV1, scale: f64, ridge: f64) -> Matrix {
    std::array::from_fn(|i| {
        std::array::from_fn(|j| {
            scale * unit(m.gram_q48()[i * N + j]) as f64 + if i == j { ridge } else { 0. }
        })
    })
}

fn fit(old: &HeadStatisticsV1, new: &HeadStatisticsV1) -> [Vector; 2] {
    let rhs = |m: &HeadStatisticsV1, i: usize| unit(m.rhs_q48()[N + i]) as f64;
    let w = solve(gram(old, 1., 4.), std::array::from_fn(|i| rhs(old, i)));
    let anchor = gram(old, 1. / 16., 4.);
    let mut a = gram(new, 1., 0.);
    let mut b = [0.; N];
    for (i, row) in a.iter_mut().enumerate() {
        b[i] = rhs(new, i);
        for (j, v) in row.iter_mut().enumerate() {
            *v += anchor[i][j];
            b[i] += anchor[i][j] * w[j];
        }
    }
    [w, solve(a, b)]
}

#[derive(Default)]
struct Trace {
    heads: Digest32Builder,
    scores: Digest32Builder,
    both: Digest32Builder,
    routes: Digest32Builder,
    cube: i64,
    peak: i64,
    outside: usize,
    new_rows: usize,
    rows: usize,
    evaluations: usize,
    merges: usize,
}

impl Trace {
    fn head(
        &mut self,
        c: &HeadLearningContractV1,
        id: StableId,
        model: Vector,
    ) -> Checked<CellHeadV1> {
        let mut weights = vec![0; 4 * D];
        let w = model.map(|z| {
            assert!(z.is_finite() && z.abs() <= 8.);
            (z * Q as f64).round_ties_even() as i64
        });
        let mut lower = w[D];
        let mut upper = w[D];
        for &v in &w[..D] {
            lower += v.min(0);
            upper += v.max(0);
        }
        let peak = lower.abs().max(upper.abs());
        self.cube = self.cube.max(peak);
        self.outside += usize::from(peak > MAX_CELL_HEAD_Q24_V1);
        for z in w {
            self.heads.update(&z.to_le_bytes());
        }
        weights[D..2 * D].copy_from_slice(&w[..D]);
        let bias = vec![0, w[D], 0, 0];
        let digest = canonical_cell_head_digest_v1(
            &id,
            c.generation,
            c.encoder_digest,
            D,
            2,
            &weights,
            &bias,
            0,
        );
        let head = CellHeadV1::new(
            id,
            c.generation,
            c.encoder_digest,
            digest,
            D,
            2,
            weights,
            bias,
            0,
        )?;
        c.require_head(&head)?;
        Ok(head)
    }

    fn run_case(
        &mut self,
        panels: [&Panel; 6],
        c: &HeadLearningContractV1,
        owner: &mut SharedEncoderOwnerV1<Identity>,
    ) -> Checked<()> {
        let [a, b, d, e, pilot, target] = panels;
        assert_eq!(pilot.schema, target.schema);
        let mut old = a.full.clone();
        for p in [b, d, e] {
            old = old.merge_exact(&p.full)?;
            self.merges += 1;
        }
        let merged = old.merge_exact(&pilot.prefix)?;
        self.merges += 1;
        assert_eq!(merged.sample_count(), old.sample_count() + 128);
        let [w0, w1] = fit(&old, &pilot.prefix);
        let ids = [StableId::new("old")?, StableId::new("adapted")?];
        let heads = [
            self.head(c, ids[0].clone(), w0)?,
            self.head(c, ids[1].clone(), w1)?,
        ];
        for (j, p) in [a, b, d, e, target].into_iter().enumerate() {
            let route = usize::from(p.schema == pilot.schema);
            assert_eq!(route, usize::from(j == 4));
            for &mask in &p.test {
                let features = vector(mask);
                let r = SharedEncoderRequestV1 {
                    request_id: StableId::new(format!("public-{}", self.rows))?,
                    generation: c.generation,
                    encoder_digest: c.encoder_digest,
                    input_digest: canonical_shared_encoder_input_digest_v1(&features),
                    input_features_q24: features,
                };
                let batch = owner.encode_for_cells(&r, &ids)?;
                for (k, head) in heads.iter().enumerate() {
                    let v = head.evaluate(&batch)?;
                    assert_eq!(v.cell_id, ids[k]);
                    assert_eq!(v.head_digest, head.head_digest());
                    assert_eq!(
                        (
                            v.abstain,
                            v.action_logits_q24[0],
                            v.value_q24,
                            v.uncertainty_q24
                        ),
                        (false, 0, 0, 0)
                    );
                    let score = v.action_logits_q24[1];
                    self.both.update(&score.to_le_bytes());
                    self.peak = self.peak.max(score.abs());
                    self.evaluations += 1;
                    if k == route {
                        self.scores.update(&score.to_le_bytes());
                        self.routes.update(&[2 * k as u8 + u8::from(score > 0)]);
                    }
                }
                self.rows += 1;
                self.new_rows += route;
            }
        }
        Ok(())
    }
}

fn main() -> Checked<()> {
    let packet = std::fs::read("evidence.dat")?;
    let mut data = packet.as_slice();
    assert_eq!(&take::<4>(&mut data)?, b"CTR2");
    let c = contract()?;
    c.digest()?;
    let mut owner = SharedEncoderOwnerV1::new(c.encoder_digest, c.generation, Identity::default())?;
    let mut stats = Digest32Builder::default();
    let mut seen = BTreeSet::new();
    let panels = (0..20)
        .map(|_| panel(&mut data, &c, &mut stats, &mut seen))
        .collect::<Checked<Vec<_>>>()?;
    let mut log = Trace::default();
    for _ in 0..60 {
        let indices = take::<6>(&mut data)?;
        assert!(indices.iter().all(|&i| usize::from(i) < panels.len()));
        log.run_case(indices.map(|i| &panels[usize::from(i)]), &c, &mut owner)?;
    }
    assert!(data.is_empty());
    let report = json!({
        "packet":Digest32::of_bytes(&packet).to_string(),
        "statistics":stats.finish().to_string(),
        "heads":log.heads.finish().to_string(),
        "scores":log.scores.finish().to_string(),
        "routes":log.routes.finish().to_string(),
        "both":log.both.finish().to_string(),
        "rows":log.rows,
        "new_rows":log.new_rows,
        "calls":owner.into_driver().0,
        "evaluations":log.evaluations,
        "peak":log.peak,
        "cube":log.cube,
        "heads_outside_cube":log.outside,
        "case_merges":log.merges,
        "train_rows":panels.iter().map(|p|p.full.sample_count()).sum::<usize>(),
        "test_rows":panels.iter().map(|p|p.test.len()).sum::<usize>(),
        "distinct_train":seen.len(),
        "duplicate_checks":panels.len(),
    });
    println!("{report}");
    Ok(())
}
