function buildJ2ColdRequest(input,I){
"use strict";
const pins={identity:"89be1ea1628cac4b4c4a0c82abfdea1d0a424ca6",selected_overwrite:"9fbf6e5107f4c4449f1b3decf94b6f71eddc535c",selected_residual_quarter:"8fea688ddff729678741047818966ec6f9d42d51",numeric_identity_text_head:"035b40e516f535a477d7b65b4210651608eee5b3"};
function need(v,m){if(!v)throw Error(m);}
const native=JSON.parse(input.originalNativeRequest),original=JSON.parse(native.stdin),route=original.route,index=Object.keys(pins).indexOf(route);
need(index>=0&&I.pinText(input.originalNativeRequest).git_blob===pins[route],"complete frozen original route request");
need(I.pinText(input.caller).git_blob==="19bd2ed74c15050d2f6587aa381dc26e1a29ab96"&&
 I.pinText(input.outer).git_blob==="c39dc6d0fbd02c28e28f7c776b27c5a6dcfffb65"&&
 I.pinText(input.registration).git_blob==="d21a06109952190af4c8a5beba552263a5559216","complete reviewed cold qualification sources");
const receipt=JSON.parse(input.warmReceipt),rp=I.pinText(input.warmReceipt),registration=JSON.parse(input.registration),regp=I.pinText(input.registration);
need(receipt.schema==="hepta.j2.completed-route-independent.v1"&&receipt.passed===true&&receipt.route===route&&
 receipt.request.git_blob===pins[route]&&receipt.all_output_bytes_received_and_verified===true&&
 receipt.scientific_status==="ROUTE_COMPLETE"&&receipt.whole_original_sphere.inside===true,"whole ROOT-frozen completed independent warm result");
need(rp.bytes<=65536&&receipt.cohort_gzip.bytes<=262144&&receipt.audit_gzip.bytes<=2097152,"unchanged bounded warm evidence");
need(receipt.current.git_blob==="6e23126d078e4eadb22154bd8598bcd25d83f877"&&
 registration.family_id==="J2_cold_forward_qualification_v1"&&
 registration.qualification_caller.git_blob===I.pinText(input.caller).git_blob,"same complete checkpoint and independent qualification registration");
const scientific=original.files.find(x=>x.name==="J2_REQUEST.json"),current=original.files.find(x=>x.name==="CURRENT.f32");
need(current.bytes===receipt.current.bytes&&current.sha256===receipt.current.sha256,"same actual whole parameter bytes");
const request={schema:"hepta.j2.cold-forward-request.v1",family_id:"J2_cold_forward_qualification_v1",route,
 runtime:original.runtime,study_request_sha256:scientific.sha256,current_checkpoint_sha256:receipt.current.sha256,
 qualification_registration:{content:input.registration,...regp},
 warm:{native_job:receipt.native_job,native_request_git:pins[route],receipt:rp,cohort:receipt.cohort_gzip,audit:receipt.audit_gzip}};
const requestText=JSON.stringify(request,null,2)+"\n";
function row(name,content){const p=I.pinText(content);return{name,bytes:p.bytes,sha256:p.sha256,content};}
const files=original.files.filter(x=>!["THETA0.f32","J1_BASELINE.json.gz","J1_BASELINE_RECEIPT.json"].includes(x.name)).map(x=>JSON.parse(JSON.stringify(x)));
files.push(row("J2_ORIGINAL_CALLER.py",original.caller.content),
 {name:"WARM_COHORT.json.gz",bytes:receipt.cohort_gzip.bytes,sha256:receipt.cohort_gzip.sha256,source_path:original.root+"/work/J2_COHORT.json.gz"},
 {name:"WARM_AUDIT.json.gz",bytes:receipt.audit_gzip.bytes,sha256:receipt.audit_gzip.sha256,source_path:original.root+"/work/J2_AUDIT.json.gz"},
 row("WARM_RECEIPT.json",input.warmReceipt),row("COLD_REQUEST.json",requestText));
const root="/home/qian-qi/HeptaRuntimeTasks/ndu-j2-cold-qualification-v1-"+String(index).padStart(2,"0"),owning="ndu-j2-cold-"+route.replace(/_/g,"-")+"-v1";
const declaration={schema:"hepta-private-input-manifest-v1",owning_task:owning,is_private:true,license_name:"Proprietary",
 total_bytes:files.reduce((n,x)=>n+x.bytes,0),files:files.map(x=>({name:x.name,path:root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
need(files.length===16&&new Set(files.map(x=>x.name)).size===16&&declaration.total_bytes<=7181266&&
 files.every(x=>x.bytes<=4194304)&&I.pinText(requestText).bytes<=16384,"full16 exact bounded private inputs");
const declarationText=JSON.stringify(declaration,null,2)+"\n";
const envelope={...original,schema:"hepta.J2.rog-cold-envelope.v1",root,route,owning_task:owning,
 run_nonce:I.sha256(I.utf8("J2 cold forward qualification v1 "+route+" "+regp.sha256+" "+rp.sha256)).slice(0,32),
 outer_source:I.pinText(input.outer),files,caller:{content:input.caller,...I.pinText(input.caller)},
 registration:{content:input.registration,...regp},declaration:{content:declarationText,...I.pinText(declarationText)}};
const envelopeText=JSON.stringify(envelope,null,2)+"\n",ep=I.pinText(envelopeText);
need(ep.bytes<=524288,"same bounded complete outer envelope");
const hRequest={...native,args:["-I","-B","-c",input.outer,ep.sha256],stdin:envelopeText,
 idempotency_key:"ndu-j2-cold-forward-v1-"+ep.sha256.slice(0,24)},hRequestText=JSON.stringify(hRequest,null,2)+"\n";
return{route,scientificRequest:request,scientificRequestText:requestText,scientificRequestPin:I.pinText(requestText),
 declaration,declarationText,declarationPin:I.pinText(declarationText),envelope,envelopeText,envelopePin:ep,
 nativeRequest:hRequest,nativeRequestText:hRequestText,nativeRequestPin:I.pinText(hRequestText),
 input_files:16,input_bytes:declaration.total_bytes,
 authorization_scope:"ROOT must independently authenticate the original warm full receipt before dispatch. The constructor binds its whole body; it performs no native call, no provider authentication and no retry.",
 native_dispatches:0};
}