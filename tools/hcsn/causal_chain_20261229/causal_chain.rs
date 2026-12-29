//! Four unseen events on one real journal. Never pass a future state or output.
use super::*;

const CHAIN_TEST:&str="causal_registered::dense::handoff::relay::precommit::witness::race::chain::compact_chain";
const STAGE:&str="state-ledger";
const TEMP:&str="next-slot";
const CLOCK_GAP:i32=85;
const NO_SAMPLE:i32=86;
const WRITTEN:i32=87;
const HOST_DONE:i32=88;
const BOTH_DONE:i32=89;

fn key(n:usize)->&'static str {if n%2==1 {"a-slot"} else {"b-slot"}}

struct Directory(Folder);
impl Drop for Directory{
    fn drop(&mut self){
        for name in [STAGE,key(1),key(2),TEMP] {let _=fs::remove_file(self.0.0.join(name));}
    }
}

#[derive(serde::Serialize,serde::Deserialize,Clone)]
#[serde(deny_unknown_fields)]
struct Op{n:usize,source:Control}

#[derive(serde::Serialize,serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Slot{n:usize,previous:String,previous_checkpoint:String,p:Pending}

fn ledger(f:&Folder,s:&Partition,create:bool)->Option<FileAnchorWitnessStore>{
    let path=f.0.join(STAGE);
    let file=OpenOptions::new().read(true).write(true).create_new(create).open(path).ok()?;
    if !create && file.metadata().ok()?.len()==0 {return None;}
    let domain=JournalScope{scope_digest:s.scope.digest(),
        objective_digest:sha(format!("chain.v1:{}:{}",s.source_frontier,s.definition.runtime.weights_digest).as_bytes())};
    FileAnchorWitnessStore::open(file,domain,s.definition.runtime.generation,16).ok()
}

fn odd(n:usize,s:&Partition,raw:&[u8])->JournalAnchor{
    let mut a=anchor1(s,raw);
    a.sequence=2*n as u64-1;
    a
}

fn even(n:usize,s:&Partition,log:&Log,r:&CellDecisionReceiptV1,raw:&[u8])->Option<JournalAnchor>{
    let seal=confirmation(s,log,r,raw)?;
    let staged=odd(n,s,raw);
    Some(JournalAnchor{sequence:staged.sequence+1,
        checkpoint_digest:sha(format!("chain.done.v1:{}:{}:{}",n,staged.checkpoint_digest,sha(&seal)).as_bytes())})
}

fn read_slot(f:&Folder,s:&Partition,n:usize)->Option<(Slot,Vec<u8>)>{
    let raw=read_small(f,key(n))?;
    let slot:Slot=serde_json::from_slice(&raw).ok()?;
    let p=&slot.p;
    if serde_json::to_vec(&slot).ok()?!=raw || slot.n!=n || p.version!=1 ||
        p.epoch!=s.writer_epoch || p.scope!=s.scope.digest().to_string() ||
        p.frontier!=s.source_frontier.to_string() || p.cost!=[4096,4096,3,20] {return None;}
    Some((slot,raw))
}

fn valid(slot:&Slot,r:&CellDecisionReceiptV1)->bool{
    slot.p.decision==receipt_id(r).to_string() &&
    slot.p.semantic==r.semantic_request_digest.to_string() &&
    slot.previous_checkpoint==r.checkpoint_before.to_string() &&
    slot.p.drive.as_slice()==r.representation.drive_q24.as_slice() &&
    slot.p.prior.as_slice()==r.representation.prediction_q24.as_slice()
}

struct Stream<'a>{f:&'a Folder,op:&'a Op,session:&'a Session<'a>,s:&'a Partition}

impl Stream<'_>{
    // The current witness authenticates the slot AND the live journal head.
    // Never continue from whichever slot happens to have the largest number.
    fn latest(&self,n:usize,log:&Log,current:Option<JournalAnchor>)->Option<(Memory,Digest32)>{
        let s=self.s;
        let snapshot=log.snapshot(&s.scope).ok()?;
        if snapshot.source_frontier!=s.source_frontier || snapshot.writer_epoch!=1 ||
            log.pending_inference(&s.scope).ok()?.is_some() {return None;}
        if n==0 {
            if current.is_some() || snapshot.checkpoint.is_some() {return None;}
            return Some((self.session.memory.clone(),Digest32::ZERO));
        }
        let (slot,raw)=read_slot(self.f,s,n)?;
        let request_id=id(&format!("handoff:{}",n+1));
        let r=log.lookup(&s.scope,&request_id,slot.p.semantic.parse().ok()?).ok()??;
        if !valid(&slot,&r) || Some(even(n,s,log,&r,&raw)?)!=current {return None;}
        let x=Memory::parse(self.session.model,&slot.p.state)?;
        Some((x,r.checkpoint_after))
    }

    fn produce(&self,log:&mut Log,store:&mut FileAnchorWitnessStore,cut:i32)->Option<i32>{
        let (n,s)=(self.op.n,self.s);
        let previous=store.current().ok()?;
        let (mut x,checkpoint)=self.latest(n-1,log,previous)?;
        let previous_state=sha(&x.bytes());
        let (req,encoder)=request(s,n+1,&self.op.source.event,&x.previous);
        let now=req.monotonic_micros;
        let semantic=canonical_cell_step_request_digest_v1(&s.definition,&req).ok()?;
        let entry=enter_cell_step(&s.definition,log,&encoder,req,now).ok()?;
        let CellStepEntryV1::Ready(ready)=entry else {return None;};
        let mut port=PhysicalPort{runtime:&s.definition.runtime,expected:&encoder,model:self.session.model,
            state:x.pairs,generation:1,scores:None,saved:None,lose_reply:false,reads:0};
        let mut clock=now;
        let value=checked(infer_cell_with_clock(*ready,log,&mut port,||{
            clock+=1;
            if cut==CLOCK_GAP && clock==now+2 {process::exit(CLOCK_GAP);}
            clock
        }));
        let proposal=checked(decide_cell(value,now+4));
        let feature=port.saved.expect("response");
        let y=port.scores.expect("scores").map(|v|(v*Q as f32).round() as i64);
        x.pairs=port.state;
        for i in 0..4 {x.previous[i]=2*y[8+i]-Q;x.previous[4+i]=y[4+i];}
        let p=Pending{version:1,epoch:1,scope:s.scope.digest().to_string(),frontier:s.source_frontier.to_string(),
            source_state:previous_state.to_string(),semantic:semantic.to_string(),
            decision:receipt_id(proposal.receipt()).to_string(),response:tags(&feature),
            prior:checked(feature.prediction_q24.as_slice().try_into()),
            drive:checked(feature.drive_q24.as_slice().try_into()),
            cost:[feature.observed_memory_bytes,feature.transient_allocation_bytes,
                  feature.queue_age_micros,feature.latency_micros],state:x.bytes()};
        let slot=Slot{n,previous:previous.map_or(Digest32::ZERO,|p|p.checkpoint_digest).to_string(),
                      previous_checkpoint:checkpoint.to_string(),p};
        let raw=checked(serde_json::to_vec(&slot));
        assert!(raw.len()<=65536);
        put(self.f,TEMP,&raw);
        checked(fs::rename(self.f.0.join(TEMP),self.f.0.join(key(n))));
        sync_dir(self.f);
        let staged=odd(n,s,&raw);
        checked(store.compare_and_swap(previous,staged));
        if cut==WRITTEN {process::exit(WRITTEN);}
        let r=checked(commit_cell_step(log,proposal,now+5));
        assert!(valid(&slot,&r));
        if cut==HOST_DONE {process::exit(HOST_DONE);}
        assert_eq!(cut,BOTH_DONE);
        let final_pin=even(n,s,log,&r,&raw).expect("live");
        checked(store.compare_and_swap(Some(staged),final_pin));
        process::exit(BOTH_DONE)
    }

    fn recover(&self,log:&mut Log,store:&mut FileAnchorWitnessStore)->Option<i32>{
        let (s,n)=(self.s,self.op.n);
        let current=store.current().ok()??;
        let snap=log.snapshot(&s.scope).ok()?;
        if snap.writer_epoch!=1 || snap.source_frontier!=s.source_frontier {return None;}
        let pending=log.pending_inference(&s.scope).ok()?;
        if pending.as_ref().is_some_and(|v|v.host_queue_age_micros.is_none()){
            let (prior,_)=read_slot(self.f,s,n.checked_sub(1)?)?;
            let x=Memory::parse(self.session.model,&prior.p.state)?;
            let (req,enc)=request(s,n+1,&self.op.source.event,&x.previous);
            assert!(matches!(enter_cell_step(&s.definition,log,&enc,req.clone(),80),
                Err(CellExecutionError::InferencePending)));
            assert!(matches!(recover_cell_inference(&s.definition,log,&enc,req,&mut NoReads,80),
                Err(CellExecutionError::UnmeasuredQueueCost)));
            return Some(NO_SAMPLE);
        }
        if current.sequence!=2*n as u64 && current.sequence!=2*n as u64-1 {return None;}
        let (slot,raw)=read_slot(self.f,s,n)?;
        let staged=odd(n,s,&raw);
        let sealed=current.sequence==staged.sequence+1;
        if sealed {self.latest(n,log,Some(current))?;}
        else if current!=staged {return None;}
        let x=Memory::parse(self.session.model,&slot.p.state)?;
        if n==1 {
            if slot.previous!=Digest32::ZERO.to_string() ||
                slot.p.source_state!=self.op.source.source_state ||
                slot.p.prior!=self.session.memory.previous {return None;}
        } else {
            let (prev,_)=read_slot(self.f,s,n-1)?;
            let previous=Memory::parse(self.session.model,&prev.p.state)?;
            if slot.p.source_state!=sha(&prev.p.state).to_string() ||
               slot.p.prior!=previous.previous {return None;}
            let r=log.lookup(&s.scope,&id(&format!("handoff:{n}")),prev.p.semantic.parse().ok()?).ok()??;
            if !valid(&prev,&r) || r.checkpoint_after.to_string()!=slot.previous_checkpoint {return None;}
        }
        let (req,enc)=request(s,n+1,&self.op.source.event,&slot.p.prior);
        let now=req.monotonic_micros;
        let semantic=canonical_cell_step_request_digest_v1(&s.definition,&req).ok()?;
        if semantic.to_string()!=slot.p.semantic {
            assert!(matches!(enter_cell_step(&s.definition,log,&enc,req,80),
                Err(CellExecutionError::OperationConflict)));
            return None;
        }
        let used=pending.is_some();
        let saved=if let Some(waiting)=pending {
            if sealed || waiting.host_queue_age_micros!=Some(1) ||
                waiting.semantic_request_digest!=semantic {return None;}
            let q=crate::cell_inference::feature_request(&waiting.model_request);
            let mut port=Readback(Some(slot.p.feature(s,&q)?));
            let value=recover_cell_inference(&s.definition,log,&enc,req,&mut port,now+3).ok()?;
            if port.0.is_some() {return None;}
            let decision=decide_cell(value,now+4).ok()?;
            if !valid(&slot,decision.receipt()) {return None;}
            commit_cell_step(log,decision,now+5).ok()?
        }else{
            let result=enter_cell_step(&s.definition,log,&enc,req,80).ok()?;
            let CellStepEntryV1::Replayed(r)=result else {return None;};
            *r
        };
        if !valid(&slot,&saved) {return None;}
        let pin=even(n,s,log,&saved,&raw)?;
        if !sealed {store.compare_and_swap(Some(staged),pin).ok()?;}
        let (restored,checkpoint)=self.latest(n,log,store.current().ok()?)?;
        if restored!=x || checkpoint!=saved.checkpoint_after {return None;}
        Some(if used {USED_READBACK}else{USED_REPLAY})
    }
}

struct NoReads;
impl CellInferenceReadbackPortV1 for NoReads {
    fn read_feature(&mut self,_:&NeuronFeatureRequestV1)
        ->Result<Option<NeuronFeatureReceiptV1>,NeuronModelError>{panic!("unmeasured readback")}
}

fn chain_worker(mode:&str)->!{
    let cwd=checked(std::env::current_dir());
    assert_eq!(cwd.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
    assert!(cwd.file_name().and_then(|v|v.to_str()).expect("dir").starts_with("relay-"));
    let f=Folder(cwd);
    let op:Op=checked(serde_json::from_str(&checked(std::env::var(INPUT))));
    assert!((1..=5).contains(&op.n));
    let m=compact();
    let loaded=inspect(&m,"4a9cde1eebc4a166e6800dd743807de22476a3dfcb20fe49be3af20523d9dd1d");
    let session=op.source.session(&f,&loaded).expect("lineage");
    let s=op.source.partition(&session);
    let flow=Stream{f:&f,op:&op,session:&session,s:&s};
    let create=mode!="recover" && op.n==1;
    let mut store=ledger(&f,&s,create).expect("state witness");
    let mut log=checked(f.open(&s,create));
    let result=if mode=="recover" {flow.recover(&mut log,&mut store)}
        else {flow.produce(&mut log,&mut store,checked(mode.parse()))};
    process::exit(result.unwrap_or(REFUSED))
}

fn execute(f:&Folder,op:&Op,mode:&str,expected:i32){
    let result=Command::new(checked(std::env::current_exe()))
        .args(["--exact",CHAIN_TEST,"--nocapture","--test-threads=1"])
        .current_dir(&f.0).env_clear().env("TMPDIR",checked(std::env::temp_dir().canonicalize()))
        .env(CHILD,mode).env(INPUT,checked(serde_json::to_string(op)))
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::inherit()).spawn();
    let code=Running(checked(result)).finish(Instant::now()+CHILD_WAIT);
    assert_eq!(code,expected,"event {} mode {mode}",op.n);
}

fn disk(f:&Folder)->Vec<Option<Vec<u8>>>{
    ["wire","journal","anchor",STAGE,key(1),key(2),TEMP].into_iter()
        .map(|name|if exists(f,name){Some(f.get(name))}else{None}).collect()
}

fn readonly(f:&Folder,op:&Op,mode:&str,expected:i32){
    let before=disk(f);
    execute(f,op,mode,expected);
    assert_eq!(disk(f),before);
}

fn swap_test(f:&Folder,op:&Op,mode:&str,replace:&[(&str,&[u8])]){
    let baseline=disk(f);
    let mut original=Vec::new();
    for &(name,bytes) in replace {
        let actual=f.get(name);
        assert_ne!(actual.as_slice(),bytes);
        original.push((name,actual));
        replace_fixture(f,name,bytes);
    }
    readonly(f,op,mode,REFUSED);
    for (name,bytes) in original {replace_fixture(f,name,&bytes);}
    assert_eq!(disk(f),baseline);
}

#[test]
fn compact_chain(){
    if let Ok(mode)=std::env::var(CHILD){chain_worker(&mode);}
    assert_eq!(sha(VECTORS).to_string(),VECTORS_SHA);
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let case=&cases.models[0];
    let (m,base)=load(192,case);
    let loaded=inspect(&m,&base);
    let mut src=session(&m,0,loaded.ids[0],1,input("chain:source"),Memory::cold(&m));
    src.tick(0,&case.events[0]);
    let (last,_)=src.tick(1,&case.events[1]);
    let plan=link(&src,&last,&loaded.ids,1,true,&input(TARGET));
    let wire=plan.encode(&m,&src.memory);
    let trial=Directory(Folder::fresh(54321));
    let f=&trial.0;
    put(f,"wire",&wire);
    let operation=|n:usize|{
        let mut event=case.events[2];
        event[0]=Q/8+n as i64*4567;
        event[4]=Q;
        assert!(cases.models.iter().all(|s|!s.events.contains(&event)));
        Op{n,source:Control{source_receipt:plan.source_receipt.to_string(),
            source_state:plan.data.to_string(),wire:sha(&wire).to_string(),event}}
    };
    let mut prior:Vec<Vec<u8>>=Vec::new();
    let mut records:Vec<(Vec<u8>,CellDecisionReceiptV1)>=Vec::new();
    for (i,cut) in [WRITTEN,HOST_DONE,BOTH_DONE,WRITTEN].into_iter().enumerate(){
        let n=i+1;
        let op=operation(n);
        let mode=cut.to_string();
        if n==4 {
            swap_test(f,&op,&mode,&[("journal",&prior[0]),("anchor",&prior[1])]);
        }
        execute(f,&op,&mode,cut);
        match n {
            1=>{
                let mut changed=op.clone();
                changed.source.event[0]^=1;
                readonly(f,&changed,"recover",REFUSED);
            }
            2=>readonly(f,&operation(1),"recover",REFUSED),
            3=>swap_test(f,&op,"recover",&[(key(3),&prior[3])]),
            4=>swap_test(f,&op,"recover",&[(key(4),&prior[4])]),
            _=>unreachable!(),
        }
        execute(f,&op,"recover",if cut==WRITTEN {USED_READBACK} else {USED_REPLAY});
        readonly(f,&op,"recover",USED_REPLAY);
        if n==2 {prior=["journal","anchor",STAGE,key(1),key(2)].map(|k|f.get(k)).to_vec();}
        if n==4 {swap_test(f,&op,"recover",&[(STAGE,&prior[2])]);}
        let session=op.source.session(f,&loaded).expect("initial");
        let s=op.source.partition(&session);
        let store=ledger(f,&s,false).expect("witness");
        assert_eq!(checked(store.current()).expect("marker").sequence,2*n as u64);
        let log=checked(f.open(&s,false));
        let (slot,_)=read_slot(f,&s,n).expect("current slot");
        let proof=checked(log.witnessed_checkpoint(&s.scope,&id(&format!("handoff:{}",n+1)),
                                                  checked(slot.p.semantic.parse())));
        assert_eq!(proof.shared_frame_anchor.sequence,3*n as u64);
        if let Some((_,previous))=records.last(){
            assert_eq!(proof.receipt.checkpoint_before,previous.checkpoint_after);
        }
        records.push((slot.p.state,proof.receipt));
        assert!(!exists(f,TEMP));
    }
    let gap=operation(5);
    execute(f,&gap,&CLOCK_GAP.to_string(),CLOCK_GAP);
    readonly(f,&gap,"recover",NO_SAMPLE);

    // Compute reference answers only after every independent producer and
    // recovery invocation has terminated. Keep the full actual journal open.
    let mut reference=gap.source.session(f,&loaded).expect("reference");
    let s=gap.source.partition(&reference);
    reference.owner=checked(CellPartitionOwnerV1::new(1,8));
    checked(reference.owner.admit(s.scope.clone(),&s.definition,s.source_frontier,1));
    let store=ledger(f,&s,false).expect("witness");
    let log=checked(f.open(&s,false));
    let before=disk(f);
    let pending=checked(log.pending_inference(&s.scope)).expect("admitted fifth request");
    assert!(pending.host_queue_age_micros.is_none());
    assert_eq!(checked(store.current()).expect("marker").sequence,8);
    for (i,(bytes,r)) in records.iter().enumerate(){
        let event=operation(i+1).source.event;
        let (req,enc)=request(&s,i+2,&event,&reference.memory.previous);
        let (expected,_)=reference.tick(i+2,&event);
        assert_eq!(r,&expected);
        assert_eq!(bytes,&reference.memory.bytes());
        let entry=checked(enter_cell_step(&s.definition,&log,&enc,req,80));
        let CellStepEntryV1::Replayed(saved)=entry else {panic!("history dispatch")};
        assert_eq!(saved.as_ref(),r);
    }
    assert_eq!(checked(log.pending_inference(&s.scope)),Some(pending));
    assert_eq!(before,disk(f));
    println!("CHAIN compact processes=20 events=4 readbacks=2 replays=2 retries=4 stale=6 history=4 unmeasured=1 slots=2");
}
