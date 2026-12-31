use crate::*;
use codex_hepta_neuron::*;
use serde_json::{Value, json};

pub const WIDTH: usize = 23;
const PAGES: [&str; 3] = [
    "c045f25c3b7ad90e0f3b296490db966771a1c505066d6269a6171b22f1751e7e",
    "ca4bafee4eee68207ebbd38c61196f818cb69058df44df46c108293d4537d928",
    "95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6",
];
pub const MAX: i64 = 1_000_000;
pub fn enc() -> Digest32 {
    tag("jrc1.loss-route-gate.v1")
}
#[derive(Clone)]
pub struct Control {
    pub page: Digest32,
    pub raw: Vec<u8>,
    pub scale: i64,
    pub rows: [[i64; 7]; 7],
    pub bytes: Vec<u8>,
}
impl Control {
    pub fn read(page: &[u8], version: usize) -> Self {
        assert_eq!(page.len(), 71680);
        assert!(page.iter().all(|v| *v < 2));
        assert_eq!(hash(page).to_string(), PAGES[version]);
        let raw: Vec<u8> = page[70328..70816]
            .chunks_exact(8)
            .map(|x| x.iter().enumerate().map(|(j, &b)| b << j).sum())
            .collect();
        assert_eq!(&raw[..4], b"JRC1");
        let scale = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as i64;
        assert_eq!(scale, if version == 0 { 16 * Q } else { MAX });
        assert_eq!(&raw[8..12], &[0, 2, 231, 3]);
        let rows = std::array::from_fn(|i| {
            let r = std::array::from_fn(|k| raw[12 + 7 * i + k] as i8 as i64);
            assert_eq!(
                r,
                [
                    1 << i,
                    (i % 2) as i64,
                    1,
                    -1,
                    -1,
                    1,
                    i64::from(version == 2)
                ]
            );
            r
        });
        let mut w = vec![0i64; 3 * WIDTH];
        w[0] = Q * MAX / scale;
        assert_eq!(w[0] * scale, Q * MAX);
        w[WIDTH + 1] = Q;
        for (j, r) in rows.iter().enumerate() {
            for lane in 0..3 {
                w[lane * WIDTH + 2 + 7 * lane + j] = r[6] * Q;
            }
        }
        let bytes = w.iter().flat_map(|n| n.to_le_bytes()).collect();
        Self {
            page: hash(page),
            raw,
            scale,
            rows,
            bytes,
        }
    }
    pub fn make(&self, g: u64, raw: &[u8]) -> CellHeadV1 {
        assert_eq!(raw, self.bytes);
        let w: Vec<i64> = raw
            .chunks_exact(8)
            .map(|b| i64::from_le_bytes(b.try_into().unwrap()))
            .collect();
        let bias = vec![0; 3];
        let d = canonical_cell_head_digest_v1(
            &id("decision"),
            generation(g),
            enc(),
            WIDTH,
            1,
            &w,
            &bias,
            0,
        );
        CellHeadV1::new(
            id("decision"),
            generation(g),
            enc(),
            d,
            WIDTH,
            1,
            w,
            bias,
            0,
        )
        .unwrap()
    }
}
#[derive(Clone, Copy)]
pub struct Case {
    pub role: usize,
    kind: usize,
    a: i64,
    d: i64,
    offset: i64,
}
impl Case {
    pub fn from(row: &[u8]) -> Self {
        let val = |k: usize| i16::from_le_bytes(row[k..k + 2].try_into().unwrap()) as i64;
        let out = Self {
            role: row[0] as usize,
            kind: row[1] as usize,
            a: val(2),
            d: val(4),
            offset: val(6),
        };
        assert!(
            out.role < 7
                && out.kind < 5
                && out.a.abs() <= 999
                && out.d.abs() <= 999
                && out.offset.abs() <= 268
        );
        out
    }
    pub fn features(self, c: &Control) -> Vec<i64> {
        let [n, s, p, q, m, u, _] = c.rows[self.role];
        let sign = if self.kind == 4 { -1 } else { 1 };
        let base = 64
            * sign
            * if s == 1 {
                n * (2 * self.a + (n - 1) * self.d) / 2
            } else {
                self.a + (n - 1) * self.d
            };
        let tap = if self.kind == 3 { -base } else { base };
        let value = base + self.offset;
        let pair = base + if self.kind == 2 { self.offset } else { 0 };
        let mut v = vec![0; WIDTH];
        v[0] = (value - pair).abs();
        v[1] = value;
        if p * value + q * tap != 0 || m * pair + u * tap != 0 {
            v[2 + self.role] = MAX - v[0];
            v[9 + self.role] = -value;
            v[16 + self.role] = Q;
        }
        v
    }
    pub fn oracle(self, c: &Control) -> [i64; 3] {
        let mut z = 0;
        for n in 0..1_i64 << self.role {
            let y = self.a + n * self.d;
            z = if self.role % 2 == 1 { z + y } else { y };
        }
        z *= if self.kind == 4 { -64 } else { 64 };
        let a = z + self.offset;
        let b = if self.kind == 2 { a } else { z };
        let t = if self.kind == 3 { -z } else { z };
        if c.rows[self.role][6] == 1 && (a != t || b != t) {
            [MAX, 0, Q]
        } else {
            [(a - b).abs() * MAX / c.scale, a, 0]
        }
    }
}
pub struct Identity;
impl SharedEncoderDriver for Identity {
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
pub fn batch(h: &CellHeadV1, x: &[i64]) -> SharedFeatureBatchV1 {
    let mut owner = SharedEncoderOwnerV1::new(enc(), h.generation(), Identity).unwrap();
    let request = SharedEncoderRequestV1 {
        request_id: id("single-head"),
        generation: h.generation(),
        encoder_digest: enc(),
        input_digest: canonical_shared_encoder_input_digest_v1(x),
        input_features_q24: x.to_vec(),
    };
    owner
        .encode_for_cells(&request, &[h.cell_id().clone()])
        .unwrap()
}
pub fn forward(h: &CellHeadV1, x: &[i64]) -> [i64; 3] {
    let output = h.evaluate(&batch(h, x)).unwrap();
    assert_eq!(output.abstain, output.uncertainty_q24 > 0);
    assert_eq!(output.head_digest, h.head_digest());
    [
        output.action_logits_q24[0],
        output.value_q24,
        output.uncertainty_q24,
    ]
}
pub fn decision(o: [i64; 3]) -> usize {
    if o[0] > 0 || o[1] == 0 || o[2] > 0 {
        2
    } else {
        usize::from(o[1] < 0)
    }
}

pub fn edit(from: &CellHeadV1, next: &Control) -> (Vec<u8>, Vec<StableId>, Value) {
    let pins = WeightEditBindingV1 {
        checkpoint: from.head_digest(),
        encoder: enc(),
        state_schema: tag("Q24.row.output"),
        decoder: tag("linear.pre-output.surrogate"),
        objective: tag("control.coordinate.retention"),
    };
    let old = from.weights_q24();
    let new = next.make(from.generation().get() + 1, &next.bytes);
    let mut changed = vec![];
    let mut parameters = vec![];
    for (k, row) in old.chunks_exact(WIDTH).enumerate() {
        parameters.extend(row.iter().map(|w| *w as f64 / Q as f64));
        parameters.push(0.);
        for (i, &w) in row.iter().enumerate() {
            if w != new.weights_q24()[k * WIDTH + i] {
                changed.push(id(&format!("control.row{k}.input{i}")));
            }
        }
    }
    // The contract represents the linear surrogate only. It conveys no NDU or policy qualification.
    let head = FrozenAffineHeadV1 {
        binding: pins.clone(),
        feature_width: WIDTH,
        parameters,
        groups: vec![WeightOutputGroupV1 {
            target: WeightTargetV1::ContinuationQ,
            decoder: WeightDecoderV1::Affine,
            width: 3,
        }],
    };
    let mut rules = vec![AffineEditConstraintV1 {
        binding: pins.clone(),
        features: vec![0.; WIDTH],
        goal: AffineEditGoalV1::PreserveOutputs,
    }];
    let mut preserve = 1;
    for i in 0..WIDTH {
        let mut x = vec![0.; WIDTH];
        x[i] = 1.;
        let update = (0..3).any(|k| old[k * WIDTH + i] != new.weights_q24()[k * WIDTH + i]);
        let goal = if update {
            AffineEditGoalV1::ReplaceOutputs(
                (0..3)
                    .map(|k| new.weights_q24()[k * WIDTH + i] as f64 / Q as f64)
                    .collect(),
            )
        } else {
            preserve += 1;
            AffineEditGoalV1::PreserveOutputs
        };
        rules.push(AffineEditConstraintV1 {
            binding: pins.clone(),
            features: x,
            goal,
        });
    }
    let r = compile_affine_weight_edit_v1(&head, &rules, 5.).unwrap();
    assert_eq!(r.rank, WIDTH + 1);
    let mut raw = vec![];
    for row in r.parameters.chunks_exact(WIDTH + 1) {
        assert!(row[WIDTH].abs() < 1e-12);
        for y in &row[..WIDTH] {
            raw.extend_from_slice(&((y * Q as f64).round() as i64).to_le_bytes());
        }
    }
    assert_eq!(raw, next.bytes);
    let mut conflict = rules.clone();
    let mut t = rules[0].clone();
    t.goal = AffineEditGoalV1::ReplaceOutputs(vec![1., 0., 0.]);
    conflict.push(t);
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &conflict, 5.).unwrap_err(),
        WeightEditErrorV1::ConflictingTargets
    );
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &rules, 0.).unwrap_err(),
        WeightEditErrorV1::TrustRegion
    );
    let mut wrong = rules.clone();
    wrong[0].binding.checkpoint = tag("different");
    assert_eq!(
        compile_affine_weight_edit_v1(&head, &wrong, 5.).unwrap_err(),
        WeightEditErrorV1::Binding
    );
    let info = json!({"source":r.source_head_digest.to_string(),"candidate":r.candidate_digest.to_string(),
    "rank":r.rank,"preserved":preserve,"changes":changed.len(),"bytes":hash(&raw).to_string()});
    (raw, changed, info)
}
