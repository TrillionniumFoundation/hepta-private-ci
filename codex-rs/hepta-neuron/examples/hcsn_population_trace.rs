//! Replay only the predeclared original NumPy rate frames; emit actual native bits.
use std::collections::BTreeMap;
use std::error::Error;
use std::fs::{File, OpenOptions};
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::time::Instant;

use codex_hepta_neuron::{
    HCSN_POPULATION_STEP_PROFILE_V1, HcsnPopulationRatesV1, HcsnPopulationStateV1,
    step_hcsn_population_v1,
};
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    seed: u32,
    episode: usize,
    tick: usize,
    cell: usize,
    drive: u32,
    before: [u32; 28],
    up: [u32; 26],
    down: [u32; 26],
    solved: [u32; 26],
    after: [u32; 28],
}

fn bits<const N: usize>(values: &[f32; N]) -> [u32; N] {
    values.map(f32::to_bits)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        return Err("expected input.jsonl output.jsonl".into());
    }
    let input = File::open(&args[1])?;
    if input.metadata()?.len() > 16 * 1024 * 1024 {
        return Err("input byte cap".into());
    }
    let output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&args[2])?;
    let mut writer = BufWriter::new(output);
    let mut states = BTreeMap::new();
    let mut rows = 0;
    let mut mismatches = 0;
    let mut kernel_nanos = 0_u128;
    let started = Instant::now();
    for line in BufReader::new(input).lines() {
        let line = line?;
        if line.len() > 16 * 1024 || rows >= 3840 {
            return Err("frame cap".into());
        }
        let frame: Frame = serde_json::from_str(&line)?;
        if ![65201, 65203, 65209].contains(&frame.seed)
            || frame.episode >= 4
            || frame.cell >= 8
            || frame.tick >= 40
        {
            return Err("frozen workload scope".into());
        }
        let key = (frame.seed, frame.episode, frame.cell);
        let (tick, state) = states
            .entry(key)
            .or_insert((0, HcsnPopulationStateV1::reset()));
        if *tick != frame.tick {
            return Err("frame order".into());
        }
        let before = bits(state.values());
        let rates = HcsnPopulationRatesV1::new(
            frame.up.map(f32::from_bits),
            frame.down.map(f32::from_bits),
        )?;
        let kernel_started = Instant::now();
        let result = step_hcsn_population_v1(state, &rates)?;
        kernel_nanos += kernel_started.elapsed().as_nanos();
        let same = before == frame.before
            && bits(&result.trace.solved) == frame.solved
            && bits(result.state.values()) == frame.after;
        mismatches += usize::from(!same);
        let t = &result.trace;
        let record = json!({
            "profile":HCSN_POPULATION_STEP_PROFILE_V1,
            "seed":frame.seed,"episode":frame.episode,"tick":frame.tick,"cell":frame.cell,
            "drive":frame.drive,"before":before,"up":frame.up,"down":frame.down,
            "dt":t.dt.to_bits(),"diagonal":bits(&t.diagonal),"lower":bits(&t.lower),
            "upper":bits(&t.upper),"factors":bits(&t.factors),
            "eliminated_diagonal":bits(&t.eliminated_diagonal),
            "eliminated_rhs":bits(&t.eliminated_rhs),"solved":bits(&t.solved),
            "reset_products":bits(&t.reset_products),"event_rate":t.event_rate.to_bits(),
            "after":bits(result.state.values()),"original_source_bits_equal":same,
            "authority_granted":result.authority.grants_any()
        });
        serde_json::to_writer(&mut writer, &record)?;
        writer.write_all(b"\n")?;
        *state = result.state;
        *tick += 1;
        rows += 1;
    }
    writer.flush()?;
    if rows != 3840 || states.len() != 96 || states.values().any(|(tick, _)| *tick != 40) {
        return Err("incomplete fixed workload".into());
    }
    println!(
        "{}",
        json!({"profile":HCSN_POPULATION_STEP_PROFILE_V1,"cell_steps":rows,
        "native_chains":states.len(),"original_source_bit_mismatches":mismatches,
        "kernel_wall_nanos":kernel_nanos.to_string(),
        "workload_including_trace_wall_nanos":started.elapsed().as_nanos().to_string(),
        "trace_struct_bytes":std::mem::size_of::<codex_hepta_neuron::HcsnPopulationTraceV1>(),
        "new_model_forward":false,"nonlinear_nu_certified":false})
    );
    if mismatches != 0 {
        return Err("original source bit mismatch".into());
    }
    Ok(())
}
