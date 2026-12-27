//! Real main types, real artifact bodies, and the actual inspection subprocess.
//! These tests do not import or execute the numerical candidate/backend.
use codex_hepta_bounded_numeric_worker_proposal::{
    artifacts::{Cas,paths,resolve_request},bounded_worker::{BoundedNumericWorker,WorkerMode,InputBoundary,WorkerRegistration,PinnedFile,read_catalog},
    request_decode::{decode_request,decode_invocation},research_contract::*,runtime_envelope::{Invocation,prepare}};
use codex_hepta_types::{Digest32,StableId,Generation,ExecutionStatusV1,RuntimeExecutionError,NativeExecutionAdapter,AuthorityPosture};
use std::{fs,path::{Path,PathBuf},sync::{Arc,atomic::{AtomicU64,Ordering}},future::Future,task::{Wake,Waker,Context,Poll},pin::pin,
    time::{Duration,SystemTime,UNIX_EPOCH},thread};
use std::os::unix::fs::symlink;
static SERIAL:AtomicU64=AtomicU64::new(0);
const BLOCKS:[(&str,&[u32]);22]=[
 ("stem_w",&[4,4,768]),("stem_b",&[4,4]),("fusion_w",&[5,20]),("fusion_b",&[5]),
 ("head_w0",&[16448,16]),("head_b0",&[16448]),("head_w1",&[3072,16]),("head_b1",&[3072]),
 ("head_w2",&[16000,16]),("head_b2",&[16000]),("head_w3",&[12288,16]),("head_b3",&[12288]),
 ("body",&[76]),("adapter",&[8,6]),("driver_raw",&[2,5]),("actor_w",&[15,3]),("actor_b",&[3]),
 ("initial_gain",&[8,49]),("initial_bias",&[8,49]),("initial_mix",&[8]),("readout_potentials",&[8,8,49]),("readout_mix",&[8])];
fn id(x:&str)->StableId{StableId::new(x).expect("fixed ID")}
fn d(x:&str)->Digest32{Digest32::of_bytes(x.as_bytes())}
fn reference(raw:&[u8])->ArtifactRef{ArtifactRef{bytes:raw.len() as u64,digest:Digest32::of_bytes(raw)}}
fn json_string(s:&str)->String{format!("\"{}\"",s.replace('\\',"\\\\").replace('"',"\\\""))}
fn jref(a:ArtifactRef)->String{format!("{{\"bytes\":{},\"sha256\":\"{}\"}}",a.bytes,a.digest)}
fn jtensor(t:&F64TensorRef)->String{format!("{{\"shape\":{:?},\"artifact\":{}}}",t.shape,jref(t.artifact))}
struct Signal(thread::Thread);impl Wake for Signal{fn wake(self:Arc<Self>){self.0.unpark();}fn wake_by_ref(self:&Arc<Self>){self.0.unpark();}}
fn wait<F:Future>(future:F)->F::Output{let w=Waker::from(Arc::new(Signal(thread::current())));let mut context=Context::from_waker(&w);let mut future=pin!(future);
    loop{match future.as_mut().poll(&mut context){Poll::Ready(x)=>return x,Poll::Pending=>thread::park_timeout(Duration::from_millis(20))}}}
struct Fixture{root:PathBuf,cas:PathBuf,r:ResearchRequest,inv:Invocation,config:WorkerRegistration}
impl Fixture{
    fn blob(cas:&Path,raw:&[u8])->ArtifactRef{let a=reference(raw);let p=cas.join(format!("{}.blob",a.digest));if !p.exists(){fs::write(p,raw).expect("fixture body");}a}
    fn tensor(cas:&Path,shape:&[u32],v:f64)->F64TensorRef{let n=shape.iter().map(|x|*x as usize).product::<usize>();let mut raw=Vec::with_capacity(n*8);
        for _ in 0..n{raw.extend_from_slice(&v.to_le_bytes());}F64TensorRef{shape:shape.to_vec(),artifact:Self::blob(cas,&raw)}}
    fn new()->Self{
        let serial=SERIAL.fetch_add(1,Ordering::SeqCst);let base=PathBuf::from(std::env::var("WORKER_TEST_ROOT").expect("owned test root"));
        let root=base.join(format!("case_{serial:03}"));fs::create_dir(&root).expect("create-only test case");
        let cas=root.join("cas");fs::create_dir(&cas).expect("cas");let runs=root.join("runs");fs::create_dir(&runs).expect("runs");
        let parameters=BLOCKS.iter().map(|(name,shape)|ParameterRef{name:name.to_string(),tensor:Self::tensor(&cas,shape,if *name=="initial_gain"{1.0}else{0.0})}).collect();
        let mut leaves=b"hepta.ndu.retained-leaves.v1\0".to_vec();leaves.extend_from_slice(&[2,21,1]);leaves.extend_from_slice(d("saved-leaf-fixture").as_array());
        for path in paths(){leaves.push(path.len() as u8);for(a,s)in path{leaves.extend_from_slice(&[a,s]);}
            for x in [0.5f64,0.75f64,0.4f64,0.3f64]{leaves.extend_from_slice(&x.to_le_bytes());}}
        let r=ResearchRequest{variant:ModelVariant::Learned22,initial_mode:InitialMode::TrainableMixture,batch:2,
            source_manifest:d("actual-inspection-test-source"),environment_manifest:d("inspection-environment"),numerical_profile:d("inspection-profile"),
            prior_qualification:d("inspection-only-not-a-science-qualification"),owner_identity:d("transport-fixture-not-a-real-owner"),
            encoder_model:d("frozen-fixture-encoder-no-call"),encoder_environment:d("fixture-encoder-environment"),
            encoder_return_and_conversion:d("fixture-word-binding"),visible_input_manifest:d("fixture-visible-order"),parameters,
            visible_packets:(0..2).map(|n|std::array::from_fn(|m|Self::blob(&cas,format!("opaque-observed-fixture-{n}-{m}").as_bytes()))).collect(),
            embedding:Self::tensor(&cas,&[2,4,768],0.0),missing:Self::tensor(&cas,&[2,4],0.5),kernel_weight:Self::tensor(&cas,&[15,2],0.0),
            kernel_bias:Self::tensor(&cas,&[2],0.0),qualification_initial_fee:Self::tensor(&cas,&[2],0.01),retained_leaf_diagnostic:Self::blob(&cas,&leaves),
            resources:ResourceLimits{wall_millis:30_000,cpu_millis:10_000,memory_bytes:512<<20,retained_bytes:64<<20}};
        let now=SystemTime::now().duration_since(UNIX_EPOCH).expect("epoch").as_millis() as u64;
        let inv=Invocation{operation_id:id(&format!("fixture.operation.{serial}")),cell_id:id("fixture.cell"),organ_id:id("fixture.organ"),generation:Generation::new(1).expect("generation"),
            tool_id:id("tool.ndu.artifact-inspection"),idempotency_key:id(&format!("fixture.request.{serial}")),host_scope:id("fixture.authorized-host"),
            payload_kind:id("ndu.artifact-inspection.v1"),deadline_ms:now+120_000};
        let python=PathBuf::from(std::env::var("WORKER_PYTHON").expect("actual Python"));
        let sources=PathBuf::from(std::env::var("WORKER_SOURCES").expect("actual source"));
        let entry=sources.join("worker_driver.py");let profile=root.join("PROFILE.json");
        let file_ref=|path:&Path|reference(&fs::read(path).expect("original file"));
        let config=WorkerRegistration{mode:WorkerMode::ArtifactInspection,input_boundary:InputBoundary::ResearchTiavF64,tool_id:inv.tool_id.clone(),host_scope:inv.host_scope.clone(),payload_kind:inv.payload_kind.clone(),
            source_manifest:r.source_manifest,environment_manifest:r.environment_manifest,numerical_profile:r.numerical_profile,prior_qualification:r.prior_qualification,
            retained_leaf_origin:d("saved-leaf-fixture"),python:PinnedFile{path:python.clone(),reference:file_ref(&python)},entry:PinnedFile{path:entry.clone(),reference:file_ref(&entry)},
            profile:PinnedFile{path:profile,reference:reference(b"not-written-yet")},cas_root:cas.clone(),owned_runs:runs};
        let mut value=Self{root,cas,r,inv,config};value.write_profile();value
    }
    fn write_profile(&mut self){
        let p=PathBuf::from(std::env::var("WORKER_SOURCES").expect("source"));
        let files=["artifact_wire.py","worker_sources.py","worker_driver.py","worker_ndu.py","worker_readback.py"].iter()
            .map(|name|format!("{}:{}",json_string(name),jref(reference(&fs::read(p.join(name)).expect("source body"))))).collect::<Vec<_>>().join(",");
        let ids=[("source_manifest",self.r.source_manifest),("environment_manifest",self.r.environment_manifest),("numerical_profile",self.r.numerical_profile),
            ("prior_qualification",self.r.prior_qualification),("owner_identity",self.r.owner_identity),("encoder_model",self.r.encoder_model),
            ("encoder_environment",self.r.encoder_environment),("encoder_return_and_conversion",self.r.encoder_return_and_conversion),("visible_input_manifest",self.r.visible_input_manifest)];
        let ids=ids.iter().map(|(k,v)|format!("\"{k}\":\"{v}\"")).collect::<Vec<_>>().join(",");
        let tensors=[("embedding",&self.r.embedding),("missing",&self.r.missing),("kernel_weight",&self.r.kernel_weight),
            ("kernel_bias",&self.r.kernel_bias),("qualification_initial_fee",&self.r.qualification_initial_fee)]
            .iter().map(|(k,v)|format!("\"{k}\":{}",jtensor(v))).collect::<Vec<_>>().join(",");
        let packets=self.r.visible_packets.iter().map(|row|format!("[{}]",row.iter().map(|a|jref(*a)).collect::<Vec<_>>().join(","))).collect::<Vec<_>>().join(",");
        let text=format!("{{\"schema\":\"ndu.registered-worker-profile.v1\",\"execution_authorized\":true,\"operation\":\"inspect\",\"input_semantics\":\"research-TIAV-frozen-encoder-F64LE\",\"authority\":\"DENY_ALL\",\"target_access\":\"forbidden\",\"initial_mode\":\"trainable_mixture\",\"expected\":{{{ids}}},\"worker_files\":{{{files}}},\"retained_leaf_origin\":\"{}\",\"input_bindings\":{{{tensors},\"visible_packets\":[{packets}],\"retained_leaf_diagnostic\":{}}}}}\n",self.config.retained_leaf_origin,jref(self.r.retained_leaf_diagnostic));
        fs::write(&self.config.profile.path,text.as_bytes()).expect("test-only profile before registration");self.config.profile.reference=reference(text.as_bytes());
    }
    fn prepared(&self)->crate::PreparedFixture{let p=prepare(&self.r,self.inv.clone()).expect("request");Self::blob(&self.cas,p.payload());p}
    fn adapter(&self)->BoundedNumericWorker{BoundedNumericWorker::new(self.config.clone()).expect("registered original worker")}
}
type PreparedFixture=codex_hepta_bounded_numeric_worker_proposal::runtime_envelope::PreparedRequest;

#[test]fn actual_body_decode_is_lossless_and_ordered(){let f=Fixture::new();let raw=f.r.canonical_bytes().unwrap();assert_eq!(decode_request(&raw).unwrap(),f.r);
    let p=f.prepared();assert_eq!(decode_invocation(p.payload(),p.intent()).unwrap().0,f.r);
    let (_,summary)=resolve_request(&Cas::new(f.cas).unwrap(),&f.r).unwrap();assert_eq!(summary.tensor_words,829263+6144+8+30+2+2);assert_eq!(summary.leaf_words,84);}
#[test]fn actual_inspection_worker_returns_bound_native_receipt_and_complete_originals(){let f=Fixture::new();let p=f.prepared();let a=f.adapter();
    let value=wait(a.execute_with_artifacts(p.intent().clone())).unwrap();assert!(value.complete,"{:?}",value.receipt);
    value.receipt.validate_against(p.intent()).unwrap();assert_eq!(value.receipt.execution.status,ExecutionStatusV1::Completed);
    assert_eq!(value.receipt.execution.authority,AuthorityPosture::DENY_ALL);
    let body=fs::read_to_string(value.output.join("science/BODY_RETURN.original.json")).unwrap();
    assert!(body.contains("\"model_calls\":0"));assert!(body.contains("\"scientific_entry_imported\":false"));
    assert!(value.artifacts.contains_key("INPUT_BODIES_RETURN.original.json"));assert!(value.artifacts.contains_key("ARTIFACTS.zip"));}
#[test]fn real_native_execution_trait_uses_same_process_path(){let f=Fixture::new();let p=f.prepared();let a=f.adapter();
    let r=wait(a.execute(p.intent().clone())).unwrap();r.validate_against(p.intent()).unwrap();assert_eq!(r.execution.status,ExecutionStatusV1::Completed);}
#[test]fn same_key_does_not_dispatch_a_second_process(){let f=Fixture::new();let p=f.prepared();let a=f.adapter();
    let first=wait(a.execute_with_artifacts(p.intent().clone())).unwrap();assert!(first.complete);
    assert!(matches!(wait(a.execute_with_artifacts(p.intent().clone())),Err(RuntimeExecutionError::Indeterminate)));
    assert_eq!(fs::read_dir(&f.config.owned_runs).unwrap().count(),1);}
#[test]fn one_changed_original_body_rejects_before_spawn(){let f=Fixture::new();let p=f.prepared();let a=f.adapter();
    let artifact=f.r.parameters[0].tensor.artifact;let path=f.cas.join(format!("{}.blob",artifact.digest));let mut raw=fs::read(&path).unwrap();raw[0]^=1;fs::write(path,raw).unwrap();
    assert!(wait(a.execute_with_artifacts(p.intent().clone())).is_err());assert_eq!(fs::read_dir(&f.config.owned_runs).unwrap().count(),0);}
#[test]fn correctly_hashed_nonfinite_words_are_rejected(){let mut f=Fixture::new();f.r.parameters[0].tensor=Fixture::tensor(&f.cas,&[4,4,768],f64::NAN);
    let p=f.prepared();assert!(wait(f.adapter().execute_with_artifacts(p.intent().clone())).is_err());}
#[test]fn profile_route_and_outer_host_cannot_be_substituted(){let f=Fixture::new();let p=f.prepared();let mut other=p.intent().clone();other.host_scope=id("other-host");
    assert!(decode_invocation(p.payload(),&other).is_err());let mut r=f.r.clone();r.numerical_profile=d("other-profile");
    let p=prepare(&r,f.inv.clone()).unwrap();Fixture::blob(&f.cas,p.payload());assert!(wait(f.adapter().execute_with_artifacts(p.intent().clone())).is_err());}
#[test]fn trailing_wire_and_impossible_length_do_not_allocate(){let f=Fixture::new();let mut raw=f.r.canonical_bytes().unwrap();raw.push(0);assert!(decode_request(&raw).is_err());
    assert!(decode_request(&vec![0;65537]).is_err());let p=f.prepared();let mut raw=p.payload().to_vec();raw.truncate(raw.len()-3);assert!(decode_invocation(&raw,p.intent()).is_err());}
#[test]fn leaf_domain_and_path_order_are_checked_from_original_words(){let f=Fixture::new();let p=f.cas.join(format!("{}.blob",f.r.retained_leaf_diagnostic.digest));let mut raw=fs::read(p).unwrap();
    let first=codex_hepta_bounded_numeric_worker_proposal::artifacts::LEAF_TAG.len()+3+32+1;raw[first..first+8].copy_from_slice(&1.5f64.to_le_bytes());
    assert!(codex_hepta_bounded_numeric_worker_proposal::artifacts::leaves(&raw,2).is_err());}
#[test]fn symlink_body_is_not_an_immutable_cas_original(){let f=Fixture::new();let p=f.prepared();let a=f.adapter();
    let path=f.cas.join(format!("{}.blob",f.r.parameters[0].tensor.artifact.digest));let moved=f.root.join("moved.raw");fs::rename(&path,&moved).unwrap();symlink(&moved,&path).unwrap();
    assert!(wait(a.execute_with_artifacts(p.intent().clone())).is_err());}
#[test]fn complete_output_catalog_rejects_unlisted_or_changed_files(){let f=Fixture::new();let p=f.prepared();let a=f.adapter();let r=wait(a.execute_with_artifacts(p.intent().clone())).unwrap();assert!(r.complete);
    let science=r.output.join("science");fs::write(science.join("UNLISTED.txt"),b"not committed").unwrap();
    assert!(read_catalog(&science,WorkerMode::ArtifactInspection,p.intent(),p.request_digest(),f.r.resources.retained_bytes).is_err());}
#[test]fn registered_profile_error_is_a_real_failed_process_not_completed_receipt(){let mut f=Fixture::new();let raw=fs::read(&f.config.profile.path).unwrap();
    let raw=String::from_utf8(raw).unwrap().replace("\"execution_authorized\":true","\"execution_authorized\":false");
    fs::write(&f.config.profile.path,raw.as_bytes()).unwrap();f.config.profile.reference=reference(raw.as_bytes());
    let p=f.prepared();let r=wait(f.adapter().execute_with_artifacts(p.intent().clone())).unwrap();assert!(!r.complete);
    assert_eq!(r.receipt.execution.status,ExecutionStatusV1::Failed);assert!(r.output.join("science/FINAL_FAILURE.json").exists());}

// Explicit faulty process fixtures exercise transport failures only. They are
// not substitutes for the registered scientific implementation or its tests.
#[test]fn bounded_process_timeout_retains_failed_original_operation(){let mut f=Fixture::new();
    let path=f.root.join("fault_timeout.py");let raw=b"import time\nprint('original-before-wait',flush=True)\ntime.sleep(30)\n";
    fs::write(&path,raw).unwrap();f.config.entry=PinnedFile{path,reference:reference(raw)};
    f.r.resources.wall_millis=1000;f.r.resources.cpu_millis=1000;
    let p=f.prepared();let a=f.adapter();let r=wait(a.execute_with_artifacts(p.intent().clone())).unwrap();
    assert!(!r.complete);assert_eq!(r.receipt.execution.status,ExecutionStatusV1::Failed);
    assert!(fs::read_to_string(r.output.join("stdout.original")).unwrap().contains("original-before-wait"));
    assert!(fs::read_to_string(r.output.join("PROCESS.original.txt")).unwrap().contains("timed_out=true"));
    assert!(matches!(wait(a.execute_with_artifacts(p.intent().clone())),Err(RuntimeExecutionError::Indeterminate)));}
#[test]fn returned_over_cap_stream_prefix_is_preserved_before_rejection(){let mut f=Fixture::new();
    let path=f.root.join("fault_stream.py");let raw=b"import os,time\nfor _ in range(32): os.write(1,b'x'*65536)\ntime.sleep(5)\n";
    fs::write(&path,raw).unwrap();f.config.entry=PinnedFile{path,reference:reference(raw)};
    let p=f.prepared();let a=f.adapter();assert!(wait(a.execute_with_artifacts(p.intent().clone())).is_err());
    let run=fs::read_dir(&f.config.owned_runs).unwrap().next().unwrap().unwrap().path();let len=fs::metadata(run.join("stdout.original")).unwrap().len();
    assert!(len>1<<20&&len<=(1<<20)+65536);assert!(run.join("ADAPTER_FAILURE.json").exists());}
#[test]fn native_zero_exit_without_result_artifacts_is_not_success(){let mut f=Fixture::new();
    let path=f.root.join("fault_no_result.py");let raw=b"print('zero-exit-without-scientific-product')\n";
    fs::write(&path,raw).unwrap();f.config.entry=PinnedFile{path,reference:reference(raw)};
    let p=f.prepared();let r=wait(f.adapter().execute_with_artifacts(p.intent().clone())).unwrap();
    assert!(!r.complete);assert_eq!(r.receipt.tool_outcome.exit_code,Some(0));assert_eq!(r.receipt.execution.status,ExecutionStatusV1::Failed);}

#[test]fn mp1_order_and_main_q24_are_rejected_before_registration(){let f=Fixture::new();
    for input_boundary in [InputBoundary::UnsupportedMp1Taiv,InputBoundary::UnsupportedMainQ24]{
        let mut c=f.config.clone();c.input_boundary=input_boundary;
        assert!(matches!(BoundedNumericWorker::new(c),Err(RuntimeExecutionError::Rejected)));
    }assert_eq!(fs::read_dir(&f.config.owned_runs).unwrap().count(),0);}

#[test]fn actual_packing_domains_preserve_forced_emit_and_reject_mismatches(){
    let base=PathBuf::from(std::env::var("WORKER_TEST_ROOT").unwrap());
    let source=PathBuf::from(std::env::var("WORKER_SOURCES").unwrap());
    let result=std::process::Command::new(std::env::var("WORKER_PYTHON").unwrap())
        .args(["-I","-B"]).arg(source.parent().unwrap().join("pure/qualify_array_domains.py"))
        .arg("--output").arg(base.join("packing_domains"))
        .output().expect("fixed stdlib packing helper process");
    fs::write(base.join("packing_domains.stdout.original"),&result.stdout).unwrap();
    fs::write(base.join("packing_domains.stderr.original"),&result.stderr).unwrap();
    assert!(result.status.success(),"{}",String::from_utf8_lossy(&result.stderr));
    assert!(String::from_utf8_lossy(&result.stdout).contains("packing_domain_cases=7 passed=7 returned=2 rejected=5 candidate_imports=0"));
    assert!(base.join("packing_domains/RESULT.json").is_file());
}

// One independent normal-host propagation test. It uses the real adapter and
// unchanged inspect entry, never the numerical model or native backend. The
// parent ID is inherited from the normal host, never supplied as a fixture ID.
#[test]fn normal_runtime_identity_crosses_registered_worker_env_clear(){
    let parent=std::env::var("HEPTA_RUNTIME_JOB_ID").expect("actual normal host environment");
    assert!(!parent.is_empty());
    let f=Fixture::new();let p=f.prepared();let a=f.adapter();
    let r=wait(a.execute_with_artifacts(p.intent().clone())).unwrap();
    assert!(r.complete);r.receipt.validate_against(p.intent()).unwrap();
    let observation=fs::read_to_string(r.output.join("science/RUNTIME_PARENT.original.json")).unwrap();
    assert!(observation.contains(&format!("\"job_id\":{}",json_string(&parent))));
    assert!(observation.contains("\"source\":\"actual registered worker environment\""));
    assert!(r.artifacts.contains_key("RUNTIME_PARENT.original.json"));
    let body=fs::read_to_string(r.output.join("science/BODY_RETURN.original.json")).unwrap();
    assert!(body.contains("\"model_calls\":0"));
    assert!(body.contains("\"native_calls\":0"));
    assert!(body.contains("\"scientific_entry_imported\":false"));
    let out=PathBuf::from(std::env::var("WORKER_TEST_ROOT").unwrap());
    fs::write(out.join("NORMAL_PARENT_ID_RUST.original.txt"),parent.as_bytes()).unwrap();
    fs::write(out.join("NORMAL_PARENT_ID_CHILD.original.json"),observation.as_bytes()).unwrap();
    fs::write(out.join("NORMAL_PARENT_ID_RETURN_ROOT.original.txt"),r.output.as_os_str().as_encoded_bytes()).unwrap();
}
