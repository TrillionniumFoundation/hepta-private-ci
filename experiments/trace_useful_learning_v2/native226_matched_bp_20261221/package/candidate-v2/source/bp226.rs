//! Explicit bounded qualification or exposed-training diagnostic, never default run.
#![forbid(unsafe_code)]
#[path="reference/hcsn_qvi.rs"] mod hcsn_qvi;
#[path="reference/reflected_ops.rs"] mod reflected_ops;
#[path="reference/network.rs"] mod network;
#[path="reference/data.rs"] mod data;
#[path="reference/reverse_law.rs"] mod reverse_law;
#[path="reference/reverse_phase.rs"] mod reverse_phase;
mod p15_profile;
use p15_profile::{Coefficients, Network226, Work, GAIN_MIN};
use p15_profile::reverse::{Linearization226, Gradient92, projected_step92};
use network::{Network, Forward, TraceMode, Step};
use hcsn_qvi::{State, CELLS};
use std::path::{Path,PathBuf};
use std::fs::{self,File,OpenOptions};
use std::io::Write;
use std::time::Instant;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const H: [f64;2] = [1e-5,1e-6];
const ABS: f64 = 2e-6;
const REL: f64 = 2e-3;
const UPDATES: usize = 24;
const RATE: f64 = 0.01;
fn quote(s:&str)->String {
    let mut out=String::from("\"");
    for c in s.chars() { match c {
        '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
        '\n'=>out.push_str("\\n"), '\r'=>out.push_str("\\r"),
        '\t'=>out.push_str("\\t"),
        c if c<' '=>out.push_str(&format!("\\u{:04x}",c as u32)),
        c=>out.push(c),
    }}
    out.push('"'); out
}
fn create(path:&Path)->Result<File> {
    Ok(OpenOptions::new().write(true).create_new(true).open(path)?)
}
fn save(path:&Path,text:&str)->Result<()> {
    let mut f=create(path)?; f.write_all(text.as_bytes())?; f.write_all(b"\n")?;f.sync_all()?;Ok(())
}
fn parameters(path:&Path, model:&Network226)->Result<()> {
    let mut f=create(path)?;
    for x in model.parameters(){f.write_all(&x.to_le_bytes())?;}f.sync_all()?;Ok(())
}
struct Ledger {
    out: PathBuf, log: File, start: Instant,
    forward_attempts:u64, forward_completed:u64, original166_forwards:u64,
    vjp_attempts:u64,vjp_completed:u64,reverse_steps:u64,models:u64,
    work: Work, checks:u64,failed_checks:u64,
}
impl Ledger {
    fn new(out:&Path)->Result<Self>{
        fs::create_dir(out)?;
        Ok(Self { out:out.to_owned(),log:create(&out.join("EVENTS.jsonl"))?,
            start:Instant::now(),forward_attempts:0,forward_completed:0,
            original166_forwards:0,vjp_attempts:0,vjp_completed:0,reverse_steps:0,
            models:0,work:Work::default(),checks:0,failed_checks:0 })
    }
    fn event(&mut self,kind:&str,extra:&str)->Result<()>{
        writeln!(self.log,"{{\"kind\":{},\"elapsed_seconds\":{}{} }}",
            quote(kind),self.start.elapsed().as_secs_f64(),extra)?;
        self.log.flush()?;Ok(())
    }
    fn check(&mut self,name:&str,passed:bool,extra:&str)->Result<()>{
        self.checks+=1;if !passed {self.failed_checks+=1;}
        self.event("check",&format!(",\"name\":{},\"passed\":{}{}",quote(name),passed,extra))
    }
    fn finish(&mut self,mode:&str,result:&Result<()>)->Result<()>{
        let text=format!(
            "{{\"schema\":\"hepta.native226.bp92.result.v1\",\"mode\":{},\"status\":{},\"error\":{},\
            \"wall_seconds_before_result_write\":{},\"forward_attempts\":{},\"forward_completed\":{},\
            \"original166_forwards\":{},\"vjp_attempts\":{},\"vjp_completed\":{},\"reverse_steps\":{},\
            \"models_constructed\":{},\"initial_attempts\":{},\"initial_completed\":{},\
            \"step_attempts\":{},\"steps_completed\":{},\"feature_rows\":{},\"feature_products\":{},\
            \"extension_terms\":{},\"checks\":{},\"failed_checks\":{},\
            \"fresh_confirmation\":false,\"new_direct_targets\":0,\
            \"cpu_and_rss\":\"external managed-run receipt, not inferred from wall\"}}",
            quote(mode),quote(if result.is_err(){"FAIL"}else if mode=="qualify"{"PASS"}else{"COMPLETE"}),
            result.as_ref().err().map(|e|quote(&e.to_string())).unwrap_or("null".into()),
            self.start.elapsed().as_secs_f64(),self.forward_attempts,self.forward_completed,
            self.original166_forwards,self.vjp_attempts,self.vjp_completed,self.reverse_steps,
            self.models,self.work.initial_attempts,self.work.initial_completed,
            self.work.step_attempts,self.work.steps_completed,self.work.completed_feature_rows,
            self.work.completed_feature_products,self.work.completed_extension_terms,
            self.checks,self.failed_checks);
        self.log.sync_all()?;save(&self.out.join("RESULT.json"),&text)
    }
}
fn linearize<'a>(model:&'a Network226,x:&'a [[f64;5]],l:&mut Ledger)
    -> Result<Linearization226<'a>> {
    l.forward_attempts+=1;
    let started=Instant::now();
    let result=Linearization226::new(model,x,&mut l.work);
    if result.is_ok(){l.forward_completed+=1;}
    l.event("retained_forward",&format!(",\"completed\":{},\"seconds\":{}",
        result.is_ok(),started.elapsed().as_secs_f64()))?;
    Ok(result?)
}
fn reverse(lin:&Linearization226<'_>,label:usize,l:&mut Ledger)->Result<(f64,Gradient92)>{
    let (ce,seed)=data::cross_entropy(&lin.primal().logits,label);
    if !ce.is_finite(){return Err("nonfinite CE".into());}
    l.vjp_attempts+=1;
    let started=Instant::now(); let result=lin.pullback92(&seed);
    if let Ok(g)=&result {l.vjp_completed+=1;l.reverse_steps+=g.reverse_steps as u64;}
    l.event("reverse92",&format!(",\"completed\":{},\"seconds\":{}",
        result.is_ok(),started.elapsed().as_secs_f64()))?;
    Ok((ce,result?))
}
fn model(original:&Network,theta:&Coefficients,l:&mut Ledger)->Result<Network226>{
    let start=Instant::now();let result=Network226::from_fixed_edit(original,theta);
    if result.is_ok(){l.models+=1;}
    l.event("construct226",&format!(",\"completed\":{},\"seconds\":{}",
        result.is_ok(),start.elapsed().as_secs_f64()))?;Ok(result?)
}
// These are the explicit Rust numerical piece selectors read in the pinned
// source, NOT a claim to enumerate libm internals or all floating-point effects.
// Velocity sign is deliberately NOT a selector: the actual law rates are linear
// in MU-v, with no sign-dependent upwind switch.
fn piece_codes(old:&State,s:&p15_profile::ControlStep)->Vec<i64> {
    use hcsn_qvi::{MU,SIGMA,R,RESET,SPACING,LENGTH};
    let diffusion=0.5*SIGMA*SIGMA;
    let discriminant=(MU*MU+4.0*diffusion*R).sqrt();
    let kp=(-MU+discriminant)/(2.0*diffusion);
    let km=-R/(diffusion*kp);
    let mut out:Vec<i64>=s.clip_flags.iter().flatten().map(|x|*x as i64).collect();
    for c in 0..CELLS {
        let y=RESET-old.boundary[c];
        out.push(i64::from((kp*y).abs()>0.5));
        out.push(i64::from((km*y).abs()>0.5));
        out.push(i64::from(y<=0.5*LENGTH));
        out.push(i64::from(s.native.drive[c]>=0.0));
        out.push(i64::from(network::sigmoid(s.native.drive[c])<=0.5));
        out.push(((RESET-s.native.state.boundary[c])/SPACING-0.5).floor() as i64);
    }
    out
}
fn actual_piece_signature(lin:&Linearization226<'_>)->Vec<i64>{
    let mut result=Vec::new();
    for (t,s) in lin.steps().iter().enumerate(){
        let old=if t==0 {lin.initial()} else {&lin.steps()[t-1].native.state};
        result.extend(piece_codes(old,s));
    }
    result
}

fn probe(net:&Network226,x:&[[f64;5]],label:usize,l:&mut Ledger)
    ->Result<(f64,Vec<i64>,usize)>{
    l.forward_attempts+=1;
    let mut signature=Vec::new();let mut endpoints=0;
    let mut previous:Option<State>=None;let mut velocity_sign_counts=[0_u64;3];
    let start=Instant::now();
    let result=net.forward_observed(x,&mut l.work,|_,state,controlled|{
        if let Some(s)=controlled {
            let old=previous.as_ref().ok_or(p15_profile::Error::Invalid("missing probe old state"))?;
            signature.extend(piece_codes(old,s));
            for v in s.native.velocity {velocity_sign_counts[if v<0.0{0}else if v>0.0{2}else{1}]+=1;}
            endpoints+=s.features.iter().map(|r|r[1..6].iter().filter(|x|x.abs()==1.0).count()).sum::<usize>();
        }previous=Some(state.clone());Ok(())
    });
    if result.is_ok(){l.forward_completed+=1;}
    l.event("probe_forward",&format!(",\"completed\":{},\"seconds\":{},\"velocity_sign_counts_negative_zero_positive\":{:?}",
        result.is_ok(),start.elapsed().as_secs_f64(),velocity_sign_counts))?;
    let (ce,_)=data::cross_entropy(&result?.logits,label);
    if !ce.is_finite(){return Err("nonfinite probe CE".into());}
    Ok((ce,signature,endpoints))
}
fn state_bits(s:&State)->Vec<u64>{
    let mut v=Vec::new();
    for c in 0..CELLS {
        v.push(s.boundary[c].to_bits());
        v.extend(s.active[c].iter().map(|x|x.to_bits()));
        v.extend(s.age[c].iter().map(|x|x.to_bits()));v.push(s.escape[c].to_bits());
    }v
}
fn step_bits(s:&Step)->Vec<u64>{
    let mut v=state_bits(&s.state);
    v.extend(s.observations.iter().flatten().map(|x|x.to_bits()));
    for a in [&s.drive,&s.target,&s.velocity,&s.events,&s.returned_upper]{
        v.extend(a.iter().map(|x|x.to_bits()));
    }v
}
fn final_bits(f:&Forward)->Vec<u64>{
    let mut v=state_bits(&f.state);
    for a in [&f.features[..],&f.logits[..],&f.event_count[..],&f.returned_upper_total[..]]{
        v.extend(a.iter().map(|x|x.to_bits()));
    }
    v.push(f.maximum_mass_error.to_bits());v.push(f.minimum_probability.to_bits());v
}
fn derivative_check(l:&mut Ledger,name:&str,ad:f64,fd:f64,h:f64,same_piece:bool)->Result<()>{
    let error=(ad-fd).abs(); let limit=ABS+REL*ad.abs().max(fd.abs());
    l.check(name,ad.is_finite()&&fd.is_finite()&&error<=limit&&same_piece,
        &format!(",\"analytic\":{ad},\"finite_difference\":{fd},\"h\":{h},\"abs_error\":{error},\"limit\":{limit},\"same_declared_numerical_piece\":{same_piece}"))
}
fn qualify(original:&Network,data:&data::Data,l:&mut Ledger)->Result<()>{
    let (x,label)=data.sample(17)?;
    let baseline=Network226::embed_original(original)?;l.models+=1;
    let initial_coeff=baseline.coefficients();
    // No adaptive step shrink or replacement sample: fail this frozen qualification.
    if initial_coeff.iter().any(|r|r[6]<=GAIN_MIN+2e-5||r[7]<=GAIN_MIN+2e-5){
        return Err("original gain too close to bound for frozen central steps".into());
    }
    for mode in 0..2 {
        let mut theta=initial_coeff;
        if mode==1 {
            for u in 0..4 {for k in 0..15 {
                theta[u][8+k]=(if (u+k)%2==0 {1.0}else{-1.0})*0.02*(k+1) as f64/15.0;
            }}
        }
        let net=model(original,&theta,l)?;
        let lin=linearize(&net,&x,l)?;
        if mode==0 {
            l.original166_forwards+=1;
            let start=Instant::now();let old=original.forward(&x,TraceMode::Retain)?;
            l.event("original166_parity_forward",&format!(",\"seconds\":{}",start.elapsed().as_secs_f64()))?;
            let old_initial=original.initial_state()?;
            l.check("zero_extension_initial",state_bits(&old_initial)==state_bits(lin.initial()),"")?;
            l.check("zero_extension_final",final_bits(&old)==final_bits(lin.primal()),"")?;
            let full_trace = x.len()==80 && old.trace.len()==80 && lin.steps().len()==80
                && old.trace.len()==lin.steps().len() && lin.steps().len()==x.len();
            l.check("complete_80_step_parity_coverage",full_trace,
                &format!(",\"inputs\":{},\"original_trace\":{},\"retained_steps\":{}",x.len(),old.trace.len(),lin.steps().len()))?;
            if !full_trace {return Err("parity requires exactly80 actual steps before zip".into());}
            for (t,(a,b)) in old.trace.iter().zip(lin.steps()).enumerate(){
                l.check("zero_extension_step",step_bits(a)==step_bits(&b.native),
                    &format!(",\"tick\":{t}"))?;
            }
        }
        let (_,gradient)=reverse(&lin,label,l)?;
        let signature=actual_piece_signature(&lin);
        l.check("no_clip_endpoints",gradient.clip_endpoint_visits==0,&format!(",\"mode\":{mode}"))?;
        let new_signal=gradient.coefficients.iter().flat_map(|r|r[8..].iter()).any(|x|*x!=0.0);
        l.check("new60_receive_gradient",new_signal,&format!(",\"mode\":{mode}"))?;
        save(&l.out.join(format!("GRADIENT_MODE{mode}.json")),
            &format!("{:?}",gradient.coefficients))?;
        for u in 0..4 {for c in 0..23 {for h in H {
            let mut plus=theta;let mut minus=theta;plus[u][c]+=h;minus[u][c]-=h;
            let a=model(original,&plus,l)?;let b=model(original,&minus,l)?;
            let (av,asig,ae)=probe(&a,&x,label,l)?;let (bv,bsig,be)=probe(&b,&x,label,l)?;
            derivative_check(l,&format!("coordinate_mode{mode}_u{u}_c{c}"),
                gradient.coefficients[u][c],(av-bv)/(2.0*h),h,
                asig==signature&&bsig==signature&&ae==0&&be==0)?;
        }}}
        let direction:Coefficients=std::array::from_fn(|u|std::array::from_fn(|c|
            (((7*(u*23+c)+3)%11) as f64-5.0)/5.0));
        let ad=gradient.coefficients.iter().flatten().zip(direction.iter().flatten()).map(|(a,b)|a*b).sum();
        for h in H {
            let plus=std::array::from_fn(|u|std::array::from_fn(|c|theta[u][c]+h*direction[u][c]));
            let minus=std::array::from_fn(|u|std::array::from_fn(|c|theta[u][c]-h*direction[u][c]));
            let a=model(original,&plus,l)?;let b=model(original,&minus,l)?;
            let (av,asig,ae)=probe(&a,&x,label,l)?;let (bv,bsig,be)=probe(&b,&x,label,l)?;
            derivative_check(l,&format!("direction_mode{mode}"),ad,(av-bv)/(2.0*h),h,
                asig==signature&&bsig==signature&&ae==0&&be==0)?;
        }
        l.check("nonfinite_seed_rejected",lin.pullback92(&[f64::NAN;10]).is_err(),"")?;
    }
    // Feasible one-sided gain derivatives at the exact original bound, no softplus.
    let mut floor=initial_coeff;
    for row in &mut floor {row[6]=GAIN_MIN;row[7]=GAIN_MIN;}
    let net=model(original,&floor,l)?;let lin=linearize(&net,&x,l)?;
    let (base_ce,g)=reverse(&lin,label,l)?;let signature=actual_piece_signature(&lin);
    l.check("floor_no_clip_endpoints",g.clip_endpoint_visits==0,"")?;
    for u in 0..4 {for c in [6,7] {for h in H {
        let mut theta=floor;theta[u][c]+=h;let a=model(original,&theta,l)?;
        let (v,sig,e)=probe(&a,&x,label,l)?;
        derivative_check(l,&format!("floor_u{u}_c{c}"),g.coefficients[u][c],
            (v-base_ce)/h,h,sig==signature&&e==0)?;
    }}}
    let projected=projected_step92(original,&net,&[[1.0;23];4],RATE)?;l.models+=1;
    l.check("projection_exact_gain_floor",projected.coefficients().iter().all(|r|
        r[6].to_bits()==GAIN_MIN.to_bits()&&r[7].to_bits()==GAIN_MIN.to_bits()),"")?;
    l.check("projection_preserves134",projected.frozen134_equal(original.parameters()),"")?;
    let mut bad=floor;bad[0][6]=0.0;
    l.check("invalid_gain_rejected",Network226::from_fixed_edit(original,&bad).is_err(),"")?;
    l.check("invalid_gradient_rejected",projected_step92(original,&net,&[[f64::NAN;23];4],RATE).is_err(),"")?;
    let mut empty_work=Work::default();
    l.check("empty_sequence_rejected",Linearization226::new(&net,&[],&mut empty_work).is_err(),"")?;
    l.check("complete_Q_work_counts",l.forward_completed==763 && l.original166_forwards==1
        && l.vjp_completed==3 && l.reverse_steps==240,
        &format!(",\"actual_226_forwards\":{},\"actual_166_forwards\":{},\"actual_vjps\":{},\"actual_reverse_steps\":{}",
            l.forward_completed,l.original166_forwards,l.vjp_completed,l.reverse_steps))?;
    if l.failed_checks!=0{return Err("frozen numerical qualification failed; all completed rows retained".into());}
    Ok(())
}
fn train(original:&Network,data:&data::Data,l:&mut Ledger)->Result<()>{
    let mut net=Network226::embed_original(original)?;l.models+=1;
    parameters(&l.out.join("PARAMETERS_00.f64le"),&net)?;
    for update in 0..UPDATES {
        let mut mean_gradient=[[0.0;23];4];let mut ce=0.0;let mut correct=0;
        for j in 0..32 {
            let index=(37*j+17)%1000;let (x,label)=data.sample(index)?;
            let lin=linearize(&net,&x,l)?;
            let (loss,g)=reverse(&lin,label,l)?;
            ce+=loss;correct+=usize::from(data::argmax(&lin.primal().logits)==label);
            for u in 0..4 {for c in 0..23 {mean_gradient[u][c]+=g.coefficients[u][c];}}
            l.event("training_sample",&format!(",\"update\":{update},\"position\":{index},\"label\":{label},\"ce\":{loss},\"clip_endpoints\":{}",g.clip_endpoint_visits))?;
        }
        for row in &mut mean_gradient {for x in row {*x/=32.0;}}
        save(&l.out.join(format!("GRADIENT_UPDATE_{update:02}.json")),&format!("{:?}",mean_gradient))?;
        l.event("pre_update_panel",&format!(",\"update\":{update},\"mean_ce\":{},\"correct\":{correct}",ce/32.0))?;
        let start=Instant::now();
        net=projected_step92(original,&net,&mean_gradient,RATE)?;l.models+=1;
        l.event("project_and_reconstruct",&format!(",\"update\":{update},\"seconds\":{}",start.elapsed().as_secs_f64()))?;
        parameters(&l.out.join(format!("PARAMETERS_{:02}.f64le",update+1)),&net)?;
    }
    let mut ce=0.0;let mut correct=0;
    for j in 0..32 {
        let index=(37*j+17)%1000;let (x,label)=data.sample(index)?;
        l.forward_attempts+=1;let start=Instant::now();
        let result=net.forward_observed(&x,&mut l.work,|_,_,_|Ok(()));
        if result.is_ok(){l.forward_completed+=1;}
        l.event("endpoint_forward",&format!(",\"position\":{index},\"completed\":{},\"seconds\":{}",result.is_ok(),start.elapsed().as_secs_f64()))?;
        let f=result?;let loss=data::cross_entropy(&f.logits,label).0;
        if !loss.is_finite(){return Err("nonfinite endpoint CE".into());}
        ce+=loss;correct+=usize::from(data::argmax(&f.logits)==label);
        l.event("endpoint_prediction",&format!(",\"position\":{index},\"label\":{label},\"ce\":{loss},\"predicted\":{},\"logits\":{:?}",data::argmax(&f.logits),f.logits))?;
    }
    save(&l.out.join("ENDPOINT.json"),&format!("{{\"updates\":24,\"rows\":32,\"mean_ce\":{},\"correct\":{correct},\"fresh_confirmation\":false,\"selected_by_ce\":false}}",ce/32.0))?;
    l.check("complete_T_work_counts",l.forward_completed==800 && l.original166_forwards==0
        && l.vjp_completed==768 && l.reverse_steps==61440,
        &format!(",\"actual_226_forwards\":{},\"actual_166_forwards\":{},\"actual_vjps\":{},\"actual_reverse_steps\":{}",
            l.forward_completed,l.original166_forwards,l.vjp_completed,l.reverse_steps))?;
    if l.failed_checks!=0{return Err("training diagnostic completion counts failed; actual prefix retained".into());}
    Ok(())
}
fn run(mode:&str,input:&Path,l:&mut Ledger)->Result<()>{
    let data=data::Data::load(&input.join("fit_inputs.bin"),5999)?;
    let roster=fs::read(input.join("samples.u32le"))?;
    if roster.len()!=32*8{return Err("wrong frozen roster length".into());}
    for j in 0..32 {
        let i=u32::from_le_bytes(roster[j*8..j*8+4].try_into().unwrap()) as usize;
        let y=u32::from_le_bytes(roster[j*8+4..j*8+8].try_into().unwrap()) as usize;
        if i!=(37*j+17)%1000||data.sample(i)?.1!=y{return Err("frozen original roster mismatch".into());}
    }
    let start=Instant::now();
    let original=Network::from_research_initializer(data::read_initializer(&input.join("INITIAL166.f64le"))?)?;
    l.event("original166_constructor",&format!(",\"seconds\":{}",start.elapsed().as_secs_f64()))?;
    match mode { "qualify"=>qualify(&original,&data,l),
        "train-exposed"=>train(&original,&data,l),_=>Err("explicit frozen mode required".into()) }
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    if args.len()!=4 || !matches!(args[1].as_str(),"qualify"|"train-exposed"){
        eprintln!("usage: bp226 (qualify|train-exposed) INPUT_DIR NEW_OUTPUT_DIR");
        std::process::exit(2);
    }
    let mut ledger=match Ledger::new(Path::new(&args[3])) {Ok(x)=>x,Err(e)=>{eprintln!("{e}");std::process::exit(2);}};
    let result=run(&args[1],Path::new(&args[2]),&mut ledger);
    if let Err(e)=ledger.finish(&args[1],&result){eprintln!("evidence finish failed: {e}");std::process::exit(1);}
    if let Err(e)=result{eprintln!("diagnostic failed: {e}");std::process::exit(1);}
}
