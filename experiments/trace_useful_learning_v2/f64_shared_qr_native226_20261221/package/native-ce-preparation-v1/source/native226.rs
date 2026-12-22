//! One fixed 166-vs-226 forward comparison, no optimizer or forced trajectory.
//! The runner must verify immutable input/source/binary identities before use.
#![forbid(unsafe_code)]
#[path = "reference/hcsn_qvi.rs"] mod hcsn_qvi;
#[path = "reference/reflected_ops.rs"] mod reflected_ops;
#[path = "reference/network.rs"] mod network;
#[path = "reference/data.rs"] mod data;
mod p15_profile;

use hcsn_qvi::{State, CELLS, ACTIVE, AGE};
use network::{Forward, Network, Step, TraceMode};
use p15_profile::{Error, Features, Network226, Work};
use std::fs::{self, File, OpenOptions};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};
use std::time::Instant;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const ID: &str = "p15-native226-fixed-sse-round0-d01ae8c518bc-v1";
const SELECTED_MASKS: [usize; 4] = [3, 3, 2, 3];

fn quote(value: &str) -> String {
    let mut out = String::from("\"");
    for c in value.chars() {
        match c {
            '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"), '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c < '\u{20}' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"'); out
}
fn save(path: &Path, value: &str) -> Result<()> {
    let mut f = OpenOptions::new().write(true).create_new(true).open(path)?;
    f.write_all(value.as_bytes())?; f.write_all(b"\n")?; f.sync_all()?; Ok(())
}
fn raw<const N: usize>(path: &Path) -> Result<[f64; N]> {
    let b = fs::read(path)?;
    if b.len() != 8 * N { return Err("wrong fixed f64 array length".into()); }
    let x = std::array::from_fn(|i| f64::from_le_bytes(b[8*i..8*i+8].try_into().unwrap()));
    if x.iter().any(|v| !v.is_finite()) { return Err("nonfinite fixed input".into()); }
    Ok(x)
}
fn raw_file(path: &Path, values: impl IntoIterator<Item=f64>) -> Result<()> {
    let mut f = OpenOptions::new().write(true).create_new(true).open(path)?;
    for x in values { f.write_all(&x.to_le_bytes())?; }
    f.sync_all()?; Ok(())
}
fn nums(values: impl IntoIterator<Item=f64>) -> String {
    format!("[{}]", values.into_iter().map(|x| format!("{x:.17e}")).collect::<Vec<_>>().join(","))
}
fn state_values(s: &State, cells: std::ops::Range<usize>) -> Vec<f64> {
    let mut out=Vec::new();
    for c in cells {
        out.push(s.boundary[c]);
        out.extend_from_slice(&s.active[c]); out.extend_from_slice(&s.age[c]);
        out.push(s.escape[c]);
    }
    out
}
fn controls(s: &Step, cells: std::ops::Range<usize>) -> Vec<f64> {
    let mut v=Vec::new();
    for c in cells.clone() { v.extend_from_slice(&s.observations[c]); }
    for a in [&s.drive,&s.target,&s.velocity,&s.events,&s.returned_upper] {
        for c in cells.clone() { v.push(a[c]); }
    }
    v
}
fn eq(a: &[f64], b: &[f64], why: &'static str) -> p15_profile::Result<()> {
    if a.len()!=b.len() || a.iter().zip(b).any(|(x,y)| x.to_bits()!=y.to_bits()) {
        return Err(Error::Invalid(why));
    }
    Ok(())
}
fn forward_eq(a: &Forward, b: &Forward) -> p15_profile::Result<()> {
    eq(&a.features,&b.features,"embedding final features mismatch")?;
    eq(&a.logits,&b.logits,"embedding final logits mismatch")?;
    eq(&a.event_count,&b.event_count,"embedding events mismatch")?;
    eq(&a.returned_upper_total,&b.returned_upper_total,"embedding returned mass mismatch")?;
    eq(&[a.maximum_mass_error,a.minimum_probability],
       &[b.maximum_mass_error,b.minimum_probability],"embedding diagnostics mismatch")?;
    eq(&state_values(&a.state,0..8),&state_values(&b.state,0..8),"embedding final state mismatch")
}

#[derive(Default)]
struct Dynamics {
    states: usize, steps: usize, min_boundary: f64, max_boundary: f64,
    min_probability: f64, max_mass_error: f64, max_abs_drive: f64,
    max_abs_velocity: f64, max_abs_call: f64, max_abs_risk: f64,
    returned_upper_sum: f64, clipped_components: usize,
}
impl Dynamics {
    fn state(&mut self,s:&State) {
        for c in 0..8 {
            if self.states==0 && c==0 {self.min_boundary=s.boundary[c];self.max_boundary=s.boundary[c];self.min_probability=s.active[c][0];}
            self.min_boundary=self.min_boundary.min(s.boundary[c]);
            self.max_boundary=self.max_boundary.max(s.boundary[c]);
            self.max_mass_error=self.max_mass_error.max((s.mass(c)-1.0).abs());
            for v in s.active[c].iter().chain(s.age[c].iter()).chain(std::iter::once(&s.escape[c])) {
                self.min_probability=self.min_probability.min(*v);
            }
        }
        self.states+=1;
    }
    fn step(&mut self,s:&Step,x:&Features) {
        self.state(&s.state);self.steps+=1;
        for c in 0..8 {
            self.max_abs_drive=self.max_abs_drive.max(s.drive[c].abs());
            self.max_abs_velocity=self.max_abs_velocity.max(s.velocity[c].abs());
            self.max_abs_call=self.max_abs_call.max(s.observations[c][0].abs());
            self.max_abs_risk=self.max_abs_risk.max(s.observations[c][1].abs());
            self.returned_upper_sum+=s.returned_upper[c];
        }
        self.clipped_components+=x.iter().map(|r|r[1..6].iter().filter(|v|**v < -1.0 || **v > 1.0).count()).sum::<usize>();
    }
    fn json(&self)->String {
        if self.states==0 {return "{\"states_observed\":0,\"steps_observed\":0,\"extrema\":null}".to_owned();}
        format!(concat!("{{\"states_observed\":{},\"steps_observed\":{},\"minimum_boundary\":{:.17e},",
            "\"maximum_boundary\":{:.17e},\"minimum_probability\":{:.17e},\"maximum_mass_error\":{:.17e},",
            "\"maximum_absolute_drive\":{:.17e},\"maximum_absolute_velocity\":{:.17e},",
            "\"maximum_absolute_call\":{:.17e},\"maximum_absolute_risk\":{:.17e},",
            "\"returned_upper_sum\":{:.17e},\"p15_clipped_components\":{},",
            "\"scope\":\"observed finite-horizon trajectory only; no global stability proof\"}}"),
            self.states,self.steps,self.min_boundary,self.max_boundary,self.min_probability,
            self.max_mass_error,self.max_abs_drive,self.max_abs_velocity,self.max_abs_call,
            self.max_abs_risk,self.returned_upper_sum,self.clipped_components)
    }
}

struct Files {
    state: BufWriter<File>, controls: BufWriter<File>, features: BufWriter<File>,
}
impl Files {
    fn new(root: &Path) -> Result<Self> {
        fs::create_dir(root)?;
        let open=|n:&str| OpenOptions::new().create_new(true).write(true).open(root.join(n));
        Ok(Self {state:BufWriter::new(open("STATE.f64le")?),
            controls:BufWriter::new(open("CONTROLS.f64le")?),
            features:BufWriter::new(open("UPPER_FEATURES.f64le")?)})
    }
    fn state(&mut self,s:&State)->p15_profile::Result<()> {
        for x in state_values(s,0..8) { self.state.write_all(&x.to_le_bytes())?; }
        Ok(())
    }
    fn step(&mut self,s:&Step,x:&Features)->p15_profile::Result<()> {
        self.state(&s.state)?;
        for value in controls(s,0..8) { self.controls.write_all(&value.to_le_bytes())?; }
        for value in x.iter().flatten() { self.features.write_all(&value.to_le_bytes())?; }
        Ok(())
    }
    fn flush(&mut self)->Result<()> {
        self.state.flush()?; self.controls.flush()?; self.features.flush()?;
        self.state.get_ref().sync_all()?; self.controls.get_ref().sync_all()?;
        self.features.get_ref().sync_all()?; Ok(())
    }
}
fn work_json(w:&Work)->String {
    format!(concat!("{{\"initial_attempts\":{},\"initial_completed\":{},",
        "\"step_attempts\":{},\"steps_completed\":{},\"completed_feature_rows\":{},",
        "\"completed_feature_products\":{},\"completed_extension_terms\":{}}}"),
        w.initial_attempts,w.initial_completed,w.step_attempts,w.steps_completed,
        w.completed_feature_rows,w.completed_feature_products,w.completed_extension_terms)
}
fn prediction(out:&Path,f:&Forward,label:usize,sample:usize,position:usize)->Result<f64> {
    let (ce,_)=data::cross_entropy(&f.logits,label);
    if !ce.is_finite() { return Err("nonfinite CE".into()); }
    let correct=data::argmax(&f.logits)==label;
    save(&out.join("PREDICTION.json"),&format!(concat!(
        "{{\"position\":{},\"sample\":{},\"label\":{},\"profile\":{},\"ce\":{:.17e},",
        "\"correct\":{},\"features\":{},\"logits\":{},\"maximum_mass_error\":{:.17e},",
        "\"minimum_probability\":{:.17e},\"event_count\":{},\"returned_upper_total\":{}}}"),
        position,sample,label,quote(f.profile),ce,correct,nums(f.features),nums(f.logits),
        f.maximum_mass_error,f.minimum_probability,nums(f.event_count),nums(f.returned_upper_total)))?;
    raw_file(&out.join("FEATURES_AND_LOGITS.f64le"),f.features.into_iter().chain(f.logits))?;
    Ok(ce)
}
fn main_run(input:&Path,out:&Path)->Result<()> {
    if out.exists() { return Err("output directory already exists".into()); }
    fs::create_dir(out)?;
    let start=Instant::now();
    let original_values=raw::<166>(&input.join("INITIAL166.f64le"))?;
    let original=Network::from_research_initializer(original_values)?;
    let mut selected=[[0.0;23];4];
    for upper in 0..4 { selected[upper]=raw::<23>(&input.join(format!("selected/cell_{}.f64le",upper+4)))?; }
    let embedded=Network226::embed_original(&original)?;
    let edited=Network226::from_fixed_edit(&original,&selected)?;
    if !embedded.frozen134_equal(&original_values) || !edited.frozen134_equal(&original_values) {
        return Err("frozen134 check failed".into());
    }
    let data= data::Data::load(&input.join("fit_inputs.bin"),5999)?;
    let sample_bytes=fs::read(input.join("samples.u32le"))?;
    if sample_bytes.len()!=256 { return Err("sample roster length".into()); }
    let mut panel=Vec::new();
    for j in 0..32 {
        let sample=u32::from_le_bytes(sample_bytes[8*j..8*j+4].try_into().unwrap()) as usize;
        let label=u32::from_le_bytes(sample_bytes[8*j+4..8*j+8].try_into().unwrap()) as usize;
        if sample!=(37*j+17)%1000 || label>=10 { return Err("fixed roster mismatch".into()); }
        let (inputs,actual_label)=data.sample(sample)?;
        if actual_label!=label || inputs.len()!=80 { return Err("original label/steps mismatch".into()); }
        panel.push((sample,label,inputs));
    }
    save(&out.join("INVOCATION.json"),&format!(
        "{{\"experiment_id\":{},\"original_profile\":{},\"new_profile\":{},\"selected_masks\":{:?},\"examples\":32,\"steps\":80,\"new_target_generation\":0,\"solver_calls\":0,\"body_vjp\":0,\"body_jvp\":0}}",
        quote(ID),quote(network::PROFILE),quote(p15_profile::PROFILE),SELECTED_MASKS))?;
    raw_file(&out.join("BASELINE166.f64le"),original_values)?;
    raw_file(&out.join("EMBEDDED226.f64le"),*embedded.parameters())?;
    raw_file(&out.join("EDITED226.f64le"),*edited.parameters())?;
    raw_file(&out.join("SELECTED92.f64le"),selected.into_iter().flatten())?;
    fs::create_dir(out.join("baseline"))?;fs::create_dir(out.join("edited"))?;
    let mut progress=OpenOptions::new().create_new(true).write(true).open(out.join("PROGRESS.jsonl"))?;
    let mut parity=OpenOptions::new().create_new(true).write(true).open(out.join("PARITY.csv"))?;
    writeln!(parity,"position,sample,completed_tick,initial_or_step_bits_equal,original_features_equal")?;
    let mut baselines=Vec::new();let mut initials=Vec::new();
    let mut base_ce_sum=0.0;let mut base_correct=0usize;
    let mut embed_work=Work::default();let mut edit_work=Work::default();
    let mut baseline_completed=0usize;
    let mut evidence_initial_completed=0usize;
    let mut baseline_feature_products=0usize;
    let mut parity_completed=0usize;
    let mut baseline_forward_wall=0.0;let mut baseline_evidence_wall=0.0;
    let mut embedding_observed_wall=0.0;let mut edited_observed_wall=0.0;
    // Finish ALL original/zero-extension parity checks before any edited CE.
    for (position,(sample,label,inputs)) in panel.iter().enumerate() {
        writeln!(progress,"{{\"phase\":\"baseline_and_embedding_start\",\"position\":{position}}}")?; progress.sync_all()?;
        let initial=original.initial_state()?; evidence_initial_completed+=1;
        let original_timer=Instant::now();
        let forward=original.forward(inputs,TraceMode::Retain)?;
        baseline_forward_wall+=original_timer.elapsed().as_secs_f64();
        let evidence_timer=Instant::now();
        baseline_completed+=1;
        if forward.trace.len()!=80 { return Err("baseline trace length".into()); }
        let root=out.join("baseline").join(format!("sample_{position:02}"));
        let mut files=Files::new(&root)?; files.state(&initial)?;
        let mut dynamics=Dynamics::default();dynamics.state(&initial);
        let mut all_features=Vec::new();
        for tick in 0..80 {
            let old=if tick==0 {&initial} else {&forward.trace[tick-1].state};
            let x=p15_profile::features_for_original_step(old,&forward.trace[tick])?;
            baseline_feature_products+=60;
            files.step(&forward.trace[tick],&x)?; dynamics.step(&forward.trace[tick],&x);all_features.push(x);
        }
        files.flush()?;
        save(&root.join("DYNAMICS.json"),&dynamics.json())?;
        base_ce_sum+=prediction(&root,&forward,*label,*sample,position)?;
        base_correct+=usize::from(data::argmax(&forward.logits)==*label);
        baseline_evidence_wall+=evidence_timer.elapsed().as_secs_f64();
        let embedding_timer=Instant::now();
        let check=embedded.forward_observed(inputs,&mut embed_work,|completed,state,step| {
            if completed==0 {
                eq(&state_values(state,0..8),&state_values(&initial,0..8),"embedding initial state mismatch")?;
            } else {
                let expected=&forward.trace[completed-1];
                eq(&state_values(state,0..8),&state_values(&expected.state,0..8),"embedding step state mismatch")?;
                eq(&controls(&step.unwrap().native,0..8),&controls(expected,0..8),"embedding step controls mismatch")?;
                eq(&step.unwrap().features.iter().flatten().copied().collect::<Vec<_>>(),
                   &all_features[completed-1].iter().flatten().copied().collect::<Vec<_>>(),"embedding features mismatch")?;
            }
            writeln!(parity,"{position},{sample},{completed},true,true")?;
            Ok(())
        })?;
        forward_eq(&forward,&check)?; parity_completed+=1;
        embedding_observed_wall+=embedding_timer.elapsed().as_secs_f64();
        initials.push(initial);baselines.push(forward);
        writeln!(progress,"{{\"phase\":\"baseline_and_embedding_complete\",\"position\":{position}}}")?;progress.sync_all()?;
    }
    parity.sync_all()?;
    save(&out.join("PARITY_PASSED.json"),&format!(
        "{{\"examples\":{},\"zero_extension\":true,\"full_step_state_controls_features_bit_equal\":true,\"final_readout_bit_equal\":true,\"teacher_forced_rows_read\":false}}",parity_completed))?;
    let mut edit_ce_sum=0.0;let mut edit_correct=0usize;let mut edit_success=0usize;
    let mut edit_failures=0usize;let mut lower_checks=0usize;let mut clips=0usize;
    for (position,(sample,label,inputs)) in panel.iter().enumerate() {
        writeln!(progress,"{{\"phase\":\"edited_start\",\"position\":{position}}}")?;progress.sync_all()?;
        let root=out.join("edited").join(format!("sample_{position:02}"));
        let mut files=Files::new(&root)?;
        let mut dynamics=Dynamics::default();
        let prior=edit_work.steps_completed;
        let mut adapter_mismatch=false;
        let edited_timer=Instant::now();
        let result=edited.forward_observed(inputs,&mut edit_work,|completed,state,step| {
            if completed==0 {
                let test=eq(&state_values(state,0..8),&state_values(&initials[position],0..8),"edited initial state mismatch");
                if test.is_err(){adapter_mismatch=true;} test?; files.state(state)?;dynamics.state(state);
            } else {
                let expected=&baselines[position].trace[completed-1];
                let actual=step.unwrap();
                let test=eq(&state_values(state,0..4),&state_values(&expected.state,0..4),"edited lower state mismatch")
                    .and_then(|_|eq(&controls(&actual.native,0..4),&controls(expected,0..4),"edited lower controls mismatch"));
                if test.is_err(){adapter_mismatch=true;} test?;
                lower_checks+=1;clips+=actual.clip_flags.iter().flatten().filter(|x|**x!=0).count();
                files.step(&actual.native,&actual.features)?;dynamics.step(&actual.native,&actual.features);
            }
            Ok(())
        });
        edited_observed_wall+=edited_timer.elapsed().as_secs_f64();
        files.flush()?;
        save(&root.join("DYNAMICS.json"),&dynamics.json())?;
        match result {
            Ok(forward)=>{
                let ce=prediction(&root,&forward,*label,*sample,position)?;
                edit_ce_sum+=ce;edit_correct+=usize::from(data::argmax(&forward.logits)==*label);
                edit_success+=1;
                save(&root.join("STATUS.json"),&format!("{{\"status\":\"complete\",\"completed_steps\":{},\"ce\":{:.17e}}}",edit_work.steps_completed-prior,ce))?;
            }
            Err(error)=>{
                edit_failures+=1;
                save(&root.join("STATUS.json"),&format!(
                    "{{\"status\":\"failed\",\"completed_steps\":{},\"partial_step_internal_work\":\"unknown\",\"adapter_mismatch\":{},\"error\":{}}}",
                    edit_work.steps_completed-prior,adapter_mismatch,quote(&error.to_string())))?;
                if adapter_mismatch || matches!(&error,Error::Io(_)) { return Err(error.into()); }
                // Numerical rejection retained; next fixed sample starts afresh.
            }
        }
        writeln!(progress,"{{\"phase\":\"edited_complete_or_failed\",\"position\":{position},\"completed_steps\":{}}}",edit_work.steps_completed-prior)?;
        progress.sync_all()?;
    }
    save(&out.join("TIMING_SCOPES.json"),&format!(
        "{{\"original_forward_wall_seconds\":{},\"original_evidence_and_prediction_wall_seconds\":{},\"embedding_forward_and_bit_parity_wall_seconds\":{},\"edited_forward_and_observer_io_wall_seconds\":{},\"scope\":\"nonidentical instrumented scopes; no throughput comparison; outer process CPU/wall recorded separately\"}}",
        baseline_forward_wall,baseline_evidence_wall,embedding_observed_wall,edited_observed_wall))?;
    let base_mean=base_ce_sum/32.0;
    let full=edit_success==32;
    let mean=if full {format!("{:.17e}",edit_ce_sum/32.0)} else {"null".to_owned()};
    let delta=if full {format!("{:.17e}",edit_ce_sum/32.0-base_mean)} else {"null".to_owned()};
    let improved=full && edit_ce_sum/32.0 < base_mean-1e-10 && edit_correct>=base_correct;
    save(&out.join("RESULT.json"),&format!(concat!(
        "{{\"experiment_id\":{},\"status\":{},\"baseline_examples\":{},\"baseline_mean_ce\":{:.17e},",
        "\"baseline_correct\":{},\"edited_completed\":{},\"edited_failures\":{},\"edited_mean_ce\":{},",
        "\"edited_minus_baseline_mean_ce\":{},\"edited_correct\":{},\"mean_ce_gate_and_nondecreasing_accuracy\":{},",
        "\"parity_examples\":{},\"lower_step_bit_checks\":{},\"actual_p15_clip_count\":{},",
        "\"original_evidence_initial_states\":{},\"baseline_feature_products\":{},",
        "\"embedding_work\":{},\"edited_work\":{},\"wall_seconds_before_final_receipt\":{},",
        "\"scope\":\"same exposed32 panel; new226 profile; no training, CE search, holdout or installation\"}}"),
        quote(ID),quote(if full {"complete"} else {"complete_with_numerical_rejections"}),baseline_completed,
        base_mean,base_correct,edit_success,edit_failures,mean,delta,edit_correct,improved,
        parity_completed,lower_checks,clips,evidence_initial_completed,baseline_feature_products,
        work_json(&embed_work),work_json(&edit_work),start.elapsed().as_secs_f64()))?;
    Ok(())
}
fn main() {
    let args=std::env::args().collect::<Vec<_>>();
    if args.len()!=4 || args[1]!="--execute-frozen-forward-once" {
        eprintln!("usage: native226 --execute-frozen-forward-once INPUTS NEW_OUTPUT");std::process::exit(2);
    }
    let output=PathBuf::from(&args[3]);
    if let Err(error)=main_run(Path::new(&args[2]),&output) {
        if output.is_dir() {
            let _=save(&output.join("FAILED.json"),&format!(
                "{{\"experiment_id\":{},\"error\":{},\"partial_evidence_retained\":true,\"automatic_retry\":false}}",
                quote(ID),quote(&error.to_string())));
        }
        eprintln!("{error}");std::process::exit(1);
    }
}
