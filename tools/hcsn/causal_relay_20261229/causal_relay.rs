//! Offline child of dense::handoff. No worker, external command or service.
use super::*;
use crate::{CellJournalPartitionV1, CellOwnerJournalV1, FileAnchorWitnessStore, JournalScope};
use std::path::PathBuf;
use std::process::{self,Command};

type Log = CellOwnerJournalV1<FileAnchorWitnessStore,crate::SparseConfig>;
type Partition = CellJournalPartitionV1<crate::SparseConfig>;
const CHILD: &str = "HCSN_RELAY_CHILD_V1";
const TARGET: &str = "relay:recipient";
const APPLIED: i32 = 81;
const RETIRED: i32 = 82;
const REPLAYED: i32 = 83;

fn sha(raw:&[u8])->Digest32 { Digest32::of_bytes(raw) }

struct Folder(PathBuf);

impl Folder {
    fn fresh(d:usize)->Self {
        let root=std::env::temp_dir().join(format!("relay-{}-{d}",process::id()));
        checked(fs::create_dir(&root));
        Self(checked(root.canonicalize()))
    }
    fn put(&self,name:&str,data:&[u8]) {
        let mut f=checked(OpenOptions::new().write(true).create_new(true).open(self.0.join(name)));
        checked(f.write_all(data));
        checked(f.sync_all());
    }
    fn get(&self,name:&str)->Vec<u8> { checked(fs::read(self.0.join(name))) }
    fn open(&self,s:&Partition,create:bool)->Result<Log,CellExecutionError>{
        let file=|name:&str|checked(OpenOptions::new().read(true).write(true)
            .create_new(create).open(self.0.join(name)));
        let anchor=checked(FileAnchorWitnessStore::open(file("anchor"),
            JournalScope{scope_digest:s.scope.digest(),objective_digest:input(TARGET).objective_digest},
            s.definition.runtime.generation,64));
        Log::open(file("journal"),anchor,vec![s.clone()],64)
    }
    // A separate parent-held pin over the exact two files, the transferred
    // envelope and the continuation state. It is not a hardware trust root.
    fn image(&self,state:&str)->Digest32{
        let mut bytes=b"relay.image.v1".to_vec();
        for name in ["wire","journal","anchor",state] {
            bytes.extend_from_slice(sha(&self.get(name)).as_array());
        }
        sha(&bytes)
    }
}

impl Drop for Folder {
    fn drop(&mut self){
        // Child paths are never owned by a child process, including panic unwinds.
        if std::env::var_os(CHILD).is_some() {return;}
        for name in ["wire","journal","anchor","first","second","retired"] {
            let _=fs::remove_file(self.0.join(name));
        }
        let _=fs::remove_dir(&self.0);
    }
}

fn receipt_id(r:&CellDecisionReceiptV1)->Digest32{
    assert_eq!(r.authority,AuthorityPosture::DENY_ALL);
    assert_eq!(r.selected_candidate,id("abstain"));
    let mut b=b"relay.receipt.v1".to_vec();
    for h in [r.scope.digest(),r.bundle_digest,r.source_frontier,r.semantic_request_digest,
              r.operation_digest,r.model_output_digest,r.checkpoint_before,r.checkpoint_after] {
        b.extend_from_slice(h.as_array());
    }
    for n in r.representation.drive_q24.iter().chain(r.representation.prediction_q24.iter()) {
        b.extend_from_slice(&n.to_be_bytes());
    }
    sha(&b)
}

#[derive(serde::Deserialize,serde::Serialize)]
#[serde(deny_unknown_fields)]
struct Expect {
    d:usize, model:[String;3], source:String, data:String, wire:String,
    previous:[[i64;8];2], receipts:[String;2], states:[String;2],
}

impl Expect {
    fn spec(&self)->Partition {
        let model=ModelId{core:checked(self.model[0].parse()),head:checked(self.model[1].parse()),
                          weights:checked(self.model[2].parse())};
        Partition {scope:input(TARGET).scope,definition:config(model,2),
            source_frontier:checked(self.wire.parse()),writer_epoch:1}
    }
    fn revoke(&self)->Digest32 {
        sha(format!("relay.revoke.v1:{}:{}:{}",self.wire,self.receipts[1],self.states[1]).as_bytes())
    }
    fn verify_state(&self,bytes:&[u8],i:usize)->bool {
        bytes.len()==8*self.d*(if self.d==192 {6} else {24})+32 && sha(bytes).to_string()==self.states[i]
    }
}

fn request(s:&Partition,t:usize,event:&[i64;32],prior:&[i64;8])->(CellStepInputV1,Event){
    let mut values=event.to_vec();
    values.extend_from_slice(prior);
    let encoder=Event(values);
    let mut req=input(TARGET);
    req.source_frontier=s.source_frontier;
    req.operation_id=id(&format!("handoff:{t}"));
    req.monotonic_micros=10+10*t as u64;
    req.observation=encoder.bytes();
    for c in &mut req.candidates {c.allowed=c.candidate_id==id("abstain");}
    (req,encoder)
}

fn physical(s:&Partition,log:&mut Log,m:&Dense,x:&mut Memory,t:usize,event:&[i64;32])
    ->CellDecisionReceiptV1 {
    let (req,encoder)=request(s,t,event,&x.previous);
    let now=req.monotonic_micros;
    let entry=checked(enter_cell_step(&s.definition,log,&encoder,req,now));
    let CellStepEntryV1::Ready(ready)=entry else {panic!("already committed")};
    let mut port=PhysicalPort {runtime:&s.definition.runtime,expected:&encoder,model:m,
        state:x.pairs.clone(),generation:1,scores:None,saved:None,lose_reply:false,reads:0};
    let mut clock=now;
    let value=checked(infer_cell_with_clock(*ready,log,&mut port,||{clock+=1;clock}));
    let decision=checked(decide_cell(value,now+4));
    let receipt=checked(commit_cell_step(log,decision,now+5));
    let y=port.scores.expect("physical").map(|v|(v*Q as f32).round() as i64);
    assert_eq!(receipt.representation.prediction_q24.as_slice(),x.previous.as_slice());
    assert_eq!(receipt.representation.drive_q24.as_slice(),&y[..8]);
    x.pairs=port.state;
    for i in 0..4 {
        x.previous[i]=2*y[8+i]-Q;
        x.previous[4+i]=y[4+i];
    }
    receipt
}

fn replay(s:&Partition,log:&Log,a:&Expect,t:usize,event:&[i64;32])->CellDecisionReceiptV1 {
    let (req,encoder)=request(s,t,event,&a.previous[t-2]);
    let mut wrong=req.clone();
    wrong.scope.principal_digest=sha(b"other-owner");
    assert!(matches!(enter_cell_step(&s.definition,log,&encoder,wrong,80),
        Err(CellExecutionError::ScopeMismatch)));
    let mut conflict=req.clone();
    conflict.observation[7]^=1;
    assert!(matches!(enter_cell_step(&s.definition,log,&encoder,conflict,80),
        Err(CellExecutionError::OperationConflict)));
    let entry=checked(enter_cell_step(&s.definition,log,&encoder,req,80));
    let CellStepEntryV1::Replayed(receipt)=entry else {panic!("physical redispatch")};
    assert_eq!(receipt_id(&receipt).to_string(),a.receipts[t-2]);
    *receipt
}

fn load(d:usize,s:&Spec)->(Dense,String) {
    if d==192 {
        return (compact(),"4a9cde1eebc4a166e6800dd743807de22476a3dfcb20fe49be3af20523d9dd1d".to_owned());
    }
    assert_eq!((d,s.size.as_str(),s.d),(1024,"0.1B",1024));
    let root=std::env::var_os("HCSN_TEST_ROOT").expect("HCSN_TEST_ROOT");
    (Dense::load(s,Path::new(&root)),s.base.clone())
}

fn first(f:&Folder,a:&Expect,s:&Partition,case:&Spec) {
    let (m,base)=load(a.d,case);
    let loaded=inspect(&m,&base);
    let plan=Link{source:loaded.ids[0],destination:loaded.ids[1],keep:true,
        source_receipt:checked(a.source.parse()),data:checked(a.data.parse()),target_scope:s.scope.digest()};
    let raw=f.get("wire");
    assert_eq!(sha(&raw),s.source_frontier);
    assert!(plan.open(&raw,&loaded,1,2,input("relay:other")).is_none());
    let session=plan.open(&raw,&loaded,1,2,input(TARGET)).expect("admitted");
    assert_eq!(session.def,s.definition);
    assert_eq!(session.input.source_frontier,s.source_frontier);
    let mut x=session.memory;
    assert_eq!(x.previous,a.previous[0]);
    let mut log=checked(f.open(s,true));
    let r=physical(s,&mut log,&m,&mut x,2,&case.events[2]);
    assert_eq!(receipt_id(&r).to_string(),a.receipts[0]);
    let raw=x.bytes();
    assert!(a.verify_state(&raw,0));
    f.put("first",&raw);
    // Intentionally exit before replying or dropping the active journal owner.
    process::exit(APPLIED);
}

// Rejection-only guard for this retired lineage. Never grants permission.
// A newer outer writer epoch must not revive a retired generation, identical
// source receipt or identical memory packaged with a different policy.
fn retired(a:&Expect,raw:&[u8],next_epoch:u64)->bool {
    if next_epoch<=2 || raw.len()<329 || &raw[..8]!=b"HCSNHO01" {return true;}
    let generation=u64::from_be_bytes(checked(raw[33..41].try_into()));
    let source=Digest32::from_array(checked(raw[233..265].try_into()));
    let payload=Digest32::from_array(checked(raw[265..297].try_into()));
    generation<=2 || source.to_string()==a.source || payload.to_string()==a.data
        || sha(raw).to_string()==a.wire
}

fn child(d:usize,case:&Spec,stage:i32)->! {
    let cwd=checked(std::env::current_dir());
    assert_eq!(cwd.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
    let expected_dir=checked(std::env::var("HCSN_RELAY_DIR"));
    assert_eq!(cwd.file_name().and_then(|v|v.to_str()),Some(expected_dir.as_str()));
    assert!(cwd.file_name().and_then(|s|s.to_str()).expect("dir").starts_with("relay-"));
    let f=Folder(cwd);
    let a:Expect=checked(serde_json::from_str(&checked(std::env::var("HCSN_RELAY_PLAN"))));
    assert_eq!(a.d,d);
    let s=a.spec();
    assert_eq!(sha(&f.get("wire")),s.source_frontier);
    if stage==APPLIED {first(&f,&a,&s,case); unreachable!();}
    assert!(matches!(stage,RETIRED|REPLAYED));
    let state=if stage==RETIRED {"second"} else {"retired"};
    let pin=f.image(state);
    assert_eq!(pin.to_string(),checked(std::env::var("HCSN_RELAY_IMAGE")));
    let mut log=checked(f.open(&s,false));
    let before=checked(log.snapshot(&s.scope));
    for t in [2,3] {replay(&s,&log,&a,t,&case.events[t]);}
    assert_eq!(pin,f.image(state));
    if stage==RETIRED {
        assert_eq!(before.writer_epoch,1);
        assert_eq!(before.source_frontier,s.source_frontier);
        assert!(a.verify_state(&f.get("second"),1));
        checked(log.reset_at_frontier(&s.scope,a.revoke(),2));
        f.put("retired",a.revoke().as_array());
        process::exit(RETIRED);
    }
    assert_eq!(before.writer_epoch,2);
    assert_eq!(before.source_frontier,a.revoke());
    assert!(before.checkpoint.is_none());
    assert_eq!(f.get("retired").as_slice(),a.revoke().as_array());
    for epoch in [1,2] {
        assert!(matches!(log.reset_at_frontier(&s.scope,s.source_frontier,epoch),
            Err(CellExecutionError::CommitConflict)));
    }
    let (mut fresh,encoder)=request(&s,3,&case.events[3],&a.previous[1]);
    fresh.operation_id=id("relay:republish");
    assert!(matches!(enter_cell_step(&s.definition,&log,&encoder,fresh,80),
        Err(CellExecutionError::StaleSource)));
    let mut old=f.get("wire");
    assert!(retired(&a,&old,3));
    old[33..41].copy_from_slice(&3_u64.to_be_bytes());
    old[8]=0;
    old.truncate(329);
    assert!(retired(&a,&old,3));
    old[233]^=1; // New receipt label, unchanged source memory.
    assert!(retired(&a,&old,3));
    old[265]^=1; // Distinct source and payload must not trigger this one guard.
    assert!(!retired(&a,&old,3));
    old[233]^=1; // New payload label, old receipt.
    assert!(retired(&a,&old,3));
    assert_eq!(before,checked(log.snapshot(&s.scope)));
    assert_eq!(pin,f.image(state));
    process::exit(REPLAYED);
}

fn launch(f:&Folder,a:&Expect,name:&str,stage:i32,pin:Digest32) {
    let case=format!("causal_registered::dense::handoff::relay::{name}");
    let out=checked(Command::new(checked(std::env::current_exe()))
        .args(["--exact",case.as_str(),"--nocapture","--test-threads=1"])
        .current_dir(&f.0)
        .env(CHILD,stage.to_string())
        .env("HCSN_RELAY_DIR",f.0.file_name().expect("name"))
        .env("HCSN_RELAY_PLAN",checked(serde_json::to_string(a)))
        .env("HCSN_RELAY_IMAGE",pin.to_string())
        .output());
    assert_eq!(out.status.code(),Some(stage),"{}\n{}",
        String::from_utf8_lossy(&out.stdout),String::from_utf8_lossy(&out.stderr));
}

fn exercise(d:usize,name:&str){
    assert_eq!(sha(VECTORS).to_string(),VECTORS_SHA);
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let case=&cases.models[0];
    if let Ok(stage)=std::env::var(CHILD) {child(d,case,checked(stage.parse()));}
    let f=Folder::fresh(d);
    let (m,base)=load(d,case);
    let loaded=inspect(&m,&base);
    let mut src=session(&m,0,loaded.ids[0],1,input("relay:source"),Memory::cold(&m));
    src.tick(0,&case.events[0]);
    let (last,_)=src.tick(1,&case.events[1]);
    let target=input(TARGET);
    let plan=link(&src,&last,&loaded.ids,1,true,&target);
    let wire=plan.encode(&m,&src.memory);
    f.put("wire",&wire);
    let mut reference=plan.open(&wire,&loaded,1,2,target).expect("reference");
    let start=reference.memory.previous;
    let (r1,_)=reference.tick(2,&case.events[2]);
    let first=reference.memory.clone();
    let (r2,_)=reference.tick(3,&case.events[3]);
    let second=&reference.memory;
    assert_ne!(first.pairs,second.pairs);
    let key=loaded.ids[1];
    let a=Expect{d,model:[key.core,key.head,key.weights].map(|h|h.to_string()),
        source:plan.source_receipt.to_string(),data:plan.data.to_string(),wire:sha(&wire).to_string(),
        previous:[start,first.previous],receipts:[receipt_id(&r1).to_string(),receipt_id(&r2).to_string()],
        states:[sha(&first.bytes()).to_string(),sha(&second.bytes()).to_string()]};
    let s=a.spec();

    // Different process takes the old parent's complete state, then exits
    // after one journaled child commit and a durable HCSN state write.
    launch(&f,&a,name,APPLIED,Digest32::ZERO);
    let mut log=checked(f.open(&s,false));
    let bytes=f.get("first");
    assert!(a.verify_state(&bytes,0));
    let mut x=Memory::parse(&m,&bytes).expect("first state");
    assert_eq!(x,first);
    let previous=f.image("first");
    assert_eq!(replay(&s,&log,&a,2,&case.events[2]),r1);
    let witnessed=checked(log.witnessed_checkpoint(&s.scope,&r1.operation_id,r1.semantic_request_digest));
    assert_eq!(witnessed.receipt,r1);
    assert_eq!(previous,f.image("first"));
    let actual=physical(&s,&mut log,&m,&mut x,3,&case.events[3]);
    assert_eq!(actual,r2);
    assert_eq!(&x,second);
    assert_eq!(actual.checkpoint_before,r1.checkpoint_after);
    f.put("second",&x.bytes());
    assert!(!a.verify_state(&bytes,1));
    let mut flipped=x.bytes();
    flipped[3]^=1;
    assert!(!a.verify_state(&flipped,1));
    drop(log);

    // Freeze the complete pre-revocation image for rollback controls only.
    let current=f.image("second");
    assert_ne!(previous,current);
    let archive=Folder::fresh(d+1);
    for n in ["wire","journal","anchor","second"] {archive.put(n,&f.get(n));}
    assert_eq!(archive.image("second"),current);
    launch(&f,&a,name,RETIRED,current);
    let final_pin=f.image("retired");
    assert_ne!(current,final_pin);
    let current_log=checked(f.open(&s,false));
    let new=checked(current_log.snapshot(&s.scope));
    assert_eq!((new.writer_epoch,new.source_frontier),(2,a.revoke()));
    assert!(new.checkpoint.is_none());
    drop(current_log);

    // Old journal with today's anchor must be rejected by the real journal.
    let partial=Folder::fresh(d+2);
    partial.put("journal",&archive.get("journal"));
    partial.put("anchor",&f.get("anchor"));
    assert!(partial.open(&s,false).is_err());
    // Rolling back BOTH files reproduces a valid historical view. It fails
    // the separate trusted parent's epoch/frontier and image checks.
    let historical=checked(archive.open(&s,false));
    let old=checked(historical.snapshot(&s.scope));
    assert_eq!((old.writer_epoch,old.source_frontier),(1,s.source_frontier));
    assert_eq!(replay(&s,&historical,&a,3,&case.events[3]),r2);
    assert_ne!((old.writer_epoch,old.source_frontier),(new.writer_epoch,new.source_frontier));
    assert_ne!(archive.image("second"),final_pin);
    drop(historical);
    let mut wrong=s.clone();
    wrong.definition.runtime.weights_digest=loaded.ids[0].weights;
    assert!(f.open(&wrong,false).is_err());
    launch(&f,&a,name,REPLAYED,final_pin);
    assert_eq!(f.image("retired"),final_pin);
    println!("RELAY width={d} children=3 journal_commits=2 exact_replays=6 epoch=2 rollback_cases=2");
}

#[test]
fn compact_relay(){exercise(192,"compact_relay");}

#[test]
fn dense_relay_01b(){exercise(1024,"dense_relay_01b");}
