//! Linux localhost only. Race two independent processes against one pending
//! HCSN operation. All process starts are the same offline test executable.
use super::*;
use crate::WitnessStoreError;
use std::process::{Child,Stdio};
use std::time::{Duration,Instant};

const CASE_NAME:&str="causal_registered::dense::handoff::relay::precommit::witness::race::compact_race";
const BEFORE:i32=71;
const POINTER:i32=72;
const LOST_ACK:i32=73;
const CLEAN:i32=74;
const MARKERS:[&str;7]=["ready-a","ready-b","go","owner","busy","retry","ack"];
const CHILD_WAIT:Duration=Duration::from_secs(60);
const TRIAL_WAIT:Duration=Duration::from_secs(120);
const POLL:Duration=Duration::from_millis(5);

fn wait_until(deadline:Instant,description:&str,mut ready:impl FnMut()->bool){
    while !ready() {
        assert!(Instant::now()<deadline,"timeout waiting for {description}");
        std::thread::sleep(POLL);
    }
}

struct Running(Child);
impl Running {
    fn poll(&mut self)->Option<i32>{
        checked(self.0.try_wait()).map(|status|status.code().expect("interrupted child"))
    }
    fn finish(&mut self,limit:Instant)->i32{
        let mut result=None;
        wait_until(limit,"test child exit",||{result=self.poll();result.is_some()});
        result.expect("child exit")
    }
}
impl Drop for Running {
    fn drop(&mut self){
        // Never touch processes other than direct children spawned below.
        if matches!(self.0.try_wait(),Ok(None)){
            let _=self.0.kill();
            let end=Instant::now()+Duration::from_secs(3);
            while Instant::now()<end && matches!(self.0.try_wait(),Ok(None)){
                std::thread::sleep(POLL);
            }
        }
    }
}

fn start(f:&Folder,c:&Control,mode:&str)->Running{
    let cmd=Command::new(checked(std::env::current_exe()))
        .args(["--exact",CASE_NAME,"--nocapture","--test-threads=1"])
        .current_dir(&f.0).env_clear().env("TMPDIR",checked(std::env::temp_dir().canonicalize()))
        .env(CHILD,mode).env(INPUT,checked(serde_json::to_string(c)))
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::inherit()).spawn();
    Running(checked(cmd))
}

struct Race(Experiment);
impl Drop for Race {
    fn drop(&mut self){
        for n in MARKERS {let _=fs::remove_file(self.0.0.0.0.join(n));}
    }
}

fn try_anchor(f:&Folder,s:&Partition,c:&Control,prior:&[i64;8],side:bool)
    ->Result<FileAnchorWitnessStore,WitnessStoreError>{
    let (req,_)=request(s,2,&c.event,prior);
    let semantic=checked(canonical_cell_step_request_digest_v1(&s.definition,&req));
    let (name,objective,limit)=if side {
        (WITNESS,sha(format!("relay.witness.v1:{semantic}:{}",c.wire).as_bytes()),2)
    }else{("anchor",req.objective_digest,64)};
    let file=checked(OpenOptions::new().read(true).write(true).open(f.0.join(name)));
    let scope=JournalScope{scope_digest:s.scope.digest(),objective_digest:objective};
    FileAnchorWitnessStore::open(file,scope,s.definition.runtime.generation,limit)
}

// Stage one was already independently witnessed by the producer. Stop after
// Cell commit and pointer write, immediately before final stage-witness CAS.
fn through_pointer(f:&Folder,c:&Control,session:&Session<'_>,s:&Partition,log:&mut Log,
                   store:&FileAnchorWitnessStore){
    let raw=f.get(PREP);
    let pin=anchor1(s,&raw);
    assert_eq!(checked(store.current()),Some(pin));
    let p:Pending=checked(serde_json::from_slice(&raw));
    let key=&s.definition.runtime;
    let derived=Expect{d:192,model:[key.model_manifest_digest,key.head_digest,key.weights_digest]
        .map(|h|h.to_string()),source:c.source_receipt.clone(),data:c.source_state.clone(),
        wire:c.wire.clone(),previous:[session.memory.previous,[0_i64;8]],
        receipts:[p.decision,String::new()],states:[sha(&p.state).to_string(),String::new()]};
    let probe=Case{m:session.model,s,a:&derived,event:&c.event};
    let (_,_,readback)=probe.recover(f,log).expect("host settlement");
    assert!(readback);
    assert!(anchor2(pin,f).is_some());
    assert_eq!(checked(store.current()),Some(pin));
}

fn contender(f:&Folder,c:&Control,session:&Session<'_>,label:&str,cut:i32)->!{
    let s=c.partition(session);
    let prior=&session.memory.previous;
    let end=Instant::now()+CHILD_WAIT;
    let pid=process::id().to_be_bytes();
    put(f,label,&pid);
    wait_until(end,"shared start",||exists(f,"go"));
    let mut store=match try_anchor(f,&s,c,prior,true) {
        Ok(store)=>store,
        Err(WitnessStoreError::Busy)=>{
            // The winner holds all three locks until we have tested them.
            wait_until(end,"live log owner",||read_small(f,"owner").is_some_and(|v|v.len()==4));
            assert_ne!(f.get("owner"),pid);
            let before=image(f);
            assert!(matches!(try_anchor(f,&s,c,prior,true),Err(WitnessStoreError::Busy)));
            assert!(matches!(try_anchor(f,&s,c,prior,false),Err(WitnessStoreError::Busy)));
            let journal=checked(OpenOptions::new().read(true).write(true).open(f.0.join("journal")));
            assert!(matches!(journal.try_lock(),Err(fs::TryLockError::WouldBlock)));
            drop(journal);
            assert_eq!(image(f),before);
            put(f,"busy",&pid);
            // Parent writes this only after observing termination of the first
            // owner. The exact same losing process then retries once.
            wait_until(end,"winner terminated",||exists(f,"retry"));
            let mut retry=checked(try_anchor(f,&s,c,prior,true));
            let mut log=checked(f.open(&s,false));
            let (_,_,readback)=resolve(f,c,session,&s,&mut log,&mut retry).expect("retry");
            process::exit(if readback {USED_READBACK} else {USED_REPLAY});
        }
        Err(e)=>panic!("failed to acquire side witness: {e:?}"),
    };
    let mut log=checked(f.open(&s,false));
    let initial=image(f);
    assert!(checked(log.pending_inference(&s.scope)).is_some());
    put(f,"owner",&pid);
    wait_until(end,"contender lock checks",||read_small(f,"busy").is_some_and(|v|v.len()==4));
    assert_eq!(image(f),initial);
    match cut {
        BEFORE=>process::exit(BEFORE),
        POINTER=>{
            through_pointer(f,c,session,&s,&mut log,&store);
            process::exit(POINTER);
        }
        LOST_ACK|CLEAN=>{
            let (_,r,readback)=resolve(f,c,session,&s,&mut log,&mut store).expect("holder");
            assert!(readback);
            if cut==LOST_ACK {process::exit(LOST_ACK);}
            put(f,"ack",receipt_id(&r).as_array());
            drop(log);
            drop(store);
            process::exit(CLEAN);
        }
        _=>panic!("invalid schedule"),
    }
}

fn worker(mode:&str)->!{
    let cwd=checked(std::env::current_dir());
    assert_eq!(cwd.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
    assert!(cwd.file_name().and_then(|v|v.to_str()).expect("test folder").starts_with("relay-"));
    let f=Folder(cwd);
    let c:Control=checked(serde_json::from_str(&checked(std::env::var(INPUT))));
    let m=compact();
    let loaded=inspect(&m,"4a9cde1eebc4a166e6800dd743807de22476a3dfcb20fe49be3af20523d9dd1d");
    let session=c.session(&f,&loaded).expect("source");
    if mode=="producer" {producer(&f,&c,session,PINNED);}
    let (label,n)=mode.split_once('/').expect("schedule");
    assert!(matches!(label,"ready-a"|"ready-b"));
    let cut=checked(n.parse::<i32>());
    assert!((BEFORE..=CLEAN).contains(&cut));
    contender(&f,&c,&session,label,cut);
}

fn schedule(f:&Folder,c:&Control,cut:i32){
    let end=Instant::now()+TRIAL_WAIT;
    assert_eq!(start(f,c,"producer").finish(end),PINNED);
    let before=image(f);
    let mut a=start(f,c,&format!("ready-a/{cut}"));
    let mut b=start(f,c,&format!("ready-b/{cut}"));
    let (pa,pb)=(a.0.id().to_be_bytes(),b.0.id().to_be_bytes());
    assert_ne!(pa,pb);
    wait_until(end,"two ready processes",||{
        assert!(a.poll().is_none() && b.poll().is_none(),"early child exit");
        read_small(f,"ready-a").as_deref()==Some(pa.as_slice()) &&
        read_small(f,"ready-b").as_deref()==Some(pb.as_slice())
    });
    put(f,"go",b"go");
    let mut codes=(None,None);
    wait_until(end,"winner exit",||{
        codes=(a.poll(),b.poll());
        codes.0.is_some() || codes.1.is_some()
    });
    let owner=f.get("owner");
    let busy=f.get("busy");
    let loser=match codes {
        (Some(status),None)=>{
            assert_eq!(status,cut);assert_eq!(owner,pa);assert_eq!(busy,pb);
            &mut b
        }
        (None,Some(status))=>{
            assert_eq!(status,cut);assert_eq!(owner,pb);assert_eq!(busy,pa);
            &mut a
        }
        _=>panic!("loser must still be waiting"),
    };
    let after=image(f);
    assert_eq!(after==before,cut==BEFORE);
    assert_eq!(exists(f,"ack"),cut==CLEAN);
    put(f,"retry",b"retry");
    let result=loser.finish(end);
    assert_eq!(result,if cut==BEFORE {USED_READBACK} else {USED_REPLAY});
    let settled=image(f);
    if cut==POINTER {assert_eq!(&after[..6],&settled[..6]);}
    assert_eq!(after==settled,matches!(cut,LOST_ACK|CLEAN));
}

#[test]
fn compact_race(){
    if let Ok(mode)=std::env::var(CHILD){worker(&mode);}
    assert_eq!(sha(VECTORS).to_string(),VECTORS_SHA);
    let cases:Cases=checked(serde_json::from_slice(VECTORS));
    let case=&cases.models[0];
    let (m,base)=load(192,case);
    let loaded=inspect(&m,&base);
    let mut source=session(&m,0,loaded.ids[0],1,input("race:parent"),Memory::cold(&m));
    source.tick(0,&case.events[0]);
    let (last,_)=source.tick(1,&case.events[1]);
    let plan=link(&source,&last,&loaded.ids,1,true,&input(TARGET));
    let wire=plan.encode(&m,&source.memory);
    let mut event=case.events[2];
    event[0]=Q/4+32123;
    event[4]=Q;
    assert!(cases.models.iter().all(|s| !s.events.contains(&event)));
    let control=Control{source_receipt:plan.source_receipt.to_string(),
        source_state:plan.data.to_string(),wire:sha(&wire).to_string(),event};
    let mut trials=Vec::new();
    for cut in BEFORE..=CLEAN {
        let nonce=checked(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)).as_nanos();
        let trial=Race(Experiment(Trial(Folder::fresh(nonce as usize))));
        let f=&trial.0.0.0;
        put(f,"wire",&wire);
        schedule(f,&control,cut);
        trials.push(trial);
    }
    assert_eq!(trials.len(),4);
    // No producer or recovering process sees these reference results.
    let mut reference=control.session(&trials[0].0.0.0,&loaded).expect("source");
    let s=control.partition(&reference);
    let previous=reference.memory.previous;
    let (r,_)=reference.tick(2,&event);
    let baseline=image(&trials[0].0.0.0);
    for trial in &trials {
        let f=&trial.0.0.0;
        assert_eq!(image(f),baseline);
        if exists(f,"ack") {assert_eq!(f.get("ack").as_slice(),receipt_id(&r).as_array());}
        let raw=f.get(PREP);
        let p:Pending=checked(serde_json::from_slice(&raw));
        assert_eq!(p.state,reference.memory.bytes());
        let store=checked(try_anchor(f,&s,&control,&previous,true));
        assert_eq!(checked(store.current()),Some(anchor2(anchor1(&s,&raw),f).expect("settled")));
        let log=checked(f.open(&s,false));
        assert!(checked(log.pending_inference(&s.scope)).is_none());
        let live=checked(log.witnessed_checkpoint(&s.scope,&r.operation_id,r.semantic_request_digest));
        assert_eq!(live.shared_frame_anchor.sequence,3); // admission, queue age, one commit
        assert_eq!(live.receipt,r);
        let (req,encoder)=request(&s,2,&event,&previous);
        let entry=checked(enter_cell_step(&s.definition,&log,&encoder,req,80));
        let CellStepEntryV1::Replayed(saved)=entry else {panic!("operation redispatched")};
        assert_eq!(*saved,r);
        assert_eq!(image(f),baseline);
    }
    println!("RACE compact trials=4 processes=12 busy_pairs=4 journal_blocks=4 commits=4 retry_readbacks=1 retry_replays=3");
}
