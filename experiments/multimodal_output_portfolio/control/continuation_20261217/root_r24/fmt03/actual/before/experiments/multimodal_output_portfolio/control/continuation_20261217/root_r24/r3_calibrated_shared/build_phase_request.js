function buildR3PhasePacket(scienceRequestText,pointsText,baselineDonorText,outerText,callerText,coreText,registrationText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const canonical=v=>JSON.stringify(sorted(v))+"\n",same=(a,b)=>canonical(a)===canonical(b);
const inline=content=>{const p=I.pinText(content);return{bytes:p.bytes,sha256:p.sha256,content};};
const keys=(v,n)=>v&&typeof v==="object"&&!Array.isArray(v)&&same(Object.keys(v).sort(),n.slice().sort());
const hex=x=>typeof x==="string"&&/^[0-9a-f]{64}$/.test(x);
for(const [body,sha] of [[baselineDonorText,"a55c69975db7ded262e44f5108c9a9bf193926ea"],
[outerText,"b6abc546b56bf175ea0943ebd0798bbea1f9aac0"],[callerText,"8353e6e02519ed20360930ea549d5424b5757c9e"],
[coreText,"27a83e4f1de683f6315143cc554983ebfd31b722"],[registrationText,"2f4de0b0678e831e2f89944071cbaca75b8d1e04"]])
need(I.pinText(body).git_blob===sha,"whole pinned accepted donor and independent R3 sources");
const old=JSON.parse(baselineDonorText),base=JSON.parse(old.stdin),reg=JSON.parse(registrationText);
need(I.pinText(base.caller.content).git_blob==="f22c7825bd2e4e6753271b16e225f2340cc3f984"&&
I.pinText(base.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a"&&
I.pinText(base.registration.content).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca",
"whole original scientific registration is a donor only and is never modified");
need(canonical(reg)===registrationText&&same(reg.sources.caller,I.pinText(callerText))&&
same(reg.sources.extra["r1_core.py"],I.pinText(coreText)),"complete fixed R3 source registration");
const F=reg.allocation_families,A=reg.arms,P=reg.price_grid,r=JSON.parse(scienceRequestText);
need(canonical(r)===scienceRequestText&&I.pinText(scienceRequestText).bytes<=4096&&
keys(r,["schema","family_id","phase","allocation_family","task_kind","split","runtime","price_grid",
"scale","arm","probe_id","current_sha256","beta","baseline","expansion_source","points","pool_origin","registration_sha256"])&&
r.schema==="hepta.r3.science-request.v1"&&r.family_id===reg.family_id&&r.task_kind===reg.task_kind&&r.split==="train"&&
same(r.runtime,reg.runtime)&&same(r.price_grid,P)&&F.includes(r.allocation_family)&&
hex(r.current_sha256)&&r.registration_sha256===I.pinText(registrationText).sha256&&
Number.isInteger(r.probe_id)&&r.probe_id>=0&&r.probe_id<4,"whole finite R3 request");
const i=r.probe_id,family=F[Math.floor(i/2)],price=["1","1"],arm=A[i%2];
need(same(r.scale,price)&&["probe_train","pool_train"].includes(r.phase),"fixed two-family primary-price two-arm repair mapping");
const task="/home/qian-qi/HeptaRuntimeTasks",origin=task+"/ndu-j1-local-input-recovery-v1";
const point=(phase,j)=>task+(phase==="probe_train"?"/ndu-r3-probe-v1-":"/ndu-r3-pool-v1-")+String(j).padStart(2,"0");
let currentPath;
if(r.phase==="probe_train"){
need(r.allocation_family===family&&r.arm===arm&&r.current_sha256===reg.expansion_checkpoint_sha256&&
same(r.beta,reg.expansion_and_probe_beta)&&same(r.baseline,reg.source_initializers[family])&&
same(r.expansion_source,reg.source_expansions[family])&&same(r.points,reg.paired_point_bundles[family])&&
r.pool_origin===null,"same rejected actual expansion and separate original admitted comparator");
need(typeof pointsText==="string"&&I.pinText(pointsText).bytes===r.points.bytes&&
I.pinText(pointsText).sha256===r.points.sha256&&r.points.bytes<=131072&&
canonical(JSON.parse(pointsText))===pointsText,"whole canonical paired point input already bound by the actual point builder");
currentPath=task+"/ndu-r2-probe-v1-00/work/R2_CANDIDATE.f32";
}else{
const p=r.pool_origin;
need(r.allocation_family!==family&&r.arm===null&&r.baseline===null&&r.expansion_source===null&&r.points===null&&pointsText===null&&same(r.beta,reg.expansion_and_probe_beta)&&
keys(p,["probe_id","family","arm","scale","candidate_checkpoint_sha256","candidate_beta",
"actual_receipt_sha256","report_sha256","actual_candidate_complete"])&&
p.probe_id===i&&p.family===family&&p.arm===arm&&same(p.scale,price)&&p.actual_candidate_complete===true&&
p.candidate_checkpoint_sha256===r.current_sha256&&same(p.candidate_beta,r.beta)&&
hex(p.actual_receipt_sha256)&&hex(p.report_sha256),"one complete actual original candidate under the opposite family");
currentPath=point("probe_train",i)+"/work/R3_CANDIDATE.f32";
}
const root=point(r.phase,i),owning_task=root.slice(root.lastIndexOf("/")+1);
const files=base.files.filter(x=>!["R1_REQUEST.json","R1_REGISTRATION.json","r1_core.py"].includes(x.name)).map(x=>({...x}));
const current=files.find(x=>x.name==="CURRENT.f32");
need(current&&current.bytes===3308492,"same whole checkpoint dimensions");
current.sha256=r.current_sha256;current.source_path=currentPath;
files.push({name:"r1_core.py",...inline(coreText)},{name:"R3_REGISTRATION.json",...inline(registrationText)},
{name:"R3_REQUEST.json",...inline(scienceRequestText)});
if(r.phase==="probe_train")files.push({name:"R3_POINTS.json",...inline(pointsText)});
const total=files.reduce((n,x)=>n+x.bytes,0);
need(files.length===(r.phase==="probe_train"?16:15)&&new Set(files.map(x=>x.name)).size===files.length&&
total<=8388608&&files.every(x=>Number.isInteger(x.bytes)&&x.bytes>0&&x.bytes<=4194304),
"unchanged input count, whole-file and aggregate caps");
for(const x of files)if("content"in x)need(x.bytes===I.pinText(x.content).bytes&&x.sha256===I.pinText(x.content).sha256,
"all fixed inline original and new sources fully pinned");
const declaration={schema:"hepta-private-input-manifest-v1",owning_task,is_private:true,license_name:"Proprietary",total_bytes:total,
files:files.map(x=>({name:x.name,path:root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
const cfg={schema:"hepta.R3.rog-phase-envelope.v1",root,phase:r.phase,allocation_family:r.allocation_family,owning_task,
run_nonce:I.sha256(I.utf8("R3|"+r.phase+"|"+root+"|"+I.pinText(scienceRequestText).sha256)).slice(0,32),
outer_source:I.pinText(outerText),outer_requested:base.outer_requested,affinity_cpu:base.affinity_cpu,
python:base.python,runtime:base.runtime,backend_receipt:base.backend_receipt,files,caller:inline(callerText),bootstrap:base.bootstrap,
registration:inline(registrationText),declaration:inline(canonical(declaration))};
const config_text=canonical(cfg),config_pin=I.pinText(config_text);
need(config_pin.bytes<=524288&&same(cfg.runtime,reg.runtime),"bounded whole envelope and actual same backend");
const h={...old,args:["-I","-B","-c",outerText,config_pin.sha256],stdin:config_text,
idempotency_key:"ndu-r3-phase-v1-"+config_pin.sha256.slice(0,24)};
need(h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15&&
same(cfg.outer_requested,base.outer_requested),"all original local resource caps unchanged");
const request_text=canonical(h);
return{phase:r.phase,probe_id:i,family:r.allocation_family,scale:r.scale,arm:r.arm,root,
input_count:files.length,input_bytes:total,config_text,config_pin,request_text,request_pin:I.pinText(request_text),
declaration_text:canonical(declaration),science_request_pin:I.pinText(scienceRequestText),
registration_pin:I.pinText(registrationText),point_source_paths:{current:currentPath,paired_point_wrapper:r.points},
receipt_authentication:"ROOT must authenticate complete original admitted baseline, rejected R2 expansion, actual same-theta counterfamily and future R3 candidate receipts before using this structural builder; full paired point bytes are transported, but no execution receipt authenticity is inferred from its descriptor.",
native_execution_performed:false,slot_completion_claimed:false};
}
