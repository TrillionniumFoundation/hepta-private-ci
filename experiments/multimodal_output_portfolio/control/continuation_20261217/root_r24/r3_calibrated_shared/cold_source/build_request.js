function buildR3ColdRequest(input,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error("R3 cold packet: "+m);};
const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x);
const same=(a,b)=>stable(a)===stable(b),pin=x=>I.pinText(x),text=x=>stable(x)+"\n",embed=x=>({content:x,...pin(x)});
need(pin(input.caller).git_blob==="f72ccc671dec5c62539a1a315f88d722481c5e38"&&pin(input.outer).git_blob==="56484bca3abc321fdc6ac2dd8184233c9cebef34"&&
 pin(input.registration).git_blob==="4e9a18c126b4f1ba83ac79a86ce616616fbf959c","whole frozen qualification sources");
const native=JSON.parse(input.originalNativeRequest),original=JSON.parse(native.stdin),receipt=JSON.parse(input.warmReceipt),
 rp=pin(input.warmReceipt),registration=JSON.parse(input.registration),regp=pin(input.registration);
need(receipt.schema==="hepta.r3.completed-probe-independent.v1"&&receipt.passed===true&&
 receipt.all_output_bytes_received_and_verified===true&&receipt.candidate_assessment_completed===true&&
 receipt.candidate_sphere.inside===true&&same(receipt.request,pin(input.originalNativeRequest)),"whole completed independently qualified original");
const phase=receipt.phase,j=receipt.probe_id;
need(["probe_train","pool_train"].includes(phase)&&Number.isInteger(j)&&j>=0&&j<4&&
 (phase==="probe_train"?["ACCEPT","HOLD"].includes(receipt.scientific_status):receipt.scientific_status==="POOL_COMPLETE"),"assessed fixed phase, no UNKNOWN or F32 rejection");
const index=j+(phase==="pool_train"?4:0),family=["adaptive_vertex","simultaneous_dyadic16"][phase==="probe_train"?Math.floor(j/2):1-Math.floor(j/2)];
need(receipt.allocation_family===family&&same(receipt.candidate_beta,["1","64"])&&receipt.completed_model_methods===344,"correct cold target and complete producer");
const scope={core:"27a83e4f1de683f6315143cc554983ebfd31b722",caller:"8353e6e02519ed20360930ea549d5424b5757c9e",
 outer:"b6abc546b56bf175ea0943ebd0798bbea1f9aac0",registration:"2f4de0b0678e831e2f89944071cbaca75b8d1e04"};
need(Object.entries(scope).every(([k,v])=>receipt.source_scope[k]===v)&&pin(original.caller.content).git_blob===scope.caller&&
 pin(original.registration.content).git_blob===scope.registration&&pin(native.args[3]).git_blob===scope.outer,"unchanged actual original source closure");
need(original.phase===phase&&original.allocation_family===family&&original.runtime.python==="3.12.3"&&original.runtime.torch==="2.14.1+cpu","same original phase/backend");
const point=phase==="probe_train"?receipt.candidate:receipt.current;
need(point&&point.bytes===3308492&&/^[0-9a-f]{64}$/.test(point.sha256)&&/^[0-9a-f]{40}$/.test(point.git_blob),"whole actual candidate");
need(rp.bytes<=1048576&&receipt.cohort_gzip.bytes<=262144&&receipt.audit_gzip.bytes<=2097152,"bounded complete original evidence");
need(same(registration.qualification_caller,pin(input.caller))&&same(registration.warm_source_scope,scope),"same cold registration");
const scientific=original.files.find(x=>x.name==="R3_REQUEST.json"),sq=JSON.parse(scientific.content);
need(sq.phase===phase&&sq.probe_id===j&&sq.allocation_family===family&&sq.current_sha256===receipt.current.sha256&&
 same(sq.beta,["1","64"])&&same(sq.runtime,original.runtime)&&same(sq.price_grid,[["1","1"],["1","2"],["1","4"]]),"same complete original science request");
const originalRoot="/home/qian-qi/HeptaRuntimeTasks/ndu-r3-"+(phase==="probe_train"?"probe":"pool")+"-v1-"+String(j).padStart(2,"0");
need(original.root===originalRoot,"same original known native root");
const request={schema:"hepta.r3.cold-forward-request.v1",family_id:"R3_cold_forward_qualification_v1",runtime:original.runtime,
 warm_phase:phase,probe_id:j,allocation_family:family,beta:["1","64"],current_checkpoint:point,
 study_request:embed(scientific.content),study_registration:embed(original.registration.content),
 qualification_registration:embed(input.registration),
 warm:{native_job:receipt.native_job,native_request:pin(input.originalNativeRequest),receipt:rp,cohort:receipt.cohort_gzip,audit:receipt.audit_gzip}};
const requestText=text(request);
function row(name,content){const p=pin(content);return{name,bytes:p.bytes,sha256:p.sha256,content};}
function pathRow(name,p,path){return{name,bytes:p.bytes,sha256:p.sha256,source_path:path};}
const files=original.files.filter(x=>!["THETA0.f32","R3_REGISTRATION.json","R3_REQUEST.json","R3_POINTS.json"].includes(x.name)).map(x=>JSON.parse(JSON.stringify(x)));
const ci=files.findIndex(x=>x.name==="CURRENT.f32");need(ci>=0,"actual CURRENT input");
files[ci]=pathRow("CURRENT.f32",point,originalRoot+(phase==="probe_train"?"/work/R3_CANDIDATE.f32":"/inputs/CURRENT.f32"));
const receiptPath="/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-warm-"+rp.sha256+".json";
files.push(pathRow("WARM_COHORT.json.gz",receipt.cohort_gzip,originalRoot+"/work/R3_COHORT.json.gz"),
 pathRow("WARM_AUDIT.json.gz",receipt.audit_gzip,originalRoot+"/work/R3_AUDIT.json.gz"),
 pathRow("WARM_RECEIPT.json",rp,receiptPath),row("COLD_REQUEST.json",requestText));
const root="/home/qian-qi/HeptaRuntimeTasks/ndu-r3-cold-qualification-v1-"+String(index).padStart(2,"0"),owning="ndu-r3-cold-slot"+String(index).padStart(2,"0")+"-v1";
const declaration={schema:"hepta-private-input-manifest-v1",owning_task:owning,is_private:true,license_name:"Proprietary",
 total_bytes:files.reduce((n,x)=>n+x.bytes,0),files:files.map(x=>({name:x.name,path:root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
need(files.length===16&&new Set(files.map(x=>x.name)).size===16&&declaration.total_bytes<=8273965&&
 files.every(x=>x.bytes<=4194304)&&pin(requestText).bytes<=16384,"same sixteen-file/input bounds");
const declarationText=text(declaration),envelope={schema:"hepta.R3.rog-cold-envelope.v1",root,warm_phase:phase,probe_id:j,allocation_family:family,
 owning_task:owning,run_nonce:I.sha256(I.utf8("R3 cold forward qualification v1 "+index+" "+regp.sha256+" "+rp.sha256)).slice(0,32),
 outer_source:pin(input.outer),files,caller:embed(input.caller),registration:embed(input.registration),declaration:embed(declarationText)};
for(const k of ["outer_requested","affinity_cpu","python","runtime","backend_receipt","bootstrap"])envelope[k]=original[k];
const envelopeText=text(envelope),ep=pin(envelopeText);need(ep.bytes<=524288,"same outer envelope bound");
const hRequest={...native,args:["-I","-B","-c",input.outer,ep.sha256],stdin:envelopeText,
 idempotency_key:"ndu-r3-cold-forward-v1-"+ep.sha256.slice(0,24)},hRequestText=text(hRequest);
return{warm_phase:phase,probe_id:j,allocation_family:family,slot:index,
 scientificRequest:request,scientificRequestText:requestText,scientificRequestPin:pin(requestText),
 declaration,declarationText,declarationPin:pin(declarationText),
 envelope,envelopeText,envelopePin:ep,nativeRequest:hRequest,nativeRequestText:hRequestText,nativeRequestPin:pin(hRequestText),
 warmReceiptStaging:{path:receiptPath,...rp,mode:"0600",create_only:true,source:"whole warmReceipt input; normal actual ROOT qualification, no model execution"},
 input_files:16,input_bytes:declaration.total_bytes,
 authorization_scope:"ROOT must authenticate the original whole warm H/evidence and stage the complete qualification document create-only before this single new cold execution. No provider authentication, model, H call or retry occurs in this builder.",
 native_dispatches:0};
}
