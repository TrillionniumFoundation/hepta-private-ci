function checkR3ReceiverReconciliation(x,I){
"use strict";
let count=0;const names=[],need=(v,m)=>{if(!v)throw Error(m);count++;names.push(m);};
const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
const same=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
const pinned={before:"dd253728f6e1de8d7e909f0450ba9436f08a7a4a",after:"028c53615518f239acc262d6f1e32ebddbe989fd",delta:"c9c54195f1ec1af10e0267badfbf45d93964e442",binding:"2b8356158a8b3c3a78cd588b312e75124ee28eea",fresh_request:"85e650348c8ccafa2f175b2831905f24f7303763",fresh_launch:"3eb64d2f70e7e56015530c77f8bd97d12160f407",fresh_status:"02dd4d97b0b34037cc5a4f6687d6d1be2ca8950c"};
for(const[k,p]of Object.entries(pinned))need(I.pinText(x[k]).git_blob===p,"complete pinned "+k);
const reqPins=["1635f031153c2e2c56c42b60326f5f219ec2c1f6","58542f4f68421b9ed9ca3ff02718462153be6b6b","8edb66408b2720e3236aa73bd23d3ab86d8a1a32"];
const recPins=["6747e5e88b7c049c78325e7af9b8cf4302530033","35a83d2a825104524eb65bca84c27fc2b0339382","01ea14055e49b2c5d50b2af17561421955e76c67"];
need(x.requests.length===3&&x.reconciliations.length===3,"all three actual same-key request/response pairs");
for(let j=0;j<3;j++){need(I.pinText(x.requests[j]).git_blob===reqPins[j],"whole actual request "+j);need(I.pinText(x.reconciliations[j]).git_blob===recPins[j],"whole actual reconciliation "+j);}
const d=JSON.parse(x.delta);need(d.operation_count===2&&d.operations.length===2,"only launch binding and optional provenance changes");
let s=x.before;for(const e of d.operations){need(s.slice(e.offset,e.offset+e.before.length)===e.before,"whole forward source span");s=s.slice(0,e.offset)+e.after+s.slice(e.offset+e.before.length);}
need(s===x.after,"whole v2 source reconstructed");
for(const e of d.operations.slice().reverse()){need(s.slice(e.offset,e.offset+e.after.length)===e.after,"whole reverse source span");s=s.slice(0,e.offset)+e.before+s.slice(e.offset+e.after.length);}
need(s===x.before,"whole original receiver exactly preserved");
need(typeof eval("("+x.after+")")==="function","whole v2 JavaScript parses");
const start=x.after.indexOf("function verifyR3LaunchEvidence("),end=x.after.indexOf("\nconst launchProvenance=",start);
need(start>0&&end>start,"exact isolated launch helper scope");
const fn=eval("("+x.after.slice(start,end)+")");
const run=(input,overrides={})=>{
 const request=JSON.parse(input.request),launch=JSON.parse(input.launch),q=JSON.parse(JSON.parse(request.stdin).files.find(z=>z.name==="R3_REQUEST.json").content),status=JSON.parse(input.status);
 return fn(input,overrides.request??request,overrides.q??q,overrides.launch??launch,overrides.status??status,I,(v,m)=>{if(!v)throw Error(m);},same);
};
const observations=[];
for(let j=0;j<3;j++){
 const l=JSON.parse(x.reconciliations[j]),input={request:x.requests[j],launch:x.reconciliations[j],status:JSON.stringify(l.status),
 expectedNativeJob:l.job.id,priorObservedJobBinding:x.binding};
 const p=run(input);need(p.response_reused===true&&p.response_retried_launch===false&&p.original_raw_launch_response_retained===false&&p.initial_nonreused_observation_is_ROOT_recovery_assertion===true&&p.expected_original_job_id===l.job.id,"actual reconciliation binding "+j);
 observations.push(p);
}
const fresh={request:x.fresh_request,launch:x.fresh_launch,status:x.fresh_status};
need(run(fresh)===null,"ordinary original launch produces no new provenance field");
need(run({...fresh,expectedNativeJob:JSON.parse(x.fresh_status).job_id})===null,"optional ordinary expected id agrees");
const l=JSON.parse(x.reconciliations[0]),base={request:x.requests[0],launch:x.reconciliations[0],status:JSON.stringify(l.status),expectedNativeJob:l.job.id,priorObservedJobBinding:x.binding};
const cases=[
 ["missing expected id",()=>run({...base,expectedNativeJob:undefined})],
 ["wrong expected id",()=>run({...base,expectedNativeJob:"wrong"})],
 ["missing prior binding",()=>run({...base,priorObservedJobBinding:undefined})],
 ["altered prior binding",()=>run({...base,priorObservedJobBinding:x.binding+" "})],
 ["wrong probe scope",()=>run(base,{q:{phase:"pool_train",probe_id:1}})],
 ["unregistered original-loss scope",()=>run(base,{q:{phase:"probe_train",probe_id:0}})],
 ["new or retried launch",()=>run(base,{launch:{...l,retried_launch:true}})],
 ["forged reused=false under recovery statement",()=>run(base,{launch:{...l,reused:false}})],
 ["nonboolean reused",()=>run(base,{launch:{...l,reused:0}})],
 ["wrong immutable request key",()=>run(base,{request:{...JSON.parse(base.request),idempotency_key:"different"}})],
 ["nonce mismatch",()=>run(base,{status:{...l.status,launch_nonce:"different"}})],
 ["missing nonce",()=>run(base,{status:{...l.status,launch_nonce:undefined}})],
 ["durable log mismatch",()=>run(base,{status:{...l.status,log_bytes:{stdout:{seen:1,stored:1},stderr:{seen:0,stored:0}}}})],
 ["nonoriginal reconciliation bytes",()=>run({...base,launch:base.launch+" "})],
 ["wrong ordinary expected id",()=>run({...fresh,expectedNativeJob:"wrong"})]
];
for(const[label,f]of cases){let bad=false;try{f();}catch(_){bad=true;}need(bad,"explicit synthetic rejection "+label);}
return{schema:"hepta.r3.reconciliation-receiver-source-check.v1",passed:true,checks:count,check_names:names,
input_pins:{...Object.fromEntries(Object.keys(pinned).map(k=>[k,I.pinText(x[k])])),requests:x.requests.map(I.pinText),reconciliations:x.reconciliations.map(I.pinText)},
source_operations:2,whole_original_receiver_preserved:true,actual_reconciliation_binding_cases:3,ordinary_launch_binding_cases:2,synthetic_rejections:cases.length,
reconciliation_observations:observations,
scope:"Source and launch-binding checks only. The three status snapshots in these component cases are from the actual reconciliation responses; full new qualifications additionally require separately read H status/output and all original science files. No initial raw launch response is fabricated.",
new_actual_scientific_qualifications:false,H_calls:0,native_calls:0,refs_changed:0};
}