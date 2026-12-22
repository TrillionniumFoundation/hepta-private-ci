function checkR1BaselinePackage(input,I){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const can=v=>JSON.stringify((function w(x){return Array.isArray(x)?x.map(w):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,w(x[k])])):x;})(v));
const same=(a,b)=>can(a)===can(b);
const fn=(s,n)=>{const a=s.indexOf("def "+n+"(");need(a>=0,"function "+n);const b=s.indexOf("\ndef ",a+4);return s.slice(a,b<0?s.length:b);};
const expected={registration_builder:"c5c2302d7510e46be43c4ddc564881896289606d",packet_builder:"2e8ee4af96621ffa4b59f45183d0b06c68a4e96d",
outer:"7cf57b6edf9b95e370b004f15479d835e2bcedc1",base_outer:"325747ee4d317d7b2fd40ad59a2bbff11bb65027",
donor_outer:"549c027c658ea7c0b947ec5f4174fa52e3a7c6f2",donor_request:"89be1ea1628cac4b4c4a0c82abfdea1d0a424ca6",
reviewed_core:"240ed911e4d0e587d6fa4602fad251639ec22d35",training_extension:"c2966f496e63a63d8400d232582ddba7b6f8e5f8"};
for(const[k,p]of Object.entries(expected))need(I.pinText(input[k]).git_blob===p,"complete input "+k);
need(input.texts["r1_core.py"]===input.reviewed_core+"\n\n"+input.training_extension,"original reviewed producer prefix unchanged");
const reg=eval("("+input.registration_builder+")")(input.texts,input.originalScience,I);
need(I.pinText(reg.registration_text).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca","whole exact registration");
need(same(reg.registration.limits,{science_cpu_wall:[33,43],publication_cpu_wall:[38,48],CPU:[45,46],AS:[1073741824,1073741824],
FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0],affinity:[0],nice_minimum:15,outer_H_memory_max:536870912,child_wall_seconds:60,outer_H_wall_seconds:120}),"unchanged real resource contract");
need(same(reg.registration.price_grid,[["1","1"],["1","2"],["1","4"]])&&same(reg.registration.fees,[["5","32"],["25","64"],["39","64"]]),"all original prices and fees");
need(same(reg.registration.gate_grid,[["0","1"],["1","64"],["1","32"],["1","16"],["1","8"]]),"full predeclared restoration gate grid");
need(same(reg.registration.step_sizes,[["1","256"],["1","512"],["1","1024"],["1","2048"]]),"original unchanged finite proposal steps");
const claims=reg.registration.claims;
for(const k of ["first_generation_supported","original_studies_changed","zero_gate_numeric_gradient_claimed","EVAL_used_for_training_or_selection",
"EVAL_actual_execution_in_this_registration","global_optimum_claimed","physical_fractional_compute_claimed","CPU_calibrated_prices_claimed"])
need(claims[k]===false,"explicitly unclaimed "+k);
for(const k of ["restoration_only","target_free_inference","text_copied","original_theta0_ball_preserved","actual_all96_and_original_domain_gates",
"strong_adaptive_vertex_comparison","prior_receipt_authentication_by_ROOT","UNKNOWN_not_closed","future_locked_EVAL_and_full_media_cold_pending"])
need(claims[k]===true,"fixed science boundary "+k);
need(reg.registration.scientific_budget.training_phases===2*3*2*4&&reg.registration.scientific_budget.all_phases_maximum===2+48+48,"finite same-budget families");
need(reg.registration.scientific_budget.same_theta_candidates_per_price_maximum===1+2*2*4&&reg.registration.scientific_budget.family_reports_per_price_pool_maximum===2*17,"same-theta strong finite comparison");
need(reg.registration.scientific_budget.actual_zero_gate_methods_including_diagnostics===8*13+96&&
reg.registration.scientific_budget.actual_positive_gate_methods_including_diagnostics===8*31+96&&
reg.registration.scientific_budget.proxy_model_methods_per_training_phase===8+24+24+16+144,"complete actual/proxy method arithmetic");
const build=eval("("+input.packet_builder+")");
const packets=[0,1].map(i=>build(i,input.donor_request,reg,input.texts,input.outer,I));
const requestPins=["a55c69975db7ded262e44f5108c9a9bf193926ea","12d7786b4843e2d87f962a17508e66582e8830e0"];
const cfgPins=["25e55576b29e3089289523e8e0ac4597fa0772d5","bb12ac15bf95fc9c0510359385a53a5ff7afce3d"];
for(let i=0;i<2;i++){
const p=packets[i],h=JSON.parse(p.request_text),c=JSON.parse(p.config_text),d=JSON.parse(p.declaration_text);
need(p.request_pin.git_blob===requestPins[i]&&p.config_pin.git_blob===cfgPins[i],"whole predeclared native envelope");
need(same(h,JSON.parse(input.requests[i]))&&same(c,JSON.parse(input.configs[i])),"entire independent packet reconstruction");
need(h.args.length===5&&same(h.args.slice(0,3),["-I","-B","-c"])&&h.args[3]===input.outer&&h.args[4]===p.config_pin.sha256,"whole actual source args");
need(h.stdin===p.config_text&&h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15,"native full stdin and outer limits");
need(h.idempotency_key==="ndu-r1-beta0-v1-"+p.config_pin.sha256.slice(0,24),"fixed unique dispatch key");
need(c.caller.content===input.texts.caller&&c.registration.content===reg.registration_text&&same(c.runtime,reg.registration.runtime),"fixed actual science/runtime");
need(p.input_count===15&&p.input_bytes===[8108959,8108965][i]&&d.total_bytes===p.input_bytes&&d.files.length===15,"whole fifteen-file declaration");
need(c.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r1-byte-anchor-baseline-v1-"+String(i).padStart(2,"0"),"separate immutable original baseline root");
let sum=0;
for(const r of c.files){
sum+=r.bytes;need(r.bytes>0&&r.bytes<=4194304,"unchanged per-file cap");
const m=d.files.find(x=>x.name===r.name);
need(same(m,{name:r.name,path:c.root+"/inputs/"+r.name,bytes:r.bytes,sha256:r.sha256}),"complete path/size/hash manifest row");
if("content"in r){const actual=I.pinText(r.content);need(actual.bytes===r.bytes&&actual.sha256===r.sha256,"whole inline bytes");}
else need(r.source_path==="/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/"+r.name,"observed original path without fictitious recovery");
}
need(sum===p.input_bytes&&sum<=8388608,"whole aggregate private bound");
const science=JSON.parse(c.files.find(r=>r.name==="R1_REQUEST.json").content);
need(science.phase==="baseline_train"&&same(science.beta,["0","1"])&&science.current_sha256===reg.registration.common_checkpoint_sha256&&
science.baseline===null&&science.arm===null&&science.step===null&&science.pool_origin===null&&science.prior_steps.length===0,"only a true zero-step common initializer");
need(science.allocation_family===p.family&&science.registration_sha256===p.registration_pin.sha256,"proper family/reg binding");
}
need(packets[0].request_pin.sha256!==packets[1].request_pin.sha256&&packets[0].root!==packets[1].root,"no cross-family task reuse");
need(8104220+8192+4096+262144===8378652&&8378652<=8388608,"future one-baseline16-file maximum within original private cap");
need(3308492+262144+2097152+1048576<=7340032,"whole future scientific artifact caps fit original aggregate");
for(const n of ["qfrac","finite_words","qpair","summarized"])
need(fn(input.outer,n).trimEnd()===fn(input.donor_outer,n).trimEnd(),"unchanged borrowed literal/rational helper "+n);
need(!input.outer.includes("def capture(")&&!input.outer.includes("def child_limits(")&&
input.outer.includes('exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())')&&
input.outer.includes(expected.base_outer),"accepted capture/base is whole-byte imported, not reconstructed");
need(input.base_outer.includes("WORK_SECONDS,PUBLICATION_SECONDS=90,110")&&
input.outer.includes('capture("R1_CHILD",argv,ROOT/"work",60,environment)')&&
input.outer.includes("resource_receipt(ctx,commands[0])"),"same actual deadline/reap/resource receipt connection");
need(input.outer.includes('all(row[k]==0 for k in ("head_calls","primitive_emit_calls","changed_integer_coordinates","integer_delta_square_sum"))')&&
input.outer.includes('row["primitive_decode_calls"]==0')&&input.outer.includes('"media_improvement_claimed":False'),"literal zero gate and no counterfeit media gain");
need(input.outer.includes("for j in range(7)")&&input.outer.includes('"all seven physical leaves without lost mass"')&&
input.outer.includes("expected_fees[law]")&&input.outer.includes('len(children)==8'),"complete actual law/fees/tied histories");
need(input.outer.includes('a["eligible"]==(not bad and passed and control)')&&
input.outer.includes('inner["logical_eligible"]==gates[0]["eligible"]'),"scientific eligibility is observed");
need(input.outer.includes("independent JS mathematical and cold-media replay remain separate")&&
input.outer.includes("original_native_terminal_and_ROOT_whole_reception_required_before_route_closure"),"source/pin success does not certify actual cold or terminal");
const rejected=[];
function reject(name,action){let caught=false;try{action();}catch(e){caught=true;}need(caught,name);rejected.push(name);}
reject("wrong family index",()=>build(2,input.donor_request,reg,input.texts,input.outer,I));
reject("changed old donor",()=>build(0,input.donor_request+" ",reg,input.texts,input.outer,I));
reject("changed scientific source",()=>build(0,input.donor_request,reg,{...input.texts,caller:input.texts.caller+" "},input.outer,I));
reject("changed operational source",()=>build(0,input.donor_request,reg,input.texts,input.outer+" ",I));
reject("changed preregistration",()=>build(0,input.donor_request,{...reg,registration_text:reg.registration_text+" "},input.texts,input.outer,I));
return{schema:"hepta.r1.baseline-package-source-check.v1",checks,passed:true,registration:reg.registration_pin,
packet_builder:I.pinText(input.packet_builder),registration_builder:I.pinText(input.registration_builder),outer:I.pinText(input.outer),
sources:Object.fromEntries(Object.entries(input.texts).map(([k,v])=>[k,I.pinText(v)])),
packets:packets.map(p=>({family:p.family,root:p.root,input_count:p.input_count,input_bytes:p.input_bytes,request:p.request_pin,config:p.config_pin})),
synthetic_rejections:rejected,tests_are_pure_JS_source_and_packet_checks:true,Python_or_H_execution:false,
actual_new_R1_baseline_verified:false,full_math_and_cold_media_pending:true,refs_changed:0};
}