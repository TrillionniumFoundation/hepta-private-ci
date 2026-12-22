function makeJ2ColdLosslessRequest(routeIndex,outerPin,manifestPin,packerSource,coldNativeRequestText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const ROUTES=[{"route":"identity","root":"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-00","cold_native_request":{"bytes":401983,"sha256":"d8c4c67d9de4745ae3ea911e5367be3e2be4c16743cb0bcb56437ec3a27af9c7","git_blob":"30b2a91c3b71e6d3b4056e8798c6a4fe78effdd4"},"envelope":{"bytes":330733,"sha256":"78f7aa19a9480385a4af7ab1fc41f2be89211e9bd89771865663701a341f77fb","git_blob":"f720cda8a47c3f68ace3bf2e2d3e18041f7d4e09"},"owning_task":"ndu-j2-cold-identity-v1","run_nonce":"53ec2d07d26f29388766d15e1ab9c6df"},{"route":"selected_overwrite","root":"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-01","cold_native_request":{"bytes":402732,"sha256":"f34e5b962991138e71dfca4a90833751c97bdee7739e2d9f303379db3d8f46ca","git_blob":"846632d5996138af4faef5bd65700874258a9dce"},"envelope":{"bytes":331442,"sha256":"ca5491f7bb58bf5521c6fec48aa70556adcebec65c49d6b0f14f865dccd9ead0","git_blob":"d4e71d9e44070cd3944ddd54ebcaba26c1a6b27f"},"owning_task":"ndu-j2-cold-selected-overwrite-v1","run_nonce":"46bea655e45e09e3de804a08a4f680b1"},{"route":"selected_residual_quarter","root":"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-02","cold_native_request":{"bytes":402746,"sha256":"e31a576bdfa3354e39b66808301ab511c226108a161d9c7814098d7e7b3f0a8f","git_blob":"1429d3c2f5057d77b100837883cb975015a74a29"},"envelope":{"bytes":331456,"sha256":"2dac6dc21c24dd889fce0a81a4816d9474f2ca4bae3cb38fbaa6bb568c14f6ed","git_blob":"fffe8088848fb39bda3f5c18c58a7fc0e08a6e84"},"owning_task":"ndu-j2-cold-selected-residual-quarter-v1","run_nonce":"e87801b20c1426da20efd5b8b89cfc4c"},{"route":"numeric_identity_text_head","root":"/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-03","cold_native_request":{"bytes":402412,"sha256":"94934a773ab76483a0f870d17750ac6dc2978bf0b918530690f5ff39fa7845ea","git_blob":"ad0b6f293e65630e68bad8b377e4854530dc88c8"},"envelope":{"bytes":331152,"sha256":"ceba2ef0773701098137480d8266c4fa6051ef5127e66993a455fb4d073ca5ce","git_blob":"c7bb06035e6375b39ef8e75d78f4dc710b8b5ea0"},"owning_task":"ndu-j2-cold-numeric-identity-text-head-v1","run_nonce":"ccd12ce91d29dd84d5dc9cfe05678938"}];
need(Number.isInteger(routeIndex)&&routeIndex>=0&&routeIndex<4,"fixed cold route index");
need(I.pinText(packerSource).git_blob==="2f7cdd1fb5f9225a9737f1a9dc2f7ca2e04795fd","frozen read-only lossless source");
const row=ROUTES[routeIndex],actual=I.pinText(coldNativeRequestText);
need(JSON.stringify(actual)===JSON.stringify(row.cold_native_request),"whole frozen original cold request");
const n=JSON.parse(coldNativeRequestText),cfg=JSON.parse(n.stdin);
need(cfg.root===row.root&&cfg.route===row.route&&I.pinText(n.stdin).git_blob===row.envelope.git_blob,"root comes from original cold request");
function pin(v){
 need(v&&Object.keys(v).sort().join(",")==="bytes,git_blob,sha256"&&Number.isInteger(v.bytes)&&v.bytes>0&&v.bytes<=4194304&&/^[0-9a-f]{64}$/.test(v.sha256)&&/^[0-9a-f]{40}$/.test(v.git_blob),"complete observed outer/manifest pin");
 return {bytes:v.bytes,sha256:v.sha256,git_blob:v.git_blob};
}
const c={schema:"hepta.lossless-j2-cold-reception.v1",route_index:routeIndex,route:row.route,root:row.root,cold_native_request:row.cold_native_request,
files:[{path:"ROG_RESULT.json",...pin(outerPin)},{path:"ROG_MANIFEST.json",...pin(manifestPin)}]};
const configText=JSON.stringify(c,null,2)+"\n",configPin=I.pinText(configText);
need(configPin.bytes<=32768,"bounded transport configuration");
const request={host:n.host,executable:n.executable,args:["-I","-B","-c",packerSource,configPin.sha256],cwd:n.cwd,env:n.env,cpu_quota_percent:n.cpu_quota_percent,memory_max_bytes:n.memory_max_bytes,nice:n.nice,timeout_seconds:60,
idempotency_key:"ndu-j2-cold-lossless-route"+String(routeIndex).padStart(2,"0")+"-"+configPin.sha256.slice(0,16),stdin:configText};
const requestText=JSON.stringify(request,null,2)+"\n";
return {route:row.route,source_root:row.root,config:c,configText,configPin,request,requestText,requestPin:I.pinText(requestText),
transport_output_root:"/home/qian-qi/HeptaRuntimeTasks/ndu-r24-j2-cold-lossless-route"+String(routeIndex).padStart(2,"0")+"-"+configPin.sha256.slice(0,16),
source_outputs:9,manifest_bound_inner_outputs:7,scientific_executions:0,model_calls:0,encoder_calls:0,refs_changed:false,actual_manifest_full_read_required_by_native_packer:true};
}
