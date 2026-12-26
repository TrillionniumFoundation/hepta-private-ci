use std::error::Error;

use codex_hepta_neuron::HcsnPenPhaseErrorV1;
use codex_hepta_neuron::HcsnPenPhaseV1;
use codex_hepta_neuron::HcsnPenTraceRunV1;
use codex_hepta_neuron::HcsnPenTraceStageV1;
use codex_hepta_types::Digest32;

const MODEL: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
const ROWS: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1-rows.bin");
const MODEL_PIN: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
const ROWS_PIN: &str = "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10";
const IDS: [u16; 8] = [0, 1, 24, 512, 1313, 1790, 2048, 3497];

fn words<const N: usize>(a: &[f32; N]) -> [u32; N] {
    std::array::from_fn(|i| a[i].to_bits())
}

fn emit_trace(id: u16, model_pin: &str, run: &HcsnPenTraceRunV1) {
    let t = &run.trace;
    let cells: Vec<_> = t.cells.iter().map(|c| serde_json::json!({
        "point": c.point, "cell": c.cell,
        "before": words(&c.before), "after": words(&c.after),
        "drive": c.drive.to_bits(), "free": c.free.to_bits(),
        "remainder": c.remainder.map(f32::to_bits),
        "phase": c.phase.to_bits(), "shape": c.shape.to_bits()
    })).collect();
    let result = match &run.result {
        Ok(p) => serde_json::json!({
            "ok": true, "class": p.class(), "spike_count": p.spike_count,
            "logits": words(&p.logits)
        }),
        Err(e) => serde_json::json!({"ok": false, "error": format!("{e:?}")}),
    };
    println!("{}", serde_json::json!({
        "schema": "hepta.pen-native-trace.v1",
        "row_id": id, "model_sha256": model_pin, "rows_sha256": ROWS_PIN,
        "model_duration_word": 0.2_f32.to_bits(), "result": result,
        "raw_points": t.raw_points,
        "normalized": t.normalized.iter().map(words).collect::<Vec<_>>(),
        "decay": t.decay.map(f32::to_bits), "cells": cells,
        "features": t.features.as_ref().map(|a| words(a).to_vec()),
        "attempted_logits": t.attempted_logits.as_ref().map(words),
        "stage": format!("{:?}", t.stage), "active_cell": t.active_cell,
        "work": {
            "normalized_coordinates": t.work.normalized_coordinates,
            "cells_started": t.work.cells_started, "cells_completed": t.work.cells_completed,
            "decay_f64_exp": t.work.decay_f64_exp,
            "projection_fma": t.work.projection_fma, "table_fma": t.work.table_fma,
            "readout_fma": t.work.readout_fma, "sigmoid_exp": t.work.sigmoid_exp,
            "shape_exp": t.work.shape_exp, "hit_ln": t.work.hit_ln,
            "hit_exp": t.work.hit_exp, "hit_expm1": t.work.hit_expm1
        },
        "physical_price": null, "physical_wall_duration": null
    }));
}

fn full_path_invariants(run: &HcsnPenTraceRunV1, points: &[u8]) {
    let t = &run.trace;
    assert_eq!(t.raw_points.as_ref().map(|x| &x[..]), Some(points));
    assert_eq!(t.normalized.len(), 8);
    assert_eq!(t.cells.len(), 192);
    let mut previous = [[0_u32; 4]; 24];
    let mut hits = 0;
    for (i, c) in t.cells.iter().enumerate() {
        assert_eq!((usize::from(c.point), usize::from(c.cell)), (i / 24, i % 24));
        assert_eq!(words(&c.before), previous[i % 24], "cell state chain {i}");
        assert_eq!(c.remainder.is_some(), c.free >= 0.5, "native branch {i}");
        if c.remainder.is_some() { hits += 1; }
        else { assert_eq!(c.after[0].to_bits(), c.free.to_bits()); }
        // One validation addition per cell; no exp/log or model re-forward.
        assert_eq!(c.after[2].to_bits(), (c.before[2] + c.after[3]).to_bits());
        previous[i % 24] = words(&c.after);
    }
    let features = t.features.as_ref().expect("head boundary was reached");
    for j in 0..24 {
        // 24 validation divisions, distinct from the original forward.
        let sum = f32::from_bits(previous[j][2]);
        assert_eq!(features[j].to_bits(), (sum / 8.0).to_bits());
        assert_eq!(features[j + 24].to_bits(), previous[j][3]);
    }
    let w = &t.work;
    assert_eq!(w.normalized_coordinates, 16);
    assert_eq!((w.cells_started, w.cells_completed), (192, 192));
    assert_eq!(w.decay_f64_exp, 1);
    assert_eq!((w.projection_fma, w.table_fma, w.readout_fma), (192, 384, 480));
    assert_eq!((w.sigmoid_exp, w.shape_exp), (384, 192));
    assert_eq!((w.hit_ln, w.hit_exp, w.hit_expm1), (hits, hits, hits));
    if let Ok(p) = &run.result {
        assert_eq!(t.stage, HcsnPenTraceStageV1::Complete);
        assert_eq!(p.spike_count, hits);
        assert_eq!(t.attempted_logits.as_ref().map(words), Some(words(&p.logits)));
    }
}

#[test]
fn real_eight_rows_preserve_native_words_and_complete_state() -> Result<(), Box<dyn Error>> {
    assert_eq!(MODEL.len(), 10664);
    assert_eq!(ROWS.len(), 500);
    assert_eq!(Digest32::of_bytes(MODEL), MODEL_PIN.parse::<Digest32>()?);
    assert_eq!(Digest32::of_bytes(ROWS), ROWS_PIN.parse::<Digest32>()?);
    assert_eq!(&ROWS[..8], b"HCPRAW01");
    assert_eq!(u32::from_le_bytes(ROWS[8..12].try_into()?), 8);
    let model = HcsnPenPhaseV1::load(MODEL, MODEL_PIN.parse::<Digest32>()?)?;
    let mut seen = 0;
    for (r, row) in ROWS[12..].chunks_exact(61).enumerate() {
        let id = u16::from_le_bytes([row[0], row[1]]);
        assert_eq!(id, IDS[r]);
        let points = &row[2..18];
        let original = model.predict(points)?;
        let run = model.predict_with_trace_v1(points);
        emit_trace(id, MODEL_PIN, &run);
        let traced = run.result.as_ref().map_err(|e| *e)?;
        assert_eq!(words(&traced.logits), words(&original.logits), "row {id}");
        assert_eq!((traced.class(), traced.spike_count), (original.class(), original.spike_count));
        full_path_invariants(&run, points);
        seen += 1;
    }
    assert_eq!(seen, 8);
    Ok(())
}

#[test]
fn invalid_input_preserves_original_error_and_zero_model_work() -> Result<(), Box<dyn Error>> {
    let model = HcsnPenPhaseV1::load(MODEL, MODEL_PIN.parse::<Digest32>()?)?;
    for (points, expected) in [
        (&[0_u8; 15][..], HcsnPenPhaseErrorV1::InputLength),
        (&[][..], HcsnPenPhaseErrorV1::InputLength),
        (&[101_u8; 16][..], HcsnPenPhaseErrorV1::Coordinate),
    ] {
        assert_eq!(model.predict(points).err(), Some(expected));
        let run = model.predict_with_trace_v1(points);
        assert_eq!(run.trace.work, Default::default());
        assert!(run.trace.cells.is_empty());
        assert!(run.trace.raw_points.is_none());
        assert_eq!(run.trace.stage, HcsnPenTraceStageV1::Input);
        assert_eq!(run.result.err(), Some(expected));
    }
    Ok(())
}

#[test]
fn failed_decoder_keeps_completed_cells_and_attempted_logits() -> Result<(), Box<dyn Error>> {
    // Existing negative model mutation, separately identified; not trained-model evidence.
    let mut bytes = MODEL.to_vec();
    let head = 4 + 2050 + 48 + 24 + 48;
    for field in head..head + 48 {
        bytes[8 + 4 * field..12 + 4 * field].copy_from_slice(&f32::MAX.to_le_bytes());
    }
    let pin = Digest32::of_bytes(&bytes);
    let pin_text = pin.to_string();
    let model = HcsnPenPhaseV1::load(&bytes, pin)?;
    let points = [0_u8; 16];
    assert_eq!(model.predict(&points).err(), Some(HcsnPenPhaseErrorV1::Arithmetic));
    let run = model.predict_with_trace_v1(&points);
    emit_trace(u16::MAX, &pin_text, &run);
    assert_eq!(run.result.as_ref().err(), Some(&HcsnPenPhaseErrorV1::Arithmetic));
    assert_eq!(run.trace.stage, HcsnPenTraceStageV1::Readout);
    assert_eq!(run.trace.active_cell, None);
    assert!(run.trace.attempted_logits.as_ref().expect("failed decoder words").iter().any(|x| !x.is_finite()));
    full_path_invariants(&run, &points);
    Ok(())
}
