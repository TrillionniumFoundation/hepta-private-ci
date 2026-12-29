//! Local, no-effect Q61 learning and checkout tests in the existing CJ03 fixture.
use super::*;
use crate::q61_learning::{self as learn, Draft, Pair, Part, Phase, Role, Selector, Weights};
use codex_hepta_types::CellRoleV1;
use pretty_assertions::assert_eq;
use std::io::{Read,Write};
use std::mem::ManuallyDrop;
use std::path::Path;
use std::process::{Command,Stdio};

type Owner = CellOwnerJournalV1<FileAnchorWitnessStore, Role>;
type Query = CellHistoricalCheckpointQueryV1;
const W:Weights=Weights {bias_q24:0,tau_us:86_400_000_000};
const NEXT:Weights=Weights {bias_q24:Q/4,tau_us:86_358_059_693};
const THIRD:Weights=Weights {bias_q24:7*Q/16,tau_us:86_326_604_290};

fn parent(family:CellFamilyV1,role:CellRoleV1)->Part {
    let mut b=definition_v2();
    b.native.model_digest=W.head();
    b.runtime.weights_digest=W.id();
    b.runtime.head_digest=W.head();
    b.runtime.model_manifest_digest=W.manifest();
    b.runtime.native_config_digest=checked(b.native.digest());
    b.bundle_digest=d("research-q61-root");
    let (typed,profile)=super::super::super::roles::describe(&b,role);
    let scope=scope("run1");
    Part { definition:checked(b.bind_role(family,&scope,typed,profile)),
           scope,source_frontier:d("frontier"),writer_epoch:1 }
}

fn pred()->Part {parent(CellFamilyV1::Prediction,CellRoleV1::Predictor)}

fn open_log(f:&Fixture,p:&Part)->Result<Owner,CellExecutionError> {
    Owner::open(f.file("typed"),f.witness(),vec![p.clone()],64)
}

struct Model {w:Weights,calls:usize}

impl NeuronInferenceControlPort for Model {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)
        -> Result<NeuronFeatureReceiptV1,NeuronModelError>
    {
        if r.weights_digest!=self.w.id() || r.head_digest!=self.w.head()
            || r.expected_output_width!=2 || r.feature_vector_q24.len()!=2
        {return Err(NeuronModelError::Rejected);}
        self.calls+=1;
        build_neuron_feature_receipt_v1(
            r,NeuronModelRuntimeTupleV1 {
                model_id:r.model_id.clone(),model_manifest_digest:self.w.manifest(),
                weights_digest:self.w.id(),tokenizer_digest:d("tokenizer"),
                preprocessor_digest:d("preprocessor"),quantization_digest:d("quantization"),
                runtime_digest:d("runtime"),device_digest:d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest:r.encoder_digest,head_digest:self.w.head(),
                drive_q24:r.feature_vector_q24.clone(),prediction_q24:vec![self.w.bias_q24,0],
                observed_memory_bytes:4096,transient_allocation_bytes:4096,
                queue_age_micros:3,latency_micros:20,status:NeuronFeatureTerminalStatusV1::Succeeded,
            }
        ).map_err(|_|NeuronModelError::Rejected)
    }
}

fn tick(p:&Part,n:usize,feedback:u8)->CellStepInputV1 {
    let mut input=request(["start","act","outcome","after"][n],[10,20,8212,9000][n],
                          [0,1,feedback,1][n]);
    input.scope=p.scope.clone();
    input
}

fn perform(j:&mut Owner,p:&Part,m:&mut Model,n:usize,feedback:u8)->CellDecisionReceiptV1 {
    let input=tick(p,n,feedback);
    let now=input.monotonic_micros;
    let enc=TraceEncoderV2(Cell::new(0));
    match checked(enter_cell_step(&p.definition,j,&CellRoleEncoderV1(&enc),input,now)) {
        CellStepEntryV1::Replayed(r)=>{assert_eq!(enc.0.get(),0);*r},
        CellStepEntryV1::Ready(step)=>{
            let state=checked(infer_cell(*step,j,m,now+1));
            let proposed=checked(decide_cell(state,now+2));
            checked(commit_cell_step(j,proposed,now+3))
        }
    }
}

// Save the exact earlier commit anchor. The latest head is not a substitute.
fn persist(f:&Fixture,name:&str,bytes:&[u8]) {
    let mut file=checked(std::fs::OpenOptions::new().write(true).create_new(true).open(f.0.join(name)));
    checked(file.write_all(bytes));checked(file.sync_all());
}

fn read(f:&Fixture,name:&str)->Vec<u8>{checked(std::fs::read(f.0.join(name)))}

fn seal(f:&Fixture)->Digest32 {
    let mut data=read(f,"typed");
    data.extend(read(f,"witness"));
    data.extend(read(f,"anchors"));
    Digest32::of_bytes(&data)
}

fn history(f:&Fixture,p:&Part,y:u8)->Pair {
    let bytes=read(f,"anchors");
    assert_eq!(bytes.len(),80);
    let query=|i:usize| {
        let data=&bytes[40*i..40*(i+1)];
        let event=tick(p,i+1,y);
        Query {
            scope:p.scope.clone(),operation_id:event.operation_id.clone(),
            semantic_request_digest:checked(canonical_cell_step_request_digest_v1(&p.definition,&event)),
            commit_frame_anchor:JournalAnchor {
                sequence:u64::from_le_bytes(checked(data[..8].try_into())),
                checkpoint_digest:Digest32::from_array(checked(data[8..].try_into())),
            }
        }
    };
    Pair {commits:[query(0),query(1)],split:TemporalSplitV1::Training}
}

fn run_trace(f:&Fixture,p:&Part,w:Weights,y:u8)->Pair {
    let mut j=checked(open_log(f,p));
    let initial=checked(j.snapshot(&p.scope));
    assert_eq!(initial.revision,0);
    assert!(initial.checkpoint.is_none());
    let mut m=Model {w,calls:0};
    let mut prior=Digest32::ZERO;
    let mut anchors=vec![];
    for k in 0..3 {
        let receipt=perform(&mut j,p,&mut m,k,y);
        let proof=checked(j.witnessed_checkpoint(&p.scope,&receipt.operation_id,receipt.semantic_request_digest));
        assert_eq!(receipt.checkpoint_before,prior);
        assert!(!receipt.authority.grants_any());
        assert_eq!(receipt.representation.prediction_q24[0],w.bias_q24);
        if k>0 {
            anchors.extend_from_slice(&proof.shared_frame_anchor.sequence.to_le_bytes());
            anchors.extend_from_slice(proof.shared_frame_anchor.checkpoint_digest.as_array());
        }
        let cp=proof.partition_snapshot.checkpoint.unwrap();
        assert_eq!(cp.sequence(),k as u64+1);
        assert_eq!(cp.monotonic_micros(),tick(p,k,y).monotonic_micros);
        if k==1 {
            assert_eq!(cp.trace_q24().next(),Some(0));
            assert_eq!(cp.trace_q61()[0],if w==W {266879977} else if w==NEXT {267009589} else {267106881});
        }
        if k==2 && y==1 {
            assert_eq!(cp.trace_q24().next(),Some(1));
            assert_eq!(cp.trace_q61()[0],if w==W {218894937133} else if w==NEXT {219001244755} else {219081043698});
        }
        println!("Q61-TRACE {} {} {} {} {} {} {}",p.definition.runtime.generation.get(),
            k,y,receipt.representation.prediction_q24[0],w.tau_us,cp.trace_q61()[0],cp.trace_q24().next().unwrap());
        prior=receipt.checkpoint_after;
        drop(j);
        j=checked(open_log(f,p));
        assert_eq!(checked(j.snapshot(&p.scope)).checkpoint.unwrap(),cp);
        assert_eq!(perform(&mut j,p,&mut m,k,y),receipt);
    }
    assert_eq!(m.calls,3);
    persist(f,"anchors",&anchors);
    history(f,p,y)
}

fn get(j:&mut Owner,p:&Part,w:Weights,h:&Pair)->Draft {
    checked(learn::propose(j,p,w,h)).unwrap()
}
fn selected(d:&Draft)->Selector {
    let start=Selector::new(d);
    checked(start.transition(start.digest(),Phase::Selected))
}
fn install(j:&mut Owner,p:&Part,d:&Draft)->Part {
    let s=selected(d);
    checked(learn::checkout(j,p,d,s,s.digest(),&d.next.bytes()))
}

fn replay(f:&Fixture,p:&Part,w:Weights) {
    let original=seal(f);
    let mut j=checked(open_log(f,p));
    let mut m=Model{w,calls:0};
    let mut receipts=vec![];
    for i in 0..3 {
        let r=perform(&mut j,p,&mut m,i,1);
        assert_eq!(r.representation.prediction_q24[0],w.bias_q24);
        receipts.push(r);
    }
    assert_eq!(m.calls,0);
    let s=checked(j.snapshot(&p.scope));
    drop(j);
    let ro=checked(CellOwnerJournalReadbackV1::open(f.file("typed"),f.witness(),vec![p.clone()],64));
    assert_eq!(checked(ro.snapshot(&p.scope)),s);
    assert!(checked(ro.pending_inference(&p.scope)).is_none());
    for r in receipts {
        assert_eq!(checked(ro.lookup(&p.scope,&r.operation_id,r.semantic_request_digest)),Some(r));
    }
    assert_eq!(seal(f),original);
}

#[test]
fn two_roles_two_successions_exact_states_and_reversible_selection() {
    for p in [pred(),parent(CellFamilyV1::Memory,CellRoleV1::MemoryRead)] {
        let a=Fixture::new();
        let b=Fixture::new();
        let c=Fixture::new();
        let h=run_trace(&a,&p,W,1);
        let original=seal(&a);
        let mut j=checked(open_log(&a,&p));
        let d=get(&mut j,&p,W,&h);
        assert_eq!(d,get(&mut j,&p,W,&h));
        assert_eq!(d.next,NEXT);
        assert_eq!(d.candidate.changed_parameters,vec![id("prediction-bias-0"),id("trace-tau-us")]);
        assert_eq!(d.candidate.candidate_generation.get(),2);
        assert!(!d.candidate.authority.grants_any());
        let q=install(&mut j,&p,&d);
        assert_eq!(q,install(&mut j,&p,&d));
        assert_eq!(q.writer_epoch,2);
        assert_eq!(q.definition.native.role().lineage_digest,d.pin);
        persist(&a,"stage-2",&d.next.bytes());
        let w2=checked(Weights::read(&read(&a,"stage-2"),q.definition.runtime.weights_digest));
        let h2=run_trace(&b,&q,w2,1);
        let mut k=checked(open_log(&b,&q));
        let d2=get(&mut k,&q,w2,&h2);
        assert_eq!(d2.next,THIRD);
        let r=install(&mut k,&q,&d2);
        assert_eq!(r.definition.runtime.generation.get(),3);
        persist(&b,"stage-3",&d2.next.bytes());
        let w3=checked(Weights::read(&read(&b,"stage-3"),r.definition.runtime.weights_digest));
        run_trace(&c,&r,w3,1);
        let s=selected(&d2);
        let removed=checked(s.transition(s.digest(),Phase::Withdrawn));
        assert_eq!(checked(learn::rollback(&mut k,&q,&d2,removed,removed.digest())),q);
        drop(k);
        let s=selected(&d);
        let removed=checked(s.transition(s.digest(),Phase::Withdrawn));
        assert_eq!(checked(learn::rollback(&mut j,&p,&d,removed,removed.digest())),p);
        drop(j);
        assert_eq!(seal(&a),original);
        assert!(open_log(&b,&p).is_err() && open_log(&a,&q).is_err());
        replay(&a,&p,W);
        replay(&b,&q,w2);
        replay(&c,&r,w3);
    }
}

#[test]
fn causal_credit_arms_and_observed_zero_feedback() {
    let p=pred();
    let f=Fixture::new();
    let h=run_trace(&f,&p,W,1);
    let mut j=checked(open_log(&f,&p));
    use TemporalCreditArmV1::*;
    for (arm,expected) in [(Routed,[Q/4,-8144]),(Shuffled,[-Q/4,8144]),
                           (Scalar,[0,0]),(NoEligibility,[0,0])] {
        let credit=checked(learn::compare(&mut j,&p,W,&h,arm));
        println!("Q61-ARM {arm:?} {} {}",credit.group_deltas[0].delta_q24,credit.group_deltas[1].delta_q24);
        assert_eq!(credit.matched_feedback_count,1);
        assert_eq!([credit.group_deltas[0].delta_q24,credit.group_deltas[1].delta_q24],expected);
    }
    let f2=Fixture::new();
    let h2=run_trace(&f2,&p,W,0);
    let mut k=checked(open_log(&f2,&p));
    assert_eq!(checked(learn::propose(&mut k,&p,W,&h2)),None);
    // Changing the eventual outcome does not alter the earlier numerical state.
    assert_eq!(h.commits[0],h2.commits[0]);
    assert_ne!(h.commits[1],h2.commits[1]);
}

#[test]
fn reject_pending_stale_history_and_every_payload_byte() {
    let p=pred();
    let f=Fixture::new();
    let h=run_trace(&f,&p,W,1);
    let mut j=checked(open_log(&f,&p));
    let d=get(&mut j,&p,W,&h);
    let before=seal(&f);
    let s=selected(&d);
    let payload=d.next.bytes();
    for i in 0..16 {
        let mut damaged=payload;
        damaged[i]^=1;
        assert!(Weights::read(&damaged,d.candidate.candidate_artifact_digest).is_err());
        assert!(learn::checkout(&mut j,&p,&d,s,s.digest(),&damaged).is_err());
    }
    assert!(learn::checkout(&mut j,&p,&d,s,s.digest(),&payload[..15]).is_err());
    for i in 0..9 {
        let mut x=d.clone();
        match i {
            0=>x.source.commits.swap(0,1),
            1=>x.source.split=TemporalSplitV1::FrozenEvaluation,
            2=>x.source.commits[0].commit_frame_anchor.checkpoint_digest=digest_drift(),
            3=>x.source.commits[1].scope.run_id=id("wrong"),
            4=>x.candidate.changed_parameters.clear(),
            5=>x.request.credit_profile_digest=digest_drift(),
            6=>x.request.candidate_generation=checked(codex_hepta_types::Generation::new(3)),
            7=>x.previous.tau_us-=1,
            _=>x.source.commits[1].semantic_request_digest=digest_drift(),
        }
        assert!(learn::checkout(&mut j,&p,&x,s,s.digest(),&payload).is_err());
    }
    let mut fake=p.clone();
    fake.writer_epoch+=1;
    assert!(learn::propose(&mut j,&fake,W,&h).is_err());
    let removed=checked(s.transition(s.digest(),Phase::Withdrawn));
    assert_eq!(checked(removed.transition(removed.digest(),Phase::Withdrawn)),removed);
    assert!(removed.transition(removed.digest(),Phase::Selected).is_err());
    assert!(s.transition(removed.digest(),Phase::Selected).is_err());
    assert!(learn::rollback(&mut j,&p,&d,s,s.digest()).is_err());
    assert!(learn::checkout(&mut j,&p,&d,removed,removed.digest(),&payload).is_err());
    assert!(learn::checkout(&mut j,&p,&d,s,removed.digest(),&payload).is_err());
    assert_eq!(before,seal(&f));
    let enc=TraceEncoderV2(Cell::new(0));
    let step=checked(prepare_cell_step(&p.definition,&j,&CellRoleEncoderV1(&enc),tick(&p,3,1),9000));
    let mut model=Model{w:W,calls:0};
    let _pending=checked(infer_cell(step,&mut j,&mut model,9001));
    drop(j);
    let mut j=checked(open_log(&f,&p));
    assert!(checked(j.pending_inference(&p.scope)).is_some());
    assert!(learn::checkout(&mut j,&p,&d,s,s.digest(),&payload).is_err());
    let other=Fixture::new();
    let h2=run_trace(&other,&p,W,1);
    let mut k=checked(open_log(&other,&p));
    let d2=get(&mut k,&p,W,&h2);
    let sel=selected(&d2);
    checked(k.reset_at_frontier(&p.scope,digest_drift(),2));
    drop(k);
    let mut k=checked(open_log(&other,&p));
    assert!(learn::checkout(&mut k,&p,&d2,sel,sel.digest(),&d2.next.bytes()).is_err());
}

fn digest_drift()->Digest32 {d("drift")}


const WORKER:&str="HCSN_Q61_PINNED_CJ03_TEST";

fn child_fixture(dir:&Path,key:&str)->ManuallyDrop<Fixture> {
    let f=dir.join(key);
    assert!(f.is_dir() && !f.is_symlink());
    ManuallyDrop::new(Fixture(f))
}

fn worker(root:&Path,phase:u8,expected:Digest32,prior:Digest32,child:Digest32) {
    let fa=child_fixture(root,"root");
    let fb=child_fixture(root,"shadow");
    let p=pred();
    if phase==1 {
        let h=run_trace(&fa,&p,W,1);
        let d=get(&mut checked(open_log(&fa,&p)),&p,W,&h);
        persist(&fa,"artifact",&d.next.bytes());
        persist(&fa,"selected",&selected(&d).bytes());
        return;
    }
    assert_eq!(seal(&fa),prior);
    let h=history(&fa,&p,1);
    let mut j=checked(open_log(&fa,&p));
    let d=get(&mut j,&p,W,&h);
    let key=if phase>=5 {"withdrawn"} else {"selected"};
    let mark=checked(Selector::restore(&read(&fa,key),expected,&d));
    let raw=read(&fa,"artifact");
    if phase==4 {
        let removed=checked(mark.transition(expected,Phase::Withdrawn));
        persist(&fa,"withdrawn",&removed.bytes());
        assert_eq!(checked(learn::rollback(&mut j,&p,&d,removed,removed.digest())),p);
    } else if phase==5 {
        assert!(Selector::restore(&read(&fa,"selected"),expected,&d).is_err());
        assert!(mark.transition(expected,Phase::Selected).is_err());
        assert!(learn::checkout(&mut j,&p,&d,mark,expected,&raw).is_err());
        let restored=checked(learn::rollback(&mut j,&p,&d,mark,expected));
        assert_eq!(restored,p);
        drop(j);
        replay(&fa,&p,W);
    } else {
        let q=checked(learn::checkout(&mut j,&p,&d,mark,expected,&raw));
        assert_eq!(q.definition.runtime.weights_digest,Digest32::of_bytes(&raw));
        let loaded=checked(Weights::read(&raw,q.definition.runtime.weights_digest));
        if phase==2 {
            assert_eq!(checked(std::fs::read_dir(&fb.0)).count(),0);
            run_trace(&fb,&q,loaded,1);
        } else {
            assert_eq!(phase,3);
            replay(&fb,&q,loaded);
        }
    }
    assert_eq!(seal(&fa),prior);
    if phase>=3 {assert_eq!(seal(&fb),child);}
}

fn spawn(dir:&Path,phase:u8,expected:Digest32,prior:Digest32,child:Digest32) {
    let name=module_path!().split_once("::").unwrap().1;
    let case=format!("{name}::cold_selector_recovery_and_terminal_withdrawal");
    let mut proc=checked(Command::new(checked(std::env::current_exe()))
        .args(["--exact",&case,"--test-threads=1","--nocapture"])
        .current_dir(dir).env(WORKER,"1")
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn());
    let mut input=proc.stdin.take().unwrap();
    checked(input.write_all(&[phase]));
    for id in [expected,prior,child] {checked(input.write_all(id.as_array()));}
    drop(input);
    let start=std::time::Instant::now();
    while checked(proc.try_wait()).is_none() {
        if start.elapsed().as_secs()>20 {
            let _=proc.kill();let _=proc.wait();panic!("worker timed out");
        }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    let out=checked(proc.wait_with_output());
    let text=String::from_utf8_lossy(&out.stdout);
    assert!(out.status.success(),"{text} {}",String::from_utf8_lossy(&out.stderr));
    assert!(text.contains(&format!("checked-epoch-{phase}")));
    assert!(text.contains("test result: ok. 1 passed; 0 failed"));
}

#[test]
fn cold_selector_recovery_and_terminal_withdrawal() {
    if std::env::var_os(WORKER).is_some() {
        let cwd=checked(std::env::current_dir());
        assert_eq!(cwd.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
        assert!(cwd.file_name().unwrap().to_string_lossy().starts_with("hepta-cell-journal-"));
        let mut data=[0_u8;97];
        checked(std::io::stdin().read_exact(&mut data));
        let get=|i:usize|Digest32::from_array(checked(data[i..i+32].try_into()));
        worker(&cwd,data[0],get(1),get(33),get(65));
        println!("checked-epoch-{}",data[0]);
        return;
    }
    let f=Fixture::new();
    for key in ["root","shadow"] {checked(std::fs::create_dir(f.0.join(key)));}
    let a=child_fixture(&f.0,"root");
    let b=child_fixture(&f.0,"shadow");
    let z=Digest32::ZERO;
    spawn(&f.0,1,z,z,z);
    let prior=seal(&a);
    let p=pred();
    let d=get(&mut checked(open_log(&a,&p)),&p,W,&history(&a,&p,1));
    let active=selected(&d);
    assert_eq!(active.bytes().as_slice(),read(&a,"selected").as_slice());
    let activated=active.digest();
    spawn(&f.0,2,activated,prior,z);
    let changed=seal(&b);
    assert_ne!(prior,changed);
    spawn(&f.0,3,activated,prior,changed);
    spawn(&f.0,4,activated,prior,changed);
    let withdrawn=checked(active.transition(activated,Phase::Withdrawn));
    assert_eq!(withdrawn.bytes().as_slice(),read(&a,"withdrawn").as_slice());
    spawn(&f.0,5,withdrawn.digest(),prior,changed);
    assert_eq!(seal(&a),prior);
    assert_eq!(seal(&b),changed);
    // Once child replay is sealed, let the controller send a fresh event after rollback.
    let mut j=checked(open_log(&a,&p));
    let restored=checked(learn::rollback(&mut j,&p,&d,withdrawn,withdrawn.digest()));
    let parent_model=checked(Weights::read(&W.bytes(),restored.definition.runtime.weights_digest));
    let mut m=Model{w:parent_model,calls:0};
    let before=checked(j.snapshot(&restored.scope)).checkpoint.unwrap();
    let after=perform(&mut j,&restored,&mut m,3,1);
    assert_eq!(after.checkpoint_before,before.digest());
    assert_eq!(after.representation.prediction_q24[0],W.bias_q24);
    assert_eq!(m.calls,1);
    assert!(learn::rollback(&mut j,&p,&d,withdrawn,withdrawn.digest()).is_err());
    drop(j);
    let mut j=checked(open_log(&a,&p));
    let state=checked(j.snapshot(&restored.scope)).checkpoint.unwrap();
    assert_eq!(state.sequence(),4);
    assert_eq!(perform(&mut j,&restored,&mut m,3,1),after);
    assert_eq!(m.calls,1);
    assert_ne!(seal(&a),prior);
    assert_eq!(seal(&b),changed);
    println!("Q61-RESTORED {} {} {} {} {}",restored.definition.runtime.generation.get(),
        state.sequence(),after.representation.prediction_q24[0],state.trace_q61()[0],m.calls);
    println!("Q61-COLD {} {} {} {} {} {} {}",W.tau_us,d.next.bias_q24,d.next.tau_us,
        prior!=changed,activated!=withdrawn.digest(),5,3);
}
