//! New adapter/ABI qualification over saved Rust receipts. No projection call.
#![deny(unsafe_op_in_unsafe_fn)]
#[cfg(not(all(target_os="linux",target_arch="x86_64",target_endian="little",target_pointer_width="64")))]
compile_error!("fixed Linux x86_64 little-endian SysV AMD64");
#[path="exact_f64_q52_18limb.rs"]
mod exact_f64_q52_18limb;
#[path="q52_joint_adapter.rs"]
mod q52_joint_adapter;
#[path="q52_native_ffi.rs"]
mod q52_native_ffi;
use exact_f64_q52_18limb::{Receipt,Reject,Phase,Work,Prefix,Output};
use q52_joint_adapter::{AdmissionReceipt,AdmissionError,admit_projection_q00_q10_q01_q11};
use std::io::{self,Write as IoWrite};

struct Case { id:&'static str,source_case:u8,projection:Receipt }
include!("saved_receipts.rs");

pub fn quoted(s:&str)->String {
    let mut out=String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"), '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32)<32 => out.push_str(&format!("\\u{:04x}",c as u32)),
            _ => out.push(c),
        }
    }
    out.push('"');out
}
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

pub fn emit(out:&mut impl IoWrite,line:&str)->io::Result<()> {
    out.write_all(line.as_bytes())?;out.write_all(b"\n")?;out.flush()
}
fn admission_json(r:&AdmissionReceipt)->String {
    format!(concat!(
        "{{\"started\":{},\"finished\":{},\"original_input_words\":{},\"counts_q00_q10_q01_q11\":{},",
        "\"range_comparisons\":{},\"checked_adds\":{},\"total_equalities\":{},",
        "\"reference_accepts\":{},\"callback_attempted\":{},\"callback_returned\":{},",
        "\"native_status\":{},\"accepted\":{},\"first_error\":{}}}"),
        r.started,r.finished,r.original_input_words.as_ref().map(words).unwrap_or_else(||"null".into()),
        r.counts_q00_q10_q01_q11.map(|a|list(a.iter().map(|v|quoted(&v.to_string())))).unwrap_or_else(||"null".into()),
        r.range_comparisons,r.checked_adds,r.total_equalities,
        r.reference_accepts.map(|x|x.to_string()).unwrap_or_else(||"null".into()),
        r.callback_attempted,r.callback_returned,
        r.native_status.map(|x|quoted(&x.to_string())).unwrap_or_else(||"null".into()),
        r.accepted,r.first_error.map(|x|quoted(&format!("{:?}",x))).unwrap_or_else(||"null".into()))
}
#[derive(Default)]
struct Progress { started:u8,returned:u8,accepted:u8,rejected:u8 }
fn cases(native:&mut q52_native_ffi::Native,out:&mut impl IoWrite,p:&mut Progress)->io::Result<()> {
    for case in &CASES {
        let before=case.projection;
        let mut receipt=AdmissionReceipt::default();
        emit(out,&format!(
            "{{\"schema\":\"hepta.q52-connect.adapter-intent.v1\",\"id\":{},\"source_case\":{},\"projection_before\":{}}}",
            quoted(case.id),case.source_case,receipt_json(&before)))?;
        p.started+=1;
        let outcome=std::panic::catch_unwind(std::panic::AssertUnwindSafe(||
            admit_projection_q00_q10_q01_q11(&case.projection,&mut receipt,
                |counts|native.call(case.id,counts,out))));
        let (outcome_name,result,error)=match outcome {
            Ok(Ok(q))=>{
                p.returned+=1;
                ("returned",format!(
                    "{{\"counts\":{},\"left_error_mass\":{},\"right_error_mass\":{},\"both_error_mass\":{}}}",
                    list(q.counts().iter().map(|x|quoted(&x.to_string()))),
                    quoted(&q.left_error_mass().to_string()),quoted(&q.right_error_mass().to_string()),
                    quoted(&q.both_error_mass().to_string())),None)
            }
            Ok(Err(e))=>{p.returned+=1;("returned","null".to_owned(),Some(format!("{:?}",e)))}
            Err(_)=>("panic","null".to_owned(),Some("adapter_panic".to_owned())),
        };
        emit(out,&format!(concat!(
            "{{\"schema\":\"hepta.q52-connect.adapter-return.v1\",\"id\":{},\"source_case\":{},",
            "\"outcome\":{},\"projection_after\":{},\"projection_unchanged\":{},",
            "\"admission\":{},\"result\":{},\"error\":{}}}"),
            quoted(case.id),case.source_case,quoted(outcome_name),receipt_json(&case.projection),
            case.projection==before,admission_json(&receipt),result,
            error.as_ref().map(|s|quoted(s)).unwrap_or_else(||"null".into())))?;
        if case.projection!=before || outcome_name!="returned" {
            return Err(io::Error::other("projection_mutated_or_adapter_panic"));
        }
        if before.complete {
            if error.is_some() || !receipt.accepted || !receipt.finished ||
                !receipt.callback_attempted || !receipt.callback_returned ||
                receipt.native_status!=Some(1) {
                return Err(io::Error::other("completed_projection_native_admission_failed"));
            }
            p.accepted+=1;
        } else {
            if error.as_deref()!=Some("ProjectionNotComplete") ||
                receipt.first_error!=Some(AdmissionError::ProjectionNotComplete) ||
                receipt.callback_attempted || receipt.callback_returned ||
                !receipt.finished || receipt.accepted {
                return Err(io::Error::other("original_rejection_must_make_zero_FFI"));
            }
            p.rejected+=1;
        }
    }
    if (p.started,p.returned,p.accepted,p.rejected)!=(24,24,19,5) {
        return Err(io::Error::other("fixed_24_adapter_verdicts"));
    }
    Ok(())
}
fn run(out:&mut impl IoWrite)->io::Result<bool> {
    if std::env::args_os().count()!=1 { return Err(io::Error::other("no_arguments")); }
    emit(out,concat!(
        "{\"schema\":\"hepta.q52-connect.start.v1\",\"saved_projection_receipts\":24,",
        "\"projection_reruns\":0,\"old_wire_only_cases_replayed\":0,\"adapter_limit\":24,",
        "\"FFI_limit\":19,\"endianness\":\"little\",\"core_float_operations\":0}"))?;
    let mut native=q52_native_ffi::Native::new();
    let mut progress=Progress::default();
    let outcome=std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        native.load()?;cases(&mut native,out,&mut progress)
    }));
    match outcome {
        Ok(Ok(()))=>{},
        Ok(Err(e))=>native.note(e.to_string()),
        Err(_)=>native.note("qualification_panic".to_owned()),
    }
    let closed=native.finish();
    if let Err(e)=closed { native.note(e.to_string()); }
    emit(out,&native.ledger())?;
    let w=&native.work;
    let complete=native.first_error.is_none() && native.cleanup_errors.is_empty() &&
        (progress.started,progress.returned,progress.accepted,progress.rejected)==(24,24,19,5) &&
        (w.open_attempts,w.open_returned,w.loads_started,w.loads_returned,w.symbol_lookups)==(1,1,1,1,1) &&
        (w.intents,w.ffi_started,w.ffi_returned)==(19,19,19) &&
        w.checkpoints==3 && w.returned_bytes==41184 && w.compared_bytes==41184 &&
        w.close_return==Some(0);
    emit(out,&format!(concat!(
        "{{\"schema\":\"hepta.q52-connect.terminal.v1\",\"complete\":{},\"first_error\":{},",
        "\"adapter_started\":{},\"adapter_returned\":{},\"accepted\":{},\"expected_rejected\":{},",
        "\"FFI_started\":{},\"FFI_returned\":{},\"projection_reruns\":0,\"mock_callbacks\":0,",
        "\"qualification_verified_by_outer\":false}}"),
        complete,native.first_error.as_ref().map(|s|quoted(s)).unwrap_or_else(||"null".into()),
        progress.started,progress.returned,progress.accepted,progress.rejected,w.ffi_started,w.ffi_returned))?;
    Ok(complete)
}
fn main() {
    let stdout=io::stdout();let mut out=stdout.lock();
    let status=match run(&mut out) {
        Ok(true)=>0,Ok(false)=>1,Err(e)=>{eprintln!("q52_connection_output_error:{e}");2}
    };
    std::process::exit(status);
}
