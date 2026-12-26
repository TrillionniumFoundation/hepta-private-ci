//! Fixed dataset bridge for the real PEN point/portfolio helper; no owner or labels.
#[path = "pen_pair_support/mod.rs"]
mod policy;
use codex_hepta_neuron::{HcsnPenPointViewV1, HcsnPenPortfolioViewV1};
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{Read, Write};
use policy::{FixedPenV1, PairCriticV1, PairPolicyV1, PairReceiptV1, PrefixReceiptV1};

const INPUT_CAP: usize = 262144;
const LINE_CAP: usize = 16384;
const SCHEMA: &str = "hepta.pen-pair.native-input.v1";
const CONT_SCHEMA: &str = "hepta.pen-pair.continuation-input.v1";
const CONT_DATA_SHA: &str = "8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85";
const CONT_INFERENCE_SHA: &str = "e1bc03bfca52b5fdbc0b468490214cd9e1d56f760f4fc08ef9146fbbbe53d96b";

#[derive(Deserialize)]
#[serde(tag = "phase", deny_unknown_fields)]
enum Request {
    #[serde(rename = "teacher")]
    Teacher { schema: String, data_sha256: String, model: Vec<u8>, inputs: Vec<[u8; 16]> },
    #[serde(rename = "test")]
    Test { schema: String, data_sha256: String, model: Vec<u8>,
        inputs: Vec<[[u8; 16]; 2]>, critic: Vec<u8>, critic_sha256: String },
    #[serde(rename = "continuation")]
    Continuation { schema: String, data_sha256: String, inference_sha256: String,
        model: Vec<u8>, fit_pair_indices: [usize;2], inputs: [[[u8;16];2];2],
        teacher_shard_sha256: String, teacher_row_sha256: [String;4], teacher_rows: [String;4] },
}
fn digest(s: &str) -> Result<Digest32, String> {
    if s.len() != 64 || !s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err("canonical_digest".into());
    }
    let d: Digest32 = s.parse().map_err(|e| format!("{e}"))?;
    if d.is_zero() { return Err("nonzero_digest".into()); }
    Ok(d)
}
fn parse(raw: &[u8], expected: &str) -> Result<Request, String> {
    if raw.is_empty() || raw.len() > INPUT_CAP || Digest32::of_bytes(raw) != digest(expected)? {
        return Err("whole_owner_stdin_pin_and_bound".into());
    }
    let r: Request = serde_json::from_slice(raw).map_err(|e| format!("input_schema:{e}"))?;
    let expected_schema=if matches!(&r,Request::Continuation {..}) {CONT_SCHEMA} else {SCHEMA};
    let (schema, data, model, valid) = match &r {
        Request::Teacher { schema, data_sha256, model, inputs } =>
            (schema, data_sha256, model, inputs.len() == 1280 && inputs.iter().flatten().all(|&x| x <= 100)),
        Request::Test { schema, data_sha256, model, inputs, critic, critic_sha256 } => {
            if critic.len() != policy::CRITIC_BYTES || Digest32::of_bytes(critic) != digest(critic_sha256)? {
                return Err("exact_fitted_critic_pin".into());
            }
            (schema, data_sha256, model, inputs.len() == 256 &&
                inputs.iter().flatten().flatten().all(|&x| x <= 100))
        }
        Request::Continuation {schema,data_sha256,inference_sha256,model,fit_pair_indices,
            inputs,teacher_shard_sha256,teacher_row_sha256,teacher_rows} => {
            digest(teacher_shard_sha256)?;
            for i in 0..4 {
                if teacher_rows[i].is_empty()||teacher_rows[i].len()>LINE_CAP
                    ||Digest32::of_bytes(teacher_rows[i].as_bytes())!=digest(&teacher_row_sha256[i])? {
                    return Err("original_teacher_row_pin_and_bound".into());
                }
            }
            (schema,data_sha256,model,*fit_pair_indices==[0,1]&&data_sha256==CONT_DATA_SHA
                &&inference_sha256==CONT_INFERENCE_SHA
                &&inputs.iter().flatten().flatten().all(|&x|x<=100))
        }
    };
    digest(data)?;
    if schema != expected_schema || !valid || model.len() != 10664 ||
        Digest32::of_bytes(model) != digest(policy::MODEL_SHA)? {
        return Err("fixed_phase_shape_model_and_coordinate_domain".into());
    }
    Ok(r)
}
fn point(v: &HcsnPenPointViewV1) -> Value {
    let state = json!({"raw_points":v.raw_points, "completed_points":v.completed_points,
        "mode":format!("{:?}",v.mode), "stage":format!("{:?}",v.stage),
        "active_cell":v.active_cell, "voltage":v.voltage, "filtered":v.filtered,
        "sum":v.sum, "last":v.last});
    json!({"state":state,"decay_word":v.decay_word,"model_delta_word":v.model_delta_word,
        "spike_count":v.spike_count,"used":v.used.units,"remaining":v.remaining.units,
        "attempted_logits":v.attempted_logits,
        "last_error":v.last_error.map(|e|format!("{e}"))})
}
fn portfolio(v: &HcsnPenPortfolioViewV1) -> Value {
    let c = &v.control;
    let control = json!({"attempts":c.attempts,"admitted":c.admitted,"settled":c.settled,
        "child_begins":c.child_begins,"child_refines":c.child_refines,
        "child_emits":c.child_emits,"child_views":c.child_views,"position_reads":c.position_reads});
    let actions: Vec<_> = v.admitted_actions.iter().map(|a|a.map(|x|format!("{x:?}"))).collect();
    json!({"children":[point(&v.children[0]),point(&v.children[1])],"paid_mask":v.paid_mask,
        "admitted_actions":actions,"output_words":v.output_words,"output_spikes":v.output_spikes,
        "mode":format!("{:?}",v.mode),"limit":v.limit.units,"used":v.used.units,
        "remaining":v.remaining.units,"held":v.held.units,"control":control,
        "last_error":v.last_error.map(|e|format!("{e}"))})
}
fn teacher(r: &PrefixReceiptV1) -> Value {
    let rows: Vec<_> = r.completed.iter().map(|p|json!({"stop":p.stop,
        "common_four":p.common_four.as_slice(),"logits":p.logits,
        "predicted_class":p.predicted_class,"final_view":point(&p.final_view)})).collect();
    json!({"begin_attempts":r.begin_attempts,"class_comparisons":r.class_comparisons,
        "completed":rows,"current":r.current.as_ref().map(point),
        "first_error":r.first_error,"done":r.done})
}
fn paired(r: &PairReceiptV1) -> Value {
    json!({"started":r.started,"start_failure":r.start_failure,
        "start_used":r.start_used,"start_held":r.start_held,
        "common_words":r.common_words.as_ref().map(|x|x.as_slice()),
        "selected":r.selected,"estimated_moment_words":r.estimated_moments.map(|x|x.map(f64::to_bits)),
        "critic_work":r.critic_work,"latest":r.latest.as_ref().map(portfolio),
        "output_classes":r.output_classes,"class_comparisons":r.class_comparisons,
        "first_error":r.first_error,"done":r.done})
}
fn line(out: &mut impl Write, row: Value) -> Result<(), String> {
    let mut raw = serde_json::to_vec(&row).map_err(|e|format!("serialize:{e}"))?;
    raw.push(b'\n');
    if raw.len() > LINE_CAP { return Err("record_16384_byte_cap".into()); }
    out.write_all(&raw).map_err(|e|format!("stdout:{e}"))?;
    out.flush().map_err(|e|format!("stdout_flush:{e}"))
}
fn plus<const N: usize>(total: &mut [u64; N], row: &[u64; N]) -> Result<(), String> {
    for i in 0..N { total[i] = total[i].checked_add(row[i]).ok_or("counter_overflow")?; }
    Ok(())
}

fn live_route(out: &mut impl Write, r: &policy::continuation::RouteReceiptV1) -> Result<(),String> {
    for (index,snapshot) in r.snapshots.iter().enumerate() {
        line(out,json!({"schema":"hepta.pen-continuation.snapshot.v1",
            "pair":r.pair,"route":r.route,"route_name":policy::continuation::ROUTE_NAMES[usize::from(r.route)],
            "index":index,"action":snapshot.action.map(|a|format!("{a:?}")),
            "view":portfolio(&snapshot.view)}))?;
    }
    line(out,json!({"schema":"hepta.pen-continuation.route-result.v1","pair":r.pair,"route":r.route,
        "route_name":policy::continuation::ROUTE_NAMES[usize::from(r.route)],
        "start_attempted":r.start_attempted,
        "start_failure":r.start_failure.map(|e|json!({"error":format!("{}",e.error),
            "used":e.used.units,"held":e.held.units})),
        "snapshot_count":r.snapshots.len(),"first_error":r.first_error,"done":r.done}))
}
fn live_complete(out: &mut impl Write, r: &policy::continuation::BatchReceiptV1,
                 request_sha: &str, teacher_sha: &str, row_pins: &[String;4],
                 softplus: u64) -> Result<(),String> {
    // At most eight fixed routes. Reservations and spent work are never overwritten by zero.
    let mut used=[0_u64;15];let mut held=[0_u64;15];
    let mut begins=0_u64;let mut points=0_u64;let mut heads=0_u64;
    for route in &r.routes {
        if let Some(last)=route.snapshots.last() {
            plus(&mut used,&last.view.used.units)?;plus(&mut held,&last.view.held.units)?;
            begins+=u64::from(last.view.control.child_begins);
            points+=u64::from(last.view.control.child_refines);
            heads+=u64::from(last.view.control.child_emits);
        } else if let Some(failure)=route.start_failure {
            plus(&mut used,&failure.used.units)?;plus(&mut held,&failure.held.units)?;
        }
    }
    let w=&r.work;
    line(out,json!({"schema":"hepta.pen-continuation.batch-result.v1",
        "request_sha256":request_sha,"data_sha256":CONT_DATA_SHA,"inference_sha256":CONT_INFERENCE_SHA,
        "model_sha256":policy::MODEL_SHA,"teacher_shard_sha256":teacher_sha,"teacher_row_sha256":row_pins,
        "fit_pair_indices":[0,1],"routes":r.routes.len(),"commutation_pairs":r.commutation_pairs,
        "preflight_complete":r.preflight_complete,"done":r.done,"first_error":r.first_error,
        "observation_error":r.observation_error,"known_used":used,"unsettled_held":held,
        "normal_operation_upper":policy::continuation::ALL_EIGHT_UPPER,
        "control_observed_child_begins":begins,"control_observed_child_refines":points,
        "control_observed_child_emits":heads,
        "failed_start_control_unknown":r.routes.iter().any(|x|x.start_failure.is_some()),
        "observations":{"word_pairs":w.word_pairs,"integer_pairs":w.integer_pairs,
            "boolean_gates":w.boolean_gates,"snapshot_attempts":w.snapshot_attempts,
            "snapshot_returns":w.snapshot_returns,"teacher_points":w.teacher_points,
            "live_teacher_points":w.live_teacher_points,"commutation_points":w.commutation_points},
        "teacher_parse_rows":4,"teacher_parse_bytes_are_original":true,
        "model_load_calls":1,"model_load_gain_checks":48,"original_loader_gain_predicates":48,
        "extra_loader_branch_audit_predicates":48,"model_load_softplus_exp":softplus,
        "model_load_softplus_ln1p":softplus,"model_loading_other_work_priced":false,
        "physical_price":Value::Null,"quality_gain":Value::Null,"critic_training":false,
        "replayed_teacher_forward":false,"no_label_fields_in_request":true}))
}
fn execute(request: Request, request_sha: &str, out: &mut impl Write) -> Result<(), String> {
    // Parse the four fixed original observations before loading or beginning a session.
    let continuation_refs=match &request {
        Request::Continuation {teacher_rows,..} =>
            Some(policy::continuation::decode_teacher_rows(teacher_rows)?),
        _=>None,
    };
    let (model_bytes, data_sha) = match &request {
        Request::Teacher { model, data_sha256, .. } | Request::Test { model, data_sha256, .. }
            | Request::Continuation {model,data_sha256,..} =>
            (model, data_sha256.clone())
    };
    // Original loader includes gain softplus; never count loading as zero work.
    let mut softplus = 0_u64;
    for i in 0..48 {
        let offset = 8 + 4 * (4 + 2050 + 48 + 24 + i);
        let x = f32::from_le_bytes(model_bytes[offset..offset+4].try_into().map_err(|_|"gain_shape")?);
        if x <= 20.0 { softplus += 1; }
    }
    let model = FixedPenV1::load(model_bytes)?;
    let mut used = [0_u64; 15];
    let mut critic_work = [0_u64; 6];
    let mut class_comparisons = 0_u64;
    let (phase, records) = match request {
        Request::Teacher { inputs, .. } => {
            for (index, input) in inputs.into_iter().enumerate() {
                let mut r = PrefixReceiptV1::default();
                let answer = policy::collect_prefixes(&model, input, &mut r);
                // Failure record precedes nonzero exit. Current/complete fields are retained verbatim.
                line(out,json!({"schema":"hepta.pen-pair.native-row.v1","phase":"teacher",
                    "index":index,"input":input,"receipt":teacher(&r)}))?;
                answer?;
                for row in &r.completed { plus(&mut used,&row.final_view.used.units)?; }
                class_comparisons += u64::from(r.class_comparisons);
            }
            ("teacher",1280)
        }
        Request::Test { inputs, critic, critic_sha256, .. } => {
            let c = PairCriticV1::load(&critic,digest(&critic_sha256)?,digest(&data_sha)?)?;
            for (index,input) in inputs.into_iter().enumerate() {
                for arm in 0..4 {
                    let mut r = PairReceiptV1::default();
                    let p = if arm < 3 { PairPolicyV1::Fixed(arm) } else { PairPolicyV1::Learned(&c) };
                    let answer = policy::run_pair(&model,input,p,&mut r);
                    line(out,json!({"schema":"hepta.pen-pair.native-row.v1","phase":"test",
                        "index":index,"arm":arm,"input":input,"receipt":paired(&r)}))?;
                    answer?;
                    plus(&mut used,&r.latest.as_ref().ok_or("complete_portfolio_receipt")?.used.units)?;
                    plus(&mut critic_work,&r.critic_work)?;
                    class_comparisons += u64::from(r.class_comparisons);
                }
            }
            ("test",1024)
        }
        Request::Continuation {inputs,teacher_shard_sha256,teacher_row_sha256,..} => {
            let refs=continuation_refs.as_ref().ok_or("decoded_continuation_references")?;
            let mut r=policy::continuation::BatchReceiptV1::default();
            let answer=policy::continuation::run_eight(&model,inputs,refs,&mut r,
                |route|live_route(out,route));
            let final_write=live_complete(out,&r,request_sha,&teacher_shard_sha256,
                &teacher_row_sha256,softplus);
            // Preserve an earlier scientific/observer failure if final evidence writing also fails.
            answer?;
            return final_write;
        }
    };
    line(out,json!({"schema":"hepta.pen-pair.native-complete.v1","phase":phase,
        "request_sha256":request_sha,"data_sha256":data_sha,"model_sha256":policy::MODEL_SHA,
        "records":records,"used":used,"critic_work":critic_work,"class_comparisons":class_comparisons,
        "model_load_calls":1,"model_load_gain_checks":48,
        "original_loader_gain_predicates":48,"extra_loader_branch_audit_predicates":48,
        "model_load_softplus_exp":softplus,"model_load_softplus_ln1p":softplus,
        "model_loading_other_work_priced":false,"physical_price":Value::Null,
        "no_label_fields_in_request":true}))
}
fn main() {
    let result = (|| {
        let args: Vec<_> = std::env::args().collect();
        if args.len() != 3 || args[1] != "--stdin-sha256" { return Err("fixed_cli".to_string()); }
        let mut raw = Vec::new();
        std::io::stdin().lock().take((INPUT_CAP+1) as u64).read_to_end(&mut raw)
            .map_err(|e|format!("stdin:{e}"))?;
        let r = parse(&raw,&args[2])?;
        execute(r,&args[2],&mut std::io::stdout().lock())
    })();
    if let Err(e) = result {
        eprintln!("{}",json!({"schema":"hepta.pen-pair.native-error.v1","error":e,
            "stdout_prefix_preserved":true,"automatic_replay_allowed":false}));
        std::process::exit(1);
    }
}

#[cfg(test)]
mod wire_tests {
    use super::*;
    fn request() -> Value {
        json!({"schema":SCHEMA,"phase":"teacher","data_sha256":"11".repeat(32),
            "model":include_bytes!("../../fixtures/hcsn-pen-phase-v1.bin").to_vec(),
            "inputs":vec![[0_u8;16];1280]})
    }
    fn accept(v: Value) -> bool {
        let bytes=serde_json::to_vec(&v).expect("fixture JSON");
        parse(&bytes,&Digest32::of_bytes(&bytes).to_string()).is_ok()
    }
    #[test] fn fixed_teacher_shape_is_admitted_without_forward() { assert!(accept(request())); }
    #[test] fn label_field_is_not_an_inference_input() {
        let mut v=request();v["labels"]=json!([1,2]);assert!(!accept(v));
    }
    #[test] fn missing_teacher_row_is_rejected() {
        let mut v=request();v["inputs"].as_array_mut().expect("rows").pop();assert!(!accept(v));
    }
    #[test] fn outside_raw_coordinate_domain_is_rejected() {
        let mut v=request();v["inputs"][1279][15]=json!(101);assert!(!accept(v));
    }
    #[test] fn alternative_model_bytes_are_rejected() {
        let mut v=request();let old=v["model"][8].as_u64().expect("byte");
        v["model"][8]=json!(old ^ 1);assert!(!accept(v));
    }
    #[test] fn zero_data_identity_is_rejected() {
        let mut v=request();v["data_sha256"]=json!("00".repeat(32));assert!(!accept(v));
    }
    #[test] fn request_pin_is_not_self_declared() {
        let raw=serde_json::to_vec(&request()).expect("fixture");
        assert!(parse(&raw,&"22".repeat(32)).is_err());
    }
    #[test] fn failed_prefix_serialization_keeps_the_first_error() {
        let r=PrefixReceiptV1 { begin_attempts:1,first_error:Some("failure".into()),
            ..PrefixReceiptV1::default() };
        let v=teacher(&r);
        assert_eq!(v["begin_attempts"],1);
        assert_eq!(v["first_error"],"failure");
        assert_eq!(v["done"],false);assert!(v["current"].is_null());
    }
}
