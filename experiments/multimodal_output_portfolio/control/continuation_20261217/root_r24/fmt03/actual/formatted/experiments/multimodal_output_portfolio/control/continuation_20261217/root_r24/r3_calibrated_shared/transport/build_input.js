function buildR3PhaseLosslessInput(slotIndex,manifestText,outerPin,basePin,I){
"use strict";
const need=(x,m)=>{if(!x)throw Error("R3 lossless input: "+m);},p3=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
need(Number.isInteger(slotIndex)&&slotIndex>=0&&slotIndex<8,"fixed 8 slots");
const j=slotIndex%4,f=slotIndex<4?Math.floor(j/2):1-Math.floor(j/2),p=0,a=j%2,phase=slotIndex<4?"probe_train":"pool_train";
const root="/home/qian-qi/HeptaRuntimeTasks/"+(slotIndex<4?"ndu-r3-probe-v1-":"ndu-r3-pool-v1-")+String(j).padStart(2,"0");
const m=JSON.parse(manifestText),same=(x,y)=>JSON.stringify(p3(x))===JSON.stringify(p3(y));
const pinOK=x=>x&&Number.isInteger(x.bytes)&&x.bytes>=0&&x.bytes<=4194304&&typeof x.sha256==="string"&&/^[0-9a-f]{64}$/.test(x.sha256)&&typeof x.git_blob==="string"&&/^[0-9a-f]{40}$/.test(x.git_blob);
need(pinOK(outerPin)&&pinOK(basePin)&&basePin.bytes===3308492,"whole original outer and complete current pins");
need(slotIndex>=4||same(basePin,{bytes:3308492,sha256:"ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0",git_blob:"183716f6470a63c4e51ca553ea7c915951b894da"}),"probe must use the whole actual rejected R2 expansion CURRENT");
need(m.schema==="hepta-r3-rog-phase-output-manifest-v1"&&m.phase===phase&&m.owning_task===root.split("/").at(-1)&&m.allocation_family===["adaptive_vertex","simultaneous_dyadic16"][f]&&same(m.result,outerPin),"actual matching phase manifest and result");
const allowed=new Set(["work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R3_COHORT.json.gz","work/R3_AUDIT.json.gz","work/R3_RESULT.json","R3_PHASE_CHILD.stdout","R3_PHASE_CHILD.stderr","work/R3_CANDIDATE.f32"]);
need(Array.isArray(m.files)&&m.files.length<=8&&new Set(m.files.map(x=>x.path)).size===m.files.length&&m.files.every(x=>allowed.has(x.path)&&pinOK(x)),"complete bounded original manifest inventory");
const files=[{path:"ROG_RESULT.json",...p3(outerPin)},{path:"ROG_MANIFEST.json",...I.pinText(manifestText)},...m.files.map(x=>({path:x.path,...p3(x)}))];
const input={schema:"hepta.lossless-r3-phase-reception.v1",slot_index:slotIndex,root,base:p3(basePin),files};
const text=JSON.stringify(input,null,2)+"\n",pin=I.pinText(text);need(pin.bytes>0&&pin.bytes<=32768,"original whole stdin cap");
return{input_text:text,input_pin:pin,phase,root,slot_index:slotIndex,indices:{family:f,price:p,arm:a,probe_id:j},source_file_count:files.length,manifest_pin:I.pinText(manifestText),actual_input_or_execution_authenticated_here:false};
}
