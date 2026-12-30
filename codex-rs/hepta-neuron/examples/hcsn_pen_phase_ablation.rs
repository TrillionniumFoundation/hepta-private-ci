//! Fixed-checkpoint PenDigits ablation; no training or model adoption.

use std::error::Error;
use std::fs;
use std::fs::OpenOptions;
use std::io::BufWriter;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_types::Digest32;
use serde_json::json;

#[path = "hcsn_pen_phase_ablation/model.rs"]
mod model;

#[path = "hcsn_pen_phase_ablation/trace_parts.rs"]
mod trace_parts;

const EXPECTED_ROWS: usize = 3498;
const VARIANT_NAMES: [&str; 3] = ["original", "same_events_without_bump", "reset_free_base"];

struct Row {
    points: [u8; 16],
    label: usize,
}

fn rows_from_csv(bytes: &[u8], expected: usize) -> Result<Vec<Row>, Box<dyn Error>> {
    let text = std::str::from_utf8(bytes)?;
    let mut rows = Vec::new();
    for line in text.lines() {
        let fields: Vec<u8> = line
            .split(',')
            .map(|value| value.trim().parse())
            .collect::<Result<_, _>>()?;
        if fields.len() != 17 || fields[..16].iter().any(|&x| x > 100) || fields[16] > 9 {
            return Err("invalid original UCI row".into());
        }
        rows.push(Row {
            points: fields[..16].try_into()?,
            label: usize::from(fields[16]),
        });
    }
    if rows.len() != expected {
        return Err("unexpected original UCI row count".into());
    }
    Ok(rows)
}

fn read_pinned(path: &Path, pin: Digest32) -> Result<Vec<u8>, Box<dyn Error>> {
    let file = fs::File::open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > 2_000_000 || pin.is_zero() {
        return Err("invalid bounded input".into());
    }
    let mut bytes = Vec::new();
    file.take(2_000_001).read_to_end(&mut bytes)?;
    if bytes.len() > 2_000_000 || Digest32::of_bytes(&bytes) != pin {
        return Err("input identity mismatch".into());
    }
    Ok(bytes)
}

fn class(logits: &[f32; 10]) -> usize {
    let mut best = 0;
    for i in 1..10 {
        if logits[i] > logits[best] {
            best = i;
        }
    }
    best
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 5 {
        return Err("expected MODEL MODEL_SHA256 TEST_CSV TEST_SHA256 OUTPUT_DIRECTORY".into());
    }
    let model_pin: Digest32 = args[1].to_str().ok_or("model pin is not UTF-8")?.parse()?;
    let data_pin: Digest32 = args[3].to_str().ok_or("data pin is not UTF-8")?.parse()?;
    let model_bytes = read_pinned(Path::new(&args[0]), model_pin)?;
    let data_bytes = read_pinned(Path::new(&args[2]), data_pin)?;
    let rows = rows_from_csv(&data_bytes, EXPECTED_ROWS)?;
    let original = HcsnPenPhaseV1::load(&model_bytes, model_pin)?;
    let ablation = model::AblationModel::load(&model_bytes, model_pin)?;
    let output_dir = Path::new(&args[4]);
    fs::create_dir(output_dir)?;
    let mut predictions = BufWriter::new(
        OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(output_dir.join("PREDICTIONS.bin"))?,
    );
    let mut traces = trace_parts::TracePartsWriter::new(output_dir, rows.len())?;
    predictions.write_all(b"HCPABL01")?;
    predictions.write_all(&(EXPECTED_ROWS as u32).to_le_bytes())?;
    let mut correct = [0_usize; 3];
    let mut confusion = [[[0_usize; 10]; 10]; 3];
    let mut paired_correctness = [[[0_usize; 2]; 2]; 2];
    let mut changed_classes = [0_usize; 2];
    let mut changed_reduced_class = 0;
    let mut maximum_logit_delta = [0.0_f32; 2];
    let mut maximum_reduced_logit_delta = 0.0_f32;
    let mut maximum_reduction_state_delta = 0.0_f32;
    let mut maximum_bump = 0.0_f32;
    let mut phase_clamps = 0;
    let mut spike_total = 0_u64;
    let mut reference_seconds = 0.0_f64;
    let mut instrumented_seconds = 0.0_f64;
    let start = Instant::now();
    for (index, row) in rows.iter().enumerate() {
        let begin = Instant::now();
        let reference = original.predict(&row.points)?;
        reference_seconds += begin.elapsed().as_secs_f64();
        let begin = Instant::now();
        let observed = ablation.predict(&row.points)?;
        instrumented_seconds += begin.elapsed().as_secs_f64();
        if reference.spike_count != observed.spike_count
            || reference.logits.map(f32::to_bits) != observed.logits.map(f32::to_bits)
        {
            return Err(format!("production parity failed at original row {index}").into());
        }
        let logits = [
            observed.logits,
            observed.base_logits[0],
            observed.base_logits[1],
        ];
        let classes = [
            usize::from(observed.class()),
            class(&logits[1]),
            class(&logits[2]),
        ];
        for variant in 0..3 {
            correct[variant] += usize::from(classes[variant] == row.label);
            confusion[variant][row.label][classes[variant]] += 1;
        }
        for contrast in 0..2 {
            let variant = contrast + 1;
            paired_correctness[contrast][usize::from(classes[0] == row.label)]
                [usize::from(classes[variant] == row.label)] += 1;
            changed_classes[contrast] += usize::from(classes[0] != classes[variant]);
            for k in 0..10 {
                maximum_logit_delta[contrast] =
                    maximum_logit_delta[contrast].max((logits[0][k] - logits[variant][k]).abs());
            }
        }
        changed_reduced_class += usize::from(classes[1] != classes[2]);
        for k in 0..10 {
            maximum_reduced_logit_delta =
                maximum_reduced_logit_delta.max((logits[1][k] - logits[2][k]).abs());
        }
        phase_clamps += observed.phase_clamps;
        spike_total += u64::from(observed.spike_count);
        predictions.write_all(&(index as u32).to_le_bytes())?;
        predictions.write_all(&[
            row.label as u8,
            classes[0] as u8,
            classes[1] as u8,
            classes[2] as u8,
        ])?;
        predictions.write_all(&observed.spike_count.to_le_bytes())?;
        for value in logits
            .iter()
            .flatten()
            .chain(observed.features.iter().flatten())
        {
            predictions.write_all(&value.to_le_bytes())?;
        }
        for entry in &observed.trace {
            maximum_reduction_state_delta =
                maximum_reduction_state_delta.max((entry[3] - entry[4]).abs());
            maximum_bump = maximum_bump.max(entry[5]);
        }
        traces.write_row(index, &observed.trace)?;
    }
    predictions.flush()?;
    predictions.get_ref().sync_all()?;
    let trace_parts = traces.finish()?;
    let elapsed = start.elapsed().as_secs_f64();
    let summary = json!({
        "schema": "hepta.hcsn-pen-phase.fixed-checkpoint-ablation.v1",
        "model_sha256": model_pin.to_string(), "test_csv_sha256": data_pin.to_string(),
        "rows": rows.len(), "variants": VARIANT_NAMES, "correct": correct,
        "trace_parts": trace_parts,
        "trace_format": {
            "magic": "HCPABT01", "header_bytes": 12,
            "header_row_count": "little-endian u32 rows in this part",
            "max_rows_per_part": trace_parts::ROWS_PER_PART,
            "row_record_bytes": trace_parts::ROW_BYTES,
            "row_index": "little-endian u32 original global index",
            "entries_per_row": trace_parts::ENTRIES_PER_ROW,
            "values_per_entry": trace_parts::VALUES_PER_ENTRY,
            "value_encoding": "original f32 little-endian bits",
            "entry_order": "step-major then cell-major",
            "fields": ["drive", "voltage", "filtered", "raw_base", "reduced_base", "bump", "original_output"]
        },
        "confusion_truth_then_prediction": confusion,
        "paired_correctness_original_then_ablation": paired_correctness,
        "class_disagreements_from_original": changed_classes,
        "class_disagreements_between_bases": changed_reduced_class,
        "maximum_logit_delta_from_original": maximum_logit_delta,
        "maximum_logit_delta_between_bases": maximum_reduced_logit_delta,
        "maximum_raw_base_reduction_delta": maximum_reduction_state_delta,
        "maximum_phase_bump": maximum_bump, "phase_clamps": phase_clamps,
        "original_spikes": spike_total, "production_reference_bitwise_parity_rows": rows.len(),
        "reference_seconds": reference_seconds, "instrumented_seconds": instrumented_seconds,
        "loop_and_output_seconds": elapsed, "nested_timings_not_additive": true,
        "training_updates": 0, "native_hia_calls": 0,
        "test_previously_seen_by_project": true,
        "claim": "Fixed-checkpoint descriptive ablation on a previously evaluated public benchmark; no retraining, future-data generalization, speedup or RSI claim."
    });
    let mut report = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("RESULT.json"))?;
    serde_json::to_writer_pretty(&mut report, &summary)?;
    report.write_all(b"\n")?;
    report.sync_all()?;
    println!("{}", serde_json::to_string(&summary)?);
    Ok(())
}

#[cfg(test)]
#[path = "hcsn_pen_phase_ablation/ablation_tests.rs"]
mod tests;
