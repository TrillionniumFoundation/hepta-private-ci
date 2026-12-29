//! Isolated format/precision probe. Compile as hepta-neuron/examples/native_fit.rs.
//! Uses unchanged sources from the same workspace. No model registration.
#![allow(dead_code)]
#[path = "../src/bin/hepta-cell-population/models.rs"]
mod models;
#[path = "../../hepta-infer-worker-host/src/model_worker_sequence_v3.rs"]
mod reader;
use reader::{
    SequenceBatchObservationV3, SequenceCellHeadV3, SequenceReadFenceV3, evaluate_sequence_heads_v3,
};
#[path = "../../hepta-infer-worker-host/src/model_worker_stem_v4.rs"]
mod v4;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::{Value, json};
use std::io::Read;
use std::path::Path;

const Q: i64 = 1 << 24;
fn pin(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn epoch() -> Generation {
    Generation::new(1).unwrap()
}
fn fixed(v: f32) -> i64 {
    (v as f64 * Q as f64).round_ties_even() as i64
}

struct Echo;
impl SharedEncoderDriver for Echo {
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
fn features(x: Vec<i64>) -> SharedFeatureBatchV1 {
    let enc = pin("offline.identity");
    let req = SharedEncoderRequestV1 {
        request_id: id("probe"),
        generation: epoch(),
        encoder_digest: enc,
        input_digest: canonical_shared_encoder_input_digest_v1(&x),
        input_features_q24: x,
    };
    SharedEncoderOwnerV1::new(enc, epoch(), Echo)
        .unwrap()
        .encode_for_cells(&req, &[id("test.cell")])
        .unwrap()
}
fn make(d: usize, k: usize, w: Vec<i64>, b: Vec<i64>) -> Result<CellHeadV1, CellHeadError> {
    let cell = id("test.cell");
    let enc = pin("offline.identity");
    let h = canonical_cell_head_digest_v1(&cell, epoch(), enc, d, k, &w, &b, 0);
    CellHeadV1::new(cell, epoch(), enc, h, d, k, w, b, 0)
}
fn population(d: usize, ws: &[i64], b: &[i64]) -> models::Population {
    models::Population {
        context: models::Context {
            principal_id: "fixture".to_string(),
            scope_id: "diagnostic".to_string(),
        },
        encoder_generation: 1,
        input_width: d,
        heads: vec![models::Head {
            cell_id: "test.cell".to_string(),
            action_width: 4,
            weights_q24: ws.to_vec(),
            bias_q24: b.to_vec(),
            abstain_threshold_q24: 0,
        }],
    }
}
fn projection(
    d: usize,
    w: Vec<i64>,
) -> Result<v4::FrozenQ24ProjectionStemV4, v4::StemPhysicalErrorV4> {
    v4::FrozenQ24ProjectionStemV4::new(v4::FrozenProjectionProfileV4 {
        input_width: 32,
        output_width: d,
        weights_q24: w,
        bias_q24: vec![0; d],
        modality: FeatureModalityV3::Text,
        tokenizer_digest: pin("fixture.tokenizer"),
        normalizer_digest: pin("fixture.norm"),
        quantization_digest: pin("fixture.round"),
        preprocessing_digest: pin("fixture.prep"),
        adapter_digest: pin("fixture.adapter"),
    })
}
fn sparse(d: usize) -> Result<Digest32, SparseError> {
    SparseConfig {
        model_digest: pin("m"),
        normalization_digest: pin("n"),
        generation: epoch(),
        width: d,
        top_k: d / 10,
        temporal_decay_q24: 0,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: 0,
        threshold_rate_q24: 0,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: 0,
    }
    .digest()
}
fn edit(
    d: usize,
    groups: usize,
    parameters: Vec<f64>,
) -> Result<CompiledAffineEditV1, WeightEditErrorV1> {
    let binding = WeightEditBindingV1 {
        checkpoint: pin("a"),
        encoder: pin("b"),
        state_schema: pin("c"),
        decoder: pin("d"),
        objective: pin("e"),
    };
    let head = FrozenAffineHeadV1 {
        binding: binding.clone(),
        groups: vec![
            WeightOutputGroupV1 {
                target: WeightTargetV1::ContinuationQ,
                decoder: WeightDecoderV1::Affine,
                width: 4
            };
            groups
        ],
        feature_width: d,
        parameters,
    };
    compile_affine_weight_edit_v1(
        &head,
        &[AffineEditConstraintV1 {
            binding,
            features: vec![0.; d],
            goal: AffineEditGoalV1::PreserveOutputs,
        }],
        1.,
    )
}

fn controls() {
    assert!(make(4096, 16, vec![0; 4096 * 18], vec![0; 18]).is_ok());
    assert_eq!(
        make(4097, 16, vec![0; 4097 * 18], vec![0; 18]).unwrap_err(),
        CellHeadError::InvalidInputWidth
    );
    assert_eq!(
        make(1, 17, vec![0; 19], vec![0; 19]).unwrap_err(),
        CellHeadError::InvalidActionWidth
    );
    assert!(make(1, 1, vec![8 * Q, -8 * Q, 0], vec![0; 3]).is_ok());
    assert_eq!(
        make(1, 1, vec![8 * Q + 1, 0, 0], vec![0; 3]).unwrap_err(),
        CellHeadError::ParameterRangeViolation
    );
    assert_eq!(
        make(1, 1, vec![8 * Q, 0, 0], vec![0; 3])
            .unwrap()
            .evaluate(&features(vec![2 * Q]))
            .unwrap_err(),
        CellHeadError::OutputRangeViolation
    );
    assert_eq!(
        make(1, 1, vec![0, 0, -1], vec![0; 3])
            .unwrap()
            .evaluate(&features(vec![Q]))
            .unwrap_err(),
        CellHeadError::OutputRangeViolation
    );
    let one = make(1, 1, vec![-3, 0, 0], vec![0; 3]).unwrap();
    assert_eq!(
        one.evaluate(&features(vec![Q / 2]))
            .unwrap()
            .action_logits_q24[0],
        -1
    );
    for d in [64, 65] {
        let p = population(d, &vec![0; 6 * d], &[0; 6]);
        let bytes = serde_json::to_vec(&p).unwrap();
        let parsed: models::Population = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(parsed.validate().is_ok(), d == 64);
        if d == 64 {
            assert_eq!(
                parsed
                    .evaluate("example", "test.cell", &vec![0; 64])
                    .unwrap()["abstain"],
                false
            );
        }
    }
    assert!(projection(512, vec![Q; 512 * 32]).is_ok());
    assert!(matches!(
        projection(513, vec![Q; 513 * 32]),
        Err(v4::StemPhysicalErrorV4::InvalidProfile)
    ));
    assert!(matches!(
        projection(1, vec![Q + 1; 32]),
        Err(v4::StemPhysicalErrorV4::InvalidProfile)
    ));
    assert!(sparse(256).is_ok());
    assert_eq!(sparse(257), Err(SparseError::InvalidConfig));
    assert!(edit(256, 4, vec![0.; 16 * 257]).is_ok());
    assert_eq!(
        edit(257, 4, vec![0.; 16 * 258]).unwrap_err(),
        WeightEditErrorV1::Shape
    );
    assert_eq!(
        edit(256, 5, vec![0.; 20 * 257]).unwrap_err(),
        WeightEditErrorV1::Shape
    );
    let pen = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
    assert!(HcsnPenPhaseV1::load(pen, Digest32::of_bytes(pen)).is_ok());
    let qvi = include_bytes!("../fixtures/hcsn_qvi/edge.hcsnq");
    assert!(hcsn_qvi::Model::decode(qvi).is_ok());
}

#[derive(Default, serde::Serialize)]
struct Counts {
    values: u64,
    changed: u64,
    range_rejected: u64,
    largest_abs: f64,
    largest_residual: f64,
    rounded_to_zero: u64,
}
impl Counts {
    #[inline]
    fn visit(&mut self, f: f32) {
        assert!(f.is_finite());
        self.values += 1;
        let x = f as f64;
        let restored = fixed(f) as f64 / Q as f64;
        self.changed += u64::from(restored != x);
        self.range_rejected += u64::from(x.abs() > 8.);
        self.largest_abs = self.largest_abs.max(x.abs());
        self.largest_residual = self.largest_residual.max((restored - x).abs());
        self.rounded_to_zero += u64::from(x != 0. && restored == 0.);
    }
}
fn scan(mut f: std::fs::File, layers: usize, d: usize) -> (Value, Vec<i64>, Vec<f32>) {
    let mut counts = [Counts::default(), Counts::default(), Counts::default()];
    let mut b = vec![0u8; 4 * 1024 * 1024];
    let mut input = Vec::new();
    let mut head = Vec::new();
    for (i, total) in [32 * d, 4 * layers * d * (d + 1), 28 * (d + 1)]
        .into_iter()
        .enumerate()
    {
        let mut rest = 4 * total;
        while rest > 0 {
            let take = rest.min(b.len());
            f.read_exact(&mut b[..take]).unwrap();
            for v in b[..take].chunks_exact(4) {
                let x = f32::from_le_bytes(v.try_into().unwrap());
                counts[i].visit(x);
                if i == 0 {
                    input.push(fixed(x));
                }
                if i == 2 {
                    head.push(x);
                }
            }
            rest -= take;
        }
    }
    assert_eq!(f.read(&mut [0u8]).unwrap(), 0);
    (
        json!({"input":counts[0],"blocks":counts[1],"readout":counts[2]}),
        input,
        head,
    )
}

fn probe(dir: &Path, tag: &str, l: usize, d: usize) -> Value {
    let path = dir.join(format!("{tag}.f32"));
    let mut prefix = vec![0u8; 10664];
    std::fs::File::open(&path)
        .unwrap()
        .read_exact(&mut prefix)
        .unwrap();
    assert!(matches!(
        HcsnPenPhaseV1::load(&prefix, Digest32::of_bytes(&prefix)),
        Err(HcsnPenPhaseErrorV1::Format)
    ));
    assert!(matches!(
        hcsn_qvi::Model::decode(&prefix[..1526]),
        Err(hcsn_qvi::Error::Magic)
    ));
    let (coefficients, input, head) = scan(std::fs::File::open(&path).unwrap(), l, d);
    assert!(input.iter().all(|x| (-Q..=Q).contains(x)));
    assert!(matches!(
        projection(d, input),
        Err(v4::StemPhysicalErrorV4::InvalidProfile)
    ));
    assert_eq!(sparse(d), Err(SparseError::InvalidConfig));
    let zero = features(vec![0; d]);
    let unit = features((0..d).map(|i| if i == 0 { Q } else { 0 }).collect());
    let mut results = Vec::new();
    for (name, raw) in ["PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN"]
        .into_iter()
        .zip(head.chunks_exact(4 * (d + 1)))
    {
        let mut weights = Vec::new();
        let mut bias = Vec::new();
        let mut changed = 0u64;
        for &x in raw {
            changed += u64::from(fixed(x) as f64 / Q as f64 != x as f64);
        }
        for row in raw.chunks_exact(d + 1) {
            weights.extend(row[..d].iter().copied().map(fixed));
            bias.push(fixed(row[d]));
        }
        assert_eq!(
            edit(d, 1, raw.iter().map(|&x| x as f64).collect()).unwrap_err(),
            WeightEditErrorV1::Shape
        );
        assert_eq!(
            make(d, 4, weights.clone(), bias.clone()).unwrap_err(),
            CellHeadError::ParameterShapeMismatch
        );
        let two = make(d, 2, weights.clone(), bias.clone()).unwrap();
        let interpreted_two = match two.evaluate(&zero) {
            Ok(out) => {
                assert_eq!(out.action_logits_q24.len(), 2);
                assert_eq!(out.uncertainty_q24, bias[3]);
                "two_actions_only"
            }
            Err(CellHeadError::OutputRangeViolation) => "negative_uncertainty",
            _ => panic!("unexpected four-row shape"),
        };
        weights.resize(6 * d, 0);
        bias.resize(6, 0);
        let padded = make(d, 4, weights.clone(), bias.clone()).unwrap();
        assert_eq!(padded.weights_q24(), weights);
        assert_eq!(padded.bias_q24(), bias);
        let doc = population(d, &weights, &bias);
        assert!(doc.validate().is_err());
        let z = padded.evaluate(&zero).unwrap();
        assert_eq!(z.action_logits_q24.as_ref(), &bias[..4]);
        assert_eq!((z.value_q24, z.uncertainty_q24, z.abstain), (0, 0, false));
        let u = padded.evaluate(&unit).unwrap();
        let mut top = Vec::new();
        let mut max_error = 0.0_f64;
        for (i, row) in raw.chunks_exact(d + 1).enumerate() {
            let value = row[0] as f64 + row[d] as f64;
            assert_eq!(u.action_logits_q24[i], weights[i * d] + bias[i]);
            max_error = max_error.max((value - u.action_logits_q24[i] as f64 / Q as f64).abs());
            top.push(row[d] as f64);
        }
        top.sort_by(|a, b| a.total_cmp(b));
        let source_abstain = top[3] - top[2].max(0.) < 0.04;
        assert!(source_abstain);
        let stress = features(weights[..d].iter().map(|q| q.signum() * Q).collect());
        let stress_range_rejected = match padded.evaluate(&stress) {
            Ok(_) => false,
            Err(CellHeadError::OutputRangeViolation) => true,
            _ => panic!("other error"),
        };
        results.push(
            json!({"name":name,"changed_coefficients":changed,"as_two_actions":interpreted_two,
    "zero_key_stem_abstains":source_abstain,"zero_key_padded_native_abstains":z.abstain,
    "unit_key_max_error":max_error,"sign_key_range_rejected":stress_range_rejected}),
        );
    }
    assert_eq!(results.len(), 7);
    json!({"size":tag,"layers":l,"width":d,"state_words":l*2*d,"state_bytes":l*2*d*8,
 "coefficients":coefficients,"heads":results,"controls_per_size":{"raw_prefix_magic_rejected":2,
 "v4_real_input_width_rejected":true,"sparse_rejected":true,"raw_k4_wrong_shape":7,
 "edit_width_reject":7,"padded_library_loaded":7,"padded_population_rejected":7}})
}
fn main() {
    let dir = std::env::args_os().nth(1).unwrap();
    controls();
    let data = [("0.1B", 24, 1024), ("0.5B", 30, 2048), ("1B", 38, 2560)]
        .into_iter()
        .map(|(tag, l, d)| probe(Path::new(&dir), tag, l, d))
        .collect::<Vec<_>>();
    println!("{}", serde_json::to_string(&data).unwrap());
}
