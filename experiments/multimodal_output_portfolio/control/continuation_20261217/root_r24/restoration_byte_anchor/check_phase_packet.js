function checkR1PhasePacket(x,I){
"use strict";
let checks=0;const names=[];const need=(v,m)=>{checks++;if(!v)throw Error(m);names.push(m);};
const sort=v=>Array.isArray(v)?v.map(sort):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v;
const canon=v=>JSON.stringify(sort(v))+"\n",same=(a,b)=>canon(a)===canon(b);
const fn=(s,n)=>{const a=s.indexOf("def "+n+"(");if(a<0)throw Error(n);const b=s.indexOf("\ndef ",a+1);return s.slice(a,b<0?s.length:b+1);};
const fixed={outer:"f9d86f78d5f070648dabe18edc6e0cae009050ad",builder:"decddbffd16e57ba86706fc699dcd9373f67830c",
baselineOuter:"7cf57b6edf9b95e370b004f15479d835e2bcedc1",baseLibrary:"325747ee4d317d7b2fd40ad59a2bbff11bb65027",
caller:"f22c7825bd2e4e6753271b16e225f2340cc3f984",core:"9a480465de6b758b134d53975068468d779428ab",
registration:"79571976de49bb5d90b82ecb5d411a772a52e9ca",baselineRequest:"a55c69975db7ded262e44f5108c9a9bf193926ea",
actualBaselineReceipt:"f6369df72af75df37b546231dcde1adfcc1a4321",firstScience:"f77056bc4dc2d3ace359ac6a3b8ebb0e53816305",
firstConfig:"87f0b158cd82eb93cf44e0c1c87a36b7a9ec0a8a",firstRequest:"555b4693008ea88c93635a268f5958cb346cc01e",
firstManifest:"a81a35633dacf8696044331c14a66bad3a71ce92"};
need(same(Object.keys(x).sort(),Object.keys(fixed).sort()),"complete finite input map");
const pins={};for(const[k,id]of Object.entries(fixed)){pins[k]=I.pinText(x[k]);need(pins[k].git_blob===id,"whole original "+k);}
const b=eval("("+x.builder+")"),packet=b(x.firstScience,x.baselineRequest,x.outer,I);
need(packet.config_text===x.firstConfig,"complete first cfg reconstructed");
need(packet.request_text===x.firstRequest,"complete first H request reconstructed");
need(packet.declaration_text===x.firstManifest,"complete private manifest reconstructed");
const r=JSON.parse(x.firstScience),cfg=JSON.parse(x.firstConfig),h=JSON.parse(x.firstRequest),mf=JSON.parse(x.firstManifest);
const oldH=JSON.parse(x.baselineRequest),oldCfg=JSON.parse(oldH.stdin),reg=JSON.parse(x.registration),actual=JSON.parse(x.actualBaselineReceipt);
need(actual.passed===true&&actual.logical_eligible===true&&actual.native_job==="1a29e311adc-d253-b064","real complete qualified baseline00 receipt");
need(actual.cohort_gzip.git_blob==="29b62005596a1adc57133e9f62109748e48f00bd"&&
r.baseline.bytes===actual.cohort_gzip.bytes&&r.baseline.sha256===actual.cohort_gzip.sha256&&
r.baseline.actual_receipt_sha256===pins.actualBaselineReceipt.sha256,"whole actual accepted cohort and its own receipt");
need(actual.current.sha256===r.current_sha256&&r.current_sha256===reg.common_checkpoint_sha256&&same(r.beta,["0","1"]),"same actual theta and zero gate");
need(actual.request.git_blob===pins.baselineRequest.git_blob&&actual.artifact_count===7,"original baseline complete-output provenance");
need(r.phase==="step_train"&&r.allocation_family==="adaptive_vertex"&&r.arm==="mean"&&r.step===0&&same(r.scale,["1","1"])&&r.prior_steps.length===0&&r.pool_origin===null,"only first fixed attempt");
need(cfg.registration.content===x.registration&&cfg.caller.content===x.caller&&cfg.files.find(z=>z.name==="r1_core.py").content===x.core,"no science or registration change");
for(const z of cfg.files){
if("content"in z){const p=I.pinText(z.content);need(z.bytes===p.bytes&&z.sha256===p.sha256,"complete inline "+z.name);}
else need(["THETA0.f32","CURRENT.f32","BANK_ORIGINALS.tar.gz","R1_BASELINE.json.gz"].includes(z.name),"only authenticated original point file "+z.name);
}
for(const z of oldCfg.files.filter(z=>z.name!=="R1_REQUEST.json"))need(same(z,cfg.files.find(t=>t.name===z.name)),"unchanged original source/data row "+z.name);
need(cfg.files.length===16&&mf.files.length===16&&new Set(cfg.files.map(z=>z.name)).size===16,"sixteen unique private inputs");
need(cfg.files.reduce((a,z)=>a+z.bytes,0)===8122763&&mf.total_bytes===8122763&&packet.input_bytes===8122763,"complete first-step private bytes");
need(8122763<=8388608&&cfg.files.every(z=>z.bytes>0&&z.bytes<=4194304),"original private count/file/total caps");
need(cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r1-train-v1-0-0-0-0"&&cfg.owning_task==="ndu-r1-train-v1-0-0-0-0","one deterministic new slot root");
need(cfg.files.find(z=>z.name==="R1_BASELINE.json.gz").source_path==="/home/qian-qi/HeptaRuntimeTasks/ndu-r1-byte-anchor-baseline-v1-00/work/R1_COHORT.json.gz","baseline00 actual native original path");
need(cfg.files.find(z=>z.name==="CURRENT.f32").source_path==="/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/CURRENT.f32","same unmodified common checkpoint original");
for(const[k,v]of Object.entries(oldH))if(!["args","stdin","idempotency_key"].includes(k))need(same(h[k],v),"unchanged actual H field "+k);
need(h.args.length===5&&same(h.args.slice(0,3),["-I","-B","-c"])&&h.args[3]===x.outer&&h.args[4]===pins.firstConfig.sha256&&h.stdin===x.firstConfig,"exact whole source and isolated entry");
need(h.idempotency_key==="ndu-r1-phase-v1-"+pins.firstConfig.sha256.slice(0,24),"one fixed caller request key");
need(same(cfg.outer_requested,oldCfg.outer_requested)&&h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15,"unchanged outer resource caps");
for(const key of ["bootstrap","python","runtime","backend_receipt","affinity_cpu"])need(same(cfg[key],oldCfg[key]),"unchanged actual "+key);
need(cfg.outer_source.git_blob===pins.outer.git_blob&&cfg.registration.sha256===r.registration_sha256,"complete outer and original registration bindings");
need(cfg.declaration.content===x.firstManifest&&cfg.declaration.sha256===pins.firstManifest.sha256,"exact private declaration");
for(let j=0;j<16;j++){const f=cfg.files[j];need(same(mf.files[j],{name:f.name,path:cfg.root+"/inputs/"+f.name,bytes:f.bytes,sha256:f.sha256}),"actual declared private file "+j);}
for(const n of ["qfrac","finite_words","qpair","summarized","exact_seven_laws"])need(fn(x.outer,n).trimEnd()===fn(x.baselineOuter,n).trimEnd(),"unchanged qualified math helper "+n);
need(x.outer.includes('exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())')&&
x.outer.includes('_BASE_PREPARE=prepare')&&x.outer.includes('ctx=_BASE_PREPARE(c,raw,source,report)'),"whole accepted capture/prepare library retained");
for(const n of ["capture","postimages","resource_receipt","tool_state","output_row"])need(!x.outer.includes("def "+n+"(")&&x.baseLibrary.includes("def "+n+"("),"inherited actual resource/identity helper "+n);
const oldRun=fn(x.baselineOuter,"run_once").replaceAll('"R1_CHILD"','"R1_PHASE_CHILD"').replace('"R1_BASELINE_COMPLETE"','"R1_PHASE_COMPLETE"');
need(fn(x.outer,"run_once").trimEnd()===oldRun.trimEnd(),"only phase spool/status names differ in bounded launch");
need(x.outer.includes('module.validate_request(r)')&&x.outer.includes('exec(compile(caller,module.__file__,"exec"),module.__dict__)'),"original complete caller request validator reused");
need(x.outer.includes('engine.recursive(cohort,law,arm,outer_check,counter)')&&x.outer.includes('name="actual_ndu_assessment.py"'),"original exact NDU engine re-used without model calls");
need(x.outer.includes('squared<=(1<<292)')&&x.outer.includes('qpair(_F(squared,1<<298))')&&x.outer.includes('3308492'),"whole original F32 sphere units and original1/64 radius");
need(x.outer.includes('improvement>_F(1,1<<32)')&&x.outer.includes('accepted=after["eligible"] and strict and (candidate!=current or beta!=r["beta"])'),"original strict actual-eligibility acceptance");
need(x.outer.includes('next_sha=sha(candidate if accepted else current);next_beta=beta if accepted else r["beta"]')&&
x.outer.includes('if row["status"]=="ACCEPT":'),"non-ACCEPT retains original accepted point and its cohort");
need(x.outer.includes('"work/R1_CANDIDATE.f32","work/R1_COHORT.json.gz"')&&x.outer.includes('with_cohort=final["status"]!="PROJECTED_F32_BALL_REJECT"'),"complete candidate kept even when no assessed cohort");
need(x.outer.includes('"actual_changed_byte_count_not_computed_here":True')&&x.outer.includes("positive_beta_integer_noop_head_calls"),"integer no-ops and literal reuse not promoted to media gains");
need(same(reg.limits.CPU,[45,46])&&same(reg.limits.AS,[1073741824,1073741824])&&reg.output_caps.total_bytes===7340032,"unchanged scientific limits");
need(8*(1+3+3+6+18)+96===344&&8*(1+3+3+6)+96===200&&8*(1+3+3+2+18)===216,"all positive, zero and proxy method budgets");
need(2+2*3*2*4+2*3*2*4===reg.scientific_budget.all_phases_maximum&&reg.scientific_budget.all_phases_maximum===98,"same finite registered phase ceiling");
// The following are explicitly synthetic transport-only chain cases. No source receipt or checkpoint is claimed actual.
const synth=JSON.parse(x.firstScience),row={family:r.allocation_family,arm:r.arm,scale:r.scale,step:0,
input_checkpoint_sha256:r.current_sha256,input_beta:r.beta,next_checkpoint_sha256:r.current_sha256,next_beta:r.beta,
actual_receipt_sha256:"1".repeat(64),report_sha256:"2".repeat(64),status:"HOLD",evidence_kind:"science_report",slot_closed:true};
synth.step=1;synth.prior_steps=[row];
let p=b(canon(synth),x.baselineRequest,x.outer,I);
need(p.point_source_paths.current===packet.point_source_paths.current&&p.point_source_paths.accepted_baseline===packet.point_source_paths.accepted_baseline,"synthetic HOLD retains both prior source paths");
row.status="ACCEPT";row.next_checkpoint_sha256="3".repeat(64);row.next_beta=["1","64"];synth.current_sha256=row.next_checkpoint_sha256;synth.beta=row.next_beta;
p=b(canon(synth),x.baselineRequest,x.outer,I);
need(p.point_source_paths.current===cfg.root+"/work/R1_CANDIDATE.f32"&&p.point_source_paths.accepted_baseline===cfg.root+"/work/R1_COHORT.json.gz","synthetic ACCEPT advances both source paths together");
const pool={...JSON.parse(x.firstScience),phase:"pool_train",allocation_family:"simultaneous_dyadic16",arm:null,step:null,baseline:null,beta:["1","64"],
current_sha256:"3".repeat(64),pool_origin:{family:r.allocation_family,arm:r.arm,scale:r.scale,step:0,candidate_checkpoint_sha256:"3".repeat(64),
candidate_beta:["1","64"],actual_receipt_sha256:"1".repeat(64),report_sha256:"2".repeat(64),actual_candidate_complete:true}};
p=b(canon(pool),x.baselineRequest,x.outer,I);
need(p.input_count===15&&p.point_source_paths.current===cfg.root+"/work/R1_CANDIDATE.f32"&&p.point_source_paths.accepted_baseline===null,"synthetic counterfamily retains complete candidate and has no accepted-baseline input");
const rejects=[];
const reject=(label,v)=>{let bad=false;try{b(canon(v),x.baselineRequest,x.outer,I);}catch{bad=true;}need(bad,"rejected synthetic "+label);rejects.push(label);};
reject("UNKNOWN",{...synth,prior_steps:[{...row,status:"UNKNOWN"}]});
reject("HOLD changes theta",{...synth,prior_steps:[{...row,status:"HOLD"}]});
reject("wrong accepted gate",{...synth,prior_steps:[{...row,next_beta:["1","8"]}]});
reject("missing prior slot",{...synth,prior_steps:[]});
reject("same-family pool",{...pool,allocation_family:r.allocation_family});
reject("incomplete candidate pool",{...pool,pool_origin:{...pool.pool_origin,actual_candidate_complete:false}});
reject("noncanonical registration",{...r,registration_sha256:"0".repeat(64)});
reject("changed task semantics",{...r,task_kind:"first_generation"});
return{schema:"hepta.r1.phase-package-source-checks.v1",passed:true,checks,names,inputs:pins,
first_actual_input_binding:{baseline_job:actual.native_job,cohort:actual.cohort_gzip,receipt:pins.actualBaselineReceipt,
root:cfg.root,science_request:pins.firstScience,request:pins.firstRequest,input_count:16,input_bytes:8122763},
synthetic_chain_cases:3,synthetic_rejections:rejects,synthetic_cases_are_not_actual_receipts:true,
science_registration_changed:false,native_execution:0,Python_execution:0,model_calls:0,H_calls:0,refs_changed:0,
new_phase_actual_completion_claimed:false,scope:"Whole finite source/packet reconstruction and accepted-baseline input binding; new step's actual success and independent mathematics remain pending."};
}