function buildR1BaselinePacket(index,donorRequestText,registrationBuild,texts,outerText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const walk=v=>Array.isArray(v)?v.map(walk):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,walk(v[k])])):v;
const canonical=v=>JSON.stringify(walk(v))+"\n";
const inline=content=>{const p=I.pinText(content);return{bytes:p.bytes,sha256:p.sha256,content};};
need(index===0||index===1,"one of two immutable baseline phases");
need(I.pinText(donorRequestText).git_blob==="89be1ea1628cac4b4c4a0c82abfdea1d0a424ca6","whole accepted actual J2 transport donor");
need(I.pinText(outerText).git_blob==="7cf57b6edf9b95e370b004f15479d835e2bcedc1","whole new baseline outer");
const old=JSON.parse(donorRequestText),base=JSON.parse(old.stdin);
need(I.pinText(base.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a"&&
I.pinText(base.backend_receipt.content).git_blob==="6bafb11743d2216576a93b53a6736a0044066cc8","actual bootstrap/backend originals");
const reg=registrationBuild.registration,rt=registrationBuild.registration_text;
need(I.pinText(rt).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca"&&canonical(JSON.parse(rt))===rt,
"whole frozen source/finite-budget registration");
const family=reg.allocation_families[index],request=registrationBuild.requests[index];
need(request.family===family&&I.pinText(request.text).git_blob===["d1b50b3c6578c2e0656eb048158c4da50547b2a2","0dc065e061d68e6a28fb26af4207e688d8417c7d"][index],"whole baseline request");
need(I.pinText(texts.caller).git_blob===reg.sources.caller.git_blob&&I.pinText(texts.loader).git_blob===reg.sources.loader.git_blob,"actual caller and accepted loader");
const root="/home/qian-qi/HeptaRuntimeTasks/ndu-r1-byte-anchor-baseline-v1-"+String(index).padStart(2,"0");
const owning_task="ndu-r1-beta0-"+family.replaceAll("_","-")+"-v1";
const files=base.files.slice(0,8).map(x=>({...x}));
files.push({name:"J1_LOADER.py",...inline(texts.loader)});
for(const name of ["j4_allocation.py","j4_seven_assessment.py","r1_native_residual.py","r1_core.py"]){
need(I.pinText(texts[name]).git_blob===reg.sources.extra[name].git_blob,"whole registered extra "+name);
files.push({name,...inline(texts[name])});
}
files.push({name:"R1_REGISTRATION.json",...inline(rt)},{name:"R1_REQUEST.json",...inline(request.text)});
const total=files.reduce((a,r)=>a+r.bytes,0);
need(files.length===15&&new Set(files.map(x=>x.name)).size===15&&total<=8388608&&files.every(x=>x.bytes>0&&x.bytes<=4194304),"all fifteen unchanged-cap inputs");
for(const f of files){if("content"in f)need(I.pinText(f.content).bytes===f.bytes&&I.pinText(f.content).sha256===f.sha256,"whole inline input");}
const declaration={schema:"hepta-private-input-manifest-v1",owning_task,is_private:true,license_name:"Proprietary",total_bytes:total,
files:files.map(x=>({name:x.name,path:root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
const cfg={schema:"hepta.R1.rog-baseline-envelope.v1",root,allocation_family:family,owning_task,
run_nonce:I.sha256(I.utf8("R1|baseline|"+family+"|"+I.pinText(rt).sha256)).slice(0,32),
outer_source:I.pinText(outerText),outer_requested:base.outer_requested,affinity_cpu:base.affinity_cpu,
python:base.python,runtime:base.runtime,backend_receipt:base.backend_receipt,files,caller:inline(texts.caller),
bootstrap:base.bootstrap,registration:inline(rt),declaration:inline(canonical(declaration))};
const cfg_text=canonical(cfg),cfg_pin=I.pinText(cfg_text);need(cfg_pin.bytes<=524288,"whole outer input cap");
const h={...old,args:["-I","-B","-c",outerText,cfg_pin.sha256],stdin:cfg_text,
idempotency_key:"ndu-r1-beta0-v1-"+cfg_pin.sha256.slice(0,24)};
need(h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15,
"same accepted H outer constraints; child remains60wall");
const request_text=canonical(h);
return{index,family,root,input_count:files.length,input_bytes:total,config_text:cfg_text,config_pin:cfg_pin,
request_text,request_pin:I.pinText(request_text),declaration_text:canonical(declaration),
science_request_pin:I.pinText(request.text),registration_pin:I.pinText(rt),
no_new_H_or_native_execution:true,actual_baseline_and_cold_pending:true};
}