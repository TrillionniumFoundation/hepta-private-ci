//! No archived outputs enter the process. Each generation consumes two
//! on-demand inference events shared by seven independently admitted scopes.
use super::*;
use pretty_assertions::assert_eq;
use std::io::{BufRead, BufReader, Write};
use std::process::{Child, ChildStdout, Command, Stdio};

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    size:String,
    worker:String,
    encoder:String,
    patch:String,
    ids:[[String;2];2],
    inputs:Vec<Vec<i64>>,
}

struct Pipe {
    child:Child,
    output:BufReader<ChildStdout>,
}

impl Pipe {
    fn start()->Self {
        let mut c=checked(Command::new("python3").args(["-I","-B","-u","../peer.py"])
            .env("OPENBLAS_NUM_THREADS","1").env("OMP_NUM_THREADS","1")
            .env("MKL_NUM_THREADS","1").env("NUMEXPR_NUM_THREADS","1")
            .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn());
        let output=BufReader::new(c.stdout.take().unwrap());
        Self{child:c,output}
    }
    fn ask(&mut self,q:&Value)->Value {
        let data=checked(serde_json::to_vec(q));
        assert!(data.len()<8192);
        let stream=self.child.stdin.as_mut().unwrap();
        checked(stream.write_all(&data));
        checked(stream.write_all(b"\n"));
        checked(stream.flush());
        let mut line=String::new();
        let n=checked(self.output.read_line(&mut line));
        assert!(n>0 && n<8192);
        checked(serde_json::from_str(&line))
    }
}

impl Drop for Pipe {
    fn drop(&mut self) {
        if self.child.try_wait().ok().flatten().is_none() {
            let _=self.child.kill();
        }
        let _=self.child.wait();
    }
}

fn words(values:&[i64])->String {
    let raw:Vec<u8>=values.iter().flat_map(|x|x.to_le_bytes()).collect();
    Digest32::of_bytes(&raw).to_string()
}

struct Batch {
    pipe:Option<Pipe>,
    pending:Option<(Record,Value)>,
    prefix:String,
    state:String,
    forecast:Vec<i64>,
    reads:usize,
    receipts:Vec<Value>,
    start_count:usize,
}

impl Batch {
    fn begin()->Self {
        let mut raw=b"hcsn.frame.f32.q24.v1".to_vec();
        raw.extend_from_slice(&[0;64]);
        Self {
            pipe:None,pending:None,prefix:Digest32::ZERO.to_string(),
            state:Digest32::of_bytes(&raw).to_string(),forecast:vec![0;8],
            reads:0,receipts:vec![],start_count:0,
        }
    }

    fn read(&mut self,c:&NeuronRuntimeConfigV1,index:u64,input:&[i64])->&Record {
        if self.pending.is_none() {
            if self.pipe.is_none() {
                self.start_count+=1;
                self.pipe=Some(Pipe::start());
            }
            let pipe=self.pipe.as_mut().unwrap();
            let request=json!({"op":"prepare","input_q24":input,"index":index,
                "generation":c.generation.get(),"heads":c.head_digest.to_string(),
                "weights":c.weights_digest.to_string(),"prior":self.prefix});
            let raw=pipe.ask(&request);
            assert_eq!(raw["ok"],true);
            for field in ["generation","index","heads","weights","input_q24"] {
                assert_eq!(raw[field],request[field]);
            }
            let row=Record {
                index,input_q24:input.to_vec(),
                scores_q24:checked(serde_json::from_value(raw["scores_q24"].clone())),
                prediction_q24:checked(serde_json::from_value(raw["prediction_q24"].clone())),
                latency_micros:raw["latency_micros"].as_u64().unwrap(),
                observed_memory_bytes:raw["observed_memory_bytes"].as_u64().unwrap(),
                process_peak_bytes:raw["process_peak_bytes"].as_u64().unwrap(),
                before:raw["before"].as_str().unwrap().to_owned(),
                after:raw["after"].as_str().unwrap().to_owned(),
            };
            assert_eq!(row.before,self.state);
            assert_eq!(row.prediction_q24,self.forecast);
            assert_eq!(row.scores_q24.len(),28);
            assert!(row.scores_q24.iter().all(|v|(-8*Q..=8*Q).contains(v)));
            // Receiving the same data request twice cannot advance the stream.
            let duplicate=pipe.ask(&request);
            assert_eq!(duplicate["ok"],false);
            assert_eq!(duplicate["calls"].as_u64().unwrap(),(self.receipts.len()+1) as u64);
            self.pending=Some((row,raw));
        }
        self.reads+=1;
        assert!(self.reads<=7);
        let (r,wire)=self.pending.as_ref().unwrap();
        assert_eq!(r.index,index);
        assert_eq!(r.input_q24.as_slice(),input);
        assert_eq!(wire["generation"],c.generation.get());
        assert_eq!(wire["weights"],c.weights_digest.to_string());
        assert_eq!(wire["heads"],c.head_digest.to_string());
        r
    }

    fn acknowledge(&mut self,anchor:Digest32,partitions:usize) {
        assert_eq!(partitions,7);
        assert_eq!(self.reads,7);
        let (r,wire)=self.pending.take().unwrap();
        let pipe=self.pipe.as_mut().unwrap();
        let command=json!({"op":"ack","seal":wire["seal"],"anchor":anchor.to_string(),
                           "partitions":partitions});
        let mut short=command.clone();
        short["partitions"]=json!(6);
        let rejected=pipe.ask(&short);
        assert_eq!(rejected["ok"],false);
        assert_eq!(rejected["commits"].as_u64().unwrap(),self.receipts.len() as u64);
        let mut drift=command.clone();
        drift["seal"]=json!(Digest32::ZERO.to_string());
        assert_eq!(pipe.ask(&drift)["ok"],false);
        let ack=pipe.ask(&command);
        assert_eq!(ack["ok"],true);
        assert_eq!(ack["state"],r.after);
        assert_eq!(ack["commits"].as_u64().unwrap(),(self.receipts.len()+1) as u64);
        assert_eq!(pipe.ask(&command)["ok"],false);
        for k in 0..4 {
            self.forecast[k]=2*r.scores_q24[k+8]-Q;
            self.forecast[k+4]=r.scores_q24[k+4];
        }
        self.state=r.after.clone();
        self.prefix=anchor.to_string();
        self.receipts.push(json!({
            "generation":wire["generation"],"index":r.index,
            "weights":wire["weights"],"heads":wire["heads"],
            "input":words(&r.input_q24),"scores":words(&r.scores_q24),
            "prediction":words(&r.prediction_q24),"forecast":words(&self.forecast),
            "state":wire["state"],"hidden":wire["hidden"],"before":r.before,"after":r.after,
            "journal_witness":self.prefix,"reads":self.reads,
            "latency_micros":r.latency_micros,"forward_micros":wire["forward_micros"],
            "observed_memory_bytes":r.observed_memory_bytes,"process_peak_bytes":r.process_peak_bytes
        }));
        self.reads=0;
    }

    fn finish(&mut self)->Value {
        assert!(self.pending.is_none());
        assert_eq!(self.start_count,1);
        assert_eq!(self.receipts.len(),4);
        let p=self.pipe.as_mut().unwrap();
        let last=p.ask(&json!({"op":"finish"}));
        assert_eq!(last["ok"],true);
        assert_eq!(last["calls"],4);
        assert_eq!(last["commits"],4);
        assert_eq!(last["anchor"],self.prefix);
        assert!(checked(p.child.wait()).success());
        last
    }
}

struct Control<'a> {
    batch:&'a mut Batch,
    cfg:&'a NeuronRuntimeConfigV1,
    step:u64,
    input:&'a [i64],
    used:bool,
}

impl NeuronInferenceControlPort for Control<'_> {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)
    -> Result<NeuronFeatureReceiptV1,NeuronModelError> {
        let c=self.cfg;
        if self.used || r.generation!=c.generation || r.model_id!=c.model_id
            || r.weights_digest!=c.weights_digest || r.head_digest!=c.head_digest
            || r.encoder_digest!=c.encoder_digest || r.expected_output_width!=8
            || r.feature_vector_q24.as_slice()!=self.input {
            return Err(NeuronModelError::Rejected);
        }
        self.used=true;
        let new=self.batch.read(c,self.step,self.input);
        // Reuse only the parent's receipt validation mechanics with this freshly
        // returned in-memory record. No previous output file is staged or read.
        let mut adapter=Archived{cfg:c,rec:new,calls:0};
        adapter.execute_feature(r)
    }
}

fn event(p:&Partition,n:u64,x:&[i64])->CellStepInputV1 {
    let mut e=input("run1");
    e.scope=p.scope.clone();
    e.source_frontier=p.source_frontier;
    e.operation_id=id(&format!("online-test-{n}"));
    e.observation=x.iter().flat_map(|v|v.to_le_bytes()).collect();
    e.candidates=p.definition.candidates.iter().map(|item| CellCandidateMaskV1 {
        candidate_id:item.candidate_id.clone(),allowed:true,
    }).collect();
    e.monotonic_micros=n*1_000;
    e.deadline_micros=e.monotonic_micros+180_000_000;
    e
}

fn generation_plan(plan:&Plan,k:usize,state:&str)->Epoch {
    let weights=digest(&plan.ids[k][0]);
    let head=digest(&plan.ids[k][1]);
    let manifest=Digest32::of_parts(&[
        b"online-numerical-test",weights.as_array(),head.as_array(),
        digest(state).as_array(),digest(&plan.worker).as_array(),
    ]);
    Epoch {
        generation:(k+1) as u64,model_id:format!("hcsn-renewal-{}",plan.size),
        manifest_sha256:manifest.to_string(),encoder_sha256:plan.encoder.clone(),
        start_state:state.to_owned(),weights_sha256:plan.ids[k][0].clone(),
        seven_heads_sha256:plan.ids[k][1].clone(),runtime_sha256:plan.worker.clone(),
        patch_sha256:if k==1 {Some(plan.patch.clone())} else {None},carry_forecast:k==1,steps:vec![],
    }
}

#[test]
fn admit_once_call_shared_physical_worker_and_carry_after_seven_commits() {
    assert!(!std::path::Path::new("../verified-hcsn-stream.json").exists());
    let raw=checked(std::fs::read("../plan.json"));
    let plan:Plan=checked(serde_json::from_slice(&raw));
    assert_eq!(plan.inputs.len(),4);
    assert_eq!(Digest32::of_bytes(&checked(std::fs::read("../peer.py"))),digest(&plan.worker));
    let mut batch=Batch::begin();
    let mut parent=Digest32::ZERO;
    let mut old:Option<(Fixture,Table)>=None;
    let mut replays=0;
    let mut readbacks=0;
    for g in 0..2 {
        let age=generation_plan(&plan,g,&batch.state);
        let table:Table=(0..7).map(|i|partition(i,&age,parent)).collect();
        let f=Fixture::new();
        let mut handle=checked(owner(&f,table.clone()));
        let mut expected=vec![];
        let mut prior=[Digest32::ZERO;7];
        for step in 0..2 {
            let n=(step+1) as u64;
            let x=&plan.inputs[2*g+step];
            let mut acknowledged=0;
            for (i,part) in table.iter().enumerate() {
                let adapter=CellRoleEncoderV1(&Bytes32);
                let clock=n*1000;
                let prepared=checked(prepare_cell_step(
                    &part.definition,&handle,&adapter,event(part,n,x),clock,
                ));
                let mut control=Control {
                    batch:&mut batch,cfg:&part.definition.runtime,step:n,input:x,used:false,
                };
                let emitted=checked(infer_cell(prepared,&mut handle,&mut control,clock+1));
                assert!(control.used);
                assert!(checked(handle.pending_inference(&part.scope)).is_some());
                let step=checked(decide_cell(emitted,clock+2));
                let rec=checked(commit_cell_step(&mut handle,step,clock+3));
                assert_eq!(rec.checkpoint_before,prior[i]);
                prior[i]=rec.checkpoint_after;
                let value=&batch.pending.as_ref().unwrap().0;
                assert_eq!(rec.representation.drive_q24.as_slice(),&value.scores_q24[..8]);
                assert_eq!(rec.representation.prediction_q24,value.prediction_q24);
                assert_eq!(rec.cost.model_latency_micros,value.latency_micros);
                assert_eq!(rec.cost.resident_bytes,value.observed_memory_bytes);
                assert_eq!(rec.cost.transient_allocation_bytes,value.process_peak_bytes);
                assert_eq!(rec.selected_candidate,id("abstain"));
                assert!(!rec.authority.grants_any());
                let view=checked(handle.witnessed_checkpoint(
                    &part.scope,&rec.operation_id,rec.semantic_request_digest,
                ));
                assert_eq!(view.receipt,rec);
                assert_eq!(view.partition_snapshot.revision,n);
                assert_eq!(view.partition_snapshot.writer_epoch,age.generation);
                let cp=view.partition_snapshot.checkpoint;
                assert!(cp.is_some());
                assert_eq!(matches!(cp,Some(CellMixedCheckpointV1::Temporal(_))),temporal(i));
                expected.push(rec);
                acknowledged+=1;
            }
            drop(handle);
            handle=checked(owner(&f,table.clone()));
            for (i,p) in table.iter().enumerate() {
                let entry=checked(enter_cell_step(
                    &p.definition,&handle,&CellRoleEncoderV1(&Bytes32),event(p,n,x),n*1000,
                ));
                let CellStepEntryV1::Replayed(old)=entry else {panic!("uncommitted frame")};
                assert_eq!(*old,expected[7*step+i]);
                replays+=1;
            }
            batch.acknowledge(frame_hash(&f),acknowledged);
        }
        drop(handle);
        let ro=checked(CellOwnerJournalReadbackV1::open(
            f.file("typed"),witness(&f),table.clone(),LIMIT,
        ));
        for rec in &expected {
            assert_eq!(checked(ro.lookup(&rec.scope,&rec.operation_id,rec.semantic_request_digest)),
                       Some(rec.clone()));
            readbacks+=1;
        }
        drop(ro);
        if let Some((fixture,t))=&old {
            assert!(owner(&f,t.clone()).is_err());
            assert!(owner(fixture,table.clone()).is_err());
            assert_eq!(parent,frame_hash(fixture));
        }
        parent=frame_hash(&f);
        assert_eq!(batch.prefix,parent.to_string());
        old=Some((f,table));
    }
    assert_eq!((readbacks,replays),(28,28));
    let last=batch.finish();
    let result=json!({"records":batch.receipts,"worker":plan.worker,"size":plan.size,
                      "plan":Digest32::of_bytes(&raw).to_string(),"finish":last,
                      "replays":replays,"readbacks":readbacks,"starts":batch.start_count});
    checked(std::fs::write("../live-output.json",checked(serde_json::to_vec(&result))));
}
