// Private integration test. Only the CJ03 owner process exits. The model batch stays live.
use std::path::Path;
const SLOT:&str="HCSN_JOURNAL_CHILD";
const NAME:&str="cell_journal::tests::temporal::mixed::physical::live::admit_once_call_shared_physical_worker_and_carry_after_seven_commits";

fn record(r:&Record)->Value {
    json!({"index":r.index,"input_q24":r.input_q24,"scores_q24":r.scores_q24,
           "prediction_q24":r.prediction_q24,"latency_micros":r.latency_micros,
           "observed_memory_bytes":r.observed_memory_bytes,"process_peak_bytes":r.process_peak_bytes,
           "before":r.before,"after":r.after})
}

fn save(path:&Path,data:&[u8]) {
    let mut f=checked(std::fs::File::create_new(path));
    checked(f.write_all(data));
    checked(f.sync_all());
    checked(checked(std::fs::File::open(path.parent().unwrap())).sync_all());
}

struct Writer<'a> {
    inner:Archived<'a>,
    path:&'a Path,
}

impl NeuronInferenceControlPort for Writer<'_> {
    fn execute_feature(&mut self,request:&NeuronFeatureRequestV1)
        ->Result<NeuronFeatureReceiptV1,NeuronModelError> {
        let receipt=self.inner.execute_feature(request)?;
        let data=json!({"row":record(self.inner.rec),"receipt":receipt.receipt_digest.to_string(),
                        "request":receipt.request_digest.to_string()});
        save(self.path,&checked(serde_json::to_vec(&data)));
        Ok(receipt)
    }
}

fn writer(plan:&Plan)->! {
    let task:Value=checked(serde_json::from_reader(std::io::stdin().lock()));
    let i=task["part"].as_u64().unwrap() as usize;
    assert!((1..=2).contains(&i));
    let dirname=task["directory"].as_str().unwrap();
    assert!(dirname.starts_with("hepta-cell-journal-") &&
            dirname.bytes().all(|b|b.is_ascii_alphanumeric() || b==b'-'));
    // Only the supervisor owns cleanup. This child intentionally exits with pending state.
    let f=std::mem::ManuallyDrop::new(Fixture(std::env::temp_dir().join(dirname)));
    let prior=digest(task["parent"].as_str().unwrap());
    let age=generation_plan(plan,1,task["start"].as_str().unwrap());
    let table:Table=(0..7).map(|k|partition_with_trace(k,&age,prior,true)).collect();
    let part=&table[i];
    let mut host=checked(owner(&f,table.clone()));
    assert_eq!(frame_hash(&f).to_string(),task["before"].as_str().unwrap());
    let row:Record=checked(serde_json::from_value(task["record"].clone()));
    assert_eq!(row.index,3);
    assert_eq!(row.input_q24,plan.inputs[plan.inputs.len()/2+2]);
    let e=event(part,3,&row.input_q24);
    let prepared=checked(prepare_cell_step(&part.definition,&host,&CellRoleEncoderV1(&Bytes32),e,3000));
    let filepath=f.0.join(format!("reply-{i}"));
    let inner=Archived{cfg:&part.definition.runtime,rec:&row,calls:0};
    let mut port=Writer{inner,path:&filepath};
    let emitted=checked(infer_cell(prepared,&mut host,&mut port,3001));
    assert_eq!(port.inner.calls,1);
    let pending=checked(host.pending_inference(&part.scope)).unwrap();
    let before=bytes(&f);
    let raw=checked(std::fs::read(&filepath));
    let seq=replies(&plan.size).into_iter().find(|x|x.part==i && x.step==3).unwrap();
    let real=plan.size=="0.1B" && i==1;
    let (tag,bad)=seq.failed.into_iter().find(|(mode,frame)|{
        if real {*mode=="exit" && frame.reply.len()==192} else {*mode=="projection"}
    }).unwrap();
    assert_eq!(bad.source,seq.accepted.source);
    if real {
        assert_ne!(bad.status,0);
        assert_eq!(bad.reply,seq.accepted.reply);
    }
    vm_gate::offer(bad);
    assert!(matches!(decide_cell(emitted,3002),Err(CellExecutionError::StateTransitionRejected)));
    assert_eq!(vm_gate::observed(),tag);
    assert_eq!(bytes(&f),before);
    assert_eq!(checked(host.pending_inference(&part.scope)).unwrap(),pending);
    assert_eq!(checked(std::fs::read(&filepath)),raw);
    let stamp=json!({"anchor":frame_hash(&f).to_string(),"tag":tag,
                     "record":Digest32::of_bytes(&raw).to_string()});
    save(&f.0.join(format!("exit-{i}")),&checked(serde_json::to_vec(&stamp)));
    std::process::exit(73)
}

struct Disk<'a> {
    path:std::path::PathBuf,
    cfg:&'a NeuronRuntimeConfigV1,
    retained:&'a mut Retained,
    reads:usize,
}

impl crate::CellInferenceReadbackPortV1 for Disk<'_> {
    fn read_feature(&mut self,request:&NeuronFeatureRequestV1)
        ->Result<Option<NeuronFeatureReceiptV1>,NeuronModelError> {
        self.reads+=1;
        let bytes=match std::fs::read(&self.path){
            Ok(bytes)=>bytes,
            Err(e) if e.kind()==std::io::ErrorKind::NotFound=>return Ok(None),
            Err(_)=>return Err(NeuronModelError::Rejected),
        };
        let data:Value=serde_json::from_slice(&bytes).map_err(|_|NeuronModelError::Rejected)?;
        let rec:Record=serde_json::from_value(data["row"].clone()).map_err(|_|NeuronModelError::Rejected)?;
        if rec.scores_q24.len()!=28 || rec.prediction_q24.len()!=8 || rec.index!=3 {
            return Err(NeuronModelError::Rejected);
        }
        // This adapter rebuilds a typed receipt from saved scores. It cannot call a model.
        let receipt=rebuild(request,self.cfg,&rec)?;
        if data["request"]!=receipt.request_digest.to_string()
            || data["receipt"]!=receipt.receipt_digest.to_string(){
            return Err(NeuronModelError::Rejected);
        }
        assert!(self.retained.result.replace((request.clone(),receipt.clone())).is_none());
        Ok(Some(receipt))
    }
}

fn launch(task:Value){
    let mut child=checked(Command::new(checked(std::env::current_exe()))
        .args(["--test-threads=1","--exact",NAME])
        .env(SLOT,"yes").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn());
    checked(serde_json::to_writer(child.stdin.take().unwrap(),&task));
    let result=checked(child.wait_with_output());
    assert!(result.status.code()==Some(73),"owner child failed {:?}, {} {}",
            result.status.code(),String::from_utf8_lossy(&result.stdout),String::from_utf8_lossy(&result.stderr));
}

fn rebuild(req:&NeuronFeatureRequestV1,c:&NeuronRuntimeConfigV1,r:&Record)
    ->Result<NeuronFeatureReceiptV1,NeuronModelError> {
        if req.generation!=c.generation || req.model_id!=c.model_id
            || req.weights_digest!=c.weights_digest || req.head_digest!=c.head_digest
            || req.encoder_digest!=c.encoder_digest || req.expected_output_width!=8
            || req.feature_vector_q24!=r.input_q24
        {
            return Err(NeuronModelError::Rejected);
        }
        let tuple=NeuronModelRuntimeTupleV1 {
            model_id:c.model_id.clone(),model_manifest_digest:c.model_manifest_digest,
            weights_digest:c.weights_digest,tokenizer_digest:c.tokenizer_digest,
            preprocessor_digest:c.preprocessor_digest,quantization_digest:c.quantization_digest,
            runtime_digest:c.runtime_digest,device_digest:c.device_digest,
        };
        let obs=NeuronFeatureObservationV1 {
            encoder_digest:c.encoder_digest,head_digest:c.head_digest,
            drive_q24:r.scores_q24[..8].to_vec(), prediction_q24:r.prediction_q24.clone(),
            queue_age_micros:0, latency_micros:r.latency_micros,
            observed_memory_bytes:r.observed_memory_bytes,
            // As in the original owner_tick adapter this field transports
            // observed process VmHWM. No per-step allocation is inferred.
            transient_allocation_bytes:r.process_peak_bytes,
            status:NeuronFeatureTerminalStatusV1::Succeeded,
        };
        build_neuron_feature_receipt_v1(req,tuple,obs).map_err(|_|NeuronModelError::Rejected)
}
