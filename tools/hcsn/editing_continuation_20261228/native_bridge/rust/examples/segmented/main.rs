//! Offline numeric example over a separately pinned set of complete V1 members.
//! Each member has its own original, bounded native frame and projection.
//! Inputs come from an already admitted local producer. No ownership decision,
//! grant, service, production cache publication or computed body is provided.
#![forbid(unsafe_code)]

use codex_hcsn_event_bridge::BridgeSource;
use codex_hcsn_event_bridge::EventStemDriver;
use codex_hcsn_event_bridge::prepared::PreparedMember;
use codex_hcsn_event_bridge::source_pins;
use codex_hcsn_event_bridge::wire::Context;
use codex_hcsn_event_bridge::wire::Frame;
use codex_hcsn_event_bridge::wire::Projection;
use codex_hcsn_event_bridge::wire::Q24;
use codex_hcsn_event_bridge::wire::Result;
use codex_hcsn_event_bridge::wire::pin;
use codex_hcsn_event_bridge::wire::q24;
use codex_hcsn_event_bridge::wire::require;
use codex_hcsn_event_bridge::wire::verified;
use codex_hepta_infer_core::shared_feature_v2::ImmutableFeatureSnapshotV2;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;
use std::io::Read;
use std::sync::Arc;
use std::time::Instant;

const STEPS: usize = 7;
const CHANNELS: usize = 4;
const Q: i128 = Q24 as i128;
const MASK: i64 = 2 * Q24 - 1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Part {
    offset: usize,
    width: usize,
    frame: String,
    projection: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Case {
    schema: String,
    width: usize,
    span: usize,
    first: Context,
    members: Vec<Part>,
    raw_le128: String,
    output_le64: String,
    target: [[u32; CHANNELS]; STEPS],
}

fn packet(input: &mut impl Read, limit: usize) -> Result<Vec<u8>> {
    let mut length = [0; 4];
    input.read_exact(&mut length).map_err(|e| e.to_string())?;
    let n = u32::from_le_bytes(length) as usize;
    require((1..=limit).contains(&n), "packet length")?;
    let mut bytes = vec![0; n];
    input.read_exact(&mut bytes).map_err(|e| e.to_string())?;
    Ok(bytes)
}

fn round_even(value: i128) -> i128 {
    let whole = value.div_euclid(Q);
    let remainder = value.rem_euclid(Q);
    whole + i128::from(remainder > Q / 2 || (remainder == Q / 2 && whole % 2 != 0))
}

// Each product fits 54 magnitude bits. At most 1024 reduced terms, each
// below 2^25, enter this sum. The nonnegative low bits also work for negatives.
fn low_bits(row: &[i64], hidden: &[i64]) -> i128 {
    let sum: i64 = row.iter().zip(hidden).map(|(&w, &x)| (w * x) & MASK).sum();
    i128::from(sum & MASK)
}

// For N = 2Qk + r, RNE(N / Q) = 2k + RNE(r / Q), including both midpoint
// parities. A rounded output by itself does not determine N.
fn lift(native: i64, bias: i64, residue: i128) -> i128 {
    (i128::from(native) - i128::from(bias) - round_even(residue)) * Q + residue
}

fn convert(words: &[u32]) -> Result<Vec<i64>> {
    words.iter().map(|bits| q24(*bits, 8.0)).collect()
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Original,
    Prepared,
    Compare,
}

#[derive(PartialEq)]
struct Observation {
    features: Vec<i64>,
    request: SharedEncoderRequestV1,
    binding: Digest32,
    snapshot: Arc<ImmutableFeatureSnapshotV2>,
}

fn native_row(
    source: BridgeSource<'_>,
    frame: &Frame,
    column: usize,
    plan: Option<(&PreparedMember<'_>, Mode)>,
) -> Result<Vec<i64>> {
    let pins = source_pins(source.context, source.projection_sha256)?;
    let stable = |name| StableId::new(name).map_err(|e| e.to_string());
    let mut frontier = b"numeric-act-columns/research-v1\0".to_vec();
    frontier.extend_from_slice(pin(&source.context.checkpoint)?.as_array());
    frontier.extend_from_slice(&(column as u64).to_be_bytes());
    let identity = SharedFeatureIdentityV2 {
        principal_id: stable("numeric-qualification-principal")?,
        purpose_id: stable("numeric-only-act-readout")?,
        scope_id: stable("offline-member-example")?,
        generation: Generation::new(source.context.generation).map_err(|e| e.to_string())?,
        authority_epoch: 1,
        encoder_digest: pins.encoder_digest,
        tokenizer_digest: pins.tokenizer_digest,
        preprocessor_digest: pins.preprocessor_digest,
        normalizer_digest: pins.normalizer_digest,
        quantization_digest: pins.quantization_digest,
        source_frontier_digest: Digest32::of_bytes(&frontier),
        input_digest: frame.input_digest(source.row)?,
    };
    let source_row = source.row;
    let original = |identity| {
        observe(EventStemDriver::new(
            source, identity, /*now_ms*/ 10, /*expires_at_ms*/ 20,
        )?)
    };
    let actual = if let Some((prepared, mode)) = plan {
        let row = prepared.driver(
            source_row,
            identity.clone(),
            /*now_ms*/ 10,
            /*expires_at_ms*/ 20,
        )?;
        let newer = observe(row)?;
        if mode == Mode::Compare {
            require(newer == original(identity)?, "original driver agreement")?;
        }
        newer
    } else {
        original(identity)?
    };
    Ok(actual.features)
}

fn observe(driver: EventStemDriver) -> Result<Observation> {
    let stable = |name| StableId::new(name).map_err(|e| e.to_string());
    let request = driver.request();
    let ids = [stable("numeric-cell:a")?, stable("numeric-cell:b")?];
    let mut owner = SharedEncoderOwnerV1::new(request.encoder_digest, request.generation, driver)
        .map_err(|e| e.to_string())?;
    let batch = owner
        .encode_for_cells(&request, &ids)
        .map_err(|e| e.to_string())?;
    let driver = owner.into_driver();
    let values = batch.feature_vector_q24();
    for id in &ids {
        let selected = batch
            .features_for_cell(id)
            .ok_or("missing shared feature")?;
        require(std::ptr::eq(values, selected), "shared cell allocation")?;
    }
    let snapshot = driver.snapshot().ok_or("missing native result")?;
    require(
        values.len() == CHANNELS
            && values == snapshot.features_q24.as_ref()
            && driver.encode_attempts == 1
            && driver.projection_attempts == 1
            && driver.cached_entries() == 1,
        "complete native projection",
    )?;
    Ok(Observation {
        features: values.to_vec(),
        request,
        binding: driver.projection_digest(),
        snapshot,
    })
}

#[derive(Default)]
struct Schedule {
    native_ns: u128,
    setup_ns: u128,
    side_ns: u128,
    member_bytes: usize,
    decoded_words: usize,
    terms: usize,
    calls: usize,
}

struct Join {
    mode: Mode,
    sum: [[i128; CHANNELS]; STEPS],
    eager: [[i128; CHANNELS]; STEPS],
    bias: [i64; CHANNELS],
    inputs: Option<Vec<u32>>,
    schedule: Schedule,
}

impl Join {
    fn member(&mut self, input: &mut impl Read, part: &Part, context: &Context) -> Result<()> {
        let raw = packet(input, 1_048_576)?;
        let weights = packet(input, 8_388_608)?;
        self.schedule.member_bytes += raw.len() + weights.len();
        if self.mode != Mode::Original {
            return self.prepared(part, context, &raw, &weights);
        }
        let side = Instant::now();
        let frame = Frame::decode(&raw, &part.frame, context)?;
        let spec = Projection::decode(&weights, &part.projection, &frame)?;
        require(spec.outputs == CHANNELS, "ACT output width")?;
        if let Some(shared) = &self.inputs {
            require(&frame.inputs == shared, "identical causal inputs")?;
        } else {
            self.inputs = Some(frame.inputs.clone());
        }
        let bias = convert(&spec.bias)?;
        if part.offset == 0 {
            self.bias.copy_from_slice(&bias);
        } else {
            require(spec.bias == [0; CHANNELS], "bias is assigned once")?;
        }
        let bank = convert(&spec.weights)?;
        self.schedule.decoded_words += spec.weights.len() + spec.bias.len();
        self.schedule.side_ns += side.elapsed().as_nanos();
        for (row, vector) in frame.hidden.chunks_exact(part.width).enumerate() {
            let source = BridgeSource {
                frame_bytes: &raw,
                frame_sha256: &part.frame,
                context,
                projection_bytes: &weights,
                projection_sha256: &part.projection,
                row,
            };
            let t = Instant::now();
            let native = native_row(source, &frame, part.offset, None)?;
            self.schedule.native_ns += t.elapsed().as_nanos();
            self.schedule.calls += 1;
            let t = Instant::now();
            let hidden = convert(vector)?;
            self.schedule.decoded_words += hidden.len();
            for (j, axis) in bank.chunks_exact(part.width).enumerate() {
                let n = lift(native[j], bias[j], low_bits(axis, &hidden));
                self.sum[row][j] += n;
                self.eager[row][j] += i128::from(native[j]);
                self.schedule.terms += part.width;
            }
            self.schedule.side_ns += t.elapsed().as_nanos();
        }
        Ok(())
    }

    fn prepared(
        &mut self,
        part: &Part,
        context: &Context,
        raw: &[u8],
        weights: &[u8],
    ) -> Result<()> {
        let t = Instant::now();
        let prepared =
            PreparedMember::decode(raw, &part.frame, context, weights, &part.projection)?;
        let frame = prepared.frame();
        let bias = prepared.bias_q24();
        require(bias.len() == CHANNELS, "ACT output width")?;
        if let Some(shared) = &self.inputs {
            require(&frame.inputs == shared, "identical causal inputs")?;
        } else {
            self.inputs = Some(frame.inputs.clone());
        }
        if part.offset == 0 {
            self.bias.copy_from_slice(bias);
        } else {
            require(
                prepared.bias_words() == [0; CHANNELS],
                "bias is assigned once",
            )?;
        }
        self.schedule.setup_ns += t.elapsed().as_nanos();
        for row in 0..frame.context.steps {
            let source = BridgeSource {
                frame_bytes: raw,
                frame_sha256: &part.frame,
                context,
                projection_bytes: weights,
                projection_sha256: &part.projection,
                row,
            };
            let t = Instant::now();
            let native = native_row(source, frame, part.offset, Some((&prepared, self.mode)))?;
            self.schedule.native_ns += t.elapsed().as_nanos();
            self.schedule.calls += 1;
            let t = Instant::now();
            let hidden = prepared.hidden_q24(row)?;
            for (j, axis) in prepared.weights_q24().chunks_exact(part.width).enumerate() {
                let n = lift(native[j], bias[j], low_bits(axis, hidden));
                self.sum[row][j] += n;
                self.eager[row][j] += i128::from(native[j]);
                self.schedule.terms += part.width;
            }
            self.schedule.side_ns += t.elapsed().as_nanos();
        }
        Ok(())
    }

    fn finish(self, case: &Case, plan_size: usize) -> Result<serde_json::Value> {
        let t = Instant::now();
        let mut raw = Vec::new();
        let mut late = Vec::new();
        let mut naive = Vec::new();
        let mut changes = 0;
        let mut max_f32 = 0.0_f64;
        for (row, values) in self.sum.iter().enumerate() {
            for (j, &n) in values.iter().enumerate() {
                let y = round_even(n) + i128::from(self.bias[j]);
                require((-8 * Q..=8 * Q).contains(&y), "ACT result bound")?;
                let target = f64::from(f32::from_bits(case.target[row][j]));
                let error = (target - y as f64 / Q24 as f64).abs();
                require(error <= 0.0002, "whole ACT FP32 comparison")?;
                max_f32 = max_f32.max(error);
                let alternative = self.eager[row][j];
                changes += usize::from(y != alternative);
                raw.extend_from_slice(&n.to_le_bytes());
                late.extend_from_slice(&(y as i64).to_le_bytes());
                naive.extend_from_slice(&(alternative as i64).to_le_bytes());
            }
        }
        require(
            Digest32::of_bytes(&raw) == pin(&case.raw_le128)?
                && Digest32::of_bytes(&late) == pin(&case.output_le64)?,
            "independent complete-row reference",
        )?;
        let s = self.schedule;
        let final_ns = t.elapsed().as_nanos();
        let mut report = json!({
            "width":case.width, "span":case.span, "members":case.members.len(),
            "calls":s.calls, "cell_views":2*s.calls, "maximum_f32_error":max_f32, "checked_outputs":STEPS*CHANNELS,
            "raw_le128":case.raw_le128, "output_le64":case.output_le64,
            "naive_le64":Digest32::of_bytes(&naive).to_string(), "naive_differences":changes,
            "member_bytes":s.member_bytes, "plan_bytes":plan_size,
            "additional_verified_bytes":if self.mode==Mode::Original {s.member_bytes} else {0},
            "side_converted_words":s.decoded_words, "side_dot_terms":s.terms,
            "native_ns":s.native_ns, "side_ns":s.side_ns, "finish_ns":final_ns
        });
        if self.mode != Mode::Original {
            let checks = if self.mode == Mode::Compare {
                s.calls
            } else {
                0
            };
            report["setup_ns"] = json!(s.setup_ns);
            report["compared_calls"] = json!(checks);
            report["calls"] = json!(s.calls + checks);
            report["cell_views"] = json!(2 * (s.calls + checks));
        }
        Ok(report)
    }
}

fn read_case(input: &mut impl Read, expected: &str, mode: Mode) -> Result<serde_json::Value> {
    let plan = packet(input, 16_384)?;
    let case: Case = verified(&plan, expected, 16_384)?;
    require(
        case.schema == "research.native-act-members.v1"
            && matches!(case.width, 1024 | 2048 | 2560)
            && matches!(case.span, 512 | 1024)
            && case.first.steps == STEPS
            && case.first.width == case.span
            && case.members.len() == case.width.div_ceil(case.span),
        "declared numeric example geometry",
    )?;
    let mut output = Join {
        mode,
        sum: [[0; CHANNELS]; STEPS],
        eager: [[0; CHANNELS]; STEPS],
        bias: [0; CHANNELS],
        inputs: None,
        schedule: Schedule::default(),
    };
    let mut offset = 0;
    for part in &case.members {
        require(
            part.offset == offset && part.width == case.span.min(case.width - offset),
            "complete ordered columns",
        )?;
        let context = Context {
            width: part.width,
            ..case.first.clone()
        };
        output.member(input, part, &context)?;
        offset += part.width;
    }
    let mut last = [0];
    require(
        offset == case.width && input.read(&mut last).map_err(|e| e.to_string())? == 0,
        "complete stream",
    )?;
    output.finish(&case, plan.len())
}

fn main() -> Result<()> {
    let expected = std::env::args().nth(1).ok_or("expected plan SHA-256")?;
    let mode = match std::env::args().nth(2).as_deref() {
        None => Mode::Original,
        Some("--prepared") => Mode::Prepared,
        Some("--compare") => Mode::Compare,
        Some(_) => return Err("expected --prepared or --compare".into()),
    };
    let report = read_case(&mut std::io::stdin().lock(), &expected, mode)?;
    println!("{report}");
    Ok(())
}

#[cfg(test)]
#[path = "segmented_tests.rs"]
mod tests;
