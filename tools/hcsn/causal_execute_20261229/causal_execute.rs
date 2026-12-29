//! A test-only control port. Inputs consist of 32 raw Q24 channels, not head scores.
//! The host fixture's cost accounting is synthetic and carries no execution rights.
use super::*;
use std::io::Read;
use std::path::Path;

const VECTORS: &[u8] = include_bytes!("vectors.json");
const VECTORS_SHA: &str = "9c67618506b9b3df65045571e8fb88343c91d0bcaee37852d11f17cb8c2e96fc";
const Q: i64 = 1 << 24;

#[derive(Deserialize)]
struct Spec {
    size: String, d: usize, layers: usize, base: String, size_bytes: u64,
    tensors: Vec<(String,usize,String)>, original: String, candidate: String,
    rest: [i64;2], events: [[i64;32];4], targets: [[f64;28];4],
    unchanged: [[f64;28];4], reset: [[f64;28];4],
}

#[derive(Deserialize)]
struct Cases { models: Vec<Spec> }

struct Dense {
    d: usize, layers: usize,
    input: Vec<f32>, blocks: Vec<(Vec<f32>,Vec<f32>)>,
    heads: [Vec<f32>;2], initial: [i64;2],
}

fn hash_f32(row: &[f32]) -> String {
    let b = row.iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<_>>();
    Digest32::of_bytes(&b).to_string()
}

impl Dense {
    fn load(s:&Spec, path:&Path) -> Self {
        assert!(matches!((s.size.as_str(),s.layers,s.d),("0.1B",24,1024)|("0.5B",30,2048)|("1B",38,2560)));
        let d=s.d;
        let mut f=checked(std::fs::File::open(path.join(format!("{}.f32",s.size))));
        assert_eq!(checked(f.metadata()).len(),s.size_bytes);
        let mut tensors=s.tensors.iter();
        let mut next=|name:&str,count:usize| {
            let (key,n,h)=tensors.next().expect("missing tensor");
            assert_eq!((key.as_str(),*n),(name,count));
            let mut b=vec![0_u8;count*4];
            checked(f.read_exact(&mut b));
            assert_eq!(Digest32::of_bytes(&b).to_string(),*h);
            let v=b.chunks_exact(4)
                .map(|a| f32::from_le_bytes([a[0],a[1],a[2],a[3]])).collect::<Vec<_>>();
            assert!(v.iter().all(|x| x.is_finite()));
            v
        };
        let input=next("input",d*32);
        let mut blocks=Vec::new();
        for i in 0..s.layers {
            for j in 0..4 {
                let w=next(&format!("block.{i}.{j}.W"),d*d);
                let b=next(&format!("block.{i}.{j}.bias"),d);
                blocks.push((w,b));
            }
        }
        let original=next("head",28*(d+1));
        assert!(tensors.next().is_none());
        assert_eq!(checked(f.read(&mut [0])),0);
        assert_eq!(hash_f32(&original),s.original);
        let mut child=original.clone();
        for v in &mut child[8*(d+1)..9*(d+1)] { *v *= 0.75; }
        child[9*(d+1)-1] += 0.225;
        assert_eq!(hash_f32(&child),s.candidate);
        Self{d,layers:s.layers,input,blocks,heads:[original,child],initial:s.rest}
    }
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

impl CellInferenceReadbackPortV1 for PhysicalPort<'_> {
    fn read_feature(&mut self,r:&NeuronFeatureRequestV1)
        ->Result<Option<NeuronFeatureReceiptV1>,NeuronModelError>{
        self.reads+=1;
        let saved=self.saved.as_ref().ok_or(NeuronModelError::Unavailable)?;
        verify_neuron_feature_receipt_v1(r,saved).map_err(|_|NeuronModelError::Rejected)?;
        Ok(Some(saved.clone()))
    }
}

#[test]
fn dense_cell_executes() {
    assert_eq!(Digest32::of_bytes(VECTORS).to_string(),VECTORS_SHA);
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    assert_eq!(cases.models.len(),3);
    let path=std::env::var_os("HCSN_TEST_ROOT").expect("HCSN_TEST_ROOT");
    for s in &cases.models {
        println!("opening {}",s.size);
        let dense=Dense::load(s,Path::new(&path));
        let mut state=vec![dense.initial;dense.d*dense.layers];
        let mut previous=[0_i64;8];
        let mut worst=0_f64;
        let mut temporal=0_f64;
        let mut edited=0_f64;
        let mut recovered=0;
        let mut committed=0;
        for g in 0..2 {
            let head=if g==0 {&s.original} else {&s.candidate};
            let bound=Digest32::of_bytes(format!("hcsn.full.v1:{}:{head}",s.base).as_bytes());
            let mut def=definition();
            def.max_input_bytes=40*8;
            def.native.width=8;
            def.native.generation=checked(Generation::new(g as u64+1));
            def.native.model_digest=checked(head.parse());
            def.runtime.generation=def.native.generation;
            def.runtime.calibration.generation=def.native.generation;
            def.runtime.native_config_digest=checked(def.native.digest());
            def.runtime.model_id=id("hcsn:full");
            def.runtime.model_manifest_digest=checked(s.base.parse());
            def.runtime.encoder_digest=Digest32::of_bytes(b"hcsn.raw32.previous8.v1");
            def.runtime.head_digest=def.native.model_digest;
            def.runtime.weights_digest=bound;
            def.bundle_digest=Digest32::of_bytes(format!("hcsn.full.bundle:{bound}").as_bytes());
            def.runtime.input_feature_dimension=40;
            def.runtime.state_width=8;
            let initial=input(&format!("dense:{}:{g}",s.size));
            let mut owner=checked(CellPartitionOwnerV1::new(1,2));
            checked(owner.admit(initial.scope.clone(),&def,initial.source_frontier,1));
            let mut checkpoint=Digest32::ZERO;
            for t in 2*g..2*g+2 {
                let mut v=s.events[t].to_vec();
                v.extend_from_slice(&previous);
                let encoder=Event(v);
                let mut req=initial.clone();
                req.operation_id=id(&format!("event:{t}"));
                let now=10+10*t as u64;
                req.monotonic_micros=now;
                req.observation=encoder.bytes();
                for candidate in &mut req.candidates { candidate.allowed=candidate.candidate_id==id("abstain"); }
                let entry=checked(enter_cell_step(&def,&owner,&encoder,req.clone(),now));
                let CellStepEntryV1::Ready(prepared)=entry else {panic!("unexpected replay")};
                let mut port=PhysicalPort{runtime:&def.runtime,expected:&encoder,model:&dense,
                    state:state.clone(),generation:g,scores:None,saved:None,lose_reply:t%2==1,reads:0};
                let mut clock=now;
                let result=infer_cell_with_clock(*prepared,&mut owner,&mut port,|| {clock+=1;clock});
                let inferred=if port.lose_reply {
                    assert!(matches!(result,Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))));
                    assert!(matches!(enter_cell_step(&def,&owner,&encoder,req.clone(),now+3),
                                    Err(CellExecutionError::InferencePending)));
                    recovered+=1;
                    checked(recover_cell_inference(&def,&owner,&encoder,req.clone(),&mut port,now+3))
                } else { checked(result) };
                assert_eq!(port.reads,if port.lose_reply{1}else{0});
                let proposal=checked(decide_cell(inferred,now+4));
                let receipt=checked(commit_cell_step(&mut owner,proposal,now+5));
                committed+=1;
                assert_eq!(receipt.authority,AuthorityPosture::DENY_ALL);
                assert_eq!(receipt.selected_candidate,id("abstain"));
                assert_eq!(receipt.checkpoint_before,checkpoint);
                checkpoint=receipt.checkpoint_after;
                let scores=port.scores.expect("physical execution");
                let y=scores.map(|a|(a*Q as f32).round() as i64);
                assert_eq!(receipt.representation.drive_q24.as_slice(),&y[..8]);
                assert_eq!(receipt.representation.prediction_q24.as_slice(),previous.as_slice());
                let retry=checked(enter_cell_step(&def,&owner,&encoder,req,now+6));
                let CellStepEntryV1::Replayed(old)=retry else { panic!("redispatch") };
                assert_eq!(*old,receipt);
                // External references are used only after the host committed the model result.
                for (k,num) in scores.iter().enumerate() {
                    let e=(f64::from(*num)-s.targets[t][k]).abs();
                    worst=worst.max(e);
                    if g==0 {temporal=temporal.max((f64::from(*num)-s.reset[t][k]).abs());}
                    if g==1 && k==8 {edited=edited.max((f64::from(*num)-s.unchanged[t][k]).abs());}
                }
                for i in 0..4 { previous[i]=2*y[8+i]-Q; previous[4+i]=y[4+i]; }
                state=port.state;
            }
        }
        println!("DENSE {} {} {} {:.10} {:.10} {:.10}",s.size,committed,recovered,worst,temporal,edited);
        assert_eq!((committed,recovered),(4,2));
        assert!(worst<0.0002 && temporal>0.01 && edited>0.01);
    }
}
