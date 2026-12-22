function buildR2PhasePacket(scienceRequestText,baselineDonorText,outerText,callerText,coreText,registrationText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const canonical=v=>JSON.stringify(sorted(v))+"\n",same=(a,b)=>canonical(a)===canonical(b);
const inline=content=>{const p=I.pinText(content);return{bytes:p.bytes,sha256:p.sha256,content};};
const keys=(v,n)=>v&&typeof v==="object"&&!Array.isArray(v)&&same(Object.keys(v).sort(),n.slice().sort());
const hex=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x);
for(const [body,sha] of [[baselineDonorText,"a55c69975db7ded262e44f5108c9a9bf193926ea"],
[outerText,"33c5eecace8403a02e7833c093b70a10f8895e25"],[callerText,"ce7992290f53bfea2b3d0e01306784b68de2a9ed"],
[coreText,"abb487def11865ce85d0bab604ab6531e1163ffd"],[registrationText,"1365d762e94c2320556405cad1b18b24b7ad926f"]])
need(I.pinText(body).git_blob===sha,"whole pinned accepted donor and independent R2 sources");
const old=JSON.parse(baselineDonorText),base=JSON.parse(old.stdin),reg=JSON.parse(registrationText);
need(I.pinText(base.caller.content).git_blob==="f22c7825bd2e4e6753271b16e225f2340cc3f984"&&
I.pinText(base.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a"&&
I.pinText(base.registration.content).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca",
"whole original scientific registration is a donor only and is never modified");
need(canonical(reg)===registrationText&&same(reg.sources.caller,I.pinText(callerText))&&
same(reg.sources.extra["r1_core.py"],I.pinText(coreText)),"complete fixed R2 source registration");
const F=reg.allocation_families,A=reg.arms,P=reg.price_grid,r=JSON.parse(scienceRequestText);
need(canonical(r)===scienceRequestText&&I.pinText(scienceRequestText).bytes<=4096&&
keys(r,["schema","family_id","phase","allocation_family","task_kind","split","runtime","price_grid",
"scale","arm","probe_id","current_sha256","beta","baseline","pool_origin","registration_sha256"])&&
r.schema==="hepta.r2.science-request.v1"&&r.family_id===reg.family_id&&r.task_kind===reg.task_kind&&r.split==="train"&&
same(r.runtime,reg.runtime)&&same(r.price_grid,P)&&F.includes(r.allocation_family)&&
hex(r.current_sha256)&&r.registration_sha256===I.pinText(registrationText).sha256&&
Number.isInteger(r.probe_id)&&r.probe_id>=0&&r.probe_id<12,"whole finite R2 request");
const i=r.probe_id,family=F[Math.floor(i/6)],price=P[Math.floor(i/2)%3],arm=A[i%2];
need(same(r.scale,price)&&["probe_train","pool_train"].includes(r.phase),"fixed two-family three-price two-arm mapping");
const task="/home/qian-qi/HeptaRuntimeTasks",origin=task+"/ndu-j1-local-input-recovery-v1";
const point=(phase,j)=>task+(phase==="probe_train"?"/ndu-r2-probe-v1-":"/ndu-r2-pool-v1-")+String(j).padStart(2,"0");
let currentPath,baselinePath=null;
if(r.phase==="probe_train"){
need(r.allocation_family===family&&r.arm===arm&&r.current_sha256===reg.common_checkpoint_sha256&&
same(r.beta,reg.initial_beta)&&same(r.baseline,reg.source_initializers[family])&&r.pool_origin===null,
"every independent probe starts at the same whole actual family initializer");
currentPath=origin+"/CURRENT.f32";
baselinePath=task+"/ndu-r1-byte-anchor-baseline-v1-"+String(F.indexOf(family)).padStart(2,"0")+"/work/R1_COHORT.json.gz";
}else{
const p=r.pool_origin;
need(r.allocation_family!==family&&r.arm===null&&r.baseline===null&&same(r.beta,reg.probe_beta)&&
keys(p,["probe_id","family","arm","scale","candidate_checkpoint_sha256","candidate_beta",
"actual_receipt_sha256","report_sha256","actual_candidate_complete"])&&
p.probe_id===i&&p.family===family&&p.arm===arm&&same(p.scale,price)&&p.actual_candidate_complete===true&&
p.candidate_checkpoint_sha256===r.current_sha256&&same(p.candidate_beta,r.beta)&&
hex(p.actual_receipt_sha256)&&hex(p.report_sha256),"one complete actual original candidate under the opposite family");
currentPath=point("probe_train",i)+"/work/R2_CANDIDATE.f32";
}
const root=point(r.phase,i),owning_task=root.slice(root.lastIndexOf("/")+1);
const files=base.files.filter(x=>!["R1_REQUEST.json","R1_REGISTRATION.json","r1_core.py"].includes(x.name)).map(x=>({...x}));
const current=files.find(x=>x.name==="CURRENT.f32");
need(current&&current.bytes===3308492,"same whole checkpoint dimensions");
current.sha256=r.current_sha256;current.source_path=currentPath;
files.push({name:"r1_core.py",...inline(coreText)},{name:"R2_REGISTRATION.json",...inline(registrationText)},
{name:"R2_REQUEST.json",...inline(scienceRequestText)});
if(r.phase==="probe_train")files.push({name:"R2_BASELINE.json.gz",bytes:r.baseline.bytes,sha256:r.baseline.sha256,source_path:baselinePath});
const total=files.reduce((n,x)=>n+x.bytes,0);
need(files.length===(r.phase==="probe_train"?16:15)&&new Set(files.map(x=>x.name)).size===files.length&&
total<=8388608&&files.every(x=>Number.isInteger(x.bytes)&&x.bytes>0&&x.bytes<=4194304),
"unchanged input count, whole-file and aggregate caps");
for(const x of files)if("content"in x)need(x.bytes===I.pinText(x.content).bytes&&x.sha256===I.pinText(x.content).sha256,
"all fixed inline original and new sources fully pinned");
const declaration={schema:"hepta-private-input-manifest-v1",owning_task,is_private:true,license_name:"Proprietary",total_bytes:total,
files:files.map(x=>({name:x.name,path:root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
const cfg={schema:"hepta.R2.rog-phase-envelope.v1",root,phase:r.phase,allocation_family:r.allocation_family,owning_task,
run_nonce:I.sha256(I.utf8("R2|"+r.phase+"|"+root+"|"+I.pinText(scienceRequestText).sha256)).slice(0,32),
outer_source:I.pinText(outerText),outer_requested:base.outer_requested,affinity_cpu:base.affinity_cpu,
python:base.python,runtime:base.runtime,backend_receipt:base.backend_receipt,files,caller:inline(callerText),bootstrap:base.bootstrap,
registration:inline(registrationText),declaration:inline(canonical(declaration))};
const config_text=canonical(cfg),config_pin=I.pinText(config_text);
need(config_pin.bytes<=524288&&same(cfg.runtime,reg.runtime),"bounded whole envelope and actual same backend");
const h={...old,args:["-I","-B","-c",outerText,config_pin.sha256],stdin:config_text,
idempotency_key:"ndu-r2-phase-v1-"+config_pin.sha256.slice(0,24)};
need(h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15&&
same(cfg.outer_requested,base.outer_requested),"all original local resource caps unchanged");
const request_text=canonical(h);
return{phase:r.phase,probe_id:i,family:r.allocation_family,scale:r.scale,arm:r.arm,root,
input_count:files.length,input_bytes:total,config_text,config_pin,request_text,request_pin:I.pinText(request_text),
declaration_text:canonical(declaration),science_request_pin:I.pinText(scienceRequestText),
registration_pin:I.pinText(registrationText),point_source_paths:{current:currentPath,accepted_baseline:baselinePath},
receipt_authentication:"ROOT must authenticate the complete real initializer or original candidate receipts before using this structural builder; no receipt body is invented or independently authenticated here.",
native_execution_performed:false,slot_completion_claimed:false};
}
