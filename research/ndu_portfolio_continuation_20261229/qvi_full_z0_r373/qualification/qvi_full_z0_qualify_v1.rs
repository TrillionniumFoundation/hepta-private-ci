//! SOURCE_ONLY fixed qualification; no model update, NDU, or gradients.
#![forbid(unsafe_code)]
#[path = "../parent/hcsn_qvi.rs"] mod hcsn_qvi;
#[path = "../source/hcsn_qvi_full_z0_v1.rs"] mod hcsn_qvi_full_z0_v1;
#[path = "z0_words_v1.rs"] mod words;
use hcsn_qvi::{Error, Model, Output, TraceMode, MAX_SEQUENCE_STEPS};
use hcsn_qvi_full_z0_v1::{FullZ0V1, Z0ErrorV1};
use std::fs;
use std::io::{Read, Write};
use std::path::Path;
use words::{Counts, WordFile, core_words, input_words, inspection_words, output_words};

const IDS: [&str; 6] = [
    "dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b",
    "teacher_input_0", "teacher_input_1",
];
const TICKS: [usize; 6] = [80, 80, 80, 80, 16, 16];

fn fixed_read(path: &str, size: usize) -> Result<Vec<u8>, String> {
    let file = fs::File::open(path).map_err(|e| format!("input open: {e}"))?;
    if !file.metadata().map_err(|e| format!("input metadata: {e}"))?.is_file() {
        return Err("input is not regular".into());
    }
    let mut data = Vec::with_capacity(size + 1);
    file.take((size + 1) as u64).read_to_end(&mut data)
        .map_err(|e| format!("input read: {e}"))?;
    if data.len() != size { return Err("fixed input byte length".into()); }
    Ok(data)
}
fn parse_inputs(raw: &[u8]) -> Result<Vec<Vec<[f64; 5]>>, String> {
    if raw.len() != 14112 || &raw[..8] != b"HEADIN01" {
        return Err("fixed input shape/magic".into());
    }
    for (j, ticks) in TICKS.iter().enumerate() {
        let n = u32::from_be_bytes(raw[8 + 4*j..12 + 4*j].try_into()
            .map_err(|_| "input ticks")?);
        if n as usize != *ticks { return Err("fixed tick order".into()); }
    }
    let mut pos = 32;
    let mut cases = Vec::new();
    for ticks in TICKS {
        let mut rows = Vec::new();
        for _ in 0..ticks {
            let mut row = [0.0; 5];
            for value in &mut row {
                let word = u64::from_le_bytes(raw[pos..pos+8].try_into()
                    .map_err(|_| "input word")?);
                pos += 8;
                *value = f64::from_bits(word);
                if !value.is_finite() { return Err("nonfinite frozen input".into()); }
            }
            rows.push(row);
        }
        cases.push(rows);
    }
    if pos != raw.len() { return Err("trailing frozen input".into()); }
    Ok(cases)
}
fn begin(
    model: &Model, inputs: &[[f64; 5]], mode: TraceMode, c: &mut Counts,
) -> Result<FullZ0V1, String> {
    c.typed_begin_attempts += 1;
    let state = FullZ0V1::begin(model, inputs, mode).map_err(|e| format!("{e:?}"))?;
    c.typed_begin_successes += 1;
    Ok(state)
}
fn advance(s: &mut FullZ0V1, n: usize, c: &mut Counts) -> Result<(), String> {
    let before = s.progress();
    let result = s.advance_exact(n);
    let after = s.progress();
    c.typed_step_attempts += after.step_attempts - before.step_attempts;
    c.typed_successful_ticks += after.ticks - before.ticks;
    result.map(|_| ()).map_err(|e| format!("{e:?}"))
}
fn advance_with_prefix(
    s: &mut FullZ0V1, n: usize, c: &mut Counts, file: &mut WordFile, tag: u64,
) -> Result<(), String> {
    match advance(s, n, c) {
        Ok(()) => Ok(()),
        Err(primary) => {
            if let Err(cleanup) = file.put(tag, &inspection_words(&s.inspect()), c) {
                c.cleanup_errors.push(format!("failed-step-prefix: {cleanup}"));
            }
            Err(primary)
        }
    }
}
fn finish(s: FullZ0V1, c: &mut Counts) -> Result<Output, String> {
    c.typed_finish_attempts += 1;
    let out = s.finish().map_err(|e| format!("{e:?}"))?;
    c.typed_finish_successes += 1;
    Ok(out)
}
fn restore(
    s: &FullZ0V1, file: &mut WordFile, c: &mut Counts, tag: u64,
) -> Result<FullZ0V1, String> {
    let before = inspection_words(&s.inspect());
    file.put(tag, &before, c)?;
    c.checkpoint_attempts += 1;
    let saved = s.checkpoint().map_err(|e| format!("{e:?}"))?;
    c.resume_attempts += 1;
    let restored = FullZ0V1::resume(saved).map_err(|e| format!("{e:?}"))?;
    let after = inspection_words(&restored.inspect());
    file.put(tag + 1, &after, c)?;
    c.same(&before, &after, "full checkpoint/resume")?;
    Ok(restored)
}
fn completed_guards(
    s: &mut FullZ0V1, file: &mut WordFile, c: &mut Counts, tag: u64,
) -> Result<(), String> {
    let before = inspection_words(&s.inspect());
    c.need(s.advance_one() == Ok(false), "complete advance_one is no-op")?;
    c.need(s.advance_exact(1) == Err(Z0ErrorV1::AdvanceExceedsRemaining),
        "complete overrun rejected")?;
    c.need(s.advance_exact(0).is_ok(), "complete zero advance")?;
    let after = inspection_words(&s.inspect());
    file.put(tag, &after, c)?;
    c.same(&before, &after, "complete guards leave exact state")?;
    Ok(())
}
fn group(
    model: &Model, inputs: &[[f64; 5]], mode: TraceMode,
    output: &Path, group_index: usize, c: &mut Counts,
) -> Result<Vec<u64>, String> {
    let n = inputs.len();
    let mut file = WordFile::create(&output.join(format!("GROUP_{group_index:02}.words")))?;
    c.reference_attempts += 1;
    let reference = match model.forward(inputs, mode) {
        Ok(out) => {
            c.reference_successes += 1;
            c.reference_successful_ticks += n as u64;
            out
        }
        Err(error) => {
            c.reference_failed_partial_ticks_unknown = true;
            return Err(format!("original forward: {error:?}"));
        }
    };
    let reference_words = output_words(&reference);
    file.put(1, &reference_words, c)?;
    c.need(core_words(&reference).len() == 428, "full output core shape")?;
    c.need(reference.trace.len() == if mode == TraceMode::Retain { n } else { 0 },
        "reference trace shape")?;

    let expected_cache = input_words(inputs);
    let mut caller_inputs = inputs.to_vec();
    let caller_model = model.clone();
    let mut whole = begin(&caller_model, &caller_inputs, mode, c)?;
    drop(caller_model);
    // These are caller-owned copies, never the frozen input bytes.
    for row in &mut caller_inputs { row.fill(f64::NAN); }
    c.same(&input_words(whole.inspect().input_cache), &expected_cache,
        "whole uses owned cache after caller poison")?;
    drop(caller_inputs);
    file.put(10, &inspection_words(&whole.inspect()), c)?;
    advance_with_prefix(&mut whole, n, c, &mut file, 900)?;
    file.put(11, &inspection_words(&whole.inspect()), c)?;
    completed_guards(&mut whole, &mut file, c, 12)?;
    let whole_output = finish(whole, c)?;
    let whole_words = output_words(&whole_output);
    file.put(13, &whole_words, c)?;
    c.same(&reference_words, &whole_words, "reference versus whole typed output")?;

    let mut caller_inputs = inputs.to_vec();
    let caller_model = model.clone();
    let mut split = begin(&caller_model, &caller_inputs, mode, c)?;
    drop(caller_model);
    for row in &mut caller_inputs { row.fill(f64::NAN); }
    drop(caller_inputs);
    c.same(&input_words(split.inspect().input_cache), &expected_cache,
        "split uses owned cache after caller poison")?;
    let before = inspection_words(&split.inspect());
    c.need(split.advance_exact(n + 1) == Err(Z0ErrorV1::AdvanceExceedsRemaining),
        "initial overrun rejected before work")?;
    c.need(split.advance_exact(0).is_ok(), "initial zero advance")?;
    c.same(&before, &inspection_words(&split.inspect()), "initial guards leave state")?;
    c.checkpoint_attempts += 1;
    let early_checkpoint = split.checkpoint().map_err(|e| format!("{e:?}"))?;
    c.resume_attempts += 1;
    let early = FullZ0V1::resume(early_checkpoint).map_err(|e| format!("{e:?}"))?;
    c.need(matches!(early.finish(), Err(Z0ErrorV1::Incomplete)),
        "premature finish rejects without readout")?;
    c.same(&before, &inspection_words(&split.inspect()), "early copy leaves source state")?;

    let mut cuts = vec![0, 1, 7, 8, 9, n / 2, n - 1, n];
    cuts.sort_unstable();
    cuts.dedup();
    let mut previous = 0;
    for (j, cut) in cuts.iter().copied().enumerate() {
        advance_with_prefix(&mut split, cut - previous, c, &mut file, 901 + j as u64)?;
        c.need(split.progress().cursor == cut && split.progress().ticks == cut as u64
            && split.progress().step_attempts == cut as u64
            && split.progress().final_sequence_length == n,
            "split cursor/ticks/final length")?;
        split = restore(&split, &mut file, c, 100 + 2 * j as u64)?;
        previous = cut;
    }
    completed_guards(&mut split, &mut file, c, 200)?;
    let split_output = finish(split, c)?;
    let split_words = output_words(&split_output);
    file.put(201, &split_words, c)?;
    c.same(&reference_words, &split_words, "reference versus resumed full output")?;
    c.same(&whole_words, &split_words, "whole versus resumed full output")?;
    Ok(core_words(&reference))
}
fn invalid_inputs(model: &Model, inputs: &[[f64; 5]], c: &mut Counts) -> Result<(), String> {
    let mut cases = vec![Vec::new(), vec![[0.0; 5]; MAX_SEQUENCE_STEPS + 1]];
    let mut first = inputs.to_vec(); first[0][0] = f64::NAN; cases.push(first);
    let mut middle = inputs.to_vec(); let k = middle.len() / 2;
    middle[k][4] = f64::INFINITY; cases.push(middle);
    let mut last = inputs.to_vec(); let k = last.len() - 1;
    last[k][2] = f64::NEG_INFINITY; cases.push(last);
    for invalid in &cases {
        c.rejected_begin_attempts += 1;
        c.need(matches!(FullZ0V1::begin(model, invalid, TraceMode::Omit),
            Err(Z0ErrorV1::Native(Error::InvalidInput))), "invalid begin")?;
        c.rejected_begin_successes += 1;
    }
    Ok(())
}
fn qualify(
    model_path: &str, input_path: &str, output: &Path, c: &mut Counts, rows: &mut Vec<String>,
) -> Result<(), String> {
    let raw_model = fixed_read(model_path, 1526)?;
    let model = Model::decode(&raw_model).map_err(|e| format!("model decode: {e:?}"))?;
    c.need(model.encode() == raw_model, "original model roundtrip bytes")?;
    let cases = parse_inputs(&fixed_read(input_path, 14112)?)?;
    invalid_inputs(&model, &cases[0], c)?;
    let mut omit_core = Vec::new();
    let mut failed = false;
    let mut first_group_error: Option<String> = None;
    for (mode_index, mode) in [TraceMode::Omit, TraceMode::Retain].into_iter().enumerate() {
        for j in 0..6 {
            let index = 6 * mode_index + j;
            match group(&model, &cases[j], mode, output, index, c) {
                Ok(core) => {
                    if mode_index == 0 { omit_core.push(Some(core)); }
                    else if let Some(old) = &omit_core[j] {
                        if let Err(error) = c.same(old, &core, "omit versus retain core") {
                            failed = true;
                            if first_group_error.is_none() { first_group_error = Some(error.clone()); }
                            rows.push(format!("{{\"index\":{index},\"case_id\":{},\"mode\":{mode_index},\"passed\":false,\"error\":{}}}",
                                words::quoted(IDS[j]), words::quoted(&error)));
                            continue;
                        }
                    } else {
                        failed = true;
                        if first_group_error.is_none() { first_group_error = Some("missing earlier omit output".into()); }
                        rows.push(format!("{{\"index\":{index},\"case_id\":{},\"mode\":{mode_index},\"passed\":false,\"error\":\"missing earlier omit output\"}}",
                            words::quoted(IDS[j])));
                        continue;
                    }
                    rows.push(format!("{{\"index\":{index},\"case_id\":{},\"mode\":{mode_index},\"ticks\":{},\"passed\":true}}",
                        words::quoted(IDS[j]), TICKS[j]));
                }
                Err(error) => {
                    failed = true;
                    if first_group_error.is_none() { first_group_error = Some(error.clone()); }
                    if mode_index == 0 { omit_core.push(None); }
                    rows.push(format!("{{\"index\":{index},\"case_id\":{},\"mode\":{mode_index},\"passed\":false,\"error\":{}}}",
                        words::quoted(IDS[j]), words::quoted(&error)));
                }
            }
        }
    }
    let counts_result = c.need(c.reference_attempts == 12 && c.reference_successes == 12
        && c.reference_successful_ticks == 704 && !c.reference_failed_partial_ticks_unknown
        && c.typed_begin_attempts == 24 && c.typed_begin_successes == 24
        && c.typed_step_attempts == 1408 && c.typed_successful_ticks == 1408
        && c.typed_finish_attempts == 24 && c.typed_finish_successes == 24
        && c.checkpoint_attempts == 104 && c.resume_attempts == 104
        && c.rejected_begin_attempts == 5 && c.rejected_begin_successes == 5,
        "exact complete scientific menu");
    let groups_result = c.need(!failed && rows.len() == 12 && c.checks == 437
        && c.word_comparisons == 1_389_776 && c.persisted_records == 268
        && c.persisted_bytes == 16_577_568 && c.cleanup_errors.is_empty(),
        "all twelve groups and exact complete evidence menu");
    for result in [counts_result, groups_result] {
        if let Err(error) = result {
            if first_group_error.is_none() { first_group_error = Some(error); }
            else { c.secondary_errors.push(error); }
        }
    }
    match first_group_error { Some(error) => Err(error), None => Ok(()) }
}
fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        eprintln!("usage: qvi_full_z0_qualify MODEL INPUTS NEW_OUTPUT_DIRECTORY");
        std::process::exit(2);
    }
    let output = Path::new(&args[3]);
    if let Err(error) = fs::create_dir(output) {
        eprintln!("exclusive output create: {error}");
        std::process::exit(2);
    }
    let mut counts = Counts::default();
    let mut rows = Vec::new();
    let mut primary = qualify(&args[1], &args[2], output, &mut counts, &mut rows).err();
    let result = format!(
        "{{\"schema\":\"hepta.hcsn.qvi.full-z0.qualification.v1\",\"complete\":{},\"all_passed\":{},\"primary\":{},\"counts\":{},\"groups\":[{}]}}\n",
        primary.is_none(), primary.is_none(), primary.as_ref().map_or("null".into(), |e| words::quoted(e)),
        counts.json(), rows.join(","));
    let result_written = match words::write_summary(&output.join("RESULT.json"), result.as_bytes()) {
        Ok(()) => true,
        Err(error) => {
            counts.cleanup_errors.push(format!("RESULT: {error}"));
            if primary.is_none() { primary = Some(error); }
            false
        }
    };
    let disk_final = format!(
        "{{\"schema\":\"hepta.hcsn.qvi.full-z0.final.v1\",\"accepted\":{},\"result_written\":{},\"primary\":{},\"cleanup\":[{}]}}\n",
        primary.is_none(), result_written, primary.as_ref().map_or("null".into(), |e| words::quoted(e)),
        counts.cleanup_errors.iter().map(|e| words::quoted(e)).collect::<Vec<_>>().join(","));
    let final_written = match words::write_summary(&output.join("FINAL.json"), disk_final.as_bytes()) {
        Ok(()) => true,
        Err(error) => {
            counts.cleanup_errors.push(format!("FINAL: {error}"));
            if primary.is_none() { primary = Some(error); }
            false
        }
    };
    // This later stream receipt includes RESULT/FINAL write outcomes.
    // Its own successful capture/EOF/exit must still be checked by the outer owner.
    let stream_final = format!(
        "{{\"schema\":\"hepta.hcsn.qvi.full-z0.stream-final.v1\",\"accepted\":{},\"result_written\":{},\"final_written\":{},\"primary\":{},\"cleanup\":[{}]}}\n",
        primary.is_none(), result_written, final_written,
        primary.as_ref().map_or("null".into(), |e| words::quoted(e)),
        counts.cleanup_errors.iter().map(|e| words::quoted(e)).collect::<Vec<_>>().join(","));
    if let Err(error) = std::io::stdout().lock().write_all(stream_final.as_bytes()) {
        eprintln!("stdout failure: {error}");
        if primary.is_none() { primary = Some(error.to_string()); }
    }
    if primary.is_some() { std::process::exit(1); }
}
