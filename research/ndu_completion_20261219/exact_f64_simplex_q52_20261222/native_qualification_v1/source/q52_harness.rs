#![forbid(unsafe_code)]
#[cfg(not(all(target_os = "linux", target_arch = "x86_64", target_endian = "little", target_pointer_width = "64")))]
compile_error!("fixed Linux x86_64 little-endian 64-bit qualification");
#[path = "exact_f64_q52_18limb.rs"]
mod exact;
use exact::{Receipt, Reject};
use std::fmt::Write as FmtWrite;
use std::io::{self, Write as IoWrite};

struct Case {
    id: &'static str,
    source_case: u8,
    bytes: [[u8; 8]; 4],
    words: [&'static str; 4],
    limb_limit: u32,
    expected_error: Option<Reject>,
}
include!("native_cases.rs");

fn quoted(value: &str) -> String { format!("\"{}\"", value) }
fn list(values: impl Iterator<Item = String>) -> String {
    format!("[{}]", values.collect::<Vec<_>>().join(","))
}
fn words(values: &[u64; 4]) -> String {
    list(values.iter().map(|v| quoted(&format!("{:016x}", v))))
}
fn limbs(value: &[u64; 18]) -> String {
    list(value.iter().map(|v| quoted(&format!("{:016x}", v))))
}
fn optional_limbs(values: &[Option<[u64; 18]>; 4]) -> String {
    list(values.iter().map(|v| match v { Some(a) => limbs(a), None => "null".into() }))
}
fn order(value: Option<[u8; 4]>) -> String {
    match value { Some(a) => list(a.iter().map(|v| v.to_string())), None => "null".into() }
}
fn receipt_json(r: &Receipt) -> String {
    let w = r.work;
    let p = r.prefix;
    let error = r.first_error.map(|e| quoted(&format!("{:?}", e))).unwrap_or_else(|| "null".into());
    let output = match r.output {
        Some(x) => format!("{{\"counts\":{},\"rho\":{},\"active_mask\":{}}}",
            list(x.counts.iter().map(|v| quoted(&v.to_string()))), x.rho, x.active_mask),
        None => "null".into(),
    };
    let active = list(p.active_tests.iter().map(|x| x.map(|v| v.to_string()).unwrap_or_else(|| "null".into())));
    let floors = list(p.floors.iter().map(|x| x.map(|v| quoted(&v.to_string())).unwrap_or_else(|| "null".into())));
    format!(concat!(
        "{{\"input_words\":{},\"complete\":{},\"first_error\":{},\"phase\":\"{:?}\",",
        "\"work\":{{\"limb_visits\":{},\"limb_limit\":{},\"additions\":{},\"negations\":{},",
        "\"comparisons\":{},\"shifts\":{},\"small_divisions\":{},\"hamilton_increments\":{},\"decode_returns\":{}}},",
        "\"prefix\":{{\"decoded\":{},\"order\":{},\"active_tests\":{},\"rho\":{},",
        "\"numerators\":{},\"floors\":{},\"remainders\":{},\"remainder_order\":{}}},\"output\":{}}}"),
        words(&r.input_words), r.complete, error, r.phase,
        w.limb_visits, w.limb_limit, w.additions, w.negations, w.comparisons, w.shifts,
        w.small_divisions, w.hamilton_increments, w.decode_returns,
        optional_limbs(&p.decoded), order(p.order), active, p.rho,
        optional_limbs(&p.numerators), floors, optional_limbs(&p.remainders),
        order(p.remainder_order), output)
}
fn emit(out: &mut impl IoWrite, line: &str) -> io::Result<()> {
    out.write_all(line.as_bytes())?;
    out.write_all(b"\n")?;
    out.flush()
}
fn run(out: &mut impl IoWrite) -> io::Result<bool> {
    if std::env::args_os().count() != 1 {
        emit(out, "{\"schema\":\"hepta.q52-native.terminal.v1\",\"complete\":false,\"first_error\":\"unexpected_arguments\",\"started\":0,\"returned\":0}")?;
        return Ok(false);
    }
    emit(out, "{\"schema\":\"hepta.q52-native.start.v1\",\"typed_cases\":24,\"wire_only_cases\":2,\"endianness\":\"little\",\"core_float_operations\":0,\"core_source\":\"7731c5f071d09e0790e736f38504d6e1ee09573b\"}")?;
    let mut started = 0u32;
    let mut returned = 0u32;
    let mut completed = 0u32;
    let mut expected_rejected = 0u32;
    for case in &CASES {
        let input = case.bytes.map(u64::from_le_bytes);
        let mut input_le_hex = String::new();
        for row in &case.bytes {
            for b in row { write!(&mut input_le_hex, "{:02x}", b).expect("String write"); }
        }
        let endian_ok = input.iter().zip(case.words).all(|(w, s)| format!("{:016x}", w) == s);
        if !endian_ok {
            emit(out, &format!("{{\"schema\":\"hepta.q52-native.terminal.v1\",\"complete\":false,\"first_error\":\"input_endian_binding\",\"started\":{},\"returned\":{}}}", started, returned))?;
            return Ok(false);
        }
        emit(out, &format!("{{\"schema\":\"hepta.q52-native.attempt.v1\",\"id\":\"{}\",\"source_case\":{},\"input_words\":{},\"input_le_hex\":\"{}\",\"limb_limit\":{}}}",
            case.id, case.source_case, words(&input), input_le_hex, case.limb_limit))?;
        started += 1;
        let result = std::panic::catch_unwind(|| exact::project_q52(input, case.limb_limit));
        let receipt = match result {
            Ok(r) => { returned += 1; r }
            Err(_) => {
                emit(out, &format!("{{\"schema\":\"hepta.q52-native.terminal.v1\",\"complete\":false,\"first_error\":\"core_panic\",\"current_id\":\"{}\",\"started\":{},\"returned\":{},\"unreturned_core_prefix\":null}}",
                    case.id, started, returned))?;
                return Ok(false);
            }
        };
        emit(out, &format!("{{\"schema\":\"hepta.q52-native.return.v1\",\"id\":\"{}\",\"source_case\":{},\"receipt\":{}}}",
            case.id, case.source_case, receipt_json(&receipt)))?;
        let status = receipt.first_error == case.expected_error
            && receipt.complete == case.expected_error.is_none()
            && receipt.output.is_some() == case.expected_error.is_none();
        if !status {
            emit(out, &format!("{{\"schema\":\"hepta.q52-native.terminal.v1\",\"complete\":false,\"first_error\":\"unexpected_core_verdict\",\"current_id\":\"{}\",\"started\":{},\"returned\":{}}}",
                case.id, started, returned))?;
            return Ok(false);
        }
        if receipt.complete { completed += 1; } else { expected_rejected += 1; }
    }
    let complete = started == 24 && returned == 24 && completed == 19 && expected_rejected == 5;
    emit(out, &format!("{{\"schema\":\"hepta.q52-native.terminal.v1\",\"complete\":{},\"first_error\":{},\"started\":{},\"returned\":{},\"completed\":{},\"expected_rejected\":{},\"adapter_only_native_calls\":0,\"qualification_verified_by_outer\":false}}",
        complete, if complete { "null" } else { "\"fixed_count\"" }, started, returned, completed, expected_rejected))?;
    Ok(complete)
}
fn main() {
    let stdout = io::stdout();
    let mut out = stdout.lock();
    let code = match run(&mut out) {
        Ok(true) => 0,
        Ok(false) => 1,
        Err(error) => { eprintln!("q52_harness_output_error:{error}"); 2 }
    };
    std::process::exit(code);
}
