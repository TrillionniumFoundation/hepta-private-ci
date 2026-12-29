//! Child of relay. Stage full physical state before the witnessed Cell commit.
//! Only this cfg(test) executable runs. All files are scoped to a private fixture.
use super::*;
use crate::canonical_cell_step_request_digest_v1;

const MISSING:i32=51;
const TORN:i32=52;
const BAD_RESPONSE:i32=53;
const STAGED:i32=54;
const COMMITTED:i32=55;
const CONFIRMED:i32=56;
const PUBLISHED:i32=57;
const LOST_STATE:i32=58;
const BAD_SEAL:i32=59;
const BAD_STATE:i32=60;
const BAD_REQUEST:i32=61;
const REVOKED:i32=62;
const EARLY_POINTER:i32=63;
const PREP:&str="prepared";
const SEAL:&str="confirmed";
const LIVE:&str="visible";

fn sync_dir(f:&Folder) {checked(checked(fs::File::open(&f.0)).sync_all());}
fn put(f:&Folder,key:&str,b:&[u8]){
    f.put(key,b);
    sync_dir(f);
}
fn exists(f:&Folder,key:&str)->bool {f.0.join(key).is_file()}

#[derive(serde::Serialize,serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Pending {
    version:u8, epoch:u64, scope:String, frontier:String, source_state:String,
    semantic:String, decision:String, response:[String;4],
    prior:[i64;8], drive:[i64;8], cost:[u64;4], state:Vec<u8>,
}

impl Pending {
    fn bytes(&self)->Vec<u8> {checked(serde_json::to_vec(self))}

    // Recreate the exact fixture response with the host builder and compare
    // the four recorded digests. Never invoke an inference implementation.
    fn feature(&self,s:&Partition,q:&NeuronFeatureRequestV1)->Option<NeuronFeatureReceiptV1>{
        let c=&s.definition.runtime;
        let runtime=NeuronModelRuntimeTupleV1{
            model_id:c.model_id.clone(),model_manifest_digest:c.model_manifest_digest,
            weights_digest:c.weights_digest,tokenizer_digest:c.tokenizer_digest,
            preprocessor_digest:c.preprocessor_digest,quantization_digest:c.quantization_digest,
            runtime_digest:c.runtime_digest,device_digest:c.device_digest,
        };
        let observation=NeuronFeatureObservationV1{
            encoder_digest:c.encoder_digest,head_digest:c.head_digest,
            drive_q24:self.drive.to_vec(),prediction_q24:self.prior.to_vec(),
            observed_memory_bytes:self.cost[0],transient_allocation_bytes:self.cost[1],
            queue_age_micros:self.cost[2],latency_micros:self.cost[3],
            status:NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let response=build_neuron_feature_receipt_v1(q,runtime,observation).ok()?;
        verify_neuron_feature_receipt_v1(q,&response).ok()?;
        if tags(&response)!=self.response || response.authority!=AuthorityPosture::DENY_ALL {
            return None;
        }
        Some(response)
    }
}

fn tags(r:&NeuronFeatureReceiptV1)->[String;4] {
    [r.request_digest,r.runtime_tuple_digest,r.output_digest,r.receipt_digest].map(|h|h.to_string())
}

struct Readback(Option<NeuronFeatureReceiptV1>);
impl CellInferenceReadbackPortV1 for Readback {
    fn read_feature(&mut self,q:&NeuronFeatureRequestV1)
        ->Result<Option<NeuronFeatureReceiptV1>,NeuronModelError>{
        let Some(r)=self.0.take() else {return Err(NeuronModelError::Rejected)};
        verify_neuron_feature_receipt_v1(q,&r).map_err(|_|NeuronModelError::Rejected)?;
        Ok(Some(r))
    }
}

// Every publication must be inspected together with the currently opened
// journal and witness. A standalone file is never sufficient.
fn confirmation(s:&Partition,log:&Log,r:&CellDecisionReceiptV1,raw:&[u8])->Option<Vec<u8>>{
    let snap=log.snapshot(&s.scope).ok()?;
    if snap.writer_epoch!=1 || snap.source_frontier!=s.source_frontier ||
       snap.checkpoint.is_none() || log.pending_inference(&s.scope).ok()?.is_some() {return None;}
    let live=log.witnessed_checkpoint(&s.scope,&r.operation_id,r.semantic_request_digest).ok()?;
    if live.receipt!=*r {return None;}
    let anchor=live.shared_frame_anchor;
    let mut b=b"relay.confirm.v1".to_vec();
    b.extend_from_slice(&snap.writer_epoch.to_be_bytes());
    b.extend_from_slice(&anchor.sequence.to_be_bytes());
    for h in [s.scope.digest(),s.source_frontier,receipt_id(r),r.checkpoint_after,
              anchor.checkpoint_digest,sha(raw)] {b.extend_from_slice(h.as_array());}
    Some(b)
}

fn read_small(f:&Folder,key:&str)->Option<Vec<u8>>{
    let meta=fs::symlink_metadata(f.0.join(key)).ok()?;
    if !meta.is_file() || meta.len()>65536 {return None;}
    fs::read(f.0.join(key)).ok()
}

fn match_or_create(f:&Folder,key:&str,bytes:&[u8])->bool{
    if !f.0.join(key).exists() {put(f,key,bytes);}
    read_small(f,key).as_deref()==Some(bytes)
}

struct Case<'a>{m:&'a Dense,s:&'a Partition,a:&'a Expect,event:&'a [i64;32]}

impl Case<'_>{
    fn recover(&self,f:&Folder,log:&mut Log)->Option<(Memory,CellDecisionReceiptV1,bool)> {
        let (a,s)=(self.a,self.s);
        let snap=log.snapshot(&s.scope).ok()?;
        if snap.writer_epoch!=1 || snap.source_frontier!=s.source_frontier ||
           sha(&read_small(f,"wire")?)!=s.source_frontier {return None;}
        let raw=read_small(f,PREP)?;
        let staged:Pending=serde_json::from_slice(&raw).ok()?;
        let (req,encoder)=request(s,2,self.event,&a.previous[0]);
        let semantic=canonical_cell_step_request_digest_v1(&s.definition,&req).ok()?;
        if staged.bytes()!=raw || staged.version!=1 || staged.epoch!=snap.writer_epoch ||
           staged.scope!=s.scope.digest().to_string() || staged.frontier!=a.wire ||
           staged.source_state!=a.data || staged.semantic!=semantic.to_string() ||
           staged.prior!=a.previous[0] || staged.decision!=a.receipts[0] ||
           staged.cost!=[4096,4096,3,20] || !a.verify_state(&staged.state,0) {return None;}
        let state=Memory::parse(self.m,&staged.state)?;
        let pending=log.pending_inference(&s.scope).ok()?;
        let readback=pending.is_some();
        let r=if let Some(waiting)=pending {
            if exists(f,SEAL) || exists(f,LIVE) || waiting.host_queue_age_micros!=Some(1)
                || waiting.semantic_request_digest!=semantic {return None;}
            let q=crate::cell_inference::feature_request(&waiting.model_request);
            let mut port=Readback(Some(staged.feature(s,&q)?));
            let value=recover_cell_inference(&s.definition,log,&encoder,req,&mut port,33).ok()?;
            if port.0.is_some() {return None;}
            let decision=decide_cell(value,34).ok()?;
            if receipt_id(decision.receipt()).to_string()!=staged.decision {return None;}
            commit_cell_step(log,decision,35).ok()?
        } else {
            // Rebuild only the immutable first-step request to inspect the
            // response. This scratch owner never admits inference or commits.
            let mut initial=CellPartitionOwnerV1::new(1,2).ok()?;
            initial.admit(s.scope.clone(),&s.definition,s.source_frontier,1).ok()?;
            let ready=enter_cell_step(&s.definition,&initial,&encoder,req.clone(),30).ok()?;
            let CellStepEntryV1::Ready(step)=ready else {return None;};
            let q=crate::cell_inference::feature_request(&step.model_request);
            staged.feature(s,&q)?;
            let found=enter_cell_step(&s.definition,log,&encoder,req,80).ok()?;
            let CellStepEntryV1::Replayed(receipt)=found else {return None;};
            *receipt
        };
        if receipt_id(&r).to_string()!=staged.decision ||
           r.representation.drive_q24.as_slice()!=staged.drive.as_slice() ||
           r.representation.prediction_q24.as_slice()!=staged.prior.as_slice() {return None;}
        let seal=confirmation(s,log,&r,&raw)?;
        if exists(f,LIVE) && !exists(f,SEAL) {return None;}
        if !match_or_create(f,SEAL,&seal) || !match_or_create(f,LIVE,sha(&seal).as_array()) {
            return None;
        }
        Some((state,r,readback))
    }
}

fn crash(d:i32,case:&Spec)->!{
    assert!((MISSING..=EARLY_POINTER).contains(&d));
    let cwd=checked(std::env::current_dir());
    let dir=checked(std::env::var("HCSN_RELAY_DIR"));
    assert_eq!(cwd.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
    assert!(dir.starts_with("relay-"));
    assert_eq!(cwd.file_name().and_then(|v|v.to_str()),Some(dir.as_str()));
    let f=Folder(cwd);
    let a:Expect=checked(serde_json::from_str(&checked(std::env::var("HCSN_RELAY_PLAN"))));
    assert_eq!(a.d,192);
    let s=a.spec();
    let (m,base)=load(a.d,case);
    let loaded=inspect(&m,&base);
    let plan=Link{source:loaded.ids[0],destination:loaded.ids[1],keep:true,
        source_receipt:checked(a.source.parse()),data:checked(a.data.parse()),target_scope:s.scope.digest()};
    let wire=f.get("wire");
    assert_eq!(sha(&wire),s.source_frontier);
    let session=plan.open(&wire,&loaded,1,2,input(TARGET)).expect("handoff");
    assert_eq!(session.def,s.definition);
    let mut x=session.memory;
    assert_eq!(x.previous,a.previous[0]);
    let mut log=checked(f.open(&s,true));
    let (req,encoder)=request(&s,2,&case.events[2],&x.previous);
    let digest=checked(canonical_cell_step_request_digest_v1(&s.definition,&req));
    let entry=checked(enter_cell_step(&s.definition,&log,&encoder,req,30));
    let CellStepEntryV1::Ready(ready)=entry else {panic!("initial retry")};
    let mut port=PhysicalPort{runtime:&s.definition.runtime,expected:&encoder,model:&m,
        state:x.pairs,generation:1,scores:None,saved:None,lose_reply:false,reads:0};
    let mut clock=30;
    let value=checked(infer_cell_with_clock(*ready,&mut log,&mut port,||{clock+=1;clock}));
    let proposal=checked(decide_cell(value,34));
    let r=port.saved.expect("physical receipt");
    let y=port.scores.expect("physical scores").map(|v|(v*Q as f32).round() as i64);
    x.pairs=port.state;
    for i in 0..4 {x.previous[i]=2*y[8+i]-Q; x.previous[4+i]=y[4+i];}
    let mut pending=Pending{
        version:1,epoch:1,scope:s.scope.digest().to_string(),frontier:s.source_frontier.to_string(),
        source_state:a.data.clone(),semantic:digest.to_string(),
        decision:receipt_id(proposal.receipt()).to_string(),response:tags(&r),
        prior:checked(r.prediction_q24.as_slice().try_into()),drive:checked(r.drive_q24.as_slice().try_into()),
        cost:[r.observed_memory_bytes,r.transient_allocation_bytes,r.queue_age_micros,r.latency_micros],
        state:x.bytes(),
    };
    assert!(a.verify_state(&pending.state,0));
    assert_eq!(pending.decision,a.receipts[0]);
    if d==MISSING {process::exit(d);}
    if d==BAD_RESPONSE {pending.drive[0]^=1;}
    if d==BAD_STATE {pending.state[3]^=1;}
    if d==BAD_REQUEST {pending.semantic=sha(b"other-request").to_string();}
    let raw=pending.bytes();
    if d==TORN {put(&f,PREP,&raw[..raw.len()-1]);process::exit(d);}
    put(&f,PREP,&raw);
    if d==EARLY_POINTER {put(&f,LIVE,sha(&raw).as_array());process::exit(d);}
    if matches!(d,STAGED|BAD_RESPONSE|BAD_STATE|BAD_REQUEST) {process::exit(d);}
    let accepted=checked(commit_cell_step(&mut log,proposal,35));
    assert_eq!(receipt_id(&accepted).to_string(),a.receipts[0]);
    if d==COMMITTED {process::exit(d);}
    if d==LOST_STATE {
        checked(fs::remove_file(f.0.join(PREP)));
        sync_dir(&f);
        process::exit(d);
    }
    let mut seal=confirmation(&s,&log,&accepted,&raw).expect("witness");
    if d==BAD_SEAL {seal[0]^=1;}
    put(&f,SEAL,&seal);
    if matches!(d,CONFIRMED|BAD_SEAL) {process::exit(d);}
    put(&f,LIVE,sha(&seal).as_array());
    if d==REVOKED {checked(log.reset_at_frontier(&s.scope,a.revoke(),2));}
    process::exit(d);
}

struct Trial(Folder);
impl Drop for Trial {
    fn drop(&mut self){
        for key in [PREP,SEAL,LIVE] {let _=fs::remove_file(self.0.0.join(key));}
    }
}
fn capture(f:&Folder)->Vec<Option<Vec<u8>>>{
    ["wire","journal","anchor",PREP,SEAL,LIVE].into_iter()
        .map(|n|if exists(f,n){Some(f.get(n))} else {None}).collect()
}

#[test]
fn compact_precommit(){
    assert_eq!(sha(VECTORS).to_string(),VECTORS_SHA);
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let case=&cases.models[0];
    if let Ok(stage)=std::env::var(CHILD) {crash(checked(stage.parse()),case);}
    let (m,base)=load(192,case);
    let loaded=inspect(&m,&base);
    let mut src=session(&m,0,loaded.ids[0],1,input("relay:source"),Memory::cold(&m));
    src.tick(0,&case.events[0]);
    let (last,_)=src.tick(1,&case.events[1]);
    let target=input(TARGET);
    let plan=link(&src,&last,&loaded.ids,1,true,&target);
    let wire=plan.encode(&m,&src.memory);
    let mut reference=plan.open(&wire,&loaded,1,2,target).expect("reference");
    let start=reference.memory.previous;
    let (r1,_)=reference.tick(2,&case.events[2]);
    let first=reference.memory.clone();
    let (r2,_)=reference.tick(3,&case.events[3]);
    let key=loaded.ids[1];
    let a=Expect{d:192,model:[key.core,key.head,key.weights].map(|h|h.to_string()),
        source:plan.source_receipt.to_string(),data:plan.data.to_string(),wire:sha(&wire).to_string(),
        previous:[start,first.previous],receipts:[receipt_id(&r1).to_string(),receipt_id(&r2).to_string()],
        states:[sha(&first.bytes()).to_string(),sha(&reference.memory.bytes()).to_string()]};
    let s=a.spec();
    let probe=Case{m:&m,s:&s,a:&a,event:&case.events[2]};
    let (mut accepted,mut blocked,mut readbacks)=(0,0,0);
    for cut in MISSING..=EARLY_POINTER {
        let trial=Trial(Folder::fresh(1000+cut as usize));
        let f=&trial.0;
        put(f,"wire",&wire);
        launch(f,&a,"precommit::compact_precommit",cut,Digest32::ZERO);
        let mut log=checked(f.open(&s,false));
        let before=capture(f);
        let waiting=checked(log.pending_inference(&s.scope));
        let admitted=matches!(cut,MISSING|TORN|BAD_RESPONSE|BAD_STATE|BAD_REQUEST|EARLY_POINTER|STAGED);
        assert_eq!(waiting.is_some(),admitted);
        assert_eq!(exists(f,LIVE),matches!(cut,PUBLISHED|REVOKED|EARLY_POINTER));
        assert_eq!(exists(f,PREP),!matches!(cut,MISSING|LOST_STATE));
        assert_eq!(exists(f,SEAL),matches!(cut,CONFIRMED|PUBLISHED|BAD_SEAL|REVOKED));
        if cut==BAD_REQUEST {
            let b:Pending=checked(serde_json::from_slice(&f.get(PREP)));
            assert_eq!(b.semantic,sha(b"other-request").to_string());
        }
        let result=probe.recover(f,&mut log);
        if !(STAGED..=PUBLISHED).contains(&cut) {
            assert!(result.is_none(),"accepted invalid cut {cut}");
            assert_eq!(checked(log.pending_inference(&s.scope)),waiting);
            if !admitted {assert_eq!(replay(&s,&log,&a,2,&case.events[2]),r1);}
            assert_eq!(capture(f),before);
            blocked+=1;
            continue;
        }
        let (mut memory,saved,used_readback)=result.expect("expected committed state");
        assert_eq!(used_readback,cut==STAGED);
        assert_eq!(memory,first);
        assert_eq!(saved,r1);
        assert!(checked(log.pending_inference(&s.scope)).is_none());
        let after=capture(f);
        assert_eq!(before==after,cut==PUBLISHED);
        assert!(exists(f,PREP)&&exists(f,SEAL)&&exists(f,LIVE));
        drop(log);
        let mut log=checked(f.open(&s,false));
        assert_eq!(probe.recover(f,&mut log),Some((first.clone(),r1.clone(),false)));
        assert_eq!(capture(f),after);
        // This is a new, fourth observation, never a repeat of the third.
        let next=physical(&s,&mut log,&m,&mut memory,3,&case.events[3]);
        assert_eq!(next,r2);
        assert_eq!(memory,reference.memory);
        let final_image=capture(f);
        assert!(probe.recover(f,&mut log).is_none());
        assert_eq!(capture(f),final_image);
        accepted+=1;
        if used_readback {readbacks+=1;}
    }
    assert_eq!((accepted,blocked,readbacks),(4,9,1));
    println!("PRECOMMIT compact cuts=13 recovered={accepted} blocked={blocked} readbacks={readbacks} resumed=4");
}
