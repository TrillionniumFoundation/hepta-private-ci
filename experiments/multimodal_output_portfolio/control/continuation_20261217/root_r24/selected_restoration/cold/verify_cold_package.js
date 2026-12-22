function checkJ2ColdPackage(input,I){
"use strict";
const checks=[],need=(v,name)=>{checks.push({name,passed:!!v});if(!v)throw Error(name);};
const p3=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const fixed={caller:"19bd2ed74c15050d2f6587aa381dc26e1a29ab96",outer:"c39dc6d0fbd02c28e28f7c776b27c5a6dcfffb65",
 registration:"d21a06109952190af4c8a5beba552263a5559216",builder:"03889e46e682e75147d90e5727e82be9cc558ee9",
 complete:"ae93063b2945068891dffc5265e778c014c5d5a0",media:"7a0a736fd663de215cc1d3d0163e5cab044bd6a7",
 codec:"a32dc71ad69281bf498c947013541253c5dc2da1",warm:"6637440c06470b4b1d733874f7710835e1b2c82a",
 math:"bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f",gzip:"12e222b5b90ed8907c64b1f09ef0d65212f96904",
 adapter:"aaf813a7d9b1ec985d93a74096bfc5412e8969cb",base:"325747ee4d317d7b2fd40ad59a2bbff11bb65027",
 originalCaller:"b84f782af6667c5a352fd30288e1f5057972b38b",originalCore:"2be8759629d71968068dab975ae034ed01e9678c"};
for(const [k,p] of Object.entries(fixed))need(I.pinText(input[k]).git_blob===p,"full ordinary Git source "+k);
for(const k of ["builder","complete","media","codec","warm","math","gzip","adapter"])need(typeof eval("("+input[k]+")")==="function","JavaScript function syntax "+k);
const r=JSON.parse(input.registration),C=eval("("+input.codec+")")(I),build=eval("("+input.builder+")");
need(r.family_id==="J2_cold_forward_qualification_v1"&&r.scope.original_study_changed===false&&r.scope.qualification_only===true,"independent qualification scope");
need(r.qualification_caller.git_blob===fixed.caller&&r.original_sources.caller===fixed.originalCaller&&r.original_sources.selected_core===fixed.originalCore,"unchanged original science with separate observing harness");
need(I.utf8("HEPTAJ2COLDv1\0\0\0").length===16&&r.media.magic_hex===Array.from(I.utf8("HEPTAJ2COLDv1\0\0\0"),x=>x.toString(16).padStart(2,"0")).join(""),"exact16-byte media framing");
const modalityMax=[63,3172,32044,12616],perContext=19*modalityMax.reduce((a,b)=>a+b,0),
 shard=16+4*(76*8+perContext),all=2*shard;
need(perContext===910005&&shard===3642468&&all===7284936,"complete worst-case76-payload arithmetic");
need(shard<4194304&&all+32768===7317704&&7317704<7340032,"unchanged4MiB each and7MiB total strict cap");
need(r.media.maximum_shard_bytes===shard&&r.media.maximum_media_bytes===all&&r.media.result_cap===32768&&
 r.media.maximum_total_outputs_bytes===7317704&&r.media.existing_science_output_cap===7340032,"registration exact output bounds");
need(4740050+262144+2097152+65536+16384===7181266&&7181266<8388608&&r.inputs.max_files===16&&r.inputs.maximum_declared_worst_case_bytes===7181266,"whole16-input declared byte cap");
need(JSON.stringify(r.resources)===JSON.stringify({science_CPU_wall:[33,43],publication_CPU_wall:[38,48],child_CPU:[45,46],child_wall:60,
 child_AS:1073741824,child_FSIZE:4194304,child_NOFILE:64,child_CORE:0,affinity:[0],nice_minimum:15,additional_H_memory:536870912,additional_H_CPU_percent:100}),"all original scientific/host limits unchanged");
need(input.caller.includes('j2.evaluate_train(model,packets,r["route"],check,sink)')&&
 input.caller.includes('j2.assess_price_family(items,r["route"],check)')&&
 input.caller.includes('original.validate_registration(')&&input.caller.includes('parameters_equal=unchanged==current'),"existing frozen core entry and complete unchanged checkpoint");
need(input.caller.includes('0<=len(raw)<=32768')&&input.caller.includes('(mode==0 or len(raw)>0)')&&
 C.decode(0,new Uint8Array(),"empty UTF8 qualification boundary").length===0,"legal empty text retained without allowing empty numeric media");
need(input.caller.includes('"actual_root_state_f32_hex":audit["nodes"][0]["state_f32_hex"]')&&
 input.caller.includes('"historical_warm_raw_bytes_available":False')&&
 input.caller.includes('"independent_full_media_decode_pending":True'),"literal public root and honest historical-media scope");
need(input.outer.includes('_BASE_PREPARE=prepare')&&input.outer.includes('ctx=_BASE_PREPARE(c,raw,source,report)')&&
 input.outer.includes('capture("J2_COLD_CHILD",argv,ROOT/"work",60,environment)')&&
 !/^def capture\(/m.test(input.outer)&&!/^def postimages\(/m.test(input.outer)&&!/^def resource_receipt\(/m.test(input.outer),
 "unchanged sole-reaper capture/resource/postimage implementation reused by import");
need(input.outer.includes('CALLER=(23504,"638d54735c5627522deef69b6f5e1bf4a9212b6be9c32fb9474548c11efae2b3")')&&
 input.outer.includes('code,stdout,stderr=capture(')&&input.outer.includes('postimages(ctx,report)'),"actual isolated qualifier launch and full input re-read");
need(input.complete.includes('if(nativeMatch&&media.report.all_media_quality_history_equal)')&&
 input.complete.includes('cold_qualified:qualified')&&input.complete.includes('coldFamily=null')&&
 input.complete.includes('original_warm_generated_raw_byte_arrays_unavailable:true'),"completed mismatch is not a qualified/partially averaged result");
need(input.media.includes('C.decode(p.mode,p.raw')&&input.media.includes('C.quality(')&&
 input.media.includes('C.publicDigest(')&&input.media.includes('exact_modal_quality_values_compared:2336'),"literal bytes independently decoded/scored and histories rebuilt");
const adapter=eval("("+input.adapter+")")(I,input.math);
need(adapter.math_body_unchanged&&adapter.only_change.includes("terminal return export"),"existing exact math adapter leaves all primitive bodies unchanged");
const rows=[];
need(input.routes.length===4&&JSON.stringify(input.routes.map(x=>x.route))===JSON.stringify(r.route_order),"complete fixed four-route qualification set");
for(const routeInput of input.routes){
 const args={originalNativeRequest:routeInput.originalNativeRequest,warmReceipt:routeInput.warmReceipt,
 caller:input.caller,outer:input.outer,registration:input.registration},b=build(args,I);
 need(b.route===routeInput.route&&b.nativeRequestText===routeInput.nativeRequest,"exact complete generated route request "+b.route);
 need(b.envelopeText===routeInput.envelope&&b.scientificRequestText===routeInput.scientificRequest&&
 b.declarationText===routeInput.declaration,"whole route envelope/request/manifest "+b.route);
 need(b.input_files===16&&b.input_bytes<=7181266&&b.envelopePin.bytes<=524288,"same actual whole input bounds "+b.route);
 need(b.nativeRequest.cpu_quota_percent===100&&b.nativeRequest.memory_max_bytes===536870912&&b.nativeRequest.nice===15&&
 b.nativeRequest.timeout_seconds===120&&b.nativeRequest.args[0]==="-I"&&b.nativeRequest.args[1]==="-B",
 "unchanged original outer H limits and isolated entry "+b.route);
 const names=b.envelope.files.map(x=>x.name);
 need(!names.includes("THETA0.f32")&&!names.includes("J1_BASELINE.json.gz")&&
 names.includes("CURRENT.f32")&&names.includes("BANK_ORIGINALS.tar.gz")&&names.includes("J2_ORIGINAL_CALLER.py"),
 "qualification-only inputs preserve forward bytes and use prior complete sphere proof "+b.route);
 for(const row of b.envelope.files){
  need(row.bytes>=0&&row.bytes<=4194304&&/^[A-Za-z0-9_.-]+$/.test(row.name),"bounded ordinary private row "+b.route+"/"+row.name);
  if("content" in row){const p=I.pinText(row.content);need(p.bytes===row.bytes&&p.sha256===row.sha256,"full inline content "+b.route+"/"+row.name);}
 }
 const receipt=JSON.parse(routeInput.warmReceipt);
 need(receipt.passed&&receipt.route===b.route&&receipt.whole_original_sphere.inside,"actual full prior receipt required "+b.route);
 rows.push({route:b.route,request:b.nativeRequestPin,envelope:b.envelopePin,input_count:16,input_bytes:b.input_bytes,
  warm_receipt:I.pinText(routeInput.warmReceipt),original_warm_logical_eligible:receipt.logical_eligible});
}
const good=input.routes[0],baseArgs={originalNativeRequest:good.originalNativeRequest,warmReceipt:good.warmReceipt,
 caller:input.caller,outer:input.outer,registration:input.registration};
const cases=[
 ["modified caller",{...baseArgs,caller:input.caller+"\n"}],
 ["modified original request",{...baseArgs,originalNativeRequest:good.originalNativeRequest+" "}],
 ["unqualified warm receipt",(()=>{const r=JSON.parse(good.warmReceipt);r.passed=false;return {...baseArgs,warmReceipt:JSON.stringify(r)};})()],
 ["wrong same-model pin",(()=>{const r=JSON.parse(good.warmReceipt);r.current.sha256="0".repeat(64);return {...baseArgs,warmReceipt:JSON.stringify(r)};})()],
 ["over-cap actual warm file",(()=>{const r=JSON.parse(good.warmReceipt);r.audit_gzip.bytes=2097153;return {...baseArgs,warmReceipt:JSON.stringify(r)};})()]
];
for(const [name,args] of cases){let rejected=false;try{build(args,I);}catch(_){rejected=true;}need(rejected,"JS-only synthetic admission rejection: "+name);}
return{schema:"hepta.j2.cold-source-package-check.v1",passed:true,checks:checks.length,rows,synthetic_rejections:cases.length,
 exact_media_bounds:{max_each:shard,max_media:all,max_result:32768,max_all:all+32768},
 javascript_functions_parsed:8,original_math_bodies_unchanged:true,
 actual_cold_completed_record_replayed:false,new_native_calls:0,new_model_calls:0,H_calls:0,refs_changed:0,
 scope:"Only source/whole-package identity, exact byte/count arithmetic and declared JS-only rejection tests. Python compilation, real cold forward, resource outcomes and actual whole-record cold acceptance remain ROOT/native work."};
}
