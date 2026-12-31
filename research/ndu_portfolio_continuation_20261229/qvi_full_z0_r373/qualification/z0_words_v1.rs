//! Complete word-level evidence for the frozen full-Z0 qualification.
#![forbid(unsafe_code)]
use crate::hcsn_qvi::{Output, State, Step, TraceMode};
use crate::hcsn_qvi_full_z0_v1::InspectionV1;
use std::fs::{File, OpenOptions};
use std::io::Write;
use std::path::Path;

pub const GROUP_CAP: usize = 4 * 1024 * 1024;
pub const TOTAL_CAP: usize = 24 * 1024 * 1024;
pub const SUMMARY_CAP: usize = 512 * 1024;

pub fn quoted(x: &str) -> String {
    let mut out = String::from("\"");
    for c in x.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            c if (c as u32) < 32 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
fn f(words: &mut Vec<u64>, values: &[f64]) {
    words.extend(values.iter().map(|x| x.to_bits()));
}
pub fn state_words(s: &State) -> Vec<u64> {
    let mut words = Vec::with_capacity(400);
    f(&mut words, &s.boundary);
    for row in &s.active { f(&mut words, row); }
    for row in &s.age { f(&mut words, row); }
    f(&mut words, &s.escape);
    words
}
pub fn step_words(s: &Step) -> Vec<u64> {
    let mut words = state_words(&s.state);
    for row in &s.observations { f(&mut words, row); }
    f(&mut words, &s.drive);
    f(&mut words, &s.target);
    f(&mut words, &s.velocity);
    f(&mut words, &s.events);
    words
}
pub fn core_words(o: &Output) -> Vec<u64> {
    let mut words = state_words(&o.state);
    f(&mut words, &o.features);
    f(&mut words, &o.logits);
    f(&mut words, &o.event_count);
    f(&mut words, &[o.maximum_mass_error, o.minimum_probability]);
    words
}
pub fn output_words(o: &Output) -> Vec<u64> {
    let mut words = core_words(o);
    words.push(o.trace.len() as u64);
    for step in &o.trace { words.extend(step_words(step)); }
    words
}
pub fn inspection_words(i: &InspectionV1<'_>) -> Vec<u64> {
    let p = i.progress;
    let mut words = vec![
        1, p.cursor as u64, p.ticks, p.step_attempts,
        p.final_sequence_length as u64, p.remaining as u64,
        u64::from(p.all_steps_complete),
        u64::from(p.first_native_error.is_some()),
        if i.trace_mode == TraceMode::Omit { 0 } else { 1 },
        i.input_cache.len() as u64,
    ];
    f(&mut words, i.model_parameters);
    for row in i.input_cache { f(&mut words, row); }
    words.extend(state_words(i.state));
    f(&mut words, i.accumulated);
    f(&mut words, i.event_count);
    f(&mut words, &[i.maximum_mass_error, i.minimum_probability]);
    words.push(i.trace.len() as u64);
    for step in i.trace { words.extend(step_words(step)); }
    words
}
pub fn input_words(inputs: &[[f64; 5]]) -> Vec<u64> {
    inputs.iter().flat_map(|row| row.iter().map(|x| x.to_bits())).collect()
}

#[derive(Default)]
pub struct Counts {
    pub cleanup_errors: Vec<String>,
    pub secondary_errors: Vec<String>,
    pub checks: u64,
    pub word_comparisons: u64,
    pub reference_attempts: u64,
    pub reference_successes: u64,
    pub reference_successful_ticks: u64,
    pub reference_failed_partial_ticks_unknown: bool,
    pub typed_begin_attempts: u64,
    pub typed_begin_successes: u64,
    pub typed_step_attempts: u64,
    pub typed_successful_ticks: u64,
    pub typed_finish_attempts: u64,
    pub typed_finish_successes: u64,
    pub checkpoint_attempts: u64,
    pub resume_attempts: u64,
    pub rejected_begin_attempts: u64,
    pub rejected_begin_successes: u64,
    pub persisted_record_attempts: u64,
    pub persisted_records: u64,
    pub persisted_bytes: usize,
}
impl Counts {
    pub fn need(&mut self, yes: bool, label: &str) -> Result<(), String> {
        self.checks += 1;
        if yes { Ok(()) } else { Err(format!("assertion: {label}")) }
    }
    pub fn same(&mut self, a: &[u64], b: &[u64], label: &str) -> Result<(), String> {
        self.checks += 1;
        if a.len() != b.len() {
            return Err(format!("length mismatch: {label}: {} != {}", a.len(), b.len()));
        }
        for (k, (x, y)) in a.iter().zip(b).enumerate() {
            self.word_comparisons += 1;
            if x != y {
                return Err(format!("word mismatch: {label}: {k}: {x:016x} != {y:016x}"));
            }
        }
        Ok(())
    }
    pub fn json(&self) -> String {
        format!(concat!(
            "{{\"checks\":{},\"word_comparisons\":{},",
            "\"reference_attempts\":{},\"reference_successes\":{},",
            "\"reference_successful_ticks\":{},\"reference_failed_partial_ticks_unknown\":{},",
            "\"typed_begin_attempts\":{},\"typed_begin_successes\":{},",
            "\"typed_step_attempts\":{},\"typed_successful_ticks\":{},",
            "\"typed_finish_attempts\":{},\"typed_finish_successes\":{},",
            "\"checkpoint_attempts\":{},\"resume_attempts\":{},",
            "\"rejected_begin_attempts\":{},\"rejected_begin_successes\":{},",
            "\"persisted_record_attempts\":{},\"persisted_records\":{},\"persisted_bytes\":{},\"cleanup_errors\":[{}],\"secondary_errors\":[{}]}}"
        ), self.checks, self.word_comparisons, self.reference_attempts,
        self.reference_successes, self.reference_successful_ticks,
        self.reference_failed_partial_ticks_unknown, self.typed_begin_attempts,
        self.typed_begin_successes, self.typed_step_attempts, self.typed_successful_ticks,
        self.typed_finish_attempts, self.typed_finish_successes, self.checkpoint_attempts,
        self.resume_attempts, self.rejected_begin_attempts, self.rejected_begin_successes,
        self.persisted_record_attempts, self.persisted_records, self.persisted_bytes,
        self.cleanup_errors.iter().map(|e| quoted(e)).collect::<Vec<_>>().join(","),
        self.secondary_errors.iter().map(|e| quoted(e)).collect::<Vec<_>>().join(","))
    }
}

/// Each record is [tag:u64le, word_count:u64le, words:u64le...].
/// A partial failing write is retained. Only a synced full record is committed.
pub struct WordFile {
    file: File,
    bytes: usize,
}
impl WordFile {
    pub fn create(path: &Path) -> Result<Self, String> {
        let file = OpenOptions::new().write(true).create_new(true).open(path)
            .map_err(|e| format!("word file create: {e}"))?;
        Ok(Self { file, bytes: 0 })
    }
    pub fn put(&mut self, tag: u64, words: &[u64], counts: &mut Counts) -> Result<(), String> {
        let length = words.len().checked_mul(8).and_then(|n| n.checked_add(16))
            .ok_or_else(|| "record size overflow".to_string())?;
        if self.bytes.checked_add(length).is_none_or(|n| n > GROUP_CAP)
            || counts.persisted_bytes.checked_add(length).is_none_or(|n| n > TOTAL_CAP)
        { return Err("word evidence cap before write".into()); }
        counts.persisted_record_attempts += 1;
        let mut bytes = Vec::with_capacity(length);
        bytes.extend_from_slice(&tag.to_le_bytes());
        bytes.extend_from_slice(&(words.len() as u64).to_le_bytes());
        for word in words { bytes.extend_from_slice(&word.to_le_bytes()); }
        // Reserve attempted bytes before write; failed prefixes cannot borrow this space.
        self.bytes += length;
        counts.persisted_bytes += length;
        self.file.write_all(&bytes).map_err(|e| format!("word record write: {e}"))?;
        self.file.sync_all().map_err(|e| format!("word record sync: {e}"))?;
        counts.persisted_records += 1;
        Ok(())
    }
}
pub fn write_summary(path: &Path, bytes: &[u8]) -> Result<(), String> {
    if bytes.len() > SUMMARY_CAP { return Err("summary cap before write".into()); }
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)
        .map_err(|e| format!("summary create: {e}"))?;
    file.write_all(bytes).map_err(|e| format!("summary write: {e}"))?;
    file.sync_all().map_err(|e| format!("summary sync: {e}"))
}
