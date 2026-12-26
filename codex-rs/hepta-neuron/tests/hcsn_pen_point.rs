use std::error::Error;

use codex_hepta_neuron::{
    HcsnPenPhaseErrorV1, HcsnPenPhaseV1, HcsnPenPointErrorV1,
    HcsnPenPointModeV1, HcsnPenPointStageV1, HcsnPenPointWorkV1,
};
use codex_hepta_types::Digest32;

const MODEL: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1.bin");
const ROWS: &[u8] = include_bytes!("../fixtures/hcsn-pen-phase-v1-rows.bin");
const MODEL_PIN: &str = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
const ROWS_PIN: &str = "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10";
const IDS: [u16; 8] = [0, 1, 24, 512, 1313, 1790, 2048, 3497];

fn words<const N: usize>(a: &[f32; N]) -> [u32; N] {
    std::array::from_fn(|i| a[i].to_bits())
}

fn fixed_rows() -> Result<Vec<(u16, [u8; 16])>, Box<dyn Error>> {
    assert_eq!(MODEL.len(), 10664);
    assert_eq!(ROWS.len(), 500);
    assert_eq!(Digest32::of_bytes(MODEL), MODEL_PIN.parse::<Digest32>()?);
    assert_eq!(Digest32::of_bytes(ROWS), ROWS_PIN.parse::<Digest32>()?);
    assert_eq!(&ROWS[..8], b"HCPRAW01");
    assert_eq!(u32::from_le_bytes(ROWS[8..12].try_into()?), 8);
    let rows: Vec<_> = ROWS[12..].chunks_exact(61).enumerate().map(|(i, row)| {
        let id = u16::from_le_bytes([row[0], row[1]]);
        assert_eq!(id, IDS[i]);
        let points: [u8; 16] = row[2..18].try_into().expect("fixed coordinates");
        (id, points) // No reference class/label is made available to the fixed stopping rule.
    }).collect();
    assert_eq!(rows.len(), 8);
    Ok(rows)
}

fn expected_work(k: u64, hits: u16, emitted: bool) -> HcsnPenPointWorkV1 {
    let h = u64::from(hits);
    let e = if emitted { 1_u64 } else { 0 };
    HcsnPenPointWorkV1 {
        units: [2*k,1,24*k,48*k,48*k,24*k,h,h,h,480*e,24*e,24*k,24*k,k,96*k],
    }
}

fn load() -> Result<HcsnPenPhaseV1, Box<dyn Error>> {
    Ok(HcsnPenPhaseV1::load(MODEL, MODEL_PIN.parse::<Digest32>()?)?)
}

fn raw_field(field: usize) -> f32 {
    f32::from_le_bytes(MODEL[8 + 4 * field..12 + 4 * field].try_into().expect("fixed model field"))
}

/// Separately paid raw-artifact head; no new recurrent/cell forward.
fn reference_head(sum: &[u32; 24], last: &[u32; 24]) -> [u32; 10] {
    let mut features = [0_f32; 48];
    for j in 0..24 {
        features[j] = f32::from_bits(sum[j]) / 8.0;
        features[j + 24] = f32::from_bits(last[j]);
    }
    let head = 4 + 2050 + 48 + 24 + 48;
    let mut logits = [0_f32; 10];
    for k in 0..10 {
        let mut dot = 0_f32;
        for (j, h) in features.iter().enumerate() {
            dot = raw_field(head + 48 * k + j).mul_add(*h, dot);
        }
        logits[k] = raw_field(head + 480 + k) + dot;
    }
    words(&logits)
}

#[test]
fn point_full_eight_rows_preserve_words() -> Result<(), Box<dyn Error>> {
    let model = load()?;
    for (id, points) in fixed_rows()? {
        let old = model.predict(&points)?;
        let mut run = model.start_point_session_v1(&points, HcsnPenPointWorkV1::full_pass_limit())?;
        for k in 0..8 {
            run.refine()?;
            let v = run.view();
            assert_eq!(v.raw_points, points);
            assert_eq!(usize::from(v.completed_points), k + 1);
            assert_eq!(v.used.units[9], 0, "readout must not run during Refine");
            assert_eq!(v.used.units[11], 24 * (k + 1) as u64);
            assert_eq!(v.used.units[14], 96 * (k + 1) as u64);
            assert_eq!(v.used, expected_work((k + 1) as u64, v.spike_count, false));
        }
        if id == IDS[0] {
            let at_end = run.view();
            assert_eq!(run.refine(), Err(HcsnPenPointErrorV1::Horizon));
            assert_eq!(run.view(), at_end);
        }
        let result = run.emit()?;
        assert_eq!(words(&result.logits), words(&old.logits), "row {id}");
        assert_eq!((result.class(), result.spike_count), (old.class(), old.spike_count));
        let closed = run.view();
        assert_eq!(closed.completed_points, 8);
        assert_eq!(closed.used, expected_work(8, closed.spike_count, true));
        assert_eq!(closed.mode, HcsnPenPointModeV1::Emitted);
        assert_eq!(closed.used.units[9], 480);
        assert_eq!(closed.used.units[10], 24);
        assert_eq!(run.events().len(), usize::from(result.spike_count));
        assert_eq!(run.refine(), Err(HcsnPenPointErrorV1::Closed));
        assert_eq!(run.emit().err(), Some(HcsnPenPointErrorV1::Closed));
        assert_eq!(run.view(), closed);
    }
    Ok(())
}

#[test]
fn point_early_emit_retains_prefix_and_stops_work() -> Result<(), Box<dyn Error>> {
    let model = load()?;
    let points = fixed_rows()?[0].1;
    // One paid full trace is reused for four fixed prefixes.
    let full = model.predict_with_trace_v1(&points);
    assert!(full.result.is_ok());
    assert_eq!(full.trace.cells.len(), 192);
    for stop in [0_usize, 1, 4, 7] {
        let mut run = model.start_point_session_v1(&points, HcsnPenPointWorkV1::full_pass_limit())?;
        for _ in 0..stop { run.refine()?; }
        let before = run.view();
        let mut sum = [0_u32; 24];
        let mut last = [0_u32; 24];
        for j in 0..24 {
            let expected = if stop == 0 { [0_f32; 4] }
                else { full.trace.cells[(stop - 1) * 24 + j].after };
            assert_eq!(before.voltage[j], expected[0].to_bits());
            assert_eq!(before.filtered[j], expected[1].to_bits());
            sum[j] = expected[2].to_bits();
            last[j] = expected[3].to_bits();
        }
        assert_eq!(before.sum, sum);
        assert_eq!(before.last, last);
        assert_eq!(before.used.units[9], 0);
        assert_eq!(before.used, expected_work(stop as u64, before.spike_count, false));
        let expected_logits = reference_head(&sum, &last);
        let emitted = run.emit()?;
        assert_eq!(words(&emitted.logits), expected_logits);
        let closed = run.view();
        assert_eq!(usize::from(closed.completed_points), stop);
        assert_eq!(closed.used.units[11], 24 * stop as u64);
        assert_eq!(closed.used.units[13], stop as u64);
        assert_eq!(closed.used.units[9], 480);
        assert_eq!(closed.used.units[10], 24);
        assert_eq!(closed.remaining.units[9], 0);
        assert_eq!(closed.used, expected_work(stop as u64, closed.spike_count, true));
        assert_eq!(run.refine(), Err(HcsnPenPointErrorV1::Closed));
        assert_eq!(run.emit().err(), Some(HcsnPenPointErrorV1::Closed));
        assert_eq!(run.view(), closed);
    }
    Ok(())
}

#[test]
fn point_budget_rejections_and_failed_head_preserve_account() -> Result<(), Box<dyn Error>> {
    let model = load()?;
    let points = fixed_rows()?[0].1;
    assert_eq!(model.start_point_session_v1(&[0; 15],
        HcsnPenPointWorkV1::full_pass_limit()).err(),
        Some(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::InputLength)));
    assert_eq!(model.start_point_session_v1(&[101; 16],
        HcsnPenPointWorkV1::full_pass_limit()).err(),
        Some(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Coordinate)));
    assert_eq!(model.start_point_session_v1(&points,
        HcsnPenPointWorkV1::default()).err(), Some(HcsnPenPointErrorV1::OperationBudget));

    let only_emit = HcsnPenPointWorkV1 {
        units: [0,1,0,0,0,0,0,0,0,480,24,0,0,0,0],
    };
    let mut first = model.start_point_session_v1(&points, only_emit)?;
    let before = first.view();
    assert_eq!(first.refine(), Err(HcsnPenPointErrorV1::OperationBudget));
    assert_eq!(first.view(), before);
    first.emit()?;
    assert_eq!(first.view().used.units[9], 480);
    assert_eq!(first.view().used, expected_work(0, 0, true));

    let one_point = HcsnPenPointWorkV1 {
        units: [2,1,24,48,48,24,24,24,24,480,24,24,24,1,96],
    };
    let mut second = model.start_point_session_v1(&points, one_point)?;
    second.refine()?;
    let before = second.view();
    assert_eq!(second.refine(), Err(HcsnPenPointErrorV1::OperationBudget));
    assert_eq!(second.view(), before);
    let mut changed_observation = before.clone();
    changed_observation.completed_points = 7;
    changed_observation.remaining = HcsnPenPointWorkV1::full_pass_limit();
    assert_ne!(changed_observation, second.view());
    second.emit()?;
    assert_eq!(second.view().used.units[13], 1);
    assert_eq!(second.view().used.units[9], 480);
    assert_eq!(second.view().used, expected_work(1, second.view().spike_count, true));

    // Original head-only finite-weight overflow mutation, with a distinct model pin.
    let mut bytes = MODEL.to_vec();
    let head = 4 + 2050 + 48 + 24 + 48;
    for field in head..head + 48 {
        bytes[8 + 4 * field..12 + 4 * field].copy_from_slice(&f32::MAX.to_le_bytes());
    }
    let head_pin = Digest32::of_bytes(&bytes);
    assert_eq!(head_pin, "6929994db7f8053cb5a9abd579968c3646acf6edf991ae54aa4d6a079e8848e1".parse::<Digest32>()?);
    let bad = HcsnPenPhaseV1::load(&bytes, head_pin)?;
    let mut failed = bad.start_point_session_v1(&[0; 16], HcsnPenPointWorkV1::full_pass_limit())?;
    for _ in 0..8 { failed.refine()?; }
    assert_eq!(failed.emit().err(),
        Some(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic)));
    let closed = failed.view();
    assert_eq!(closed.mode, HcsnPenPointModeV1::Failed);
    assert_eq!(closed.stage, HcsnPenPointStageV1::Readout);
    assert_eq!(closed.completed_points, 8);
    assert_eq!(closed.used.units[9], 480);
    assert_eq!(closed.used.units[14], 768);
    assert_eq!(closed.used, expected_work(8, closed.spike_count, true));
    assert!(closed.attempted_logits.expect("failed decoder words")
        .iter().any(|w| ((w >> 23) & 255) == 255));
    assert_eq!(failed.refine(), Err(HcsnPenPointErrorV1::Closed));
    assert_eq!(failed.emit().err(), Some(HcsnPenPointErrorV1::Closed));
    assert_eq!(failed.view(), closed);

    // Valid normal F32 sd; normalization overflows on coordinate 100.
    // This independently exercises a partially charged first-cell failure.
    let mut projection_bytes = MODEL.to_vec();
    projection_bytes[8..12].copy_from_slice(&0.0_f32.to_le_bytes());
    projection_bytes[16..20].copy_from_slice(&f32::MIN_POSITIVE.to_le_bytes());
    let projection_pin = Digest32::of_bytes(&projection_bytes);
    assert_eq!(projection_pin, "e986f7a304a38b757172042d6a727d13170f107df199e388c32a1ef33d230c8b".parse::<Digest32>()?);
    let projection_model = HcsnPenPhaseV1::load(&projection_bytes, projection_pin)?;
    let mut partial = projection_model.start_point_session_v1(
        &[100; 16], HcsnPenPointWorkV1::full_pass_limit())?;
    assert_eq!(partial.refine(),
        Err(HcsnPenPointErrorV1::Native(HcsnPenPhaseErrorV1::Arithmetic)));
    let stopped = partial.view();
    assert_eq!(stopped.mode, HcsnPenPointModeV1::Failed);
    assert_eq!(stopped.stage, HcsnPenPointStageV1::Projection);
    assert_eq!(stopped.active_cell, Some(0));
    assert_eq!(stopped.completed_points, 0);
    assert_eq!(stopped.used.units, [2,1,1,0,0,0,0,0,0,0,0,1,0,0,0]);
    assert!(partial.events().is_empty());
    assert_eq!(partial.refine(), Err(HcsnPenPointErrorV1::Closed));
    assert_eq!(partial.emit().err(), Some(HcsnPenPointErrorV1::Closed));
    assert_eq!(partial.view(), stopped);
    Ok(())
}
