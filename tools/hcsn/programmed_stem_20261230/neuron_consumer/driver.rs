//! Synthetic ordered-word experiment. No dispatch, account, UI, or model admission.
#![forbid(unsafe_code)]
mod adapter;
use adapter::*;
use codex_hepta_neuron::hcsn_qvi::{Error as QviError, Model, TraceMode};
use codex_hepta_neuron::*;
use serde_json::{Value, json};

const DIM: usize = 8;
const OUT: usize = 32;
const ALPHA: f64 = 2.25;

fn sign(word: usize, index: usize) -> f64 {
    if word & (1 << index) == 0 { -1. } else { 1. }
}
fn parameters(alpha: f64) -> [f64; 166] {
    let mut w = [0.; 166];
    for k in 0..4 {
        w[5 * k + k] = 2.;
        w[5 * k + 4] = 0.02;
        w[52 + 5 * k] = 6.;
        for y in 0..10 {
            w[76 + 10 * k + y] = -alpha * sign(y, k);
            w[116 + 10 * k + y] = sign(y, k);
        }
    }
    w[28..44].fill(-4.);
    w[44..52].fill(0.5);
    w
}

fn memory() -> Vec<u8> {
    let mut weights = Vec::<i16>::new();
    for i in 0..(OUT + 2) {
        for j in 0..4 {
            weights.push(if i < OUT && i % 4 == j { 6 * 4096 } else { 0 });
        }
    }
    for i in 0..5 {
        for j in 0..10 {
            weights.push(if i == 4 {
                -3 * 4096
            } else {
                (sign(j, i) * 4096.) as i16
            });
        }
    }
    let mut bytes = b"HMCELL3\0".to_vec();
    for v in [1, OUT as u16 + 1, 4, 10] {
        bytes.extend_from_slice(&v.to_le_bytes());
    }
    bytes.extend_from_slice(&4096u32.to_le_bytes());
    bytes.extend_from_slice(&(weights.len() as u32).to_le_bytes());
    for v in weights {
        bytes.extend_from_slice(&v.to_le_bytes());
    }
    bytes
}

fn stem() -> MultimodalStemProjectionV1 {
    let source = id("research.qvi");
    let mut w = vec![0; OUT * DIM];
    let bias = vec![0; OUT];
    for i in 0..OUT {
        w[DIM * i + i % 4] = -9 * Q / 2;
        w[DIM * i + 4 + i % 4] = 2 * Q;
    }
    let key = canonical_modality_projector_digest_v1(&source, gen1(), DIM, OUT, &w, &bias);
    let mut changed = w.clone();
    changed[0] += 1;
    assert!(
        ModalityProjectorV1::new(source.clone(), gen1(), key, DIM, OUT, changed, bias.clone())
            .is_err()
    );
    let p = ModalityProjectorV1::new(source, gen1(), key, DIM, OUT, w, bias).unwrap();
    MultimodalStemProjectionV1::new(gen1(), vec![p]).unwrap()
}

fn project(s: &MultimodalStemProjectionV1, f: &[f64; 8]) -> Vec<i64> {
    let features: Vec<i64> = f.iter().map(|x| (x * Q as f64).round() as i64).collect();
    let inputs = vec![ModalityInputV1 {
        modality_id: id("research.qvi"),
        features_q24: features.clone(),
    }];
    let mut req = MultimodalStemRequestV1 {
        generation: gen1(),
        source_digest: canonical_multimodal_source_digest_v1(&inputs),
        modality_manifest_digest: s.manifest_digest(),
        inputs,
    };
    let v = s.project(&req).unwrap();
    req.source_digest = digest(b"stale");
    assert!(matches!(
        s.project(&req),
        Err(MultimodalStemError::SourceDigestMismatch)
    ));
    assert_eq!(v.missing_mask(), 0);
    let x = v.feature_vector_q24();
    assert_eq!(x.len(), OUT + 1);
    assert_eq!(x[OUT], 0);
    for i in 0..OUT {
        let k = i % 4;
        assert_eq!(x[i], (4 * features[k + 4] - 9 * features[k]) / 2);
        assert!(x[i].abs() <= Q);
    }
    x.to_vec()
}

fn sequence(a: usize, b: usize, width: usize, gap: usize, noise: f64) -> Vec<[f64; 5]> {
    let mut out = Vec::new();
    for word in [a, b] {
        for i in 0..width {
            let row = std::array::from_fn(|k| {
                if k == 4 {
                    sign(i, 0)
                } else {
                    let index = ((a * 13 + b * 31 + k * 17 + i * 7) % 23) as f64;
                    sign(word, k) + noise * (index - 11.) / 11.
                }
            });
            out.push(row);
        }
    }
    out.extend(vec![[0.; 5]; gap]);
    out
}
fn winner(values: &[f64; 10]) -> usize {
    let mut best = 0;
    for j in 1..10 {
        if values[j] > values[best] {
            best = j;
        }
    }
    best
}
fn class(word: usize) -> u32 {
    if word < 10 { 1 << word } else { 0 }
}
fn packing(x: &[f64]) -> usize {
    x.iter()
        .take(4)
        .enumerate()
        .fold(0, |bits, (k, v)| bits | (((*v > 0.) as usize) << k))
}

type Trial = (Vec<i64>, Vec<i64>);
fn study(
    primary: &Model,
    terminal: &Model,
    projector: &MultimodalStemProjectionV1,
    art: &MemoryCellArtifactV1,
    scenario: (usize, usize, f64),
    mut trials: Option<&mut Vec<Trial>>,
) -> Value {
    let (width, delay, noise) = scenario;
    let mut latest = 0;
    let mut last_only = 0;
    let mut readout = 0;
    let mut control = 0;
    let mut matched = 0;
    let mut rejected = 0;
    let mut abstain_valid = 0;
    let mut false_accept = 0;
    let mut margin = f64::INFINITY;
    let mut max_mass = 0f64;
    let mut min_prob = f64::INFINITY;
    let mut probe_bytes = Vec::new();
    for a in 0..16 {
        for b in 0..16 {
            let seq = sequence(a, b, width, delay, noise);
            let out = primary.forward(&seq, TraceMode::Omit).unwrap();
            let old = terminal.forward(&seq, TraceMode::Omit).unwrap();
            assert_eq!(out.features, old.features);
            let q = project(projector, &out.features);
            let q12: Vec<i16> = q
                .iter()
                .map(|n| ((n + 2048).div_euclid(4096)) as i16)
                .collect();
            let mem = art.predict_q12(&q12).unwrap();
            let value = mem.value;
            for (i, c) in out.features.iter().take(4).enumerate() {
                margin = margin.min(sign(b, i) * (out.features[i + 4] - ALPHA * c));
            }
            if b < 10 {
                latest += usize::from(packing(&seq[2 * width - 1]) == b);
                last_only += usize::from(packing(seq.last().unwrap()) == b);
                readout += usize::from(winner(&out.logits) == b);
                control += usize::from(winner(&old.logits) == b);
                matched += usize::from(value == class(b));
                abstain_valid += usize::from(value == 0);
            } else {
                rejected += usize::from(value == 0);
                false_accept += usize::from(value != 0);
            }
            max_mass = max_mass.max(out.maximum_mass_error);
            min_prob = min_prob.min(out.minimum_probability);
            assert!(value.count_ones() <= 1);
            for n in &q12 {
                probe_bytes.extend_from_slice(&n.to_le_bytes());
            }
            probe_bytes.extend_from_slice(&value.to_le_bytes());
            if let Some(rows) = trials.as_mut() {
                assert_eq!(value, class(b));
                rows.push((q, mem.logits_q24));
            }
        }
    }
    json!({"width":width,"blank":delay,"noise":noise,"valid":160,"invalid":96,
 "known_cut_last_input":latest,"last_blank":last_only,"terminal_head":control,"difference_head":readout,
 "memory_correct":matched,"memory_false_reject":abstain_valid,"memory_rejected_invalid":rejected,
 "memory_false_accept":false_accept,"min_signed_feature":margin,"max_mass_error":max_mass,
 "min_probability":min_prob,"q12_readouts_digest":digest(&probe_bytes).to_string()})
}

fn main() {
    let initial = Model::from_parameters(parameters(0.)).unwrap();
    let bytes = Model::from_parameters(parameters(ALPHA)).unwrap().encode();
    let model = Model::decode(&bytes).unwrap();
    assert_eq!(model.parameters(), &parameters(ALPHA));
    assert!(matches!(Model::decode(&bytes[1..]), Err(QviError::Length)));
    let mut bad = bytes.clone();
    bad[0] ^= 1;
    assert!(matches!(Model::decode(&bad), Err(QviError::Magic)));
    let mut params = parameters(ALPHA);
    params[0] = f64::NAN;
    assert!(matches!(
        Model::from_parameters(params),
        Err(QviError::NonfiniteParameter)
    ));
    assert!(model.forward(&[], TraceMode::Omit).is_err());
    assert!(model.forward(&[[f64::NAN; 5]], TraceMode::Omit).is_err());
    let mut changed = bytes.clone();
    changed[198] ^= 1;
    assert!(Model::decode(&changed).is_ok() && digest(&bytes) != digest(&changed));
    let hs = stem();
    let mm = memory();
    let art = MemoryCellArtifactV1::from_bytes(&mm).unwrap();
    let mut rows = Vec::new();
    let mut panels = Vec::new();
    for scenario in [
        (12, 1, 0.),
        (8, 1, 0.),
        (16, 1, 0.),
        (12, 1, 0.1),
        (12, 1, 0.35),
        (12, 8, 0.),
        (12, 24, 0.),
    ] {
        let trials = if panels.is_empty() {
            Some(&mut rows)
        } else {
            None
        };
        panels.push(study(&model, &initial, &hs, &art, scenario, trials));
    }
    let receipts = ticks(&mm, digest(&bytes), hs.manifest_digest(), &rows);
    println!(
        "{}",
        json!({"authority":"DENY_ALL","external_actions":0,
    "input_width":5,"qvi":digest(&bytes).to_string(),"terminal":digest(&initial.encode()).to_string(),
    "stem":hs.manifest_digest().to_string(),"runtime":receipts,"panels":panels,
    "qvi_bad_header_rejected":true,"qvi_finite_mutation_decodes":true,
    "projector_drift_rejected":true,"stale_source_rejected":true})
    );
}
