//! Linux research entry point for one memory-association Cell stem. Each invocation is a fresh process.
//! Usage: memory_cell_stem MODEL_DIR DATA_DIR CUSTODY_DIR init|step|admit|recover|replay OP_ID QUERY_FILE
//! The three directories are existing absolute paths. Data and custody must be distinct and private.
#![recursion_limit="256"]
#[path="memory_cell_stem_support/storage.rs"] mod storage;
#[path="memory_cell_stem_support/source_perception.rs"] mod source_perception;
#[path="memory_cell_stem_support/control.rs"] mod control;
#[path="memory_cell_stem_support/definition.rs"] mod definition;

use std::fs;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32,StableId};
use serde::{Deserialize,Serialize};
use serde_json::{Value,json};
use codex_hepta_ndu::{FeedbackGenerationConfigV1,FeedbackGenerationSessionV1};
use control::Control;
use definition::{monotonic_us,select};
use source_perception::Encoder;
use storage::{Result,digest,original_state_file,private_dir,read,save};

#[derive(Serialize,Deserialize)]
#[serde(deny_unknown_fields)]
struct Operation {schema:String,id:String,scope:String,bundle:String,key:String,start_us:u64,deadline_us:u64}

fn run()->Result<Value>{
    let args:Vec<_>=std::env::args().collect();
    if args.len()!=7 {return Err("memory_cell_stem MODEL_DIR DATA_DIR CUSTODY_DIR init|step|admit|recover|replay OP_ID QUERY".into());}
    let model=Path::new(&args[1]);let data=Path::new(&args[2]);let custody=Path::new(&args[3]);
    let mode=args[4].as_str();let bootstrap=mode=="init";
    if !matches!(mode,"init"|"step"|"admit"|"recover"|"replay"){return Err("unknown operation mode".into());}
    private_dir(data)?;private_dir(custody)?;
    let a=fs::metadata(data)?;let b=fs::metadata(custody)?;
    if (a.dev(),a.ino())==(b.dev(),b.ino()) {return Err("separate owner and witness directories required".into());}
    let bytes=read(&model.join("weights.hmcell"),MAX_MEMORY_CELL_ARTIFACT_BYTES)?;
    let manifest=read(&model.join("manifest.json"),32768)?;
    let training_cut=read(&model.join("TRAINING-CUT.bin"),32)?;
    let input_cut=read(&model.join("INPUT-CUT.json"),65536)?;
    let encoder=Encoder::load(model,&manifest,&training_cut)?;
    let selected=select(&bytes,&manifest,&training_cut,&encoder)?;let def=&selected.definition;
    let admission=Digest32::of_parts(&[b"hepta.memory.stem.public-input-admission.v1",selected.source.as_array(),digest(&input_cut).as_array()]);
    let cap=selected.contract.digest()?;let generation=selected.contract.generation;
    let principal=digest(format!("linux-uid={};directory={}:{};boot={}",b.uid(),b.dev(),b.ino(),selected.boot).as_bytes());
    let scope=CellScopeV1{agent_id:StableId::new("local-research")?,cell_id:def.cell_id.clone(),run_id:StableId::new("source-associations")?,principal_digest:principal};
    let objective=digest(encoder.behavior());
    // One real initial NDU research snapshot scopes all input ticks in this journal. It supplies
    // provenance, never serving authorization or an observation of Bellman optimization.
    let mut session_bytes=[0u8;8];
    session_bytes.copy_from_slice(&principal.as_array()[..8]);
    let session=FeedbackGenerationSessionV1::new(FeedbackGenerationConfigV1{
        session_id:u64::from_be_bytes(session_bytes).max(1),budget_macs:4290,emit_macs:4290,refine_macs:4290,
        max_refinements:0,portfolio_index:0,latent_digest:admission})?;
    let snapshot=session.snapshot();
    let ndu=serde_json::to_vec(&json!({"schema":"hepta.research.stem.ndu-initial-snapshot.v1","session":snapshot.session_id,
        "version":snapshot.version,"depth":snapshot.depth,"portfolio":snapshot.portfolio_index,"latent":snapshot.latent_digest.to_string(),
        "remaining_macs":session.remaining_macs(),"phase":format!("{:?}",session.phase()),"decisions":0,"effects":0}))?;
    let ndu_path=custody.join("NDU-INITIAL-SNAPSHOT.json");
    if bootstrap {save(&ndu_path,&ndu)?;}else if read(&ndu_path,32768)?!=ndu { return Err("different original NDU snapshot".into()); }
    let enrollment=json!({"schema":"hepta.research.memory-stem.owner-selection.v1","contract":cap.to_string(),"role":"MemoryAssociation",
        "definition":def.semantic_digest()?.to_string(),"ndu_snapshot":digest(&ndu).to_string(),"boot":selected.boot,"scope":scope.digest().to_string(),"principal":principal.to_string(),
        "source":selected.source.to_string(),"input_cut":digest(&input_cut).to_string(),"admission":admission.to_string(),"manifest":digest(&manifest).to_string(),"weights":digest(&bytes).to_string(),
        "data":[a.dev(),a.ino()],"custody":[b.dev(),b.ino()],"purpose":"owner-selected local research; deny all effects"});
    let enrolled=serde_json::to_vec(&enrollment)?;let selection=custody.join("SELECTION.json");
    if bootstrap {save(&selection,&enrolled)?;} else if read(&selection,32768)?!=enrolled {return Err("current research owner's enrollment changed".into());}
    let witness=FileAnchorWitnessStore::open(original_state_file(&custody.join("WITNESS.bin"),bootstrap)?,
        JournalScope{scope_digest:scope.digest(),objective_digest:objective},generation,1024)?;
    let part=CellJournalPartitionV1{scope:scope.clone(),definition:def.clone(),source_frontier:admission,writer_epoch:1};
    let mut owner=CellOwnerJournalV1::open(original_state_file(&data.join("JOURNAL.bin"),bootstrap)?,witness,vec![part],1024)?;
    let prior=owner.snapshot(&scope)?;let before=prior.checkpoint.as_ref().map_or(0,|c|c.sequence());
    if bootstrap{return Ok(json!({"operation":"enrolled","owner":enrollment,"prior_sequence":before,"model_calls":0}));}
    let id=StableId::new(&args[5])?;let key=read(Path::new(&args[6]),encoder.max_input_bytes())?;
    let key_sha=encoder.observation_id(&key)?;
    // Membership validation never extracts a target label. The only input entering inference is the key.
    let keys:Vec<String>=serde_json::from_slice(&input_cut)?;
    let key_text=key_sha.to_string();
    if keys.iter().filter(|r|r.as_str()==key_text).count()!=1 {return Err("observation outside enrolled corpus".into());}
    let reqpath=custody.join(format!("{}.operation.json",digest(id.as_str().as_bytes())));
    if matches!(mode,"step"|"admit"){
        let start=monotonic_us()?;
        let declared=Operation{schema:"hepta.research.memory-stem.operation.v1".into(),id:id.to_string(),scope:scope.digest().to_string(),
            bundle:def.bundle_digest.to_string(),key:key_sha.to_string(),start_us:start,deadline_us:start.checked_add(30_000_000).ok_or("deadline overflow")?};
        save(&reqpath,&serde_json::to_vec(&declared)?)?;
    }
    let op:Operation=serde_json::from_slice(&read(&reqpath,4096)?)?;
    if op.schema!="hepta.research.memory-stem.operation.v1" || op.id!=id.as_str() || op.scope!=scope.digest().to_string()
        || op.bundle!=def.bundle_digest.to_string() || op.key!=key_sha.to_string() || op.start_us.checked_add(30_000_000)!=Some(op.deadline_us) {
        return Err("original operation changed".into());
    }
    let input=CellStepInputV1{operation_id:id.clone(),scope:scope.clone(),source_frontier:admission,objective_digest:objective,
        ndu_snapshot_digest:digest(&ndu),monotonic_micros:op.start_us,deadline_micros:op.deadline_us,observation:key,
        candidates:def.candidates.iter().map(|c|CellCandidateMaskV1{candidate_id:c.candidate_id.clone(),allowed:true}).collect()};
    let mut backend=Control{directory:data,custody,model:selected.backend,config:&def.runtime,deadline_us:op.deadline_us,
        clock:monotonic_us,executions:0,readbacks:0};
    let receipt=if mode=="recover"{
        let computed=recover_cell_inference(def,&owner,&encoder,input,&mut backend,monotonic_us()?)?;
        let proposal=decide_cell(computed,monotonic_us()?)?;commit_cell_step(&mut owner,proposal,monotonic_us()?)?
    }else{
        match enter_cell_step(def,&owner,&encoder,input,monotonic_us()?)?{
            CellStepEntryV1::Replayed(r) if mode=="replay"=>*r,
            CellStepEntryV1::Ready(p) if mode!="replay"=>{
                let computed=infer_cell_with_clock(*p,&mut owner,&mut backend,||monotonic_us().unwrap_or(0))?;
                if mode=="admit"{
                    let pending=owner.pending_inference(&scope)?.ok_or("persisted admission missing")?;
                    return Ok(json!({"operation":"admitted","input":key_sha.to_string(),"contract":cap.to_string(),"operation_id":pending.operation_id.as_str(),
                        "prior_sequence":before,"model_calls":backend.executions,"readbacks":backend.readbacks,"queue_us":pending.host_queue_age_micros,
                        "pid":std::process::id(),"committed":false,"effects":0}));
                }
                let proposal=decide_cell(computed,monotonic_us()?)?;commit_cell_step(&mut owner,proposal,monotonic_us()?)?
            }
            _=>return Err("mode and durable original state differ".into()),
        }
    };
    let current = owner.snapshot(&scope)?;
    if mode == "replay" && current != prior {
        return Err("a committed receipt lookup changed owner state".into());
    }
    let after = current.checkpoint.ok_or("no committed checkpoint")?;
    if mode != "replay" && receipt.checkpoint_after != after.digest() {
        return Err("newly committed receipt differs from current checkpoint".into());
    }
    if receipt.selected_candidate.as_str() != "abstain" || receipt.authority.grants_any() {
        return Err("a research receipt must abstain without granting authority".into());
    }
    // The diagnostic bit value comes from the committed representation; it never causes an action.
    let drive=&receipt.representation.drive_q24;
    let bits=u32::from(drive[0]>=0) | (u32::from(drive[1]>=0)<<1);
    let mut result=json!({"schema":"hepta.memory.cell-stem.commit-original.v1","mode":mode,"pid":std::process::id(),"contract":cap.to_string(),
        "role":"MemoryAssociation","scope":scope.digest().to_string(),"input":key_sha.to_string(),"operation_id":id.as_str(),
        "source":selected.source.to_string(),"bundle":def.bundle_digest.to_string(),"weights":def.runtime.weights_digest.to_string(),
        "before_sequence":before,"after_sequence":after.sequence(),"before_checkpoint":receipt.checkpoint_before.to_string(),
        "after_checkpoint":receipt.checkpoint_after.to_string(),"owner_current_checkpoint":after.digest().to_string(),
        "original_operation_digest":receipt.operation_digest.to_string(),"output_digest":receipt.model_output_digest.to_string(),"drive_q24":drive,
        "prediction_q24":receipt.representation.prediction_q24,"retrieved_code":bits,"policy":receipt.selected_candidate.as_str(),
        "deadline_exceeded":receipt.deadline_exceeded,"model_calls":backend.executions,"readbacks":backend.readbacks,
        "model_latency_us":receipt.cost.model_latency_micros,"queue_age_us":receipt.cost.queue_age_micros,"resident":receipt.cost.resident_bytes,
        "transient":receipt.cost.transient_allocation_bytes,"checkpoint_bytes":receipt.cost.checkpoint_bytes,
        "input_consumed":receipt.cost.consumed_input_bytes,"input_truncated":receipt.cost.truncated_input_bytes,
        "clock_resolution_us":10000,"effects":0,"calibrated_for_serving":false,"scientific_n":0});
    if let Some(trace)=encoder.take_trace(){result["perception"]=trace;}
    Ok(result)
}
fn main(){match run(){Ok(v)=>println!("{v}"),Err(e)=>{eprintln!("research Cell stem refused: {e}");std::process::exit(1);}}}
