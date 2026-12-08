//! Executable, one-arm-per-process same-Q24-input mechanism resource probe.
//!
//! This is NOT a real trained model, authenticated deployment, inference worker,
//! production scheduler, NDU decision or source of longitudinal utility evidence.
//! Reports explicitly mark the fixture weights and input as UNVERIFIED. Host
//! CPU/RSS/p99 numbers are not comparable across different physical machines.

use std::env;
use std::fs;
use std::time::Instant;

use codex_hepta_neuron::ActivationPopulationV2;
use codex_hepta_neuron::DiagonalSsmCheckpointV1;
use codex_hepta_neuron::DiagonalSsmConfigV1;
use codex_hepta_neuron::GatedSparseCheckpointV3;
use codex_hepta_neuron::GatedSparseConfigV3;
use codex_hepta_neuron::InhibitoryEdge;
use codex_hepta_neuron::PopulationSparseCheckpointV2;
use codex_hepta_neuron::PopulationSparseConfigV2;
use codex_hepta_neuron::PopulationSparseTickV2;
use codex_hepta_neuron::SparseCheckpoint;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_neuron::TemporalGateV3;
use codex_hepta_neuron::TemporalProjectionEdgeV2;
use codex_hepta_neuron::diagonal_ssm_tick_v1;
use codex_hepta_neuron::gated_sparse_tick_v3;
use codex_hepta_neuron::population_sparse_tick_v2;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde::Deserialize;
use serde_json::json;

const Q: i64 = 1 << 24;
const H: i64 = 8 * Q;
const MAX_EVENTS: usize = 1_024;
const ALLOWED_CELLS: &[usize] = &[64, 256, 1_024, 4_096];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct MechanismTraceV1 {
    schema: String,
    width: usize,
    events: Vec<TraceEvent>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct TraceEvent {
    sequence: u64,
    monotonic_micros: u64,
    drive_q24: Vec<i64>,
    prediction_q24: Vec<i64>,
}

struct Configs {
    v1: SparseConfig,
    v2: PopulationSparseConfigV2,
    v3: GatedSparseConfigV3,
    ssm: DiagonalSsmConfigV1,
}

enum ActiveState {
    V1(Vec<Option<SparseCheckpoint>>),
    V2(Vec<Option<PopulationSparseCheckpointV2>>),
    V3(Vec<Option<GatedSparseCheckpointV3>>),
    Ssm(Vec<Option<DiagonalSsmCheckpointV1>>),
}

impl ActiveState {
    fn new(arm: &str, cells: usize) -> Result<Self, String> {
        match arm {
            "v1" => Ok(Self::V1(vec![None; cells])),
            "v2" => Ok(Self::V2(vec![None; cells])),
            "v3" => Ok(Self::V3(vec![None; cells])),
            "ssm" => Ok(Self::Ssm(vec![None; cells])),
            _ => Err("arm must be v1, v2, v3 or ssm".to_owned()),
        }
    }

    fn apply(
        &mut self,
        cell: usize,
        input: &PopulationSparseTickV2,
        configs: &Configs,
    ) -> Result<Digest32, String> {
        match self {
            Self::V1(states) => {
                let tick = SparseTick {
                    scope_digest: input.scope_digest,
                    objective_digest: input.objective_digest,
                    ndu_digest: input.ndu_digest,
                    body_digest: input.body_digest,
                    input_digest: input.input_digest,
                    sequence: input.sequence,
                    monotonic_micros: input.monotonic_micros,
                    drive_q24: input.temporal_drive_q24.clone(),
                    prediction_q24: input.prediction_q24.clone(),
                };
                let (next, receipt) = sparse_tick(&configs.v1, &tick, states[cell].as_ref())
                    .map_err(|error| format!("V1 tick rejected: {error:?}"))?;
                states[cell] = Some(next);
                Ok(receipt.checkpoint_after)
            }
            Self::V2(states) => {
                let (next, receipt) =
                    population_sparse_tick_v2(&configs.v2, input, states[cell].as_ref())
                        .map_err(|error| format!("V2 tick rejected: {error:?}"))?;
                states[cell] = Some(next);
                Ok(receipt.checkpoint_after)
            }
            Self::V3(states) => {
                let (next, receipt) =
                    gated_sparse_tick_v3(&configs.v3, input, states[cell].as_ref())
                        .map_err(|error| format!("V3 tick rejected: {error:?}"))?;
                states[cell] = Some(next);
                Ok(receipt.checkpoint_after)
            }
            Self::Ssm(states) => {
                let (next, receipt) =
                    diagonal_ssm_tick_v1(&configs.ssm, input, states[cell].as_ref())
                        .map_err(|error| format!("SSM tick rejected: {error:?}"))?;
                states[cell] = Some(next);
                Ok(receipt.checkpoint_after)
            }
        }
    }
}

fn make_configs(width: usize) -> Result<Configs, String> {
    let model_digest = Digest32::of_bytes(b"fixture-untrained-mechanism-model");
    let normalization_digest = Digest32::of_bytes(b"fixture-q24-normalization");
    let generation = Generation::new(/*value*/ 1).map_err(|error| format!("{error:?}"))?;
    let global_top_k = (width / 10).max(/*other*/ 1);
    let v1 = SparseConfig {
        model_digest,
        normalization_digest,
        generation,
        width,
        top_k: global_top_k,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q / 2,
        inhibition: Vec::<InhibitoryEdge>::new(),
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 2,
        threshold_rate_q24: Q / 16,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let split = width / 2;
    let first_k = global_top_k.div_ceil(/*rhs*/ 2);
    let second_k = (global_top_k / 2).max(/*other*/ 1);
    let v2 = PopulationSparseConfigV2 {
        model_digest,
        normalization_digest,
        generation,
        temporal_width: width,
        activation_width: width,
        global_top_k,
        temporal_decay_q24: Q / 2,
        projection: (0..width)
            .map(|index| TemporalProjectionEdgeV2 {
                source_temporal: index,
                target_activation: index,
                weight_q24: Q,
            })
            .collect(),
        inhibition_gain_q24: Q / 2,
        inhibition: Vec::new(),
        populations: vec![
            ActivationPopulationV2 {
                start: 0,
                len: split,
                top_k: first_k,
            },
            ActivationPopulationV2 {
                start: split,
                len: width - split,
                top_k: second_k,
            },
        ],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 2,
        threshold_rate_q24: Q / 16,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let v3 = GatedSparseConfigV3 {
        base: v2.clone(),
        gates: vec![
            TemporalGateV3 {
                bias_q24: Q / 2,
                input_gain_q24: Q / 4,
                change_gain_q24: Q / 8,
            };
            width
        ],
    };
    let ssm = DiagonalSsmConfigV1 {
        base: v2.clone(),
        decay_per_step_q24: vec![Q / 2; width],
        input_gain_q24: vec![Q / 2; width],
        time_quantum_micros: 100,
    };
    v1.digest()
        .map_err(|error| format!("V1 config: {error:?}"))?;
    v2.digest()
        .map_err(|error| format!("V2 config: {error:?}"))?;
    v3.digest()
        .map_err(|error| format!("V3 config: {error:?}"))?;
    ssm.digest()
        .map_err(|error| format!("SSM config: {error:?}"))?;
    Ok(Configs { v1, v2, v3, ssm })
}

fn parse_trace(bytes: &[u8]) -> Result<MechanismTraceV1, String> {
    let trace: MechanismTraceV1 =
        serde_json::from_slice(bytes).map_err(|error| format!("invalid trace JSON: {error}"))?;
    if trace.schema != "hepta.neuron.mechanism-probe-trace.q24.v1"
        || !(5..=256).contains(&trace.width)
        || trace.events.is_empty()
        || trace.events.len() > MAX_EVENTS
    {
        return Err("invalid trace schema, width or bounded event count".to_owned());
    }
    let mut previous_micros = 0;
    for (index, row) in trace.events.iter().enumerate() {
        if row.sequence != (index + 1) as u64
            || row.monotonic_micros <= previous_micros
            || row.drive_q24.len() != trace.width
            || row.prediction_q24.len() != trace.width
            || row
                .drive_q24
                .iter()
                .chain(&row.prediction_q24)
                .any(|value| !(-H..=H).contains(value))
        {
            return Err(format!(
                "invalid sequence, clock, Q24 bounds or dimensions at event {index}"
            ));
        }
        previous_micros = row.monotonic_micros;
    }
    Ok(trace)
}

fn request_for(row: &TraceEvent, cell: usize) -> PopulationSparseTickV2 {
    let mut event_bytes = Vec::with_capacity(16 + (row.drive_q24.len() * 16));
    event_bytes.extend_from_slice(&row.sequence.to_be_bytes());
    event_bytes.extend_from_slice(&row.monotonic_micros.to_be_bytes());
    for value in row.drive_q24.iter().chain(&row.prediction_q24) {
        event_bytes.extend_from_slice(&value.to_be_bytes());
    }
    PopulationSparseTickV2 {
        scope_digest: Digest32::of_parts(&[
            b"hepta.neuron.probe-cell-scope.v1",
            &(cell as u64).to_be_bytes(),
        ]),
        objective_digest: Digest32::of_bytes(b"probe-objective"),
        ndu_digest: Digest32::of_bytes(b"unverified-ndu-probe"),
        body_digest: Digest32::of_bytes(b"probe-body"),
        input_digest: Digest32::of_bytes(&event_bytes),
        sequence: row.sequence,
        monotonic_micros: row.monotonic_micros,
        temporal_drive_q24: row.drive_q24.clone(),
        prediction_q24: row.prediction_q24.clone(),
    }
}

fn percentile(sorted: &[u64], pct: usize) -> u64 {
    let index = ((sorted.len() * pct).div_ceil(/*rhs*/ 100)).saturating_sub(/*rhs*/ 1);
    sorted[index]
}

fn process_peak_rss_bytes() -> Option<u64> {
    let status = fs::read_to_string("/proc/self/status").ok()?;
    status.lines().find_map(|line| {
        let value = line.strip_prefix("VmHWM:")?;
        value
            .split_whitespace()
            .next()?
            .parse::<u64>()
            .ok()?
            .checked_mul(/*rhs*/ 1_024)
    })
}

fn run() -> Result<(), String> {
    let mut arm = None;
    let mut cells = None;
    let mut trace_path = None;
    let mut args = env::args().skip(/*n*/ 1);
    while let Some(flag) = args.next() {
        let value = args
            .next()
            .ok_or_else(|| format!("missing value for {flag}"))?;
        match flag.as_str() {
            "--arm" => arm = Some(value),
            "--cells" => {
                cells = Some(
                    value
                        .parse::<usize>()
                        .map_err(|_| "cells must be an integer".to_owned())?,
                )
            }
            "--trace" => trace_path = Some(value),
            _ => return Err(format!("unrecognized parameter {flag}")),
        }
    }
    let arm = arm.ok_or("required --arm")?;
    let cells = cells.ok_or("required --cells")?;
    let trace_path = trace_path.ok_or("required --trace")?;
    if !ALLOWED_CELLS.contains(&cells) {
        return Err("Cell count must be 64, 256, 1024 or 4096".to_owned());
    }
    let bytes = fs::read(trace_path).map_err(|error| format!("trace file: {error}"))?;
    let trace_digest = Digest32::of_bytes(&bytes);
    let trace = parse_trace(&bytes)?;
    let configs = make_configs(trace.width)?;
    let mut states = ActiveState::new(&arm, cells)?;
    let mut frontiers = vec![Digest32::ZERO; cells];
    let mut samples = Vec::with_capacity(cells * trace.events.len());

    let whole_start = Instant::now();
    for row in &trace.events {
        for (cell, frontier) in frontiers.iter_mut().enumerate() {
            let input = request_for(row, cell);
            let started = Instant::now();
            let digest = states.apply(cell, &input, &configs)?;
            let nanos = u64::try_from(started.elapsed().as_nanos()).unwrap_or(u64::MAX);
            samples.push(nanos);
            *frontier = digest;
        }
    }
    let wall_ns = u64::try_from(whole_start.elapsed().as_nanos()).unwrap_or(u64::MAX);
    samples.sort_unstable();
    let mut bound = b"hepta.neuron.mechanism-probe-frontiers.v1".to_vec();
    for digest in &frontiers {
        bound.extend_from_slice(digest.as_array());
    }
    let total_ticks = samples.len() as u64;
    let report = json!({
        "schema": "hepta.neuron.mechanism-resource-probe.v1",
        "evidence_kind": "UNVERIFIED_KERNEL_ONLY_NOT_TARGET_HOST_ACCEPTANCE",
        "production_qualification": false,
        "ndu_eligible": false,
        "trained_model": false,
        "state_persistence_measured": false,
        "microbatch_and_gpu_measured": false,
        "artifact_provenance_verified": false,
        "arm": arm,
        "cells": cells,
        "width": trace.width,
        "trace_sha256": trace_digest.to_string(),
        "logical_tick_count": total_ticks,
        "process_wall_micros": wall_ns / 1_000,
        "p50_tick_nanos": percentile(&samples, 50),
        "p95_tick_nanos": percentile(&samples, 95),
        "p99_tick_nanos": percentile(&samples, 99),
        "p50_tick_micros": (percentile(&samples, 50) as f64) / 1000.0,
        "p95_tick_micros": (percentile(&samples, 95) as f64) / 1000.0,
        "p99_tick_micros": (percentile(&samples, 99) as f64) / 1000.0,
        "process_peak_rss_bytes": process_peak_rss_bytes(),
        "mechanism_tick_throughput_per_second_milli": total_ticks
            .saturating_mul(1_000_000_000_000)
            .checked_div(wall_ns.max(1)).unwrap_or(0),
        "frontier_digest": Digest32::of_bytes(&bound).to_string(),
        "warning": "one arm per process; fixed synthetic untrained parameters; source trace is not independently authenticated"
    });
    println!("{report}");
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("BLOCKED_MECHANISM_PROBE: {error}");
        std::process::exit(/*code*/ 2);
    }
}

#[cfg(test)]
#[path = "neuron_shadow_mechanism_probe/probe_tests.rs"]
mod tests;
