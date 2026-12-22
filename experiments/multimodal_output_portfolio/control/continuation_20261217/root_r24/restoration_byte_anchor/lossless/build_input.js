function buildR1PhaseLosslessInput(slotIndex,manifestText,outerPin,basePin,I){
"use strict";
const need=(x,m)=>{if(!x)throw Error("R1 lossless input: "+m);},p3=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
need(Number.isInteger(slotIndex)&&slotIndex>=0&&slotIndex<96,"fixed 96 slots");
const j=slotIndex%48,f=Math.floor(j/24),p=Math.floor(j/8)%3,a=Math.floor(j/4)%2,s=j%4,phase=slotIndex<48?"step_train":"pool_train";
const root="/home/qian-qi/HeptaRuntimeTasks/"+(slotIndex<48?"ndu-r1-train-v1-":"ndu-r1-pool-v1-")+[f,p,a,s].join("-");
const m=JSON.parse(manifestText),same=(x,y)=>JSON.stringify(p3(x))===JSON.stringify(p3(y));
const pinOK=x=>x&&Number.isInteger(x.bytes)&&x.bytes>=0&&x.bytes<=4194304&&typeof x.sha256==="string"&&/^[0-9a-f]{64}$/.test(x.sha256)&&typeof x.git_blob==="string"&&/^[0-9a-f]{40}$/.test(x.git_blob);
need(pinOK(outerPin)&&pinOK(basePin)&&basePin.bytes===3308492,"whole original outer and complete current pins");
need(m.schema==="hepta-r1-rog-phase-output-manifest-v1"&&m.phase===phase&&m.owning_task===root.split("/").at(-1)&&m.allocation_family===["adaptive_vertex","simultaneous_dyadic16"][f]&&same(m.result,outerPin),"actual matching phase manifest and result");
const allowed=new Set(["work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R1_COHORT.json.gz","work/R1_AUDIT.json.gz","work/R1_RESULT.json","R1_PHASE_CHILD.stdout","R1_PHASE_CHILD.stderr","work/R1_CANDIDATE.f32"]);
need(Array.isArray(m.files)&&m.files.length<=8&&new Set(m.files.map(x=>x.path)).size===m.files.length&&m.files.every(x=>allowed.has(x.path)&&pinOK(x)),"complete bounded original manifest inventory");
const files=[{path:"ROG_RESULT.json",...p3(outerPin)},{path:"ROG_MANIFEST.json",...I.pinText(manifestText)},...m.files.map(x=>({path:x.path,...p3(x)}))];
const input={schema:"hepta.lossless-r1-phase-reception.v1",slot_index:slotIndex,root,base:p3(basePin),files};
const text=JSON.stringify(input,null,2)+"\n",pin=I.pinText(text);need(pin.bytes>0&&pin.bytes<=32768,"original whole stdin cap");
return{input_text:text,input_pin:pin,phase,root,slot_index:slotIndex,indices:{family:f,price:p,arm:a,step:s},source_file_count:files.length,manifest_pin:I.pinText(manifestText),actual_input_or_execution_authenticated_here:false};
}
