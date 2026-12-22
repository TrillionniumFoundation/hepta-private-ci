function checkR2PhasePackage(x,I){
"use strict";
const checks=[],need=(ok,name)=>{if(!ok)throw Error(name);checks.push(name);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const canonical=v=>JSON.stringify(sorted(v))+"\n",same=(a,b)=>canonical(a)===canonical(b);
const fn=(s,n)=>{const i=s.indexOf("def "+n+"(");if(i<0)throw Error("missing Python function "+n);let t=s.slice(i),m=t.slice(1).search(/\ndef |\nfrom |\nimport |\nif __name__/);return m<0?t:t.slice(0,m+1);};
const pins={donor:"a55c69975db7ded262e44f5108c9a9bf193926ea",before_outer:"f9d86f78d5f070648dabe18edc6e0cae009050ad",
outer:"33c5eecace8403a02e7833c093b70a10f8895e25",outer_delta:"2a7feb005c0dc6f230403cb117717b95d1bc9308",
builder:"cb53ab07e1841395f22fa409b287ccd862731cfd",original_core:"9a480465de6b758b134d53975068468d779428ab",
extension:"60ca2b39451bdb64335970fc7267f31c0157362e",core:"abb487def11865ce85d0bab604ab6531e1163ffd",
caller:"ce7992290f53bfea2b3d0e01306784b68de2a9ed",registration:"1365d762e94c2320556405cad1b18b24b7ad926f",
registration_builder:"0302417cd5cd9fb4d52edaef1cd0763811b48c97",initial_vertex:"f6369df72af75df37b546231dcde1adfcc1a4321",
initial_simultaneous:"77f39984ec94b6e13a96f557f85467ea1f2fc880",science:"bd2900e525cfdf41898eab8aa492bc321d329338",
request:"a2eccb64dadbdd2f7aab503a4bcf36d939207e26",config:"afc22a3c12bbe0e693d3a9c002faa6e3f03e1ce9",
declaration:"148dc0a46793c0defc729ff8ef1fa2ab419256f4",base_outer:"325747ee4d317d7b2fd40ad59a2bbff11bb65027"};
for(const [name,sha] of Object.entries(pins))need(I.pinText(x[name]).git_blob===sha,"whole "+name);
need(x.core===x.original_core+"\n\n"+x.extension,"complete frozen original R1 core prefix");
const delta=JSON.parse(x.outer_delta);let value=x.before_outer;
need(delta.edits.length===49,"complete finite outer delta");
for(let j=0;j<delta.edits.length;j++){
 const raw=delta.edits[j],e=Array.isArray(raw)?{before:raw[0],after:raw[1]}:raw;
 const count=value.split(e.before).length-1;
 need(count===(e.all?e.count:1),"outer edit "+j+" complete expected occurrences");
 value=e.all?value.split(e.before).join(e.after):value.replace(e.before,e.after);
}
need(value===x.outer,"whole new outer exact reconstruction");
for(const n of ["qfrac","finite_words","qpair","summarized","exact_seven_laws","verify_phase_tree",
 "verify_seven_assessment","original_exact_engine","exact_assessment_from_items","exact_whole_sphere"])
need(fn(x.outer,n)===fn(x.before_outer,n),"unchanged complete original math "+n);
need(x.outer.includes('_BASE_PREPARE=prepare')&&x.outer.includes('_BASE_RAW=')&&
x.outer.includes('exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())')&&
x.outer.includes(I.pinText(x.base_outer).sha256),"same actually qualified capture library whole input");
for(const s of ['need(remaining()>=63','capture("R2_PHASE_CHILD",argv,ROOT/"work",60,environment)',
'commands[0]["reaped"] is True','resource_receipt(ctx,commands[0])','postimages(ctx,report)',
'os.WNOWAIT','SIGCHLD'])need(x.outer.includes(s)||x.base_outer.includes(s),"preserved resource/capture admission "+s);
const reg=JSON.parse(x.registration),buildReg=eval("("+x.registration_builder+")");
const rebuilt=buildReg(x.caller,x.core,x.donor,x.initial_vertex,x.initial_simultaneous,I);
need(rebuilt.registration_text===x.registration&&rebuilt.probe_requests.length===12,"complete registration from actual initializer receipts");
need(rebuilt.probe_requests[0].content===x.science,"first fixed scientific request exact");
need(reg.scientific_budget.independent_training_probes===12&&reg.scientific_budget.counterfamily_pool_phases_maximum===12&&
reg.scientific_budget.all_phases_maximum===24&&reg.scientific_budget.new_baseline_phases===0,"finite independent R2 phase budget");
need(reg.scientific_budget.backwards_per_training_phase===32&&reg.scientific_budget.proxy_constraints_per_training_phase===24&&
reg.scientific_budget.proxy_model_methods_per_training_phase===216&&reg.scientific_budget.proxy_codec_decodes_per_training_phase===24,
"equal finite objective and constraint-gradient budget");
need(reg.scientific_budget.actual_positive_gate_methods_including_diagnostics===344&&
reg.scientific_budget.actual_quality_calls_per_complete_forward===224,"complete actual all-leaf verification budget");
need(reg.update_subspace.words===136000&&same(reg.update_subspace.rows,[4000,12000])&&
reg.update_subspace.all_other_parameter_bytes_frozen&&same(reg.trust_radius,["1","256"]),"declared common shared-head subspace");
need(reg.claims.original_R1_registration_changed===false&&reg.claims.finite_float_dual_gap_is_estimated===true&&
reg.claims.frozen_proxy_history_is_not_actual_new_history===true,"explicit original-study and finite-approximation boundaries");
const build=eval("("+x.builder+")"),packets=[],roots=new Set();
for(const entry of rebuilt.probe_requests){
 const p=build(entry.content,x.donor,x.outer,x.caller,x.core,x.registration,I),h=JSON.parse(p.request_text),c=JSON.parse(p.config_text);
 const r=JSON.parse(entry.content),i=r.probe_id;
 need(p.input_count===16&&p.input_bytes===8133950+r.baseline.bytes+I.pinText(entry.content).bytes,
 "complete literal input total for probe "+i);
 need(p.root.endsWith("/ndu-r2-probe-v1-"+String(i).padStart(2,"0"))&&!roots.has(p.root),"unique finite root "+i);roots.add(p.root);
 need(r.allocation_family===reg.allocation_families[Math.floor(i/6)]&&same(r.scale,reg.price_grid[Math.floor(i/2)%3])&&
r.arm===reg.arms[i%2]&&same(r.beta,["0","1"])&&r.current_sha256===reg.common_checkpoint_sha256,"fixed actual initializer point "+i);
 need(h.args[0]==="-I"&&h.args[1]==="-B"&&h.args[2]==="-c"&&h.args[3]===x.outer&&h.args[4]===p.config_pin.sha256&&
h.stdin===p.config_text&&h.timeout_seconds===120&&h.memory_max_bytes===536870912&&h.cpu_quota_percent===100&&h.nice===15,
 "unchanged exact native entry/resource limits "+i);
 need(c.registration.content===x.registration&&c.caller.content===x.caller&&
c.files.find(v=>v.name==="r1_core.py").content===x.core&&c.files.find(v=>v.name==="R2_REQUEST.json").content===entry.content,
 "whole scientific source/request wiring "+i);
 const mf=JSON.parse(c.declaration.content);
 need(mf.total_bytes===p.input_bytes&&mf.files.length===16&&mf.owning_task===c.owning_task&&mf.is_private===true&&
mf.files.every(v=>v.path===c.root+"/inputs/"+v.name&&c.files.some(f=>f.name===v.name&&f.bytes===v.bytes&&f.sha256===v.sha256)),
 "full private manifest mapping "+i);
 packets.push({probe_id:i,input_bytes:p.input_bytes,root:p.root,science:p.science_request_pin,request:p.request_pin,config:p.config_pin});
 if(i===0)need(p.request_text===x.request&&p.config_text===x.config&&p.declaration_text===x.declaration,"entire first native packet exact");
}
const base=JSON.parse(x.science);
for(const [name,change] of [
 ["unknown probe",r=>{r.probe_id=12;}],["wrong common theta",r=>{r.current_sha256="a".repeat(64);}],
 ["wrong beta",r=>{r.beta=["1","64"];}],["wrong price mapping",r=>{r.scale=["1","2"];}],
 ["wrong actual baseline receipt",r=>{r.baseline.actual_receipt_sha256="a".repeat(64);}],
 ["prior trajectory field",r=>{r.prior_steps=[];}],["cross-family first probe",r=>{r.allocation_family="simultaneous_dyadic16";}]
]){
 const r=JSON.parse(canonical(base));change(r);let rejected=false;
 try{build(canonical(r),x.donor,x.outer,x.caller,x.core,x.registration,I);}catch(_){rejected=true;}
 need(rejected,"synthetic request rejection: "+name);
}
const pool={...base,phase:"pool_train",allocation_family:"simultaneous_dyadic16",arm:null,baseline:null,
 current_sha256:"a".repeat(64),beta:["1","64"],pool_origin:{probe_id:0,family:"adaptive_vertex",arm:"mean",scale:["1","1"],
 candidate_checkpoint_sha256:"a".repeat(64),candidate_beta:["1","64"],actual_receipt_sha256:"b".repeat(64),
 report_sha256:"c".repeat(64),actual_candidate_complete:true}};
const pp=build(canonical(pool),x.donor,x.outer,x.caller,x.core,x.registration,I);
need(pp.input_count===15&&pp.point_source_paths.current.endsWith("/ndu-r2-probe-v1-00/work/R2_CANDIDATE.f32")&&
pp.point_source_paths.accepted_baseline===null,"synthetic structural counterfamily mapping only; no actual receipt claim");
need(x.outer.includes('step["actual_all_three_prices_eligible"]==all_prices_eligible')&&
x.outer.includes('accepted=all_prices_eligible and strict and media_improved')&&
x.outer.includes('gross_delta["fine64_q"]>0')&&x.outer.includes('step["proposal"]["whole_original_sphere"]==candidate_ball'),
"independent actual all-price, strict objective, gross media and full-sphere conjunction");
return{schema:"hepta.r2.phase-package-check.v1",passed:true,checks:checks.length,check_names:checks,
input_pins:Object.fromEntries(Object.entries(pins).map(([n])=>[n,I.pinText(x[n])])),probe_packets:packets,
synthetic_counterfamily_is_not_actual_candidate:true,native_execution_performed:false,
compile_or_resource_success_claimed:false,actual_receiver_and_whole_native_reception_still_required:true};
}
