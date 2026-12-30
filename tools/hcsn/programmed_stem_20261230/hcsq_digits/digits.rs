//! Offline local numerical probes. No scheduler, grant, host dispatch or action.
#![forbid(unsafe_code)]
#![allow(dead_code)]
use codex_hepta_infer_core::sequence_feature_v3::*;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_core::*;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::json;
use std::fs::File;
use std::sync::Arc;
#[path = "model_worker_sequence_v3.rs"]
mod model_worker;
use model_worker::*;
mod sequence_reader_artifact_v1;
mod sequence_reader_runtime_v1;
use sequence_reader_artifact_v1::*;
use sequence_reader_runtime_v1::*;
include!("bind.rs");

const Q: i64 = 1 << 24;
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn hash(s: &[u8]) -> Digest32 {
    Digest32::of_bytes(s)
}
fn parse(s: &str) -> Digest32 {
    s.parse().unwrap()
}

const N: usize = 384;
type Head = Arc<SequenceCellHeadV3>;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Bank {
    mode: String,
    profile: String,
    pins: Vec<String>,
    samples: Vec<Vec<i64>>,
    old_pin: String,
    old_wire: String,
}

fn bounded(x: &[i64]) -> bool {
    x.len() == N
        && x.iter().all(|t| (-Q..=Q).contains(t))
        && x.iter().map(|t| t * t).sum::<i64>() * 63 <= 64 * Q * Q
}
fn identity(b: &Bank, x: &[i64]) -> FeatureSequenceIdentityV3 {
    let digest = parse(&b.profile);
    let f = |tag: &[u8]| Digest32::of_parts(&[tag, digest.as_array()]);
    let mut input = b"lab.hia.flat.content.v1\0".to_vec();
    for v in x {
        input.extend_from_slice(&v.to_be_bytes());
    }
    let payload = hash(&input);
    FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: id("lab.principal"),
            purpose_id: id("lab.digits"),
            scope_id: id("lab.hia.flat"),
            generation: Generation::new(1).unwrap(),
            authority_epoch: 1,
            encoder_digest: f(b"encoder"),
            tokenizer_digest: f(b"none"),
            preprocessor_digest: f(b"reshape"),
            normalizer_digest: f(b"normalize"),
            quantization_digest: f(b"q24-rne"),
            source_frontier_digest: Digest32::of_parts(&[
                b"lab.flat.source",
                digest.as_array(),
                payload.as_array(),
            ]),
            input_digest: payload,
        },
        modality: match b.mode.as_str() {
            "pen" => FeatureModalityV3::Multimodal,
            "optical" => FeatureModalityV3::Image,
            "voice" => FeatureModalityV3::Audio,
            _ => unreachable!(),
        },
        preprocessing_digest: f(b"one-row-384"),
        adapter_digest: f(b"flat"),
    }
}

fn artifact(pin: &str) -> LoadedSequenceHeadV1 {
    let dg = parse(pin);
    LoadedSequenceHeadV1::load(File::open(format!("w{dg}.json")).unwrap(), dg).unwrap()
}
fn create(d: &FeatureSequenceIdentityV3, label: &str, t: &[i64]) -> Head {
    let a = &d.base;
    Arc::new(
        SequenceCellHeadV3::new(
            SequenceHeadBindingV3 {
                cell_id: id(label),
                encoder_digest: a.encoder_digest,
                tokenizer_digest: a.tokenizer_digest,
                normalizer_digest: a.normalizer_digest,
                quantization_digest: a.quantization_digest,
                preprocessing_digest: d.preprocessing_digest,
                adapter_digest: d.adapter_digest,
                modality: d.modality,
                attention: SequenceAttentionPolicyV3::Causal,
            },
            SequenceHeadParametersV3 {
                query_q24: vec![0; N],
                key_q24: vec![0; N],
                value_q24: t.to_vec(),
                local_q24: t.to_vec(),
                bias_q24: 0,
            },
        )
        .unwrap(),
    )
}

struct Planes {
    heads: Vec<Head>,
    merge: Vec<(usize, usize)>,
}

impl Planes {
    fn build(b: &Bank, d: &FeatureSequenceIdentityV3, direct: &[Head], naf: bool) -> Self {
        let mut heads = vec![];
        let mut merge = vec![];
        for (j, pin) in b.pins.iter().enumerate() {
            let raw = std::fs::read(format!("w{}.json", parse(pin))).unwrap();
            assert_eq!(hash(&raw), parse(pin));
            let doc: serde_json::Value = serde_json::from_slice(&raw).unwrap();
            let t: Vec<i64> = serde_json::from_value(doc["value_q24"].clone()).unwrap();
            assert!(bounded(&t));
            assert_eq!(create(d, &format!("digit.h{j}"), &t), direct[j]);
            let mut rebuilt = vec![0_i64; N];
            let mut rem = t.clone();
            for bit in 0..=24 {
                let mut digits = vec![0_i64; N];
                for (x, c) in rem.iter_mut().zip(digits.iter_mut()) {
                    if *x & 1 != 0 {
                        *c = if naf { 2 - x.rem_euclid(4) } else { x.signum() };
                        *x -= *c;
                    }
                    *x /= 2;
                }
                let indices: Vec<usize> = (0..N).filter(|&k| digits[k] != 0).collect();
                for (shard, coords) in indices.chunks(63).enumerate() {
                    let mut w = vec![0_i64; N];
                    for &k in coords {
                        w[k] = digits[k] * Q;
                        rebuilt[k] += digits[k] << bit;
                    }
                    heads.push(create(
                        d,
                        &format!(
                            "plane.{}.h{j}.b{bit}.s{shard}",
                            if naf { "naf" } else { "binary" }
                        ),
                        &w,
                    ));
                    merge.push((j, bit));
                }
            }
            assert_eq!(rebuilt, t);
        }
        Self { heads, merge }
    }
}

fn evaluate(
    s: &Arc<ImmutableFeatureSequenceV3>,
    heads: &[Head],
    chunk: usize,
) -> (Vec<i64>, Vec<Digest32>) {
    let mut scores = vec![];
    let mut digests = vec![];
    for batch in heads.chunks(chunk) {
        let f = SequenceReadFenceV3 {
            now_ms: 1,
            expected_identity: s.identity().clone(),
            expected_content_digest: s.content_digest(),
            maximum_attention_pairs: batch.len() as u64,
        };
        let observed = evaluate_sequence_heads_v3(&f, s, batch).unwrap();
        assert_eq!(observed.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(observed.attention_pairs, batch.len() as u64);
        assert_eq!(batch.len(), observed.cells.len());
        for (h, z) in batch.iter().zip(observed.cells) {
            assert_eq!(h.cell_id(), &z.cell_id);
            assert_eq!(h.digest(), z.head_digest);
            assert!(z.score_q24.abs() <= 8 * Q);
            scores.push(z.score_q24);
        }
        digests.push(observed.observation_digest);
    }
    (scores, digests)
}

fn reduce(scores: &[i64]) -> Vec<i32> {
    let mut max = [i64::MIN; 10];
    scores
        .chunks_exact(10)
        .map(|row| {
            for (a, v) in max.iter_mut().zip(row) {
                *a = (*a).max(*v);
            }
            let best = max.iter().max().unwrap();
            if max.iter().filter(|v| *v == best).count() == 1 {
                max.iter().position(|v| v == best).unwrap() as i32
            } else {
                -1
            }
        })
        .collect()
}

// RNE is monotone. Only a tied Q24 class maximum can hide a different Q48 winner.
fn guarded(
    direct: &[i64],
    planes: &Planes,
    s: &Arc<ImmutableFeatureSequenceV3>,
) -> (Vec<i32>, usize) {
    let mut top = reduce(direct);
    let mut needed = [false; 40];
    for (k, v) in top.iter().enumerate() {
        if *v >= 0 {
            continue;
        }
        let prefix = &direct[..(k + 1) * 10];
        let best = prefix.iter().max().unwrap();
        for (idx, x) in prefix.iter().enumerate() {
            needed[idx] |= x == best;
        }
    }
    let mut selected = vec![];
    let mut ops = vec![];
    for (head, &(j, bit)) in planes.heads.iter().zip(&planes.merge) {
        if needed[j] {
            selected.push(head.clone());
            ops.push((j, bit));
        }
    }
    if !selected.is_empty() {
        let mut rerun = vec![i64::MIN; 40];
        for (j, &keep) in needed.iter().enumerate() {
            if keep {
                rerun[j] = 0;
            }
        }
        let (scores, _) = evaluate(s, &selected, 32);
        for ((j, bit), v) in ops.into_iter().zip(scores) {
            rerun[j] += v << bit;
        }
        for (v, exact) in top.iter_mut().zip(reduce(&rerun)) {
            if *v < 0 {
                *v = exact;
            }
        }
    }
    (top, selected.len())
}

fn run(b: Bank, rt: &SequenceReaderRuntimeV1) -> serde_json::Value {
    assert_eq!(b.pins.len(), 40);
    let first = identity(&b, &b.samples[0]);
    let heads: Vec<Head> = b.pins.iter().map(|p| artifact(p).head().clone()).collect();
    let binary = Planes::build(&b, &first, &heads, false);
    let planes = Planes::build(&b, &first, &heads, true);
    let old = artifact(&b.old_pin);
    let old_wire = std::fs::read(format!("{}.hcsq", parse(&b.old_wire))).unwrap();
    assert_eq!(hash(&old_wire), parse(&b.old_wire));
    assert_eq!(old_wire.len(), 3228);
    assert_eq!(&old_wire[48..52], &[0, 8, 0, 48]);
    assert!(!bounded(&[Q; N]));
    assert!(!bounded(&[0; N - 1]));
    let mut results = vec![];
    let mut obs = Vec::new();
    for (idx, x) in b.samples.iter().enumerate() {
        assert!(bounded(x));
        let d = identity(&b, x);
        let build = |v: &[i64]| {
            Arc::new(
                ImmutableFeatureSequenceV3::build(
                    d.clone(),
                    2,
                    1,
                    N,
                    Arc::from(v),
                    Arc::from([1]),
                    Arc::from([FeatureCoordinatesV3::default()]),
                )
                .unwrap(),
            )
        };
        let original = build(x);
        let provider = SequenceReaderProviderV1::bind(
            artifact(&b.pins[0]),
            original.clone(),
            rt.clone(),
            SequenceReaderHostConfigV1 {
                model_id: id("lab.digits"),
                maximum_attention_pairs: 1,
            },
        )
        .unwrap();
        assert_eq!(provider.request(id("lab.request")).expected_output_width, 1);
        let reader = CellSequenceReaderV1::bind(
            &provider,
            CellSequenceReadoutV1::new(10, 0).unwrap(),
            d.base.source_frontier_digest,
        )
        .unwrap();
        let scope = CellScopeV1 {
            agent_id: id("lab.agent"),
            cell_id: heads[0].cell_id().clone(),
            run_id: id("lab.run"),
            principal_digest: hash(b"lab.principal"),
        };
        let decode = |wire: &[u8]| {
            reader.encode(&CellEncodingRequestV1 {
                scope: &scope,
                source_frontier: d.base.source_frontier_digest,
                encoder_digest: d.base.encoder_digest,
                observation: wire,
                checkpoint: None,
            })
        };
        let wire = reader.observation_bytes();
        assert_eq!(wire.len(), 3137);
        assert_eq!(&wire[48..52], &[0, 1, 1, 128]);
        let decoded = decode(&wire).unwrap();
        assert_eq!(decoded.feature_vector_q24, x.as_slice());
        assert_eq!(decoded.consumed_bytes, wire.len());
        assert_eq!(decoded.truncated_bytes, 0);
        let s = build(&decoded.feature_vector_q24);
        assert_eq!(s, original);
        let f = SequenceReadFenceV3 {
            now_ms: 1,
            expected_identity: d.clone(),
            expected_content_digest: s.content_digest(),
            maximum_attention_pairs: 40,
        };
        if idx == 0 {
            assert_eq!(&wire[52..52 + 8 * N], &old_wire[52..52 + 8 * N]);
            assert_ne!(&wire[8..40], &old_wire[8..40]);
            assert_eq!(decode(&old_wire), Err(CellExecutionError::EncodingMismatch));
            assert_eq!(
                evaluate_sequence_heads_v3(&f, &s, std::slice::from_ref(old.head())),
                Err(SequenceReadErrorV3::IncompatibleHead)
            );
            assert_eq!(
                evaluate_sequence_heads_v3(&f, &s, &heads[..33]),
                Err(SequenceReadErrorV3::BudgetExceeded)
            );
            assert_eq!(
                evaluate_sequence_heads_v3(&f, &s, &[heads[0].clone(), heads[0].clone()]),
                Err(SequenceReadErrorV3::DuplicateCell)
            );
            assert_eq!(
                evaluate_sequence_heads_v3(
                    &SequenceReadFenceV3 {
                        maximum_attention_pairs: 31,
                        ..f.clone()
                    },
                    &s,
                    &heads[..32]
                ),
                Err(SequenceReadErrorV3::BudgetExceeded)
            );
            let name = "lab.width";
            let bind = SequenceHeadBindingV3 {
                cell_id: id(name),
                encoder_digest: d.base.encoder_digest,
                tokenizer_digest: d.base.tokenizer_digest,
                normalizer_digest: d.base.normalizer_digest,
                quantization_digest: d.base.quantization_digest,
                preprocessing_digest: d.preprocessing_digest,
                adapter_digest: d.adapter_digest,
                modality: d.modality,
                attention: SequenceAttentionPolicyV3::Causal,
            };
            let params = |n: usize| SequenceHeadParametersV3 {
                query_q24: vec![0; n],
                key_q24: vec![0; n],
                value_q24: vec![0; n],
                local_q24: vec![0; n],
                bias_q24: 0,
            };
            assert!(SequenceCellHeadV3::new(bind.clone(), params(512)).is_ok());
            assert_eq!(
                SequenceCellHeadV3::new(bind.clone(), params(513)),
                Err(SequenceReadErrorV3::InvalidHead)
            );
            let narrow = Arc::new(SequenceCellHeadV3::new(bind, params(48)).unwrap());
            assert_eq!(
                evaluate_sequence_heads_v3(&f, &s, &[narrow]),
                Err(SequenceReadErrorV3::IncompatibleHead)
            );
        }
        let (direct, digests) = evaluate(&s, &heads, 32);
        assert_eq!(direct, evaluate(&s, &heads, 10).0);
        let (guarded_result, fallback) = guarded(&direct, &planes, &s);
        let (plane_scores, details) = evaluate(&s, &planes.heads, 32);
        let mut exact = vec![0_i64; 40];
        for ((j, bit), v) in planes.merge.iter().zip(plane_scores) {
            exact[*j] += v << bit;
        }
        let (binary_scores, base_details) = evaluate(&s, &binary.heads, 32);
        let mut check = vec![0_i64; 40];
        for ((j, bit), v) in binary.merge.iter().zip(binary_scores) {
            check[*j] += v << bit;
        }
        assert_eq!(check, exact);
        for dg in digests.into_iter().chain(details).chain(base_details) {
            obs.extend_from_slice(dg.as_array());
        }
        assert_eq!(guarded_result, reduce(&exact));
        results.push(json!({"fallback":fallback,"guarded":guarded_result,"direct":direct,"q48":exact,"top24":reduce(&direct),"top48":reduce(&exact),
            "wire":hash(&wire).to_string(),"identity":d.digest().unwrap().to_string()}));
    }
    json!({"results":results,"planes":planes.heads.len(),"binary":binary.heads.len(),"observations":hash(&obs).to_string()})
}

fn main() {
    let rt = SequenceReaderRuntimeV1::bootstrap(parse(&std::env::args().nth(1).unwrap())).unwrap();
    let input: Bank = serde_json::from_reader(std::io::stdin()).unwrap();
    println!("{}", run(input, &rt));
}
