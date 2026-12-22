function makeR3ColdLosslessRequest(coldIndex,outerText,manifestText,packerSource,coldNativeRequestText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error("R3 cold transport: "+m);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const same=(a,b)=>JSON.stringify(sorted(a))===JSON.stringify(sorted(b)),pin=s=>I.pinText(s);
need(Number.isInteger(coldIndex)&&coldIndex>=0&&coldIndex<8,"one of eight fixed cold slots");
need(pin(packerSource).git_blob==="16a6dbf5b47fc391522cf37adb0309a6f764b1df","frozen read-only packer");
const n=JSON.parse(coldNativeRequestText),cfg=JSON.parse(n.stdin),i=coldIndex,j=i%4,phase=i<4?"probe_train":"pool_train",
family=["adaptive_vertex","simultaneous_dyadic16"][i<4?Math.floor(j/2):1-Math.floor(j/2)],
root="/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-qualification-v1-"+String(i).padStart(2,"0"),owning="ndu-r3-cold-slot"+String(i).padStart(2,"0")+"-v1";
need(n.args.length===5&&same(n.args.slice(0,3),["-I","-B","-c"])&&
pin(n.args[3]).git_blob==="56484bca3abc321fdc6ac2dd8184233c9cebef34"&&n.args[4]===pin(n.stdin).sha256,
"complete original cold native source and stdin");
need(n.host==="rog"&&n.executable==="/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python"&&
n.cwd==="/"&&n.cpu_quota_percent===100&&n.memory_max_bytes===536870912&&n.nice===15&&n.timeout_seconds===120,"original qualified local CPU profile");
need(cfg.schema==="hepta.R3.rog-cold-envelope.v1"&&cfg.root===root&&cfg.warm_phase===phase&&
cfg.probe_id===j&&cfg.allocation_family===family&&cfg.owning_task===owning&&/^[0-9a-f]{32}$/.test(cfg.run_nonce),"original eight-slot source mapping");
need(pin(cfg.caller.content).git_blob==="f72ccc671dec5c62539a1a315f88d722481c5e38"&&
pin(cfg.registration.content).git_blob==="4e9a18c126b4f1ba83ac79a86ce616616fbf959c","original cold qualification sources");
need(n.idempotency_key==="ndu-r3-cold-forward-v1-"+pin(n.stdin).sha256.slice(0,24),"original cold idempotency identity");
const outer=JSON.parse(outerText),mf=JSON.parse(manifestText),op=pin(outerText),mp=pin(manifestText);
need(op.bytes>0&&op.bytes<=4194304&&mp.bytes>0&&mp.bytes<=4194304,"whole bounded actual outer and manifest");
need(outer.schema==="hepta-r3-cold-rog-run-v1"&&mf.schema==="hepta-r3-cold-rog-output-manifest-v1"&&same(outer.envelope,pin(n.stdin)),"actual cold outer and exact envelope");
for(const k of ["warm_phase","probe_id","allocation_family"])need(outer[k]===cfg[k]&&mf[k]===cfg[k],"actual "+k);
need(mf.owning_task===owning&&mf.run_nonce===cfg.run_nonce&&same(mf.result,{path:"ROG_RESULT.json",...op}),"actual whole manifest identity");
const allowed=["R3_COLD_CHILD.stdout","R3_COLD_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json",
"work/R3_COLD_MEDIA_0.bin","work/R3_COLD_MEDIA_1.bin","work/R3_COLD_RESULT.json"];
need(Array.isArray(mf.files)&&mf.files.length===7&&new Set(mf.files.map(x=>x.path)).size===7&&
same(mf.files.map(x=>x.path).sort(),allowed.sort()),"only seven complete retained outputs");
for(const r of mf.files)need(Number.isSafeInteger(r.bytes)&&r.bytes>=0&&r.bytes<=4194304&&/^[0-9a-f]{64}$/.test(r.sha256)&&/^[0-9a-f]{40}$/.test(r.git_blob),"bounded actual output identity");
const c={schema:"hepta.lossless-r3-cold-reception.v1",cold_index:i,root,cold_native_request:pin(coldNativeRequestText),
envelope:pin(n.stdin),run_nonce:cfg.run_nonce,files:[{path:"ROG_RESULT.json",...op},{path:"ROG_MANIFEST.json",...mp}]};
const configText=JSON.stringify(c,null,2)+"\n",configPin=pin(configText);
need(configPin.bytes<=32768,"same bounded transport input");
const suffix=String(i).padStart(2,"0")+"-"+configPin.sha256.slice(0,16);
const request={host:n.host,executable:n.executable,args:["-I","-B","-c",packerSource,configPin.sha256],cwd:n.cwd,env:n.env,
cpu_quota_percent:n.cpu_quota_percent,memory_max_bytes:n.memory_max_bytes,nice:n.nice,timeout_seconds:60,
idempotency_key:"ndu-r3-cold-lossless-slot"+suffix,stdin:configText};
const requestText=JSON.stringify(request,null,2)+"\n";
return{cold_index:i,warm_phase:phase,probe_id:j,allocation_family:family,source_root:root,config:c,configText,configPin,
request,requestText,requestPin:pin(requestText),transport_output_root:"/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-lossless-slot"+suffix,
source_outputs:9,manifest_bound_inner_outputs:7,scientific_executions:0,model_calls:0,encoder_calls:0,refs_changed:false,
actual_manifest_full_read_required_by_native_packer:true,actual_H_terminal_verified_here:false};
}
