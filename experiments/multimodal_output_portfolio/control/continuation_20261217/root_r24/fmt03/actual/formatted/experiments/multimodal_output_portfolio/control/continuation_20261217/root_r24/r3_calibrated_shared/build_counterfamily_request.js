function buildR3CounterfamilyRequest(qualificationText,innerText,registrationText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const canonical=v=>JSON.stringify(sorted(v))+"\n",same=(a,b)=>canonical(a)===canonical(b);
const Q=JSON.parse(qualificationText),N=JSON.parse(innerText),G=JSON.parse(registrationText);
need(I.pinText(registrationText).git_blob==="2f4de0b0678e831e2f89944071cbaca75b8d1e04","whole unchanged frozen R3 registration");
need(Q.schema==="hepta.r3.completed-probe-independent.v1"&&Q.passed===true&&Q.phase==="probe_train"&&
Q.all_output_bytes_received_and_verified===true&&Q.candidate_assessment_completed===true&&
["ACCEPT","HOLD"].includes(Q.scientific_status)&&Q.candidate_sphere.inside===true,"complete original assessed in-ball candidate, never UNKNOWN or unassessed");
need(same(Q.inner,I.pinText(innerText))&&N.schema==="hepta.r3.private-science.v1"&&N.science_completed===true&&N.exit_code===0&&
N.phase==="probe_train"&&N.status===Q.scientific_status&&N.probe_id===Q.probe_id&&N.allocation_family===Q.allocation_family&&
N.arm===Q.arm&&same(N.scale,Q.scale)&&N.registration_sha256===I.pinText(registrationText).sha256,"entire actual scientific report matches independent qualification");
const i=Q.probe_id;
need(Number.isInteger(i)&&i>=0&&i<4&&Q.allocation_family===G.allocation_families[Math.floor(i/2)]&&
Q.arm===G.arms[i%2]&&same(Q.scale,["1","1"])&&Q.completed_model_methods===344,"one frozen original probe and complete forward");
const p=Q.candidate;
need(p&&p.bytes===3308492&&/^[0-9a-f]{64}$/.test(p.sha256)&&/^[0-9a-f]{40}$/.test(p.git_blob)&&
N.candidate_checkpoint_sha256===p.sha256&&N.step_report.candidate_checkpoint_sha256===p.sha256&&
same(Q.candidate_beta,G.expansion_and_probe_beta)&&same(N.step_report.candidate_beta,Q.candidate_beta)&&
N.step_report.actual_candidate_evaluation_completed===true,"whole actual candidate theta and beta, never HOLD next-point substitution");
need(Q.source_scope.core==="27a83e4f1de683f6315143cc554983ebfd31b722"&&
Q.source_scope.caller==="8353e6e02519ed20360930ea549d5424b5757c9e"&&
Q.source_scope.outer==="b6abc546b56bf175ea0943ebd0798bbea1f9aac0"&&
Q.source_scope.registration===I.pinText(registrationText).git_blob,"same fixed scientific source scope");
const origin={probe_id:i,family:Q.allocation_family,arm:Q.arm,scale:Q.scale,
candidate_checkpoint_sha256:p.sha256,candidate_beta:Q.candidate_beta,
actual_receipt_sha256:I.pinText(qualificationText).sha256,report_sha256:I.pinText(innerText).sha256,actual_candidate_complete:true};
const q={schema:"hepta.r3.science-request.v1",family_id:G.family_id,phase:"pool_train",
allocation_family:G.allocation_families[1-Math.floor(i/2)],task_kind:G.task_kind,split:"train",runtime:G.runtime,price_grid:G.price_grid,
scale:["1","1"],arm:null,probe_id:i,current_sha256:p.sha256,beta:Q.candidate_beta,
baseline:null,expansion_source:null,points:null,pool_origin:origin,registration_sha256:I.pinText(registrationText).sha256};
const science_text=canonical(q);
return{science_text,science_pin:I.pinText(science_text),candidate:p,qualification:I.pinText(qualificationText),
inner:I.pinText(innerText),original_probe_id:i,target_family:q.allocation_family,origin_status:Q.scientific_status,
scope:"Metadata construction from complete original qualification and report. ROOT authenticates original H provenance. Both ACCEPT and HOLD candidates retain the registered counterfamily slot; no optimization, new budget or parameter update is performed.",
H_calls:0,native_calls:0,refs_changed:0};
}