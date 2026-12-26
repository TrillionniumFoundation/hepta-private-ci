//! Offline, bounded physical projection and causal heads on already normalized
//! sensor samples. No model registry, external commands or effect authority.
use std::error::Error;
use std::io;
use std::io::Read;
use std::sync::Arc;

use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_infer_worker_host::model_worker::FrozenProjectionProfileV4;
use codex_hepta_infer_worker_host::model_worker::FrozenQ24ProjectionStemV4;
use codex_hepta_infer_worker_host::model_worker::SequenceAttentionPolicyV3;
use codex_hepta_infer_worker_host::model_worker::SequenceCellHeadV3;
use codex_hepta_infer_worker_host::model_worker::SequenceHeadBindingV3;
use codex_hepta_infer_worker_host::model_worker::SequenceHeadParametersV3;
use codex_hepta_infer_worker_host::model_worker::StemPhysicalErrorV4;
use codex_hepta_infer_worker_host::model_worker::StemSourceSequenceV4;
use codex_hepta_infer_worker_host::model_worker::canonical_stem_source_digest_v4;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde_json::json;

const Q: i64 = 1 << 24;
const PAIRS: u64 = 136;
const MACS: u64 = 16 * 6 * 12;
type Result<T> = std::result::Result<T, Box<dyn Error>>;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Sample {
    row: u32,
    values: [[i64; 6]; 16],
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Model {
    name: String,
    theta: [i64; 25],
}

#[derive(Clone, Copy, Default, Deserialize)]
enum Dataset {
    #[default]
    Site864,
    Energy374,
    Bikes275([i8; 24]),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    #[serde(default)]
    dataset: Dataset,
    samples: Vec<Sample>,
    models: Vec<Model>,
    separate: bool,
    trials: bool,
}

fn digest(bytes: &[u8]) -> Digest32 {
    Digest32::of_bytes(bytes)
}

fn hex(d: Digest32) -> String {
    d.as_array().iter().map(|b| format!("{b:02x}")).collect()
}

fn profile(dataset: Dataset) -> FrozenProjectionProfileV4 {
    let mut weights = vec![0_i64; 72];
    for i in 0..6 {
        weights[i * 6 + i] = Q;
        weights[(i + 6) * 6 + i] = Q / 2;
        weights[(i + 6) * 6 + (i + 1) % 6] = -Q / 2;
    }
    FrozenProjectionProfileV4 {
        input_width: 6,
        output_width: 12,
        weights_q24: weights,
        bias_q24: vec![0; 12],
        modality: FeatureModalityV3::Multimodal,
        tokenizer_digest: digest(b"no-tokenizer"),
        normalizer_digest: match dataset {
            Dataset::Site864 => digest(b"site864-temp24by8-co2-700by700-firstdiff100-clip349524"),
            Dataset::Bikes275(_) => {
                digest(b"bikes275-hour-workday-temp-hum-wind-weather-even349524")
            }
            Dataset::Energy374 => digest(b"energy374-three-T20by10-H50by50-clip349524"),
        },
        quantization_digest: digest(b"q24-nearest-even"),
        preprocessing_digest: match dataset {
            Dataset::Site864 => digest(b"site864-four-temp-co2-causal-delta"),
            Dataset::Bikes275(_) => digest(b"bikes275-past-six-features-no-count"),
            Dataset::Energy374 => digest(b"energy374-interleaved-temperature-humidity"),
        },
        adapter_digest: digest(b"causal-distance-index-160000"),
    }
}

fn source(
    dataset: Dataset,
    sample: &Sample,
    p: &FrozenProjectionProfileV4,
    encoder: Digest32,
) -> Result<StemSourceSequenceV4> {
    if sample.row == 0
        || sample
            .values
            .iter()
            .flatten()
            .any(|v| !(-349524..=349524).contains(v))
    {
        return Err("source range".into());
    }
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: StableId::new("principal:site-lab")?,
            scope_id: StableId::new(match dataset {
                Dataset::Site864 => "scope:site864",
                Dataset::Energy374 => "scope:energy374",
                Dataset::Bikes275(_) => "scope:bikes275",
            })?,
            purpose_id: StableId::new("purpose:passive-forecast")?,
            generation: Generation::new(1)?,
            authority_epoch: 1,
            encoder_digest: encoder,
            tokenizer_digest: p.tokenizer_digest,
            preprocessor_digest: p.preprocessing_digest,
            normalizer_digest: p.normalizer_digest,
            quantization_digest: p.quantization_digest,
            source_frontier_digest: digest(&sample.row.to_be_bytes()),
            input_digest: digest(b"replaced-before-use"),
        },
        modality: p.modality,
        preprocessing_digest: p.preprocessing_digest,
        adapter_digest: p.adapter_digest,
    };
    let mut input = StemSourceSequenceV4 {
        identity,
        source_bytes: serde_json::to_vec(sample)?,
        input_width: 6,
        values_q24: sample.values.iter().flatten().copied().collect(),
        mask: vec![1; 16],
        coordinates: (0_u64..16)
            .map(|i| FeatureCoordinatesV3 {
                x: 0,
                y: 0,
                time_micros: i * 160_000,
            })
            .collect(),
        expires_at_ms: 1000,
    };
    input.identity.base.input_digest = canonical_stem_source_digest_v4(&input)?;
    Ok(input)
}

fn head(
    dataset: Dataset,
    m: &Model,
    p: &FrozenProjectionProfileV4,
    encoder: Digest32,
) -> Result<Arc<SequenceCellHeadV3>> {
    if m.theta[..24].iter().any(|x| !(-Q..=Q).contains(x))
        || !(Q / 4..=3 * Q / 4).contains(&m.theta[24])
    {
        return Err("parameter range".into());
    }
    let (query_q24, key_q24) = match dataset {
        Dataset::Bikes275(signs) => {
            if signs.iter().any(|&v| v != 1 && v != -1) {
                return Err("invalid schedule signs".into());
            }
            let values = signs.map(|v| i64::from(v) * (Q / 2));
            (values[..12].to_vec(), values[12..].to_vec())
        }
        Dataset::Site864 | Dataset::Energy374 => (
            (0..12)
                .map(|i| if i % 2 == 0 { Q / 2 } else { -Q / 2 })
                .collect(),
            (0..12)
                .map(|i| if i % 3 == 0 { -Q / 4 } else { Q / 4 })
                .collect(),
        ),
    };
    let h = SequenceCellHeadV3::new(
        SequenceHeadBindingV3 {
            cell_id: StableId::new(m.name.as_str())?,
            encoder_digest: encoder,
            tokenizer_digest: p.tokenizer_digest,
            normalizer_digest: p.normalizer_digest,
            quantization_digest: p.quantization_digest,
            preprocessing_digest: p.preprocessing_digest,
            adapter_digest: p.adapter_digest,
            modality: p.modality,
            attention: SequenceAttentionPolicyV3::Causal,
        },
        SequenceHeadParametersV3 {
            query_q24,
            key_q24,
            value_q24: m.theta[..12].to_vec(),
            local_q24: m.theta[12..24].to_vec(),
            bias_q24: m.theta[24],
        },
    )?;
    if h.parameter_count() != 49 {
        return Err("physical head size".into());
    }
    Ok(Arc::new(h))
}

fn rejected(
    stem: &mut FrozenQ24ProjectionStemV4,
    input: &StemSourceSequenceV4,
    first: &Arc<SequenceCellHeadV3>,
    other: Arc<SequenceCellHeadV3>,
) -> Result<()> {
    use StemPhysicalErrorV4 as E;
    let before = (stem.completed_forwards(), stem.completed_macs());
    let same = std::slice::from_ref(first);
    let mut wrong = input.clone();
    wrong.values_q24[0] ^= 1;
    let bad = [
        (
            stem.encode_and_read(&wrong, same, 10, PAIRS),
            E::SourceIdentityMismatch,
        ),
        (stem.encode_and_read(input, same, 1000, PAIRS), E::Expired),
        (
            stem.encode_and_read(input, &[other], 10, PAIRS),
            E::ReaderRejected,
        ),
        (
            stem.encode_and_read(
                input,
                &[Arc::clone(first), Arc::clone(first)],
                10,
                2 * PAIRS,
            ),
            E::ReaderRejected,
        ),
        (
            stem.encode_and_read(input, same, 10, PAIRS - 1),
            E::BudgetExceeded,
        ),
    ];
    for (actual, expected) in bad {
        if actual != Err(expected) {
            return Err("rejection status".into());
        }
    }
    if before != (stem.completed_forwards(), stem.completed_macs()) {
        return Err("invalid request charged a forward".into());
    }
    Ok(())
}

// Independent reconstruction of the exact vector handed to the HIA consumer.
// Inputs have even integer coordinates. The projected half-differences are exact.
fn expected_content(input: &StemSourceSequenceV4) -> Result<Digest32> {
    let mut values = Vec::with_capacity(192);
    for row in input.values_q24.chunks_exact(6) {
        if row.iter().any(|x| x % 2 != 0) {
            return Err("even sensor grid".into());
        }
        values.extend_from_slice(row);
        values.extend((0..6).map(|i| (row[i] - row[(i + 1) % 6]) / 2));
    }
    let expected = ImmutableFeatureSequenceV3::build(
        input.identity.clone(),
        input.expires_at_ms,
        16,
        12,
        Arc::from(values),
        Arc::from(input.mask.clone()),
        Arc::from(input.coordinates.clone()),
    )?;
    Ok(expected.content_digest())
}

fn main() -> Result<()> {
    let mut raw = Vec::new();
    io::stdin().take(1_048_577).read_to_end(&mut raw)?;
    if raw.len() > 1_048_576 {
        return Err("frame size".into());
    }
    let req: Request = serde_json::from_slice(&raw)?;
    if !(1..=256).contains(&req.samples.len())
        || !(1..=8).contains(&req.models.len())
        || req.samples.windows(2).any(|r| r[0].row >= r[1].row)
    {
        return Err("window bounds or order".into());
    }
    let p = profile(req.dataset);
    let mut stem = FrozenQ24ProjectionStemV4::new(p.clone())?;
    let encoder = stem.digest();
    let heads = req
        .models
        .iter()
        .map(|m| head(req.dataset, m, &p, encoder))
        .collect::<Result<Vec<_>>>()?;
    let width = if req.separate { 1 } else { heads.len() };
    let mut records = Vec::new();
    let mut forwards = 0_u64;
    let mut attempts = 0;
    for sample in &req.samples {
        let input = source(req.dataset, sample, &p, encoder)?;
        let expected = expected_content(&input)?;
        if req.trials && records.is_empty() {
            let other = head(
                req.dataset,
                &req.models[0],
                &p,
                digest(b"different-encoder"),
            )?;
            rejected(&mut stem, &input, &heads[0], other)?;
            attempts += 5;
        }
        let mut scores = Vec::new();
        let mut receipts = Vec::new();
        for group in heads.chunks(width) {
            let full = PAIRS * group.len() as u64;
            let r = stem.encode_and_read(&input, group, 10, full)?;
            forwards += 1;
            if r.encoder_digest != encoder
                || r.source_digest != input.identity.base.input_digest
                || r.feature_content_digest != expected
                || r.reader.feature_content_digest != expected
                || r.authority != AuthorityPosture::DENY_ALL
                || r.reader.authority != AuthorityPosture::DENY_ALL
                || r.encoder_forwards_this_batch != 1
                || r.encoder_macs_this_batch != MACS
                || r.cumulative_encoder_forwards != forwards
                || r.cumulative_encoder_macs != forwards * MACS
                || r.reader.attention_pairs != full
                || r.reader.cells.len() != group.len()
            {
                return Err("projection or readback".into());
            }
            for (cell, model) in r.reader.cells.iter().zip(group) {
                if cell.head_digest != model.digest()
                    || &cell.cell_id != model.cell_id()
                    || cell.attention_pairs != PAIRS
                    || !(0..=Q).contains(&cell.score_q24)
                {
                    return Err("reader result".into());
                }
                scores.push(cell.score_q24);
            }
            receipts.push(hex(r.receipt_digest));
        }
        records.push(json!({
            "row":sample.row,"scores":scores,"source":hex(input.identity.base.input_digest),
            "feature":hex(expected),"receipts":receipts,
        }));
    }
    println!(
        "{}",
        serde_json::to_string(&json!({
            "encoder":hex(encoder),"request":hex(digest(&raw)),
            "heads":heads.iter().map(|h| hex(h.digest())).collect::<Vec<_>>(),
            "forwards":stem.completed_forwards(),"macs":stem.completed_macs(),
            "rejections":attempts,"authority":"DENY_ALL","records":records,
        }))?
    );
    Ok(())
}
