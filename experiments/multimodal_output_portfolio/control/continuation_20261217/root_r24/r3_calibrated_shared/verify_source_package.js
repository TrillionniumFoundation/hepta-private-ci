function checkR3PhasePackage(x,I,B){
"use strict";
const names=[],need=(v,m)=>{if(!v)throw Error(m);names.push(m);};
const sort=v=>Array.isArray(v)?v.map(sort):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v;
const canon=v=>JSON.stringify(sort(v))+"\n",same=(a,b)=>canon(a)===canon(b);
const pins={"donor":"a55c69975db7ded262e44f5108c9a9bf193926ea","before_outer":"33c5eecace8403a02e7833c093b70a10f8895e25","outer_template":"1cab565bfea496a7478361c6aa6058418a1073ca","outer_delta":"24ad6edeca0003cd8dfd0cbf25fdb8589521dcc9","outer_factory":"6741805088dbd8c858745a03fd9eb85291bdcd9e","outer":"b6abc546b56bf175ea0943ebd0798bbea1f9aac0","builder":"1571d5c8a02fc12b84ebfbbd6cac3ccd6138b62b","original_core":"abb487def11865ce85d0bab604ab6531e1163ffd","extension":"6ec84c2c6034bedfab759d6353d907f039f1559a","core":"27a83e4f1de683f6315143cc554983ebfd31b722","before_caller":"ce7992290f53bfea2b3d0e01306784b68de2a9ed","caller_delta":"4370f442126d52549a334c4f749aea7d592209e1","caller":"8353e6e02519ed20360930ea549d5424b5757c9e","registration":"2f4de0b0678e831e2f89944071cbaca75b8d1e04","registration_builder":"2146fa53efea532144bc9191bb672aa3e9a38aa6","point_builder":"33a4cbc9446fa5e9edac873fff179294950a815d","gzip":"38b13cb405c5ef89e08c58ea056c236280edb3ea","points_vertex":"d35794f9c665046796266e7ea0d36f6320e2743d","points_simultaneous":"101eb6f9b2e818e066fc9ddea45ef8fcdcf3ec86","initial_vertex":"f6369df72af75df37b546231dcde1adfcc1a4321","initial_simultaneous":"77f39984ec94b6e13a96f557f85467ea1f2fc880","expansion_vertex":"32475a1c0551f634fb09fe9963f13c3f11706acf","expansion_vertex_inner":"c6f71a6c0cdc5fdb4da7669ccf9d5f5c9b72ec41","expansion_simultaneous":"d65c874f8bdfda2d6ffbf7ed7153b6cb08c6226a","expansion_simultaneous_inner":"1682ab314d995428e8ac17e75eda92ae50754996","pool_base64":"1197b3c265327083a173034d782ea31111e2c46b","baseline1_base64":"e4369f9f1b07bdceb86414fe74fc3816c43cedb3","science":"b69b4266a59f88b2f3204bb080a11dae852c3e4f","request":"85e650348c8ccafa2f175b2831905f24f7303763","config":"543c7dd5dd6539e3b8c5e674a72d4beccea77dd3","declaration":"c0025e063a471114299d42e1598ac3887f984005","base_outer":"325747ee4d317d7b2fd40ad59a2bbff11bb65027","design":"a32791676042ac3a57db28e7684a08cfb2ac7715"};
for(const [key,pin] of Object.entries(pins))need(I.pinText(x[key]).git_blob===pin,"whole "+key);
need(x.core===x.original_core+"\n\n"+x.extension,"frozen complete71983 B R1/R2 prefix");
const delta=JSON.parse(x.outer_delta);let code=x.before_outer;
need(delta.operations.length===75,"complete75 offset operations");
for(const [j,e] of delta.operations.entries()){
 need(code.slice(e.offset,e.offset+e.before.length)===e.before,"exact outer before span "+j);
 code=code.slice(0,e.offset)+e.after+code.slice(e.offset+e.before.length);
}
need(code===x.outer_template,"whole new transport template reconstructed");
for(const e of delta.operations.slice().reverse()){
 need(code.slice(e.offset,e.offset+e.after.length)===e.after,"exact outer reverse span "+e.offset);
 code=code.slice(0,e.offset)+e.before+code.slice(e.offset+e.after.length);
}
need(code===x.before_outer,"whole old transport restored");
const cd=JSON.parse(x.caller_delta);
function replaceSpans(source,edits,reverse){
 let t=source;
 for(const e of edits.slice().reverse()){
  const a=reverse?e.new_start:e.old_start,b=reverse?e.new_end:e.old_end,
   from=reverse?e.after:e.before,to=reverse?e.before:e.after;
  if(t.slice(a,b)!==from)throw Error("complete caller difference span");
  t=t.slice(0,a)+to+t.slice(b);
 }
 return t;
}
need(cd.edits.length===34&&replaceSpans(x.before_caller,cd.edits,false)===x.caller&&
 replaceSpans(x.caller,cd.edits,true)===x.before_caller,"all34 caller differences exactly invertible");
function fn(source,name){
 const start=source.indexOf("def "+name+"(");if(start<0)throw Error("missing helper "+name);
 const rest=source.slice(start),m=/\ndef [A-Za-z_][A-Za-z0-9_]*\(/.exec(rest.slice(1));
 return (m?rest.slice(0,m.index+2):rest).trimEnd();
}
for(const name of ["qfrac","finite_words","qpair","summarized","exact_seven_laws","verify_phase_tree",
 "verify_seven_assessment","original_exact_engine","exact_assessment_from_items","exact_whole_sphere","exact_gross_quality"])
 need(fn(x.outer,name)===fn(x.before_outer,name),"entire unchanged exact math helper "+name);
for(const name of ["need","check","sha","pin","canonical","stamp","load_support","hex64"])
 need(fn(x.caller,name)===fn(x.before_caller,name),"entire unchanged caller helper "+name);
for(const token of ['_BASE_PREPARE=prepare','exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())',
 'need(remaining()>=63','capture("R3_PHASE_CHILD",argv,ROOT/"work",60,environment)',
 'commands[0]["reaped"] is True','resource_receipt(ctx,commands[0])','postimages(ctx,report)'])
 need(x.outer.includes(token),"retained full capture/resource protocol "+token);
need(x.outer.includes(I.pinText(x.base_outer).sha256)&&x.base_outer.includes("os.WNOWAIT")&&
 x.base_outer.includes("SIGCHLD"),"whole qualified local capture and sole-leader reaping source");
const pairs=[JSON.parse(x.points_vertex),JSON.parse(x.points_simultaneous)];
need(x.pool_base64.endsWith("\n")&&!x.pool_base64.endsWith("\n\n")&&
 x.baseline1_base64.endsWith("\n")&&!x.baseline1_base64.endsWith("\n\n")&&
 pairs[1].initial_gzip_base64===x.baseline1_base64.slice(0,-1)&&
 pairs[1].expansion_gzip_base64===x.pool_base64.slice(0,-1),"actual complete original base64 carriers copied exactly");
const pointInputs=pairs.map((p,i)=>({initialBase64:p.initial_gzip_base64,
 initialQualificationText:i?x.initial_simultaneous:x.initial_vertex,expansionBase64:p.expansion_gzip_base64,
 expansionQualificationText:i?x.expansion_simultaneous:x.expansion_vertex,
 expansionInnerText:i?x.expansion_simultaneous_inner:x.expansion_vertex_inner}));
const made=eval("("+x.registration_builder+")")(x.caller,x.core,x.donor,pointInputs,I,B,x.gzip,x.point_builder);
need(made.registration_text===x.registration&&made.probe_requests.length===4,"complete actual-data registration recreated");
need(made.paired_points[0].points_text===x.points_vertex&&made.paired_points[1].points_text===x.points_simultaneous&&
 made.paired_points.every(p=>p.passed&&p.checks===15),"both full original paired gzip inputs recreated");
const final=eval("("+x.outer_factory+")")(x.registration,x.outer_template,x.caller,x.core,I);
need(final.source_text===x.outer&&!x.outer.includes("__R3_FINAL_"),"only two final metadata literals resolved from whole registration");
need(made.probe_requests[0].content===x.science,"first fixed scientific request reproduced");
const reg=JSON.parse(x.registration),budget=reg.scientific_budget;
need(budget.independent_training_probes===4&&budget.counterfamily_pool_phases_maximum===4&&
 budget.all_new_phases_maximum===8&&budget.new_baseline_phases===0&&
 budget.same_theta_beta_points_including_existing_initial_and_expansion_maximum===6&&
 budget.family_reports_per_price_pool_including_existing_sources_maximum===12,
 "finite four probes and maximum four comparison forwards, with existing points counted separately");
need(budget.backwards_per_training_phase===40&&budget.proxy_constraints_per_training_phase===24&&
 budget.proxy_model_methods_per_training_phase===216&&budget.proxy_codec_decodes_per_training_phase===24&&
 budget.actual_positive_gate_methods_including_diagnostics===344&&budget.actual_quality_calls_per_complete_forward===224&&
 budget.new_encoder_calls===0&&budget.new_encoder_VJP===0,"both objectives measured at equal declared work with true actual full-tree cost");
need(reg.update_subspace.words===136000&&same(reg.update_subspace.rows,[4000,12000])&&
 reg.update_subspace.all_other_parameter_bytes_frozen&&same(reg.trust_radius,["1","512"])&&
 same(reg.quality_guard_MSE,["1","1"])&&reg.rows_removed===0&&reg.coordinate_sweeps_maximum===64&&
 reg.coordinate_bisections===48,"shared head-only full-row bounded repair and explicit F64 trust");
need(same(reg.input_caps,{count:16,total_bytes:8388608,registration_bytes:8192,request_bytes:4096,
 paired_point_wrapper_bytes:131072,each_original_cohort_gzip_bytes:262144})&&
 reg.claims.original_R1_and_R2_changed===false&&reg.claims.integer_value_anchored_surrogate_not_actual_derivative&&
 reg.acceptance.HOLD_keeps_original_admitted_theta7_beta0_not_expansion,"private caps and exact original-admission distinction");

const build=eval("("+x.builder+")"),packets=[],roots=new Set();
for(const entry of made.probe_requests){
 const i=entry.probe_id,point=made.paired_points[Math.floor(i/2)];
 const p=build(entry.content,point.points_text,x.donor,x.outer,x.caller,x.core,x.registration,I);
 const h=JSON.parse(p.request_text),c=JSON.parse(p.config_text),r=JSON.parse(entry.content),mf=JSON.parse(c.declaration.content);
 need(p.input_count===16&&p.input_bytes===c.files.reduce((n,f)=>n+f.bytes,0)&&p.input_bytes<=8388608&&
 c.files.every(f=>Number.isInteger(f.bytes)&&f.bytes>0&&f.bytes<=4194304),"all whole private input sizes for probe "+i);
 need(p.root.endsWith("/ndu-r3-probe-v1-"+String(i).padStart(2,"0"))&&!roots.has(p.root),"one unique fixed probe root "+i);roots.add(p.root);
 need(r.allocation_family===reg.allocation_families[Math.floor(i/2)]&&same(r.scale,["1","1"])&&
 r.arm===reg.arms[i%2]&&same(r.beta,["1","64"])&&r.current_sha256===reg.expansion_checkpoint_sha256&&
 same(r.baseline,reg.source_initializers[r.allocation_family])&&same(r.expansion_source,reg.source_expansions[r.allocation_family]),
 "same rejected actual expansion and independent admitted comparator "+i);
 need(h.args[0]==="-I"&&h.args[1]==="-B"&&h.args[2]==="-c"&&h.args[3]===x.outer&&
 h.args[4]===p.config_pin.sha256&&h.stdin===p.config_text&&h.timeout_seconds===120&&
 h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15,
 "original actual backend entry and resource limits "+i);
 need(c.registration.content===x.registration&&c.caller.content===x.caller&&
 c.files.find(f=>f.name==="r1_core.py").content===x.core&&
 c.files.find(f=>f.name==="R3_REQUEST.json").content===entry.content&&
 c.files.find(f=>f.name==="R3_POINTS.json").content===point.points_text&&
 c.files.find(f=>f.name==="CURRENT.f32").source_path==="/home/qian-qi/HeptaRuntimeTasks/ndu-r2-probe-v1-00/work/R2_CANDIDATE.f32",
 "complete actual source, point and checkpoint wiring "+i);
 need(mf.total_bytes===p.input_bytes&&mf.files.length===16&&mf.owning_task===c.owning_task&&mf.is_private===true&&
 mf.files.every(f=>f.path===c.root+"/inputs/"+f.name&&c.files.some(z=>z.name===f.name&&z.bytes===f.bytes&&z.sha256===f.sha256)),
 "whole private declaration mapping "+i);
 for(const f of c.files)if("content" in f)need(I.pinText(f.content).bytes===f.bytes&&I.pinText(f.content).sha256===f.sha256,
 "whole inline source "+i+" "+f.name);
 need(p.config_pin.bytes<=524288&&I.pinText(entry.content).bytes<=4096&&
 I.pinText(point.points_text).bytes<=131072,"original bounded envelope and point wrapper "+i);
 packets.push({probe_id:i,input_bytes:p.input_bytes,root:p.root,science:p.science_request_pin,request:p.request_pin,config:p.config_pin});
 if(i===0)need(p.request_text===x.request&&p.config_text===x.config&&p.declaration_text===x.declaration,"complete first native packet exact");
}
const base=JSON.parse(x.science),bad=[];
for(const [name,change] of [
 ["unknown fifth probe",r=>{r.probe_id=4;}],
 ["using original theta as expansion",r=>{r.current_sha256=reg.common_checkpoint_sha256;}],
 ["beta zero replacing rejected expansion",r=>{r.beta=["0","1"];}],
 ["unregistered training price",r=>{r.scale=["1","2"];}],
 ["promoting expansion to admitted baseline",r=>{r.baseline.bytes=r.expansion_source.bytes;r.baseline.sha256=r.expansion_source.sha256;}],
 ["wrong actual source receipt",r=>{r.expansion_source.actual_receipt_sha256="a".repeat(64);}],
 ["unregistered history field",r=>{r.prior_steps=[];}],
 ["cross-family probe origin",r=>{r.allocation_family="simultaneous_dyadic16";}]
]){
 const r=JSON.parse(canon(base));change(r);let rejected=false;
 try{build(canon(r),x.points_vertex,x.donor,x.outer,x.caller,x.core,x.registration,I);}catch(_){rejected=true;}
 need(rejected,"synthetic structural rejection: "+name);bad.push(name);
}
let wrongWrapper=false;
try{build(x.science,x.points_simultaneous,x.donor,x.outer,x.caller,x.core,x.registration,I);}catch(_){wrongWrapper=true;}
need(wrongWrapper,"complete wrong-family actual point wrapper rejected");
const pool={...base,phase:"pool_train",allocation_family:"simultaneous_dyadic16",arm:null,
 baseline:null,expansion_source:null,points:null,current_sha256:"a".repeat(64),pool_origin:{
 probe_id:0,family:"adaptive_vertex",arm:"mean",scale:["1","1"],candidate_checkpoint_sha256:"a".repeat(64),
 candidate_beta:["1","64"],actual_receipt_sha256:"b".repeat(64),report_sha256:"c".repeat(64),actual_candidate_complete:true}};
const pp=build(canon(pool),null,x.donor,x.outer,x.caller,x.core,x.registration,I);
need(pp.input_count===15&&pp.point_source_paths.current.endsWith("/ndu-r3-probe-v1-00/work/R3_CANDIDATE.f32")&&
 pp.point_source_paths.paired_point_wrapper===null,"synthetic comparison transport only; no future actual candidate claimed");
for(const token of [
 'accepted=all_prices_eligible and strict and media_improved',
 'gross_delta["fine64_q"]>0',
 'step["proposal"]["whole_original_sphere"]==candidate_ball',
 'next_sha=sha(candidate) if accepted else _COMMON_SHA',
 'next_beta=beta if accepted else ["0","1"]',
 'record["actual_integer_MSE_margins"]==[qpair(v) for v in margins]',
 'record["actual_terminal_Q32"]==[qpair(v) for v in phi]',
 'record["objective_frozen_actual_leaf_masses"]==[qpair(v) for v in laws["fine64_q"]]',
 'step["public_field_comparison"]==exact_public_comparison'])
 need(x.outer.includes(token),"frozen outer mathematical admission "+token);
return{schema:"hepta.r3.phase-package-check.v1",passed:true,checks:names.length,check_names:names,
 input_pins:Object.fromEntries(Object.keys(pins).map(k=>[k,I.pinText(x[k])])),
 pair_input_checks:made.paired_points.map(p=>({family:p.family,checks:p.checks,points:p.points_pin,inputs:p.inputs})),
 probe_packets:packets,synthetic_rejections:bad,synthetic_pool_is_not_actual_candidate:true,
 full_original_parameter_ball_and_96_actual_constraints_preserved:true,
 original_admitted_and_rejected_expansion_distinct:true,
 native_execution_performed:false,compile_or_resource_success_claimed:false,
 independent_actual_receiver_and_full_media_cold_still_required:true};
}