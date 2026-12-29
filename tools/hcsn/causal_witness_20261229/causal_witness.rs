//! Independent local stage witness. Recovery receives NO expected answer.
use super::*;
use crate::{AnchorWitnessStore,JournalAnchor};

const INPUT:&str="HCSN_WITNESS_INPUT_V1";
const TEST:&str="causal_registered::dense::handoff::relay::precommit::witness::compact_witness";
const WITNESS:&str="stage-witness";
const NO_PIN:i32=21;
const PINNED:i32=22;
const COMMIT:i32=23;
const MARKED:i32=24;
const CLOSED:i32=25;
const EARLY_TAMPER:i32=26;
const LATE_TAMPER:i32=27;
const OTHER_EVENT:i32=28;
const CORRUPT_FILE:i32=29;
const RESET:i32=30;
const BOTH_BACK:i32=31;
const LOST_MARKER:i32=32;
const LOST_CANDIDATE:i32=33;
const OTHER_SOURCE:i32=34;
const USED_READBACK:i32=41;
const USED_REPLAY:i32=42;
const REFUSED:i32=43;

#[derive(serde::Serialize,serde::Deserialize,Clone)]
#[serde(deny_unknown_fields)]
struct Control {
    source_receipt:String, source_state:String, wire:String, event:[i64;32],
}

impl Control {
    fn session<'a>(&self,f:&Folder,loaded:&Loaded<'a>)->Option<Session<'a>>{
        if self.event.iter().any(|v| !(-Q..=Q).contains(v)) {return None;}
        let target=input(TARGET);
        let plan=Link{source:loaded.ids[0],destination:loaded.ids[1],keep:true,
            source_receipt:self.source_receipt.parse().ok()?,data:self.source_state.parse().ok()?,
            target_scope:target.scope.digest()};
        let raw=read_small(f,"wire")?;
        if sha(&raw).to_string()!=self.wire {return None;}
        plan.open(&raw,loaded,1,2,target)
    }

    fn partition(&self,session:&Session<'_>)->Partition {
        Partition{scope:session.input.scope.clone(),definition:session.def.clone(),
            source_frontier:session.input.source_frontier,writer_epoch:1}
    }

    fn open_anchor(&self,f:&Folder,s:&Partition,prior:&[i64;8],new:bool)
        ->Option<FileAnchorWitnessStore>{
        let (req,_)=request(s,2,&self.event,prior);
        let semantic=canonical_cell_step_request_digest_v1(&s.definition,&req).ok()?;
        let scope=JournalScope{scope_digest:s.scope.digest(),
            objective_digest:sha(format!("relay.witness.v1:{semantic}:{}",self.wire).as_bytes())};
        let file=OpenOptions::new().read(true).write(true).create_new(new).open(f.0.join(WITNESS)).ok()?;
        if !new && file.metadata().ok()?.len()==0 {return None;}
        FileAnchorWitnessStore::open(file,scope,s.definition.runtime.generation,2).ok()
    }
}

fn anchor1(s:&Partition,raw:&[u8])->JournalAnchor{
    let mut b=b"relay.witness.candidate.v1".to_vec();
    for h in [s.scope.digest(),s.source_frontier,s.definition.runtime.weights_digest,sha(raw)] {
        b.extend_from_slice(h.as_array());
    }
    JournalAnchor{sequence:1,checkpoint_digest:sha(&b)}
}

fn anchor2(first:JournalAnchor,f:&Folder)->Option<JournalAnchor>{
    let confirm=read_small(f,SEAL)?;
    let marker=read_small(f,LIVE)?;
    if marker.as_slice()!=sha(&confirm).as_array() {return None;}
    let mut b=b"relay.witness.settled.v1".to_vec();
    for h in [first.checkpoint_digest,sha(&confirm),sha(&marker)] {b.extend_from_slice(h.as_array());}
    Some(JournalAnchor{sequence:2,checkpoint_digest:sha(&b)})
}

// Adapter for the parent recovery protocol. Derive claim fields only after
// checking the independent on-disk commitment. No reference or caller-supplied
// post-state, output, decision or acceptance bit enters this function.
fn resolve(f:&Folder,c:&Control,session:&Session<'_>,s:&Partition,log:&mut Log,
           store:&mut FileAnchorWitnessStore)->Option<(Memory,CellDecisionReceiptV1,bool)>{
    let raw=read_small(f,PREP)?;
    let candidate=anchor1(s,&raw);
    let current=store.current().ok()??;
    if current!=candidate {
        if current.sequence!=2 || log.pending_inference(&s.scope).ok()?.is_some()
           || anchor2(candidate,f)?!=current {return None;}
    }
    let p:Pending=serde_json::from_slice(&raw).ok()?;
    let key=&s.definition.runtime;
    let derived=Expect{
        d:192,model:[key.model_manifest_digest,key.head_digest,key.weights_digest].map(|h|h.to_string()),
        source:c.source_receipt.clone(),data:c.source_state.clone(),wire:c.wire.clone(),
        previous:[session.memory.previous,[0_i64;8]],receipts:[p.decision,String::new()],
        states:[sha(&p.state).to_string(),String::new()],
    };
    let probe=Case{m:session.model,s,a:&derived,event:&c.event};
    let result=probe.recover(f,log)?;
    let sealed=anchor2(candidate,f)?;
    if current==candidate {store.compare_and_swap(Some(candidate),sealed).ok()?;}
    if store.current().ok()?!=Some(sealed) {return None;}
    Some(result)
}

fn producer(f:&Folder,c:&Control,session:Session<'_>,stage:i32)->!{
    assert!((NO_PIN..=OTHER_SOURCE).contains(&stage));
    let s=c.partition(&session);
    let mut store=c.open_anchor(f,&s,&session.memory.previous,true).expect("new anchor");
    let mut log=checked(f.open(&s,true));
    let mut x=session.memory;
    let (req,encoder)=request(&s,2,&c.event,&x.previous);
    let digest=checked(canonical_cell_step_request_digest_v1(&s.definition,&req));
    let entry=checked(enter_cell_step(&s.definition,&log,&encoder,req,30));
    let CellStepEntryV1::Ready(ready)=entry else {panic!("duplicate producer")};
    let mut port=PhysicalPort{runtime:&s.definition.runtime,expected:&encoder,model:session.model,
        state:x.pairs,generation:1,scores:None,saved:None,lose_reply:false,reads:0};
    let mut clock=30;
    let value=checked(infer_cell_with_clock(*ready,&mut log,&mut port,||{clock+=1;clock}));
    let proposal=checked(decide_cell(value,34));
    let r=port.saved.expect("physical receipt");
    let y=port.scores.expect("scores").map(|v|(v*Q as f32).round() as i64);
    x.pairs=port.state;
    for i in 0..4 {x.previous[i]=2*y[8+i]-Q; x.previous[4+i]=y[4+i];}
    let pending=Pending{
        version:1,epoch:1,scope:s.scope.digest().to_string(),frontier:s.source_frontier.to_string(),
        source_state:c.source_state.clone(),semantic:digest.to_string(),
        decision:receipt_id(proposal.receipt()).to_string(),response:tags(&r),
        prior:checked(r.prediction_q24.as_slice().try_into()),drive:checked(r.drive_q24.as_slice().try_into()),
        cost:[r.observed_memory_bytes,r.transient_allocation_bytes,r.queue_age_micros,r.latency_micros],
        state:x.bytes(),
    };
    let raw=pending.bytes();
    put(f,PREP,&raw);
    if stage==NO_PIN {process::exit(stage);}
    let pin=anchor1(&s,&raw);
    checked(store.compare_and_swap(None,pin));
    assert!(store.compare_and_swap(None,pin).is_err());
    assert_eq!(checked(store.current()),Some(pin));
    if matches!(stage,PINNED|EARLY_TAMPER|OTHER_EVENT|CORRUPT_FILE|LOST_CANDIDATE|OTHER_SOURCE) {
        process::exit(stage);
    }
    if stage==BOTH_BACK {
        put(f,"old-journal",&f.get("journal"));
        put(f,"old-anchor",&f.get("anchor"));
    }
    let accept=checked(commit_cell_step(&mut log,proposal,35));
    if matches!(stage,COMMIT|LATE_TAMPER) {process::exit(stage);}
    let confirm=confirmation(&s,&log,&accept,&raw).expect("host witness");
    put(f,SEAL,&confirm);
    put(f,LIVE,sha(&confirm).as_array());
    if stage==MARKED {process::exit(stage);}
    checked(store.compare_and_swap(Some(pin),anchor2(pin,f).expect("settlement")));
    if stage==RESET {checked(log.reset_at_frontier(&s.scope,sha(b"withdrawn"),2));}
    process::exit(stage)
}

fn consumer(f:&Folder,c:&Control,session:Session<'_>)->Option<bool>{
    let s=c.partition(&session);
    let mut store=c.open_anchor(f,&s,&session.memory.previous,false)?;
    let mut log=f.open(&s,false).ok()?;
    let (state,r,used)=resolve(f,c,&session,&s,&mut log,&mut store)?;
    let baseline=image(f);
    let again=resolve(f,c,&session,&s,&mut log,&mut store)?;
    assert_eq!(again,(state,r,false));
    assert_eq!(baseline,image(f));
    Some(used)
}

fn child_case(mode:String)->! {
    let cwd=checked(std::env::current_dir());
    assert_eq!(cwd.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
    assert!(cwd.file_name().and_then(|v|v.to_str()).expect("case").starts_with("relay-"));
    let f=Folder(cwd);
    let c:Control=checked(serde_json::from_str(&checked(std::env::var(INPUT))));
    let m=compact();
    let loaded=inspect(&m,"4a9cde1eebc4a166e6800dd743807de22476a3dfcb20fe49be3af20523d9dd1d");
    if mode=="recover" {
        // This branch does not parse vectors, execute the model or receive a cut.
        let result=c.session(&f,&loaded).and_then(|session|consumer(&f,&c,session));
        process::exit(match result {Some(true)=>USED_READBACK,Some(false)=>USED_REPLAY,None=>REFUSED});
    }
    producer(&f,&c,c.session(&f,&loaded).expect("controller"),checked(mode.parse()))
}

fn invoke(f:&Folder,c:&Control,mode:&str)->i32 {
    let out=checked(Command::new(checked(std::env::current_exe()))
        .args(["--exact",TEST,"--nocapture","--test-threads=1"]).current_dir(&f.0)
        .env_clear().env("TMPDIR",checked(std::env::temp_dir().canonicalize()))
        .env(CHILD,mode).env(INPUT,checked(serde_json::to_string(c))).output());
    let code=out.status.code().expect("child exited");
    assert!(matches!(code,NO_PIN..=OTHER_SOURCE|USED_READBACK|USED_REPLAY|REFUSED),
        "unexpected child exit {code}: {}\n{}",String::from_utf8_lossy(&out.stdout),
        String::from_utf8_lossy(&out.stderr));
    code
}

fn image(f:&Folder)->Vec<Option<Vec<u8>>>{
    let mut bytes=capture(f);
    bytes.push(Some(f.get(WITNESS)));
    bytes
}

struct Experiment(Trial);
impl Drop for Experiment {
    fn drop(&mut self){
        for n in [WITNESS,"old-journal","old-anchor"] {let _=fs::remove_file(self.0.0.0.join(n));}
    }
}

fn replace_fixture(f:&Folder,key:&str,data:&[u8]){
    // All handles are closed. This is only an isolated fault-injection copy.
    checked(fs::remove_file(f.0.join(key)));
    put(f,key,data);
}

fn fault(f:&Folder,stage:i32,c:&mut Control){
    match stage {
        EARLY_TAMPER|LATE_TAMPER=>{
            let mut p:Pending=checked(serde_json::from_slice(&f.get(PREP)));
            p.state[3]^=1;
            replace_fixture(f,PREP,&p.bytes());
        }
        OTHER_EVENT=>c.event[0]^=1,
        CORRUPT_FILE=>{
            let mut bytes=f.get(WITNESS);
            let i=bytes.len()-1;
            bytes[i]^=1;
            replace_fixture(f,WITNESS,&bytes);
        }
        BOTH_BACK=>{
            for (n,backup) in [("journal","old-journal"),("anchor","old-anchor")] {
                replace_fixture(f,n,&f.get(backup));
                checked(fs::remove_file(f.0.join(backup)));
            }
        }
        LOST_MARKER=>checked(fs::remove_file(f.0.join(LIVE))),
        LOST_CANDIDATE=>checked(fs::remove_file(f.0.join(PREP))),
        OTHER_SOURCE=>c.source_receipt=sha(b"unrelated source").to_string(),
        _=>{}
    }
    sync_dir(f);
}

#[test]
fn compact_witness(){
    if let Ok(mode)=std::env::var(CHILD){child_case(mode);}
    assert_eq!(sha(VECTORS).to_string(),VECTORS_SHA);
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let case=&cases.models[0];
    let (m,base)=load(192,case);
    let loaded=inspect(&m,&base);
    let mut source=session(&m,0,loaded.ids[0],1,input("relay:source"),Memory::cold(&m));
    source.tick(0,&case.events[0]);
    let (last,_)=source.tick(1,&case.events[1]);
    let plan=link(&source,&last,&loaded.ids,1,true,&input(TARGET));
    let wire=plan.encode(&m,&source.memory);
    let mut event=case.events[2];
    // Fixed new Q24 value outside the old 1/32 grid. No registered output.
    event[0]=Q/4+12345;
    event[4]=Q;
    assert!(cases.models.iter().all(|s| !s.events.contains(&event)));
    let c=Control{source_receipt:plan.source_receipt.to_string(),source_state:plan.data.to_string(),
                  wire:sha(&wire).to_string(),event};
    let mut invalid=checked(serde_json::to_value(&c));
    invalid["expected_state"]=serde_json::Value::String("forbidden".to_owned());
    assert!(serde_json::from_value::<Control>(invalid).is_err());

    let mut completed=Vec::new();
    let (mut blocked,mut readback,mut replayed)=(0,0,0);
    for stage in NO_PIN..=OTHER_SOURCE {
        let nonce=checked(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)).as_nanos();
        let trial=Experiment(Trial(Folder::fresh(nonce as usize)));
        let f=&trial.0.0;
        put(f,"wire",&wire);
        assert_eq!(invoke(f,&c,&stage.to_string()),stage);
        let mut control=c.clone();
        fault(f,stage,&mut control);
        let before=image(f);
        let status=invoke(f,&control,"recover");
        if !(PINNED..=CLOSED).contains(&stage){
            assert_eq!(status,REFUSED,"unexpected recovery at {stage}");
            assert_eq!(image(f),before);
            blocked+=1;
            continue;
        }
        assert_eq!(status,if stage==PINNED {USED_READBACK} else {USED_REPLAY});
        assert_eq!(image(f)==before,stage==CLOSED);
        if status==USED_READBACK {readback+=1;} else {replayed+=1;}
        completed.push(trial);
    }
    assert_eq!((completed.len(),blocked,readback,replayed),(4,10,1,3));

    // Only now, after all 28 producer/recovery processes have exited, generate
    // the independent continuous-run answers and inspect the recovered files.
    let mut reference=c.session(&completed[0].0.0,&loaded).expect("source");
    let previous=reference.memory.previous;
    let s=c.partition(&reference);
    let (r1,_)=reference.tick(2,&event);
    let first=reference.memory.clone();
    let (r2,_)=reference.tick(3,&case.events[3]);
    for trial in &completed {
        let f=&trial.0.0;
        let raw=f.get(PREP);
        let p:Pending=checked(serde_json::from_slice(&raw));
        assert_eq!(p.state,first.bytes());
        assert_eq!(p.decision,receipt_id(&r1).to_string());
        let pin=c.open_anchor(f,&s,&previous,false).expect("witness");
        assert_eq!(checked(pin.current()),Some(anchor2(anchor1(&s,&raw),f).expect("sealed")));
        let mut log=checked(f.open(&s,false));
        let (req,encoder)=request(&s,2,&event,&previous);
        let retry=checked(enter_cell_step(&s.definition,&log,&encoder,req,80));
        let CellStepEntryV1::Replayed(committed)=retry else {panic!("lost commit")};
        assert_eq!(*committed,r1);
        let mut x=Memory::parse(&m,&p.state).expect("state");
        let following=physical(&s,&mut log,&m,&mut x,3,&case.events[3]);
        assert_eq!(following,r2);
        assert_eq!(x,reference.memory);
    }
    println!("WITNESS compact processes=28 recovered=4 blocked=10 readback=1 replays=3 resumed=4");
}
