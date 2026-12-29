//! Offline codex-hepta-intelligence integration test. No production dependency changes.
use codex_hepta_learning_artifacts as art;
use art::LearningIterationObservationV1 as Obs;
use art::LearningIterationCoordinatorV1 as Coordinator;
use art::CellParameterBundleOwnerV1 as Owner;
use art::CellParameterBundleV1 as Parameters;
use art::CellCompatibilityBundleV1 as Bundle;
use art::CellParameterBundleReceiptV1 as Ack;
use codex_hepta_neuron::*;
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1,
    build_neuron_feature_receipt_v1,verify_neuron_feature_receipt_v1,
};
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_types::{AuthorityPosture,Digest32,Generation,StableId};
use std::fs;
use std::io::Write;
use std::process::{self,Command,Stdio};
use std::time::{Duration,Instant};

const Q:i64=1<<24;
const BASE:&str="4a9cde1eebc4a166e6800dd743807de22476a3dfcb20fe49be3af20523d9dd1d";
const ROLE:&str="HCSN_CONSUMER_ROLE";
const RULE:&str="hcsn.pred.row8.scale-075.offset-0225";
const EXAMPLE:&str="independent_cell_consumer";
fn checked<T,E:std::fmt::Debug>(v:Result<T,E>)->T {v.expect("offline fixture")}
fn id(s:&str)->StableId {checked(StableId::new(s))}
fn sha(b:&[u8])->Digest32 {Digest32::of_bytes(b)}
fn d(s:&str)->Digest32 {sha(s.as_bytes())}
fn gen_of(n:u64)->Generation {checked(Generation::new(n))}
fn join(tag:&str,parts:&[Digest32])->Digest32 {
    let mut b=tag.as_bytes().to_vec();
    for part in parts {b.extend_from_slice(part.as_array());}
    sha(&b)
}
fn put(name:&str,raw:&[u8]){
    let mut out=checked(fs::OpenOptions::new().write(true).create_new(true).open(name));
    checked(out.write_all(raw));checked(out.sync_all());
}
fn read(name:&str)->Vec<u8>{checked(fs::read(name))}

struct Dense {
    d: usize, layers: usize,
    input: Vec<f32>, blocks: Vec<(Vec<f32>,Vec<f32>)>,
    heads: [Vec<f32>;2], initial: [i64;2],
}

fn hash_f32(row: &[f32]) -> String {
    let b = row.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<_>>();
    Digest32::of_bytes(&b).to_string()
}


fn project(w:&[f32],b:&[f32],x:&[f32])->Vec<f32> {
    let d=x.len();
    assert_eq!(w.len()%d,0);
    assert!(b.is_empty() || b.len()==w.len()/d);
    w.chunks_exact(d).enumerate().map(|(i,row)| {
        let mut dot=0_f32;
        for (p,v) in row.iter().zip(x) {dot+=p*v;}
        dot+if b.is_empty(){0.0}else{b[i]}
    }).collect()
}

// Independent coefficient path using F64 transcendental operations. Preserve Q24 rounding.
fn step(drive:f32, clock:f32, pair:&mut [i64;2]) {
    let x=0.825-f64::from(drive);
    let y=x.max(0.0);
    let z=(-y).exp();
    let gap=-(-y).exp_m1();
    let call=gap*gap*((469./2474.)*(2.+z)+(2944./11133.)*(3.+2.*z+z*z))
              +(640./3711.)*(y*(-4.*y).exp()-gap);
    let put=(1.+3.*y)*(-3.*y).exp();
    let hit=if x>=0. { (0.625+0.5*y)*z*z } else { 1.-0.375*(2.*x).exp() };
    let dt=0.05+0.95/(1.+(-f64::from(clock).clamp(-50.,50.)).exp());
    let rate=0.5+hit;
    let eq=0.5/rate;
    let (db,da)=((-0.75*dt).exp(),(-rate*dt).exp());
    let r=(rate-0.75).abs()*dt;
    let blend=if r>0. {-(-r).exp_m1()/r} else {1.};
    let g=0.1875*hit*dt*db.max(da)*blend;
    let steady=(3.*call.clamp(0.,1.)+9.*put+4.*eq*hit)/16.;
    let [db,g,rb,da,ra]=[db,g,(1.-db)*steady-g*eq,da,(1.-da)*eq]
        .map(|v| {assert!(v.is_finite() && v>=0.); (v*Q as f64).floor() as i64});
    assert!(db+g+rb<=Q && da+ra<=Q && (db+g).max(da)<=Q*122/125);
    let [b,a]=*pair;
    *pair=[(db*b+g*a+Q/2)/Q+rb,(da*a+Q/2)/Q+ra];
    assert!(pair.iter().all(|v|(0..=Q).contains(v)));
}

impl Dense {
    fn run(&self,x:&[i64],state:&mut [[i64;2]],generation:usize) -> [f32;28] {
        assert_eq!(state.len(),self.layers*self.d);
        assert_eq!(x.len(),32);
        let xf=x.iter().map(|v|*v as f32/Q as f32).collect::<Vec<_>>();
        let mut h=project(&self.input,&[],&xf);
        let b0=self.initial[0] as f32/Q as f32;
        let gain=0.25/(self.layers as f32).sqrt();
        for (l,group) in self.blocks.chunks_exact(4).enumerate() {
            let affine=|j:usize,u:&[f32]|project(&group[j].0,&group[j].1,u);
            let drive=affine(0,&h);
            let clock=affine(1,&h);
            let gate=affine(2,&h);
            let mut mix=vec![0_f32;self.d];
            for i in 0..self.d {
                let p=&mut state[l*self.d+i];
                step(drive[i],clock[i],p);
                mix[i]=(p[0] as f32*(6./Q as f32)-6.*b0)/(1.+(-gate[i].clamp(-50.,50.)).exp());
            }
            let y=affine(3,&mix);
            for (a,b) in h.iter_mut().zip(y) { *a+=gain*b; }
        }
        h.push(1.);
        let scores=project(&self.heads[generation],&[],&h);
        assert!(scores.iter().all(|v|v.is_finite()));
        checked(scores.try_into())
    }
}

struct Event(Vec<i64>);

impl Event {
    fn bytes(&self)->Vec<u8> { self.0.iter().flat_map(|v|v.to_be_bytes()).collect() }
}
impl CellInputEncoderV1 for Event {
    fn encode(&self,r:&CellEncodingRequestV1<'_>)->Result<CellEncodedInputV1,CellExecutionError>{
        if self.0.len()!=40 || r.observation!=self.bytes().as_slice() ||
           !self.0[..32].iter().all(|v|(-Q..=Q).contains(v)) {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1{encoder_digest:r.encoder_digest,feature_vector_q24:self.0.clone(),
                                consumed_bytes:r.observation.len(),truncated_bytes:0})
    }
}

struct PhysicalPort<'a> {
    runtime: &'a NeuronRuntimeConfigV1,
    expected: &'a Event,
    model: &'a Dense,
    state: Vec<[i64;2]>,
    generation: usize,
    scores: Option<[f32;28]>,
    saved: Option<NeuronFeatureReceiptV1>,
    lose_reply: bool,
    reads: u32,
}

impl NeuronInferenceControlPort for PhysicalPort<'_> {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)
        ->Result<NeuronFeatureReceiptV1,NeuronModelError>{
        let c=self.runtime;
        if self.saved.is_some() || self.scores.is_some()
            || r.generation!=c.generation || r.model_id!=c.model_id
            || r.encoder_digest!=c.encoder_digest || r.weights_digest!=c.weights_digest
            || r.head_digest!=c.head_digest || r.expected_output_width!=8
            || r.feature_vector_q24!=self.expected.0 || r.feature_vector_q24.len()!=40 {
            return Err(NeuronModelError::Rejected);
        }
        let runtime=NeuronModelRuntimeTupleV1{
            model_id:c.model_id.clone(), model_manifest_digest:c.model_manifest_digest,
            weights_digest:c.weights_digest, tokenizer_digest:c.tokenizer_digest,
            preprocessor_digest:c.preprocessor_digest, quantization_digest:c.quantization_digest,
            runtime_digest:c.runtime_digest,device_digest:c.device_digest,
        };
        let scores=self.model.run(&r.feature_vector_q24[..32],&mut self.state,self.generation);
        self.scores=Some(scores);
        let observation=NeuronFeatureObservationV1{
            encoder_digest:c.encoder_digest,head_digest:c.head_digest,
            drive_q24:scores[..8].iter().map(|s|(*s*Q as f32).round() as i64).collect(),
            prediction_q24:r.feature_vector_q24[32..].to_vec(),
            // These four values are the host test policy's fixture fields only.
            observed_memory_bytes:4096, transient_allocation_bytes:4096,
            queue_age_micros:3,latency_micros:20,status:NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt=checked(build_neuron_feature_receipt_v1(r,runtime,observation));
        assert_eq!(receipt.authority,AuthorityPosture::DENY_ALL);
        let mut wrong=r.clone();
        wrong.feature_vector_q24[8]^=1;
        assert!(verify_neuron_feature_receipt_v1(&wrong,&receipt).is_err());
        self.saved=Some(receipt.clone());
        if self.lose_reply {return Err(NeuronModelError::Indeterminate);}
        Ok(receipt)
    }
}


fn compact() -> Dense {
    let raw = include_str!("compact.hex").trim().as_bytes();
    assert_eq!(raw.len(), 49384);
    let data: Vec<u8> = raw.chunks_exact(2).map(|p| {
        checked(u8::from_str_radix(checked(std::str::from_utf8(p)), 16))
    }).collect();
    assert_eq!(Digest32::of_bytes(&data).to_string(),
        "e59b2a8753c90408796dc9a08478500a1e951cba02b7658236b9cef86931992d");
    let values: Vec<f32> = data.chunks_exact(4)
        .map(|p| f32::from_le_bytes([p[0],p[1],p[2],p[3]])).collect();
    let (d,layers) = (192_usize, 6_usize);
    let (book,head) = values.split_at(4*d+1);
    let basis = |i: usize,j: usize| book[if j==0 {4*d} else {((2*i+1)*j)%(4*d)}];
    let phase = |i:usize| if (i*73+i*i*17)%199<99 {1_f32} else {-1_f32};
    let mut input = Vec::with_capacity(d*32);
    for i in 0..d {
        for j in 0..32 { input.push(basis(i,j)*phase(i)*((d as f64).sqrt()/4.) as f32); }
    }
    let mut blocks = Vec::new();
    for block in 0..4*layers {
        let s = block+1;
        let site = block%4;
        let mut w = Vec::with_capacity(d*d);
        let mut b = Vec::with_capacity(d);
        for i in 0..d {
            let a = (d+i-(17*s+1)%d)%d;
            for j in 0..d {
                let k = (d+j-(31*s+3)%d)%d;
                let v = if site==3 {basis(k,a)} else {basis(a,k)};
                w.push(v*phase((d+i-(13*s)%d)%d)*phase((j+7*s)%d)
                         *[0.25_f32,0.125,0.25,1.][site]);
            }
            let t = (((i+37*(block/4))%d) as f64+0.5)/(d as f64);
            b.push(match site {1 => -2.5+4.*t, 2 => 0.25-0.5*t, _ => 0.} as f32);
        }
        blocks.push((w,b));
    }
    let mut changed = head.to_vec();
    for v in &mut changed[8*(d+1)..9*(d+1)] { *v *= 0.75; }
    changed[9*(d+1)-1] += 0.225;
    assert_eq!(hash_f32(&changed), "b74434a8898d14bcd3bbba4e1c41504bbfcf58a30fd702228cf47ed2b56d3361");
    Dense { d, layers, input, blocks, heads: [head.to_vec(), changed], initial:[4596297,11996549] }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ModelId { core: Digest32, head: Digest32, weights: Digest32 }

// The input model is immutably borrowed for the lifetime of the inspected identities.
struct Loaded<'a> { model:&'a Dense, ids:[ModelId;2] }

fn inspect<'a>(m:&'a Dense, base:&str) -> Loaded<'a> {
    // This test also checks that the actual expanded stream matches the frozen manifest.
    let mut stream = Vec::with_capacity(m.input.len()+4*m.layers*m.d*(m.d+1)+28*(m.d+1));
    stream.extend_from_slice(&m.input);
    for (w,b) in &m.blocks { stream.extend_from_slice(w); stream.extend_from_slice(b); }
    let mut identity = b"dense.state.v1".to_vec();
    for n in [m.d as u64, m.layers as u64, m.initial[0] as u64, m.initial[1] as u64] {
        identity.extend_from_slice(&n.to_be_bytes());
    }
    identity.extend_from_slice(hash_f32(&stream).as_bytes());
    let core = Digest32::of_bytes(&identity);
    stream.extend_from_slice(&m.heads[0]);
    assert_eq!(hash_f32(&stream),base);
    drop(stream);
    let ids=[0_usize,1].map(|k| {
        let head = hash_f32(&m.heads[k]);
        ModelId {
            core, head: checked(head.parse()),
            weights: Digest32::of_bytes(format!("hcsn.full.v1:{base}:{head}").as_bytes()),
        }
    });
    Loaded{model:m,ids}
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Memory { pairs: Vec<[i64;2]>, previous: [i64;8] }

impl Memory {
    fn cold(m:&Dense)->Self { Self { pairs:vec![m.initial; m.layers*m.d],previous:[0;8] } }

    fn bytes(&self)->Vec<u8> {
        let mut b = Vec::with_capacity(8*self.pairs.len()+32);
        for &n in self.pairs.iter().flatten() {
            assert!((0..=Q).contains(&n));
            b.extend_from_slice(&(n as u32).to_be_bytes());
        }
        for n in self.previous {
            assert!((-8*Q..=8*Q).contains(&n));
            b.extend_from_slice(&(n as i32).to_be_bytes());
        }
        b
    }

}

struct Session<'a> {
    model:&'a Dense, index:usize, def:CellDefinitionV1, input:CellStepInputV1,
    owner:CellPartitionOwnerV1, memory:Memory,
}

impl Session<'_> {
    fn tick(&mut self,t:usize,event:&[i64;32])->(CellDecisionReceiptV1,[f32;28]) {
        let mut values=event.to_vec();
        values.extend_from_slice(&self.memory.previous);
        let encoder=Event(values);
        let mut req=self.input.clone();
        req.operation_id=id(&format!("handoff:{t}"));
        let now=10+10*t as u64;
        req.monotonic_micros=now;
        req.observation=encoder.bytes();
        for c in &mut req.candidates {c.allowed=c.candidate_id==id("abstain");}
        let step=checked(enter_cell_step(&self.def,&self.owner,&encoder,req.clone(),now));
        let CellStepEntryV1::Ready(prepared)=step else {panic!("early replay")};
        let mut port=PhysicalPort { runtime:&self.def.runtime, expected:&encoder, model:self.model,
            state:self.memory.pairs.clone(), generation:self.index, scores:None, saved:None,
            lose_reply:false, reads:0 };
        let mut clock=now;
        let value=checked(infer_cell_with_clock(*prepared,&mut self.owner,&mut port,||{clock+=1;clock}));
        let proposal=checked(decide_cell(value,now+4));
        let receipt=checked(commit_cell_step(&mut self.owner,proposal,now+5));
        assert_eq!(receipt.authority,AuthorityPosture::DENY_ALL);
        assert_eq!(receipt.selected_candidate,id("abstain"));
        assert_eq!(receipt.representation.prediction_q24.as_slice(),self.memory.previous.as_slice());
        let retry=checked(enter_cell_step(&self.def,&self.owner,&encoder,req,now+6));
        let CellStepEntryV1::Replayed(saved)=retry else {panic!("duplicate execution")};
        assert_eq!(*saved,receipt);
        let scores=port.scores.expect("physical execution");
        let y=scores.map(|v|(v*Q as f32).round() as i64);
        assert_eq!(receipt.representation.drive_q24.as_slice(),&y[..8]);
        self.memory.pairs=port.state;
        for i in 0..4 {
            self.memory.previous[i]=2*y[8+i]-Q;
            self.memory.previous[i+4]=y[4+i];
        }
        (receipt,scores)
    }
}


struct Edit(Option<Digest32>);
impl CellUpdatePortV1 for Edit {
    fn propose(&mut self,r:&CellUpdateRequestV1)->Result<CellUpdateOutcomeV1,CellExecutionError> {
        let Some(target)=self.0 else {return Ok(CellUpdateOutcomeV1::NoUpdate)};
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id:r.proposal_id.clone(),base_bundle_digest:r.base_bundle_digest,
            dataset_digest:r.dataset_digest,credit_profile_digest:r.credit_profile_digest,
            trainable_mask_digest:r.trainable_mask_digest,candidate_artifact_digest:target,
            candidate_generation:r.candidate_generation,changed_parameters:r.trainable_parameters.clone(),
            executed_steps:1,elapsed_micros:1,peak_working_bytes:256,
            authority:AuthorityPosture::DENY_ALL,
        })))
    }
}



fn definition(key:ModelId,b:&Bundle)->CellDefinitionV1{
    let c=&b.components;
    assert_eq!(key.head,c.heads);
    let native=SparseConfig{model_digest:key.head,normalization_digest:c.normalizer,
        generation:b.generation,width:8,top_k:1,temporal_decay_q24:Q/2,inhibition_gain_q24:Q,
        inhibition:vec![],activity_decay_q24:0,target_activity_q24:Q/8,threshold_rate_q24:Q/8,
        threshold_min_q24:-Q,threshold_max_q24:Q,eligibility_decay_q24:Q/2};
    let runtime=NeuronRuntimeConfigV1{
        config_id:id("config"),generation:native.generation,model_id:id("hcsn:full"),
        model_manifest_digest:key.core,encoder_digest:c.encoder,head_digest:key.head,
        weights_digest:key.weights,tokenizer_digest:c.tokenizer,preprocessor_digest:d("raw32"),
        quantization_digest:c.numeric_profile,runtime_digest:d("compact:cpu"),device_digest:d("cpu"),
        normalization_digest:c.normalizer,native_config_digest:checked(native.digest()),
        input_feature_dimension:40,state_width:8,modulator_dimension:1,
        calibration:NeuronCalibrationProfileV1{calibration_artifact_digest:c.calibration,
            ood_artifact_digest:d("ood"),generation:native.generation,valid_from_sequence:1,
            expires_after_sequence:32,zero_confidence_error_q24:16*Q,maximum_in_domain_error_q24:8*Q,
            minimum_confidence_ppm:500_000,maximum_ood_ppm:500_000,minimum_active_ppm:100_000,
            maximum_active_ppm:300_000,maximum_projection_count:8,measured_ece_ppm:1000,
            maximum_ece_ppm:50_000,measured_false_acceptance_ppm:1000,maximum_false_acceptance_ppm:20_000},
        resource_envelope:NeuronResourceEnvelopeV1{p95_latency_micros:1000,p99_latency_micros:2000,
            transient_allocation_bytes:16384,checkpoint_bytes:8192,write_amplification_ppm:4_000_000},
    };
    CellDefinitionV1{cell_id:id("cell"),bundle_digest:checked(b.digest()),state_schema_digest:c.state_schema,
        runtime,native,candidates:vec![
            CellCandidateV1{candidate_id:id("inspect"),activation_index:0,kind:CellCandidateKindV1::Action},
            CellCandidateV1{candidate_id:id("abstain"),activation_index:4,kind:CellCandidateKindV1::Abstain}],
        max_input_bytes:320,max_queue_age_micros:1000,max_resident_bytes:16384}
}
fn partition(run:&str)->art::CellStatePartitionV1{
    art::CellStatePartitionV1{principal_id:id("principal"),agent_id:id("agent"),cell_id:id("cell"),run_id:id(run)}
}
fn cold<'a>(model:&Loaded<'a>,idx:usize,b:&Bundle,run:&str,frontier:Digest32)->Session<'a>{
    let def=definition(model.ids[idx],b);
    let p=partition(run);
    let scope=CellScopeV1{agent_id:p.agent_id,cell_id:p.cell_id,run_id:p.run_id,principal_digest:d("principal")};
    let input=CellStepInputV1{scope:scope.clone(),source_frontier:frontier,operation_id:id("start"),
        objective_digest:d("objective"),ndu_snapshot_digest:d("test:ndu"),monotonic_micros:10,
        deadline_micros:100,observation:vec![],candidates:def.candidates.iter().map(|x|
            CellCandidateMaskV1{candidate_id:x.candidate_id.clone(),allowed:x.candidate_id==id("abstain")}).collect()};
    let mut owner=checked(CellPartitionOwnerV1::new(1,2));
    checked(owner.admit(scope,&def,frontier,1));
    Session{model:model.model,index:idx,def,input,owner,memory:Memory::cold(model.model)}
}

fn sample(t:usize,positive:bool)->[i64;32]{
    let mut e=[0_i64;32];
    e[0]=(if positive {1}else{-1})*(Q/4+12345+455*t as i64);
    e[4]=Q;e[8]=Q/8;e[12]=Q;e[16..20].fill(Q);e[24..].fill(Q);
    e
}

fn profile(positive:bool)->Digest32{
    d(if positive {"next-positive:brier-v1:4:margin=0.01"} else {"next-negative:brier-v1:4:margin=0.01"})
}

fn as_bytes(v:&[f32])->Vec<u8>{v.iter().flat_map(|x|x.to_le_bytes()).collect()}
fn read_model()->Dense{
    let mut m=compact();
    for (i,name) in ["base.f32","proposal.f32"].iter().enumerate(){
        let raw=read(name);
        assert_eq!(raw,as_bytes(&m.heads[i]));
        m.heads[i]=raw.chunks_exact(4).map(|p|f32::from_le_bytes(checked(p.try_into()))).collect();
    }
    m
}
fn measure(m:&Dense,positive:bool)->[u64;2]{
    let mut sums=[0_u64;2];
    for k in 0..2 {
        let mut x=Memory::cold(m);
        for i in 0..4 {
            let y=m.run(&sample(i,positive),&mut x.pairs,k);
            let pred=(y[8]*Q as f32).round() as i64;
            assert!((0..=Q).contains(&pred));
            let target=if sample(i+1,positive)[0]>0 {Q} else {0};
            sums[k]+=(pred-target).unsigned_abs().pow(2);
        }
    }
    sums
}
fn encode_evaluation(model:&Loaded<'_>,positive:bool,scores:[u64;2])->Vec<u8>{
    let mut b=b"HCSNVAL1".to_vec();
    for h in [profile(positive),model.ids[0].weights,model.ids[1].weights] {b.extend_from_slice(h.as_array());}
    for n in scores {b.extend_from_slice(&n.to_be_bytes());}
    b
}
fn eligible(scores:[u64;2])->bool {scores[0]>scores[1]+4*(Q as u64).pow(2)/100}

fn object(name:&str,hash:Digest32,bytes:usize)->art::CasArtifactRefV1{
    art::CasArtifactRefV1{artifact_id:id(name),content_digest:hash,encoded_size_bytes:bytes as u64,
        manifest_digest:d(&format!("hcsn.object.v1:{name}:{hash}:{bytes}")),
        compatibility_digest:d(&format!("hcsn.object.v1:{name}:{bytes}"))}
}
fn parameters(m:&Dense,k:usize,parent:Option<&Parameters>)->Parameters{
    let mut core=Vec::new();
    for (w,b) in &m.blocks {core.extend_from_slice(&as_bytes(w));core.extend_from_slice(&as_bytes(b));}
    let base=object("recurrence",sha(&core),core.len());
    let input=object("adapter",sha(&as_bytes(&m.input)),m.input.len()*4);
    let head=object("head",sha(&as_bytes(&m.heads[k])),m.heads[k].len()*4);
    let component=|name:&str,a:art::CasArtifactRefV1,clone:bool|art::CellComponentRefV1{
        component_id:id(name),mode:if clone {art::CellComponentModeV1::Cloned}
            else {art::CellComponentModeV1::Reinitialized},
        source_artifact_digest:clone.then_some(a.content_digest),
        compatibility_digest:a.compatibility_digest,artifact:a};
    let title=if k==0 {"bundle:g1"} else {"bundle:g2"};
    let mut p=Parameters{bundle_id:id(title),identity:art::CellIdentityV1{
        cell_id:id("cell"),child_id:id(title),scope_digest:d("principal:agent:cell"),
        generation:gen_of(k as u64+1),lineage_digest:Digest32::ZERO},
        parent_predecessor:parent.map(|a|art::CellBundlePredecessorV1{
            bundle_id:a.bundle_id.clone(),bundle_digest:a.bundle_digest,
            generation:a.identity.generation,lineage_digest:a.identity.lineage_digest}),
        shared_base:base.clone(),adapter:component("input",input.clone(),parent.is_some()),
        head:component("readout",head.clone(),false),state_schema_digest:d("HCSN:6:192:Q24:8"),
        optimizer_lineage_digest:d(if k==0 {"direct-genesis"}else{RULE}),
        artifact_manifest:checked(art::CellArtifactManifestV1::from_entries(id(title),vec![base,input,head])),
        rollback_target:None,bundle_digest:Digest32::ZERO};
    checked(p.seal());checked(p.validate());p
}
fn compatible(p:&Parameters,previous:Option<&Bundle>,dataset:Digest32,profile:Digest32)->Bundle{
    let before=previous.map(|b|checked(b.digest()));
    Bundle{artifact_id:p.bundle_id.clone(),generation:p.identity.generation,
        components:art::CellBundleComponentsV1{
            base:p.shared_base.content_digest,organ_adapter:None,cell_adapter:Some(p.adapter.artifact.content_digest),
            heads:p.head.artifact.content_digest,composition:d("32->192x6->28"),
            encoder:d("raw32.previous8"),tokenizer:d("numeric"),normalizer:d("identity"),
            calibration:d("test:calibration"),numeric_profile:d("FP32.Q24"),output_schema:d("drive8.pred8"),
            state_schema:p.state_schema_digest,state_semantics:d("HCSN:dual-clock:previous8")},
        rollback_predecessor:before,
        training_lineage:before.map(|source_bundle|art::CellTrainingLineageV1{
            source_bundle,dataset,update_rule:d(if p.rollback_target.is_some(){"rollback"}else{RULE}),
            evaluation_profile:profile})}
}

fn receipt(r:&CellDecisionReceiptV1)->Digest32{
    assert_eq!(r.authority,AuthorityPosture::DENY_ALL);
    assert_eq!(r.selected_candidate,id("abstain"));
    join("cell.consumer.receipt.v1",&[r.scope.digest(),r.source_frontier,r.bundle_digest,
        r.semantic_request_digest,r.operation_digest,r.checkpoint_before,r.checkpoint_after,r.model_output_digest])
}
fn begin(b:&Bundle,task:Digest32,selected:Digest32,profile:Digest32)
    ->(Coordinator,art::FrozenLearningScopeV2){
    let req=art::LearningIterationRequestV1{
        operation_id:id("candidate"),principal_id:id("principal"),agent_id:id("agent"),
        cell_id:id("cell"),source_run_id:id("source"),completed_task_receipt:task,
        selected_artifact_digest:selected,evaluation_profile:profile,selected_bundle:b.clone(),
        envelope:art::IterationEnvelopeV1{envelope_id:id("offline"),base_commit:d("f49b329c"),
            base_tree:d("0a492d6f"),objective_digest:d("objective"),grammar_digest:d("HCSN"),
            maximum_files:1,maximum_diff_bytes:65536,maximum_candidates:1,
            maximum_parallel_sandboxes:1,expiry_unix_seconds:1000},
        budget:art::LearningIterationBudgetV1{maximum_dataset_rows:1,maximum_dataset_bytes:16384,
            maximum_training_steps:1,maximum_training_milliseconds:1,maximum_artifact_bytes:65536}};
    let actors=art::LearningIterationOwnersV1{
        evidence_trust_digest:d("local-fixture:no-external-authority"),experience:id("experience"),
        dataset:id("dataset"),trainer:id("trainer"),evaluator:id("evaluation"),
        proposal:id("proposal"),selector:id("selector"),next_use_observer:id("observer")};
    let mut wrong=actors.clone();wrong.evaluator=actors.trainer.clone();
    assert!(matches!(Coordinator::new(req.clone(),wrong),Err(art::LearningIterationError::OwnerConflict)));
    let scope=checked(art::FrozenLearningScopeV2::freeze(&req,&actors,art::LearningUpdateScopeV2::Cell,d(RULE)));
    let c=checked(checked(Coordinator::new(req,actors)).with_frozen_scope(scope.clone()));
    (c,scope)
}
fn observation(c:&Coordinator,o:Obs,proof:Digest32)->art::LearningIterationReceiptV1{
    let s=c.snapshot();
    art::LearningIterationReceiptV1{operation_id:s.request.operation_id.clone(),
        predecessor:s.head_digest,actor_id:s.owners.owner(o.stage()).clone(),evidence_digest:proof,
        observed_unix_seconds:s.receipts.len() as u64+1,observation:o}
}
fn emit(c:&mut Coordinator,o:Obs,proof:Digest32){
    let next=observation(c,o,proof);
    let mut wrong=next.clone();wrong.actor_id=id("unknown");
    let before=c.snapshot().clone();
    assert_eq!(c.record(wrong,50),Err(art::LearningIterationError::WrongOwner));
    assert_eq!(*c.snapshot(),before);
    let head=checked(c.record(next.clone(),50));
    assert_eq!(head,sha(&checked(art::learning_iteration_receipt_signing_bytes_v1(&next))));
    assert_eq!(checked(c.record(next,50)),head);
}
fn suggest(source:&Session<'_>,dataset:Digest32,weights:Digest32)->Digest32{
    let name=id("hcsn.pred.row8");
    let mut mask=b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(name.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(name.as_str().as_bytes());
    let request=CellUpdateRequestV1{proposal_id:id("candidate"),scope:source.input.scope.clone(),
        base_bundle_digest:source.def.bundle_digest,source_frontier:source.input.source_frontier,
        dataset_digest:dataset,dataset_bytes:source.memory.bytes().len() as u64,
        credit_profile_digest:d("local-fixture:no-credit"),trainable_mask_digest:sha(&mask),
        trainable_parameters:vec![name],from_generation:gen_of(1),candidate_generation:gen_of(2),
        budget:CellUpdateBudgetV1{maximum_dataset_bytes:16384,maximum_steps:1,
            maximum_elapsed_micros:1,maximum_working_bytes:256}};
    let result=checked(propose_cell_update(&source.def,&source.owner,&mut Edit(Some(weights)),&request));
    let CellUpdateOutcomeV1::Candidate(candidate)=result else {panic!("missing candidate")};
    assert_eq!(candidate.candidate_artifact_digest,weights);
    assert_eq!(candidate.authority,AuthorityPosture::DENY_ALL);
    join("proposal",&[candidate.base_bundle_digest,candidate.dataset_digest,candidate.trainable_mask_digest,weights])
}
fn current(owner:&Owner,r:&Ack,p:&Parameters,b:&Bundle)->bool{
    owner.replay_receipt(r).is_ok() && owner.head_digest()==r.head_digest &&
    owner.current()==Some(p) && p.validate().is_ok() && r.bundle_digest==p.bundle_digest &&
    p.identity.generation==b.generation && p.bundle_id==b.artifact_id &&
    p.shared_base.content_digest==b.components.base && p.head.artifact.content_digest==b.components.heads &&
    Some(p.adapter.artifact.content_digest)==b.components.cell_adapter &&
    p.state_schema_digest==b.components.state_schema && r.authority==AuthorityPosture::DENY_ALL
}
fn reset(m:&Dense,old:&Bundle,new:&Bundle,run:&str)->art::CellBundleCutoverPlanV1{
    let checkpoint=sha(&Memory::cold(m).bytes());
    let make=|t|art::prepare_cell_bundle_cutover_v1(id(run),id("state-owner"),partition(run),old,new,t);
    assert_eq!(make(art::CellStateTransitionV1::Preserve{checkpoint}),
        Err(art::CellBundleError::IncompatiblePreservedState));
    checked(make(art::CellStateTransitionV1::Reset{initializer:d("HCSN:cold:v1"),target_checkpoint:checkpoint}))
}

// A local, reset-only activation fixture. There is no general publication
// authorization. Pin both distinct bundle contracts and the exact CAS head.
fn consume(model:&Loaded<'_>,owner:&Owner,ack:&Ack,p:&Parameters,b:&Bundle,run:&str,
           selection:Digest32,plan:Option<&art::CellBundleCutoverPlanV1>)
    ->(Digest32,CellDecisionReceiptV1,[f32;28]){
    assert!(current(owner,ack,p,b));
    let k=model.ids.iter().position(|v|v.head==p.head.artifact.content_digest).expect("known head");
    let mut dst=cold(model,k,b,run,selection);
    let initial=sha(&dst.memory.bytes());
    let pub_id=join("local-owner-publication",&[ack.bundle_digest,ack.head_digest,checked(b.digest()),
        selection,initial,d(run),model.ids[k].weights]);
    let filename=format!("receipt-{run}");
    put(&filename,pub_id.as_array());
    assert_eq!(read(&filename).as_slice(),pub_id.as_array());
    if let Some(plan)=plan {
        let r=art::CellBundleCutoverReceiptV1{operation_id:id(run),state_owner:id("state-owner"),
            state_partition_digest:partition(run).digest(),plan_digest:plan.plan_digest(),
            observed_bundle:dst.def.bundle_digest,observed_generation:dst.def.runtime.generation,
            observed_checkpoint:initial,owner_receipt_digest:pub_id};
        let mut wrong=r.clone();wrong.observed_checkpoint=sha(b"stale checkpoint");
        assert_eq!(art::validate_cell_bundle_readback_v1(plan,&wrong),
            Err(art::CellBundleError::WrongOwnerReceipt));
        checked(art::validate_cell_bundle_readback_v1(plan,&r));
    }
    let (first,scores)=dst.tick(0,&sample(6,true));
    let (next,_)=dst.tick(1,&sample(7,false));
    assert_eq!(first.checkpoint_before,Digest32::ZERO);
    assert_eq!(next.checkpoint_before,first.checkpoint_after);
    assert_eq!(next.representation.prediction_q24[0],2*(scores[8]*Q as f32).round() as i64-Q);
    assert_eq!(next.bundle_digest,checked(b.digest()));
    (pub_id,next,scores)
}

fn exercise(m:&Dense,positive:bool)->String{
    let loaded=inspect(m,BASE);
    let profile=profile(positive);
    let measurements=read("evaluation");
    let scores=measure(m,positive);
    assert_eq!(encode_evaluation(&loaded,positive,scores),measurements);
    let update=eligible(scores);
    let original=parameters(m,0,None);
    let change=parameters(m,1,Some(&original));
    let base=compatible(&original,None,Digest32::ZERO,profile);
    let mut owner=checked(Owner::new(original.identity.scope_digest));
    let head=checked(owner.append(Digest32::ZERO,original.clone()));
    assert!(current(&owner,&head,&original,&base));
    let mut source=cold(&loaded,0,&base,"source",head.head_digest);
    let (_,base_scores)=source.tick(0,&sample(6,true));
    let (done,_)=source.tick(1,&sample(7,false));
    let task=receipt(&done);
    let dataset=sha(&source.memory.bytes());
    let episode=join("episode",&[task,dataset]);
    let child=compatible(&change,Some(&base),dataset,profile);
    let child_id=checked(child.digest());
    let (mut flow,scope)=begin(&base,task,loaded.ids[0].weights,profile);
    emit(&mut flow,Obs::Experience{episode_digest:episode,completed_task_receipt:task},task);
    emit(&mut flow,Obs::Dataset{snapshot_digest:dataset,episode_digest:episode,
        withdrawal_frontier:source.input.source_frontier,rows:1,bytes:source.memory.bytes().len() as u64},dataset);
    let train=|candidate:Bundle|Obs::Training{candidate:Box::new(candidate),steps:1,
        milliseconds:1,artifact_bytes:change.head.artifact.encoded_size_bytes};
    let mut wrong=child.clone();wrong.components.base=d("replaced-base");
    let bad=observation(&flow,train(wrong),child_id);
    assert_eq!(flow.record(bad,50),Err(art::LearningIterationError::UpdateScopeMismatch));
    emit(&mut flow,train(child.clone()),loaded.ids[1].weights);
    let disposition=if update {art::LearningEvaluationDispositionV1::Qualified}
        else {art::LearningEvaluationDispositionV1::NoUpdate};
    emit(&mut flow,Obs::Evaluation{candidate_bundle:child_id,evaluation_profile:profile,disposition},
         sha(&measurements));
    let mut bad=change.clone();
    bad.head.mode=art::CellComponentModeV1::Cloned;
    bad.head.source_artifact_digest=Some(bad.head.artifact.content_digest);
    checked(bad.seal());
    assert!(matches!(owner.append(head.head_digest,bad),Err(art::CellParameterBundleErrorV1::MalformedInheritance(_))));
    assert_eq!(owner.records().len(),1);
    assert_eq!(owner.append(Digest32::ZERO,change.clone()),Err(art::CellParameterBundleErrorV1::CasConflict));

    let plan=reset(m,&base,&child,"next");
    let (ack,selected,b)=if update {
        let proposal=suggest(&source,dataset,loaded.ids[1].weights);
        emit(&mut flow,Obs::Proposal{candidate_bundle:child_id,proposal_id:id("candidate"),
            composition_digest:proposal,disposition:art::LearningProposalDispositionV1::UpdateCandidates},proposal);
        let receipt=checked(owner.append(head.head_digest,change.clone()));
        assert_eq!(checked(owner.append(head.head_digest,change.clone())).disposition,
                   art::CellParameterBundleAppendDispositionV1::IdempotentReplay);
        assert!(!current(&owner,&head,&original,&base));
        (receipt,&change,&child)
    } else {
        assert_eq!(flow.disposition(),art::LearningIterationDispositionV1::NoUpdate);
        let bad=observation(&flow,Obs::Selection{candidate_bundle:child_id,selection_digest:d("wrong")},child_id);
        assert_eq!(flow.record(bad,50),Err(art::LearningIterationError::ContextMismatch));
        (head.clone(),&original,&base)
    };
    assert_eq!(flow.next_task_bundle(),Some(b));
    let choice=checked(b.digest());
    let select=join("local-selection",&[ack.head_digest,ack.bundle_digest,choice,sha(&measurements)]);
    emit(&mut flow,Obs::Selection{candidate_bundle:choice,selection_digest:select},select);
    let (proof,used,output)=consume(&loaded,&owner,&ack,selected,b,"next",select,update.then_some(&plan));
    let use_record=|run:&str|if update {
        Obs::NextUse{candidate_bundle:choice,state_partition:partition(run),checkpoint_digest:used.checkpoint_after,
            selection_digest:select,committed_step_receipt:receipt(&used),state_cutover_receipt:proof}
    }else{
        Obs::RetainedModelNextUse{retained_bundle:choice,state_partition:partition(run),
            checkpoint_digest:used.checkpoint_after,selection_digest:select,
            committed_step_receipt:receipt(&used),task_owner_publication:proof}
    };
    let same=observation(&flow,use_record("source"),proof);
    assert_eq!(flow.record(same,50),Err(art::LearningIterationError::ContextMismatch));
    emit(&mut flow,use_record("next"),proof);
    let restored=checked(checked(Coordinator::from_snapshot(flow.snapshot().clone())).with_frozen_scope(scope));
    assert_eq!(restored.disposition(),art::LearningIterationDispositionV1::UsedByNextTask);
    assert_eq!(restored.next_stage(),None);
    assert_eq!(restored.snapshot().receipts.len(),if update {7}else{6});
    for j in 0..28 {assert_eq!(output[j].to_bits()!=base_scores[j].to_bits(),update && j==8);}
    if update {
        assert_eq!(owner.rollback_to_old_bundle(head.head_digest,&original.bundle_id,id("stale")),
                   Err(art::CellParameterBundleErrorV1::CasConflict));
        let rollback=checked(owner.rollback_to_old_bundle(ack.head_digest,&original.bundle_id,id("return")));
        assert_eq!(checked(owner.rollback_to_old_bundle(ack.head_digest,&original.bundle_id,id("return"))).disposition,
                   art::CellParameterBundleAppendDispositionV1::IdempotentReplay);
        let restored=owner.current().expect("new generation");
        assert_eq!(restored.identity.generation,gen_of(3));
        assert_eq!(restored.head.artifact,original.head.artifact);
        assert_ne!(rollback.head_digest,head.head_digest);
        assert!(owner.replay_receipt(&ack).is_ok());
        assert!(!current(&owner,&ack,&change,&child));
        let old=compatible(restored,Some(&child),dataset,profile);
        let rollback_plan=reset(m,&child,&old,"reverted");
        let new_select=join("local-revert",&[rollback.head_digest,checked(old.digest())]);
        let (_,_,after)=consume(&loaded,&owner,&rollback,restored,&old,"reverted",new_select,Some(&rollback_plan));
        assert_eq!(after.map(f32::to_bits),base_scores.map(f32::to_bits));
    }
    assert_eq!(owner.records().len(),if update {3}else{1});
    format!("{} {} {} {} {}",if update {"reset"}else{"retain"},scores[0],scores[1],
            flow.snapshot().receipts.len(),owner.records().len())
}

fn execute_role(role:&str,positive:bool,dir:&std::path::Path,code:i32){
    let mut child=checked(Command::new(checked(std::env::current_exe()))
        .args(["--exact",EXAMPLE,"--test-threads=1","--nocapture"]).current_dir(dir)
        .env_clear().env("TMPDIR",checked(std::env::temp_dir().canonicalize()))
        .env(ROLE,role).env("HCSN_PROFILE",if positive {"rise"}else{"fall"})
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::inherit()).spawn());
    let end=Instant::now()+Duration::from_secs(90);
    loop {
        if let Some(exit)=checked(child.try_wait()) {assert_eq!(exit.code(),Some(code));break;}
        if Instant::now()>=end {
            let _=child.kill();
            let _=child.wait();
            panic!("timeout");
        }
        std::thread::sleep(Duration::from_millis(10));
    }
}

#[test]
fn independent_cell_consumer(){
    if let Ok(role)=std::env::var(ROLE) {
        let root=checked(std::env::current_dir());
        assert_eq!(root.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
        assert!(root.file_name().and_then(|s|s.to_str()).expect("root").starts_with("hcsn-consume-"));
        let positive=match checked(std::env::var("HCSN_PROFILE")).as_str(){
            "rise"=>true,"fall"=>false,_=>panic!("unknown profile")};
        let m=read_model();
        match role.as_str(){
            "evaluator"=>{
                let loaded=inspect(&m,BASE);
                put("evaluation",&encode_evaluation(&loaded,positive,measure(&m,positive)));
                process::exit(51)
            }
            "consumer"=>{
                put("result",exercise(&m,positive).as_bytes());
                process::exit(52)
            }
            _=>panic!("invalid role"),
        }
    }
    let m=compact();
    let mut reports=Vec::new();
    for positive in [true,false] {
        let tmp=checked(tempfile::Builder::new().prefix("hcsn-consume-").tempdir());
        let dir=tmp.path();
        for (index,name) in ["base.f32","proposal.f32"].iter().enumerate(){
            let mut f=checked(fs::OpenOptions::new().write(true).create_new(true).open(dir.join(name)));
            checked(f.write_all(&as_bytes(&m.heads[index])));checked(f.sync_all());
        }
        execute_role("evaluator",positive,dir,51);
        execute_role("consumer",positive,dir,52);
        let summary=checked(fs::read_to_string(dir.join("result")));
        let fields:Vec<_>=summary.split_whitespace().collect();
        assert_eq!(fields.len(),5);
        assert_eq!(fields[0],if positive {"reset"}else{"retain"});
        let scores=[fields[1],fields[2]].map(|n|checked(n.parse::<u64>()));
        assert_eq!(eligible(scores),positive);
        assert_eq!(&fields[3..],if positive {&["7","3"]}else{&["6","1"]});
        assert_eq!(checked(fs::read(dir.join("evaluation"))),encode_evaluation(&inspect(&m,BASE),positive,scores));
        reports.push(summary);
    }
    println!("CONSUMER {} | {} | preserve_rejected=2 rollback_generation=3 authority=DENY_ALL",
             reports[0],reports[1]);
}
