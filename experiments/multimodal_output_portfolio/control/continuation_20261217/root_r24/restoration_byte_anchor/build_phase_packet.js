function buildR1PhasePacket(scienceRequestText,acceptedBaselineRequestText,phaseOuterText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const canonical=v=>JSON.stringify(sorted(v))+"\n",same=(a,b)=>canonical(a)===canonical(b);
const inline=content=>{const p=I.pinText(content);return{bytes:p.bytes,sha256:p.sha256,content};};
const keys=(v,names)=>v&&typeof v==="object"&&!Array.isArray(v)&&same(Object.keys(v).sort(),names.slice().sort());
const hex=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x);
need(I.pinText(acceptedBaselineRequestText).git_blob==="a55c69975db7ded262e44f5108c9a9bf193926ea","whole actually executed baseline00 carrier donor");
need(I.pinText(phaseOuterText).git_blob==="f9d86f78d5f070648dabe18edc6e0cae009050ad","whole frozen phase outer");
const old=JSON.parse(acceptedBaselineRequestText),base=JSON.parse(old.stdin),reg=JSON.parse(base.registration.content);
need(I.pinText(base.registration.content).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca"&&
I.pinText(base.caller.content).git_blob==="f22c7825bd2e4e6753271b16e225f2340cc3f984"&&
I.pinText(base.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a","same scientific registration/caller/resource bootstrap");
const F=reg.allocation_families,A=["mean","implicit_cubic_q8over9"],P=reg.price_grid,G=reg.gate_grid;
const r=JSON.parse(scienceRequestText),phase=r.phase,fi=F.indexOf(r.allocation_family),pi=P.findIndex(x=>same(x,r.scale));
need(canonical(r)===scienceRequestText&&I.pinText(scienceRequestText).bytes<=4096,"complete canonical bounded scientific request");
need(keys(r,["schema","family_id","phase","allocation_family","task_kind","split","runtime","price_grid","scale","arm","step","current_sha256","beta","baseline","prior_steps","pool_origin","registration_sha256"])&&
r.schema==="hepta.r1.science-request.v1"&&r.family_id===reg.family_id&&r.task_kind===reg.task_kind&&r.split==="train"&&
same(r.runtime,reg.runtime)&&same(r.price_grid,P)&&fi>=0&&pi>=0&&G.some(x=>same(x,r.beta))&&hex(r.current_sha256)&&
r.registration_sha256===I.pinText(base.registration.content).sha256&&Array.isArray(r.prior_steps),"exact frozen finite scientific request");
const taskroot="/home/qian-qi/HeptaRuntimeTasks",original=taskroot+"/ndu-j1-local-input-recovery-v1";
const pointroot=(family,scale,arm,step)=>taskroot+"/ndu-r1-train-v1-"+F.indexOf(family)+"-"+P.findIndex(x=>same(x,scale))+"-"+A.indexOf(arm)+"-"+step;
let arm,step,currentPath=original+"/CURRENT.f32",baselinePath=taskroot+"/ndu-r1-byte-anchor-baseline-v1-"+String(fi).padStart(2,"0")+"/work/R1_COHORT.json.gz";
if(phase==="step_train"){
arm=r.arm;step=r.step;
need(A.includes(arm)&&Number.isInteger(step)&&step>=0&&step<4&&r.prior_steps.length===step&&r.pool_origin===null,"one of four exact same-arm slots");
let checkpoint=reg.common_checkpoint_sha256,beta=G[0];
for(let j=0;j<step;j++){
const row=r.prior_steps[j];
need(keys(row,["family","arm","scale","step","input_checkpoint_sha256","input_beta","next_checkpoint_sha256","next_beta","actual_receipt_sha256","report_sha256","status","evidence_kind","slot_closed"])&&
row.family===r.allocation_family&&row.arm===arm&&same(row.scale,r.scale)&&row.step===j&&row.slot_closed===true&&
row.input_checkpoint_sha256===checkpoint&&same(row.input_beta,beta)&&hex(row.next_checkpoint_sha256)&&
hex(row.actual_receipt_sha256)&&hex(row.report_sha256)&&G.some(x=>same(x,row.next_beta))&&
["ACCEPT","HOLD","PROJECTED_F32_BALL_REJECT","CLOSED_NATIVE_FAILURE"].includes(row.status),"complete actual chronological prefix; UNKNOWN is not closed");
if(row.status==="ACCEPT"){
need(same(row.next_beta,G[j+1])&&row.evidence_kind==="science_report","accepted registered gate");
const source=pointroot(row.family,row.scale,row.arm,row.step);
currentPath=source+"/work/R1_CANDIDATE.f32";baselinePath=source+"/work/R1_COHORT.json.gz";
}else need(row.next_checkpoint_sha256===checkpoint&&same(row.next_beta,beta)&&
row.evidence_kind===(row.status==="CLOSED_NATIVE_FAILURE"?"ROOT_terminal_failure":"science_report"),"non-ACCEPT retains old theta, beta and accepted cohort");
checkpoint=row.next_checkpoint_sha256;beta=row.next_beta;
}
need(r.current_sha256===checkpoint&&same(r.beta,beta)&&keys(r.baseline,["bytes","sha256","actual_receipt_sha256"])&&
Number.isInteger(r.baseline.bytes)&&r.baseline.bytes>0&&r.baseline.bytes<=262144&&hex(r.baseline.sha256)&&hex(r.baseline.actual_receipt_sha256),"same actual accepted theta/beta/cohort point");
}else{
need(phase==="pool_train"&&r.arm===null&&r.step===null&&r.baseline===null&&r.prior_steps.length===0,"one counterfamily slot without hidden training");
const o=r.pool_origin;
need(keys(o,["family","arm","scale","step","candidate_checkpoint_sha256","candidate_beta","actual_receipt_sha256","report_sha256","actual_candidate_complete"])&&
F.includes(o.family)&&o.family!==r.allocation_family&&A.includes(o.arm)&&same(o.scale,r.scale)&&Number.isInteger(o.step)&&o.step>=0&&o.step<4&&
o.actual_candidate_complete===true&&o.candidate_checkpoint_sha256===r.current_sha256&&same(o.candidate_beta,r.beta)&&same(r.beta,G[o.step+1])&&
hex(o.actual_receipt_sha256)&&hex(o.report_sha256),"whole actual returned candidate from the opposite family");
arm=o.arm;step=o.step;currentPath=pointroot(o.family,o.scale,o.arm,o.step)+"/work/R1_CANDIDATE.f32";
}
const root=taskroot+(phase==="step_train"?"/ndu-r1-train-v1-":"/ndu-r1-pool-v1-")+fi+"-"+pi+"-"+A.indexOf(arm)+"-"+step;
const owning_task=root.slice(root.lastIndexOf("/")+1);
const files=base.files.filter(x=>x.name!=="R1_REQUEST.json").map(x=>({...x}));
const current=files.find(x=>x.name==="CURRENT.f32");need(current&&current.bytes===3308492,"original whole shared checkpoint");
current.sha256=r.current_sha256;current.source_path=currentPath;
files.push({name:"R1_REQUEST.json",...inline(scienceRequestText)});
if(phase==="step_train")files.push({name:"R1_BASELINE.json.gz",bytes:r.baseline.bytes,sha256:r.baseline.sha256,source_path:baselinePath});
const total=files.reduce((n,x)=>n+x.bytes,0);
need(files.length===(phase==="step_train"?16:15)&&new Set(files.map(x=>x.name)).size===files.length&&
total<=8388608&&files.every(x=>Number.isInteger(x.bytes)&&x.bytes>0&&x.bytes<=4194304),"unchanged input count/file/aggregate caps");
for(const x of files)if("content"in x)need(x.bytes===I.pinText(x.content).bytes&&x.sha256===I.pinText(x.content).sha256,"whole inline scientific source or registration");
const declaration={schema:"hepta-private-input-manifest-v1",owning_task,is_private:true,license_name:"Proprietary",total_bytes:total,
files:files.map(x=>({name:x.name,path:root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
const cfg={schema:"hepta.R1.rog-phase-envelope.v1",root,phase,allocation_family:r.allocation_family,owning_task,
run_nonce:I.sha256(I.utf8("R1|"+phase+"|"+root+"|"+I.pinText(scienceRequestText).sha256)).slice(0,32),
outer_source:I.pinText(phaseOuterText),outer_requested:base.outer_requested,affinity_cpu:base.affinity_cpu,
python:base.python,runtime:base.runtime,backend_receipt:base.backend_receipt,files,caller:base.caller,bootstrap:base.bootstrap,
registration:base.registration,declaration:inline(canonical(declaration))};
const config_text=canonical(cfg),config_pin=I.pinText(config_text);
need(config_pin.bytes<=524288,"same bounded whole outer stdin");
const h={...old,args:["-I","-B","-c",phaseOuterText,config_pin.sha256],stdin:config_text,
idempotency_key:"ndu-r1-phase-v1-"+config_pin.sha256.slice(0,24)};
need(h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15&&
same(cfg.outer_requested,base.outer_requested),"all accepted local caps unchanged");
const request_text=canonical(h);
return{phase,family:r.allocation_family,scale:r.scale,arm,step,root,input_count:files.length,input_bytes:total,
config_text,config_pin,request_text,request_pin:I.pinText(request_text),declaration_text:canonical(declaration),
science_request_pin:I.pinText(scienceRequestText),registration_pin:I.pinText(base.registration.content),
point_source_paths:{current:currentPath,accepted_baseline:phase==="step_train"?baselinePath:null},
receipt_authentication:"ROOT must authenticate complete real receipts before using this structural builder; no receipt body is invented or authenticated here.",
native_execution_performed:false,slot_completion_claimed:false};
}