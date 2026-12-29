//! Test-only lineage and full hidden-state handoff for causal_execute::Dense.
use super::*;
use crate::{
    CellDecisionReceiptV1, CellDefinitionV1, CellStepInputV1, CellUpdateBudgetV1,
    CellUpdateCandidateV1, CellUpdateOutcomeV1, CellUpdatePortV1, CellUpdateRequestV1,
    propose_cell_update,
};
use std::io::Write;
use std::fs::{self, OpenOptions};

use codex_hepta_types::Digest32Builder;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ModelId { core: Digest32, head: Digest32, weights: Digest32 }
struct Loaded<'a> { model:&'a Dense, ids:[ModelId;2] }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum LoadError { Layout, Size, Descriptor, Read, NonFinite, Tensor, Whole, Trailing, Candidate }

const BUFFER: usize = 65536;

fn head_hash(values:&[f32])->String {
    let mut h=Digest32Builder::default();
    let mut scratch=[0_u8;4096];
    for block in values.chunks(1024) {
        for (dst, value) in scratch.chunks_exact_mut(4).zip(block) {
            dst.copy_from_slice(&value.to_le_bytes());
        }
        h.update(&scratch[..4*block.len()]);
    }
    h.finish().to_string()
}

struct Loader<R> {
    source:R, whole:Digest32Builder, core:Digest32Builder, scratch:Vec<u8>,
}

impl<R:std::io::Read> Loader<R> {
    fn new(source:R)->Self {
        Self {source,whole:Digest32Builder::default(),core:Digest32Builder::default(),
              scratch:vec![0_u8;BUFFER]}
    }

    fn tensor(&mut self,desc:&(String,usize,String),name:&str,n:usize)->Result<Vec<f32>,LoadError>{
        if desc.0!=name || desc.1!=n || n==0 || n>2560*2560 {return Err(LoadError::Descriptor);}
        let mut local=Digest32Builder::default();
        let mut dst=Vec::with_capacity(n);
        while dst.len()<n {
            let length=BUFFER.min(4*(n-dst.len()));
            let chunk=&mut self.scratch[..length];
            self.source.read_exact(chunk).map_err(|_|LoadError::Read)?;
            local.update(chunk);
            self.whole.update(chunk);
            if name!="head" {self.core.update(chunk);}
            for p in chunk.chunks_exact(4) {
                let v=f32::from_le_bytes([p[0],p[1],p[2],p[3]]);
                if !v.is_finite() {return Err(LoadError::NonFinite);}
                dst.push(v);
            }
        }
        if local.finish().to_string()!=desc.2 {return Err(LoadError::Tensor);}
        Ok(dst)
    }

    fn finish(mut self,base:&str)->Result<Digest32,LoadError> {
        if self.source.read(&mut [0]).map_err(|_|LoadError::Read)?!=0 {
            return Err(LoadError::Trailing);
        }
        if self.whole.finish().to_string()!=base {return Err(LoadError::Whole);}
        Ok(self.core.finish())
    }
}

fn stream_model(s:&Spec,path:&Path)->Result<(Dense,[ModelId;2]),LoadError> {
    let (d,layers)=(s.d,s.layers);
    if !matches!((s.size.as_str(),layers,d),("0.5B",30,2048)|("1B",38,2560))
        || s.tensors.len()!=8*layers+2 || s.rest!=[4596297,11996549] {
        return Err(LoadError::Layout);
    }
    let src=std::fs::File::open(path.join(format!("{}.f32",s.size))).map_err(|_|LoadError::Read)?;
    let meta=src.metadata().map_err(|_|LoadError::Read)?;
    let bytes=4*(32*d+4*layers*d*(d+1)+28*(d+1)) as u64;
    if !meta.is_file() || meta.len()!=bytes || s.size_bytes!=bytes {return Err(LoadError::Size);}
    let mut loader=Loader::new(src);
    let mut desc=s.tensors.iter();
    let mut read=|name:&str,n:usize| {
        loader.tensor(desc.next().ok_or(LoadError::Descriptor)?,name,n)
    };
    let input=read("input",32*d)?;
    let mut blocks=Vec::with_capacity(4*layers);
    for l in 0..layers {
        for j in 0..4 {
            let w=read(&format!("block.{l}.{j}.W"),d*d)?;
            let b=read(&format!("block.{l}.{j}.bias"),d)?;
            blocks.push((w,b));
        }
    }
    let original=read("head",28*(d+1))?;
    if desc.next().is_some() {return Err(LoadError::Descriptor);}
    let digest=loader.finish(&s.base)?;
    let mut identity=b"dense.state.v1".to_vec();
    for n in [d as u64,layers as u64,s.rest[0] as u64,s.rest[1] as u64] {
        identity.extend_from_slice(&n.to_be_bytes());
    }
    identity.extend_from_slice(digest.to_string().as_bytes());
    let core=Digest32::of_bytes(&identity);
    let mut child=original.clone();
    for v in &mut child[8*(d+1)..9*(d+1)] {*v*=0.75;}
    child[9*(d+1)-1]+=0.225;
    if head_hash(&original)!=s.original || head_hash(&child)!=s.candidate {
        return Err(LoadError::Candidate);
    }
    let ids=[&s.original,&s.candidate].map(|head|ModelId {
        core,head:checked(head.parse()),
        weights:Digest32::of_bytes(format!("hcsn.full.v1:{}:{head}",s.base).as_bytes()),
    });
    Ok((Dense{d,layers,input,blocks,heads:[original,child],initial:s.rest},ids))
}

// Exercise error paths across a chunk boundary without changing any registered file.
fn loader_controls() {
    let n=BUFFER/4+1;
    let mut data=vec![0_u8;4*n];
    let key=Digest32::of_bytes(&data).to_string();
    let desc=("input".to_owned(),n,key.clone());
    let mut good=Loader::new(data.as_slice());
    let loaded=checked(good.tensor(&desc,"input",n));
    assert_eq!(loaded.len(),n);
    assert_eq!(checked(good.finish(&key)).to_string(),key);
    let mut wrong=Loader::new(data.as_slice());
    assert!(matches!(wrong.tensor(&desc,"head",n),Err(LoadError::Descriptor)));
    assert!(matches!(wrong.tensor(&desc,"input",n+1),Err(LoadError::Descriptor)));
    checked(wrong.tensor(&desc,"input",n));
    assert_eq!(wrong.finish("wrong"),Err(LoadError::Whole));
    assert_eq!(Loader::new(data.as_slice()).finish(&key),Err(LoadError::Trailing));
    let mut short=Loader::new(&data[..data.len()-1]);
    assert!(matches!(short.tensor(&desc,"input",n),Err(LoadError::Read)));
    data[BUFFER]=1;
    assert!(matches!(Loader::new(data.as_slice()).tensor(&desc,"input",n),Err(LoadError::Tensor)));
    data[BUFFER..].copy_from_slice(&f32::INFINITY.to_le_bytes());
    assert!(matches!(Loader::new(data.as_slice()).tensor(&desc,"input",n),Err(LoadError::NonFinite)));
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

    fn parse(m:&Dense, b:&[u8])->Option<Self> {
        if b.len() != m.layers*m.d*8+32 {return None;}
        let mut words=b.chunks_exact(4).map(|a| i32::from_be_bytes([a[0],a[1],a[2],a[3]]) as i64);
        let mut s = Self::cold(m);
        for pair in &mut s.pairs {
            *pair = [words.next()?,words.next()?];
            if pair.iter().any(|v| !(0..=Q).contains(v)) {return None;}
        }
        for n in &mut s.previous {
            *n = words.next()?;
            if !(-8*Q..=8*Q).contains(n) {return None;}
        }
        Some(s)
    }
}

fn config(model:ModelId, generation:u64) -> CellDefinitionV1 {
    let mut def = definition();
    def.max_input_bytes=320;
    def.native.width=8;
    def.native.generation=checked(Generation::new(generation));
    def.native.model_digest=model.head;
    def.runtime.generation=def.native.generation;
    def.runtime.calibration.generation=def.native.generation;
    def.runtime.native_config_digest=checked(def.native.digest());
    def.runtime.model_id=id("hcsn:full");
    def.runtime.model_manifest_digest=model.core;
    def.runtime.encoder_digest=Digest32::of_bytes(b"hcsn.raw32.previous8.v1");
    def.runtime.head_digest=model.head;
    def.runtime.weights_digest=model.weights;
    def.bundle_digest=Digest32::of_bytes(format!("hcsn.full.bundle:{}",model.weights).as_bytes());
    def.runtime.input_feature_dimension=40;
    def.runtime.state_width=8;
    def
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

fn session<'a>(m:&'a Dense, index:usize,key:ModelId, g:u64, req:CellStepInputV1,
               memory:Memory)->Session<'a> {
    assert_eq!(head_hash(&m.heads[index]),key.head.to_string());
    let def=config(key,g);
    let mut owner=checked(CellPartitionOwnerV1::new(1,2));
    checked(owner.admit(req.scope.clone(),&def,req.source_frontier,1));
    Session{model:m,index,def,input:req,owner,memory}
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

// Separate owner-supplied expectations. Never infer approval from the wire.
struct Link {
    source:ModelId, destination:ModelId, keep:bool,
    source_receipt:Digest32, data:Digest32, target_scope:Digest32,
}

impl Link {
    fn header(&self,m:&Dense)->Vec<u8> {
        let mut b=b"HCSNHO01".to_vec();
        b.push(u8::from(self.keep));
        for n in [m.layers as u64,m.d as u64,1,2] { b.extend_from_slice(&n.to_be_bytes()); }
        for digest in [self.source.core,self.source.head,self.source.weights,self.destination.core,
                       self.destination.head,self.destination.weights,self.source_receipt,
                       self.data,self.target_scope] {
            b.extend_from_slice(digest.as_array());
        }
        b
    }

    fn encode(&self,m:&Dense,memory:&Memory)->Vec<u8> {
        let mut b=self.header(m);
        let values=memory.bytes();
        assert_eq!(Digest32::of_bytes(&values),self.data);
        if self.keep { b.extend_from_slice(&values); }
        b
    }

    fn open<'a>(&self, raw:&[u8], loaded:&Loaded<'a>, which:usize,
                generation:u64, mut target:CellStepInputV1)->Option<Session<'a>> {
        let m=loaded.model;
        let expected=self.header(m);
        let key=*loaded.ids.get(which)?;
        if generation!=2 || target.scope.digest()!=self.target_scope || key!=self.destination
            || self.keep && self.source.core!=key.core || !raw.starts_with(&expected) {
            return None;
        }
        let payload=&raw[expected.len()..];
        let memory=if self.keep {
            if Digest32::of_bytes(payload)!=self.data {return None;}
            Memory::parse(m,payload)?
        } else {
            if !payload.is_empty(){return None;}
            Memory::cold(m)
        };
        target.source_frontier=Digest32::of_bytes(raw);
        Some(session(m,which,key,generation,target,memory))
    }
}

fn link(parent:&Session<'_>,last:&CellDecisionReceiptV1,keys:&[ModelId;2],which:usize,
        keep:bool,target:&CellStepInputV1)->Link {
    let snapshot=checked(parent.owner.snapshot(&last.scope));
    assert!(checked(parent.owner.pending_inference(&last.scope)).is_none());
    assert_eq!(checked(parent.owner.lookup(&last.scope,&last.operation_id,last.semantic_request_digest))
        .as_ref(),Some(last));
    assert_eq!(parent.def.runtime.weights_digest,keys[0].weights);
    let data=parent.memory.bytes();
    let parameter=id("hcsn.pred.row8");
    let mut mask=b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(parameter.as_str().as_bytes());
    let request=CellUpdateRequestV1 {
        proposal_id:target.scope.run_id.clone(),scope:last.scope.clone(),
        base_bundle_digest:parent.def.bundle_digest,source_frontier:snapshot.source_frontier,
        dataset_digest:Digest32::of_bytes(&data),dataset_bytes:data.len() as u64,
        credit_profile_digest:Digest32::of_bytes(b"fixture:no-credit"),
        trainable_mask_digest:Digest32::of_bytes(&mask),trainable_parameters:vec![parameter],
        from_generation:parent.def.runtime.generation,candidate_generation:checked(Generation::new(2)),
        budget:CellUpdateBudgetV1 {maximum_dataset_bytes:data.len() as u64,maximum_steps:1,
            maximum_elapsed_micros:1,maximum_working_bytes:256},
    };
    let edit=(which!=0).then_some(keys[which].weights);
    let outcome=checked(propose_cell_update(&parent.def,&parent.owner,&mut Edit(edit),&request));
    match outcome {
        CellUpdateOutcomeV1::NoUpdate=>assert!(edit.is_none()),
        CellUpdateOutcomeV1::Candidate(v)=>{
            assert_eq!(Some(v.candidate_artifact_digest),edit);
            assert_eq!(v.authority,AuthorityPosture::DENY_ALL);
        }
    }
    assert_eq!(checked(parent.owner.snapshot(&last.scope)),snapshot);
    let mut source=b"hcsn.handoff.source.v1".to_vec();
    for h in [last.scope.digest(),last.bundle_digest,last.source_frontier,last.semantic_request_digest,
              last.operation_digest,last.model_output_digest,last.checkpoint_after] {
        source.extend_from_slice(h.as_array());
    }
    Link {source:keys[0],destination:keys[which],keep,source_receipt:Digest32::of_bytes(&source),
          data:request.dataset_digest,target_scope:target.scope.digest()}
}

fn run(m:Dense,ids:[ModelId;2],events:&[[i64;32];4]) {
    let loaded=Loaded{model:&m,ids};
    let keys=loaded.ids;
    let mut parent=session(&m,0,keys[0],1,input("lineage:parent"),Memory::cold(&m));
    parent.tick(0,&events[0]);
    let (last,_)=parent.tick(1,&events[1]);
    let snapshot=checked(parent.owner.snapshot(&last.scope));
    let original=parent.memory.clone();
    let mut outcomes=Vec::new();
    for (name,which,keep) in [("same",0,true),("edited",1,true),("reset",1,false)] {
        let target=input(&format!("lineage:{name}"));
        let plan=link(&parent,&last,&keys,which,keep,&target);
        let bytes=plan.encode(&m,&original);
        let file=std::env::temp_dir().join(format!("handoff-{}-{}-{name}",std::process::id(),m.d));
        let mut f=checked(OpenOptions::new().create_new(true).write(true).open(&file));
        checked(f.write_all(&bytes)); checked(f.sync_all()); drop(f);
        let raw=checked(fs::read(&file)); checked(fs::remove_file(file));
        assert_eq!(raw,bytes);
        let decode=|b:&[u8]| plan.open(b,&loaded,which,2,target.clone());
        let mut bad=raw.clone();
        bad[8]^=1;
        assert!(decode(&bad).is_none());
        assert!(decode(&raw[..raw.len()-1]).is_none());
        let mut extra=raw.clone(); extra.push(0);
        assert!(decode(&extra).is_none());
        assert!(plan.open(&raw,&loaded,which,1,target.clone()).is_none());
        assert!(plan.open(&raw,&loaded,1-which,2,target.clone()).is_none());
        assert!(plan.open(&raw,&loaded,which,2,input("wrong-run")).is_none());
        if keep {
            let mut changed=raw.clone();
            let offset=plan.header(&m).len();
            changed[offset+3]^=1;
            assert!(decode(&changed).is_none());
            let mut invalid=original.bytes();
            invalid[..4].copy_from_slice(&((Q+1) as u32).to_be_bytes());
            assert!(Memory::parse(&m,&invalid).is_none());
        }
        let mut child=decode(&raw).expect("valid handoff");
        assert_eq!(child.memory,if keep {original.clone()} else {Memory::cold(&m)});
        let (receipt,scores)=child.tick(2,&events[2]);
        assert_eq!(receipt.checkpoint_before,Digest32::ZERO);
        let (later,_)=child.tick(3,&events[3]);
        assert_eq!(later.checkpoint_before,receipt.checkpoint_after);
        outcomes.push((scores, child.memory, later));
        assert_eq!(parent.memory,original);
        assert_eq!(checked(parent.owner.snapshot(&last.scope)),snapshot);
    }
    let (a,b,c)=(&outcomes[0],&outcomes[1],&outcomes[2]);
    assert_eq!(a.1.pairs,b.1.pairs);
    assert_ne!(b.1.pairs,c.1.pairs);
    assert_ne!(a.2.representation.prediction_q24,b.2.representation.prediction_q24);
    for j in 0..28 {assert_eq!(a.0[j].to_bits()!=b.0[j].to_bits(),j==8);}
    assert!(b.0.iter().zip(c.0).any(|(x,y)|(*x-y).abs()>1e-5));
    println!("HANDOFF width={} pairs={} bytes={} children=3 commits=8",
             m.d,original.pairs.len(),original.bytes().len());
}

fn run_size(name:&str) {
    assert_eq!(Digest32::of_bytes(VECTORS).to_string(),VECTORS_SHA);
    loader_controls();
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let s=cases.models.iter().find(|m|m.size==name).expect("registered size");
    let root=std::env::var_os("HCSN_TEST_ROOT").expect("HCSN_TEST_ROOT");
    let (m,ids)=checked(stream_model(s,Path::new(&root)));
    println!("LOADED {} bytes={} tensors={} scratch={} invalid=7",name,s.size_bytes,s.tensors.len(),BUFFER);
    run(m,ids,&s.events);
}

#[test]
fn dense_handoff_05b() {run_size("0.5B");}

#[test]
fn dense_handoff_1b() {run_size("1B");}
