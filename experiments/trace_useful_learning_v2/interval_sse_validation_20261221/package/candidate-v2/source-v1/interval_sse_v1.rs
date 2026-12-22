//! Conservative direct-row SSE enclosures for the already frozen sixteen P15 faces.
//! No fitting, model execution, new target, mask selection, or authority construction.
//! Qualification requires the separate exact endpoint checker and frozen input pins.
#![deny(unsafe_op_in_unsafe_fn)]
#[cfg(not(all(target_arch = "x86_64", target_os = "linux", target_endian = "little")))]
compile_error!("this bounded floating-point profile is x86_64 little-endian Linux only");

use std::arch::asm;
use std::env;
use std::fs::{self, OpenOptions};
use std::hint::black_box;
use std::io::{Read, Write};
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Path, PathBuf};
use std::time::Instant;

const ROWS: usize = 2560;
const COLS: usize = 23;
const CELLS: [usize; 4] = [4, 5, 6, 7];
const O_NOFOLLOW: i32 = 0x20000;
const FILE_LIMIT: usize = 4 * 1024 * 1024;
type Res<T> = Result<T, String>;

#[derive(Clone, Default)]
struct Counts {
    input_row_values: u64,
    input_coefficients: u64,
    cells_started: u64,
    cells_completed: u64,
    faces_started: u64,
    faces_completed: u64,
    residual_rows_completed: u64,
    point_products: u64,
    square_products: u64,
    endpoint_adds: u64,
    endpoint_subtracts: u64,
    next_down_calls: u64,
    next_up_calls: u64,
    zero_crossing_rows: u64,
    fp_environment_reads: u64,
    fp_probe_operations: u64,
    output_bound_values: u64,
}
impl Counts {
    fn json(&self) -> String {
        format!(concat!(
            "{{\"input_row_values\":{},\"input_coefficients\":{},",
            "\"cells_started\":{},\"cells_completed\":{},",
            "\"faces_started\":{},\"faces_completed\":{},",
            "\"residual_rows_completed\":{},\"point_products\":{},",
            "\"square_products\":{},\"endpoint_adds\":{},",
            "\"endpoint_subtracts\":{},\"next_down_calls\":{},",
            "\"next_up_calls\":{},\"zero_crossing_rows\":{},",
            "\"fp_environment_reads\":{},\"fp_probe_operations\":{},",
            "\"output_bound_values\":{}}}"),
            self.input_row_values, self.input_coefficients,
            self.cells_started, self.cells_completed, self.faces_started,
            self.faces_completed, self.residual_rows_completed,
            self.point_products, self.square_products, self.endpoint_adds,
            self.endpoint_subtracts, self.next_down_calls, self.next_up_calls,
            self.zero_crossing_rows, self.fp_environment_reads,
            self.fp_probe_operations, self.output_bound_values)
    }
}

#[derive(Clone, Copy)]
struct FloatEnvironment { mxcsr: u32, x87_control: u16 }
impl FloatEnvironment {
    fn read(c: &mut Counts) -> Self {
        let mut mxcsr = 0_u32;
        let mut x87_control = 0_u16;
        // Read only. Neither instruction changes rounding, FTZ/DAZ, or masks.
        // The named memory outputs prevent LLVM from treating this as pure arithmetic.
        unsafe {
            asm!("stmxcsr [{p}]", p = in(reg) &mut mxcsr,
                 options(nostack, preserves_flags));
            asm!("fnstcw [{p}]", p = in(reg) &mut x87_control,
                 options(nostack, preserves_flags));
        }
        c.fp_environment_reads += 1;
        Self { mxcsr, x87_control }
    }
    fn validate(self) -> Res<()> {
        // Bits 0..5 are sticky exception status and may change during arithmetic.
        // Require round-to-nearest-even, gradual underflow, and masked exceptions.
        if self.mxcsr & 0xffc0 != 0x1f80 {
            return Err(format!("unsupported MXCSR controls: {:08x}", self.mxcsr));
        }
        // Scalar Rust f64 on this frozen target uses SSE2, not x87 precision control.
        // Nonetheless reject a non-nearest x87 rounding mode or unmasked exception.
        if self.x87_control & 0x0c3f != 0x003f {
            return Err(format!("unsupported x87 controls: {:04x}", self.x87_control));
        }
        Ok(())
    }
    fn same_controls(self, other: Self) -> bool {
        self.mxcsr & 0xffc0 == other.mxcsr & 0xffc0
            && self.x87_control == other.x87_control
    }
    fn json(self) -> String {
        format!("{{\"mxcsr_hex\":\"{:08x}\",\"x87_control_hex\":\"{:04x}\"}}",
                self.mxcsr, self.x87_control)
    }
}

fn actual_behavior_probes(c: &mut Counts) -> Res<()> {
    // Fixed sanity probes supplement, rather than prove, the machine assumptions.
    let tiny = black_box(f64::from_bits(1));
    let unit = black_box(1.0_f64);
    let keep_subnormal = tiny * unit;
    c.fp_probe_operations += 1;
    if keep_subnormal.to_bits() != 1 { return Err("DAZ/FTZ subnormal operand probe".into()); }
    let half_min_normal = black_box(f64::MIN_POSITIVE) * black_box(0.5_f64);
    c.fp_probe_operations += 1;
    if half_min_normal.to_bits() != 0x0008_0000_0000_0000 {
        return Err("gradual underflow result probe".into());
    }
    let half_ulp = black_box(f64::from_bits(0x3ca0_0000_0000_0000)); // 2^-53
    let even = black_box(1.0_f64) + half_ulp;
    c.fp_probe_operations += 1;
    if even.to_bits() != 1.0_f64.to_bits() { return Err("nearest-even lower tie probe".into()); }
    let odd = black_box(f64::from_bits(1.0_f64.to_bits() + 1)) + half_ulp;
    c.fp_probe_operations += 1;
    if odd.to_bits() != 1.0_f64.to_bits() + 2 { return Err("nearest-even upper tie probe".into()); }
    Ok(())
}

fn finite(x: f64, what: &str) -> Res<f64> {
    if x.is_finite() { Ok(x) } else { Err(format!("nonfinite {what}")) }
}
fn down(x: f64, c: &mut Counts) -> Res<f64> {
    let x = finite(x, "rounded result before next_down")?;
    c.next_down_calls += 1;
    let y = if x == 0.0 { f64::from_bits(0x8000_0000_0000_0001) }
        else if x > 0.0 { f64::from_bits(x.to_bits() - 1) }
        else { f64::from_bits(x.to_bits() + 1) };
    finite(y, "outward lower endpoint")
}
fn up(x: f64, c: &mut Counts) -> Res<f64> {
    let x = finite(x, "rounded result before next_up")?;
    c.next_up_calls += 1;
    let y = if x == 0.0 { f64::from_bits(1) }
        else if x > 0.0 { f64::from_bits(x.to_bits() + 1) }
        else { f64::from_bits(x.to_bits() - 1) };
    finite(y, "outward upper endpoint")
}

#[derive(Clone, Copy)]
struct Interval { lo: f64, hi: f64 }
impl Interval {
    fn valid(self) -> Res<Self> {
        finite(self.lo, "interval lower")?;
        finite(self.hi, "interval upper")?;
        if self.lo > self.hi { return Err("reversed interval".into()); }
        Ok(self)
    }
    fn product(a: f64, b: f64, c: &mut Counts) -> Res<Self> {
        c.point_products += 1;
        let p = a * b;
        // Both rounded-product bits are observed by next_down/next_up before any sum.
        // Do not replace these operations with mul_add or fast-math expressions.
        Self { lo: down(p, c)?, hi: up(p, c)? }.valid()
    }
    fn add(self, rhs: Self, c: &mut Counts) -> Res<Self> {
        c.endpoint_adds += 1;
        let lo = down(self.lo + rhs.lo, c)?;
        c.endpoint_adds += 1;
        let hi = up(self.hi + rhs.hi, c)?;
        Self { lo, hi }.valid()
    }
    fn subtract_point(self, y: f64, c: &mut Counts) -> Res<Self> {
        c.endpoint_subtracts += 1;
        let lo = down(self.lo - y, c)?;
        c.endpoint_subtracts += 1;
        let hi = up(self.hi - y, c)?;
        Self { lo, hi }.valid()
    }
    fn square(self, c: &mut Counts) -> Res<Self> {
        let minimum_absolute = if self.lo >= 0.0 { self.lo }
            else if self.hi <= 0.0 { -self.hi }
            else { c.zero_crossing_rows += 1; 0.0 };
        let maximum_absolute = self.lo.abs().max(self.hi.abs());
        // Always perform both products, including exact zero, for fixed row coverage.
        c.square_products += 1;
        let lo = down(minimum_absolute * minimum_absolute, c)?.max(0.0);
        c.square_products += 1;
        let hi = up(maximum_absolute * maximum_absolute, c)?;
        Self { lo, hi }.valid()
    }
    fn nonnegative_sum(self, rhs: Self, c: &mut Counts) -> Res<Self> {
        let sum = self.add(rhs, c)?;
        Self { lo: sum.lo.max(0.0), hi: sum.hi }.valid()
    }
}

fn read_exact(path: &Path, bytes: usize) -> Res<Vec<u8>> {
    if bytes > FILE_LIMIT { return Err("input extent exceeds file bound".into()); }
    let mut f = OpenOptions::new().read(true).custom_flags(O_NOFOLLOW).open(path)
        .map_err(|e| format!("open {}: {e}", path.display()))?;
    let before = f.metadata().map_err(|e| e.to_string())?;
    if !before.is_file() || before.len() != bytes as u64 || before.nlink() != 1 {
        return Err(format!("regular single-link input extent: {}", path.display()));
    }
    let mut raw = Vec::with_capacity(bytes);
    (&mut f).take((bytes + 1) as u64).read_to_end(&mut raw).map_err(|e| e.to_string())?;
    let after = f.metadata().map_err(|e| e.to_string())?;
    if raw.len() != bytes || after.len() != before.len()
        || after.dev() != before.dev() || after.ino() != before.ino()
        || after.mtime() != before.mtime() || after.mtime_nsec() != before.mtime_nsec()
        || after.nlink() != 1 {
        return Err(format!("input changed while reading: {}", path.display()));
    }
    Ok(raw)
}
fn decode(raw: &[u8]) -> Res<Vec<f64>> {
    if raw.len() % 8 != 0 { return Err("binary64 input arity".into()); }
    raw.chunks_exact(8).map(|v| {
        let bits: [u8; 8] = v.try_into().map_err(|_| "binary64 input width")?;
        finite(f64::from_le_bytes(bits), "saved binary64 input")
    }).collect()
}
fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"), '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c <= '\u{1f}' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"'); out
}
fn write_new(path: &Path, raw: &[u8]) -> Res<()> {
    if raw.len() > FILE_LIMIT { return Err("output file bound".into()); }
    let mut f = OpenOptions::new().write(true).create_new(true).mode(0o600).open(path)
        .map_err(|e| format!("create {}: {e}", path.display()))?;
    f.write_all(raw).and_then(|_| f.sync_all()).map_err(|e| e.to_string())
}
fn write_json(path: &Path, value: String) -> Res<()> {
    write_new(path, format!("{value}\n").as_bytes())
}
fn endpoint_hex(x: f64) -> String { format!("{:016x}", x.to_bits()) }

fn face(rows: &[f64], theta: &[f64], c: &mut Counts) -> Res<Interval> {
    if rows.len() != ROWS * (COLS + 1) || theta.len() != COLS {
        return Err("complete face input arity".into());
    }
    let mut sse = Interval { lo: 0.0, hi: 0.0 };
    for row in rows.chunks_exact(COLS + 1) {
        let mut prediction = Interval { lo: 0.0, hi: 0.0 };
        for j in 0..COLS {
            prediction = prediction.add(Interval::product(row[j], theta[j], c)?, c)?;
        }
        let residual = prediction.subtract_point(row[COLS], c)?;
        sse = sse.nonnegative_sum(residual.square(c)?, c)?;
        c.residual_rows_completed += 1;
    }
    if sse.lo < 0.0 { return Err("negative SSE lower endpoint".into()); }
    sse.valid()
}

fn execute(input: &Path, coefficients: &Path, output: &Path, c: &mut Counts,
           stages: &mut Vec<String>, observations: &mut Vec<String>, initial: FloatEnvironment) -> Res<()> {
    initial.validate()?;
    actual_behavior_probes(c)?;
    for cell in CELLS {
        c.cells_started += 1;
        let cell_begin = FloatEnvironment::read(c);
        observations.push(format!("{{\"phase\":\"cell{cell}.before\",\"environment\":{}}}", cell_begin.json()));
        cell_begin.validate()?;
        if !cell_begin.same_controls(initial) { return Err("floating controls changed before cell".into()); }
        let rows = decode(&read_exact(&input.join(format!("cell_{cell}.f64le")), ROWS * (COLS + 1) * 8)?)?;
        c.input_row_values += rows.len() as u64;
        let cell_out = output.join(format!("cell_{cell}"));
        fs::create_dir(&cell_out).map_err(|e| e.to_string())?;
        for mask in 0..4 {
            c.faces_started += 1;
            let before = c.clone();
            let began = Instant::now();
            let raw = read_exact(&coefficients.join(format!("cell_{cell}/mask_{mask}.f64le")), COLS * 8)?;
            let theta = decode(&raw)?;
            c.input_coefficients += theta.len() as u64;
            let bounds = face(&rows, &theta, c)?;
            let mut raw_bounds = Vec::with_capacity(16);
            raw_bounds.extend_from_slice(&bounds.lo.to_le_bytes());
            raw_bounds.extend_from_slice(&bounds.hi.to_le_bytes());
            write_new(&cell_out.join(format!("mask_{mask}.bounds.f64le")), &raw_bounds)?;
            c.output_bound_values += 2;
            let bits = theta.iter().map(|&v| quote(&endpoint_hex(v))).collect::<Vec<_>>().join(",");
            write_json(&cell_out.join(format!("mask_{mask}.json")), format!(concat!(
                "{{\"schema\":\"p15-interval-sse-face-v1\",\"cell\":{},\"mask\":{},",
                "\"row_count\":{},\"column_count\":{},\"coefficient_bits\":[{}],",
                "\"sse_lower_bits\":\"{}\",\"sse_upper_bits\":\"{}\",",
                "\"scope\":\"outward direct-row SSE; no solve or model\"}}"),
                cell, mask, ROWS, COLS, bits, endpoint_hex(bounds.lo), endpoint_hex(bounds.hi)))?;
            c.faces_completed += 1;
            stages.push(format!(concat!(
                "{{\"cell\":{},\"mask\":{},\"wall_seconds\":{:.9},",
                "\"counts_before\":{},\"counts_after\":{}}}"),
                cell, mask, began.elapsed().as_secs_f64(), before.json(), c.json()));
        }
        let cell_end = FloatEnvironment::read(c);
        observations.push(format!("{{\"phase\":\"cell{cell}.after\",\"environment\":{}}}", cell_end.json()));
        cell_end.validate()?;
        if !cell_end.same_controls(initial) { return Err("floating controls changed after cell".into()); }
        c.cells_completed += 1;
    }
    // These are actual completion counters, never substituted into a failed prefix.
    if c.input_row_values != 245760 || c.input_coefficients != 368
        || c.cells_started != 4 || c.cells_completed != 4
        || c.faces_started != 16 || c.faces_completed != 16
        || c.residual_rows_completed != 40960 || c.point_products != 942080
        || c.square_products != 81920 || c.endpoint_adds != 1966080
        || c.endpoint_subtracts != 81920 || c.output_bound_values != 32
        || c.fp_probe_operations != 4 {
        return Err("actual complete sixteen-face coverage gate".into());
    }
    Ok(())
}

fn main() {
    let args = env::args().collect::<Vec<_>>();
    if args.len() != 4 {
        eprintln!("usage: interval_sse_v1 FIXED_ROWS_DIRECTORY ACTUAL_COEFFICIENT_DIRECTORY NEW_OUTPUT_DIRECTORY");
        std::process::exit(2);
    }
    let input = PathBuf::from(&args[1]);
    let coefficients = PathBuf::from(&args[2]);
    let output = PathBuf::from(&args[3]);
    // Failure here must not write an error file into any pre-existing output.
    if let Err(e) = fs::create_dir(&output) {
        eprintln!("create-only output refused: {e}");
        std::process::exit(2);
    }
    let start = Instant::now();
    let mut counts = Counts::default();
    let mut stages = Vec::new();
    let initial = FloatEnvironment::read(&mut counts);
    let mut observations = vec![format!("{{\"phase\":\"start\",\"environment\":{}}}", initial.json())];
    let mut result = execute(&input, &coefficients, &output, &mut counts, &mut stages, &mut observations, initial);
    let final_environment = FloatEnvironment::read(&mut counts);
    observations.push(format!("{{\"phase\":\"end\",\"environment\":{}}}", final_environment.json()));
    if let Err(e) = final_environment.validate() { result = Err(e); }
    if !initial.same_controls(final_environment) {
        result = Err("floating control state changed across event".into());
    }
    if result.is_ok() && counts.fp_environment_reads != 10 {
        result = Err("complete floating control read coverage".into());
    }
    let status = if result.is_ok() { "COMPLETE_INTERVAL_BOUNDS" } else { "FAILED" };
    let error = result.as_ref().err().map(|e| quote(e)).unwrap_or_else(|| "null".into());
    let report = format!(concat!(
        "{{\"schema\":\"p15-interval-sse-native-v1\",\"status\":\"{}\",",
        "\"error\":{},\"wall_seconds\":{:.9},\"counts\":{},",
        "\"initial_fp_environment\":{},\"final_fp_environment\":{},",
        "\"fp_observations\":[{}],",
        "\"model_calls\":0,\"solver_calls\":0,\"target_calls\":0,",
        "\"exact_oracle_calls\":0,\"independent_qualification\":false}}"),
        status, error, start.elapsed().as_secs_f64(), counts.json(),
        initial.json(), final_environment.json(), observations.join(","));
    let saved = write_json(&output.join("STAGES.json"), format!("[{}]", stages.join(",")))
        .and_then(|_| write_json(&output.join("RESULT.json"), report));
    if let Err(e) = saved { eprintln!("saving interval result failed: {e}"); std::process::exit(1); }
    if let Err(e) = result { eprintln!("interval verification failed: {e}"); std::process::exit(1); }
}
