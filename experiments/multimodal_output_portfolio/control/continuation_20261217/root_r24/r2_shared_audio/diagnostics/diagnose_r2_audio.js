function diagnoseR2ActualAudio(cohortText,qualificationText,innerText,beforeQualificationText,I,adapterSource,mathSource){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
need(I.pinText(adapterSource).git_blob==="e21913fd7b3bda0849385da1a3660c43765e6242"&&
I.pinText(mathSource).git_blob==="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f","same exact original seven-leaf arithmetic");
const J=eval("("+adapterSource+")")(I,mathSource),E=J.E,{R,F,P,add,sub,mul,div,eq,cmp,sum}=E;
const q=JSON.parse(qualificationText),c=JSON.parse(cohortText),inner=JSON.parse(innerText),b=JSON.parse(beforeQualificationText);
need(q.schema==="hepta.r2.completed-probe-independent.v1"&&q.passed&&q.all_output_bytes_received_and_verified&&
q.phase==="probe_train"&&q.candidate_assessment_completed&&q.source_scope.core==="abb487def11865ce85d0bab604ab6531e1163ffd"&&
q.source_scope.caller==="ce7992290f53bfea2b3d0e01306784b68de2a9ed"&&
E.same(I.pinText(cohortText),q.cohort_decoded)&&E.same(I.pinText(innerText),q.inner)&&
E.same(I.pinText(beforeQualificationText),q.accepted_before_receipt),"complete actual candidate/inner and original initializer qualification");
need(b.schema==="hepta.r1.completed-baseline-independent.v1"&&b.passed&&b.logical_eligible&&
b.allocation_family===q.allocation_family&&inner.probe_id===q.probe_id&&inner.status===q.scientific_status,
"fixed family, original initializer and actual status");
const trees=J.compact(c.items,c.family),st=inner.step_report,lin=st.linearization,d=st.dual,D=R(16000n*65535n*65535n),Z=R(0);
need(trees.length===8&&lin.context_records.length===8&&d.scaled_affine_residuals.length===24,"all eight contexts and 24 training rows");
const audio=[],treeBounds=[],rounding=[];
for(let context=0;context<8;context++){
const t=trees[context],rec=lin.context_records[context],raw=F(t.item.leaf_quality[0][2]);
const rawSSE=mul(sub(R(1),raw),D),sse=t.item.leaf_quality.map(row=>mul(sub(R(1),F(row[2])),D));
need(rawSSE[1]===1n&&sse.every(x=>x[1]===1n)&&BigInt(rec.raw_audio_SSE)===rawSSE[0],"all exact full16000 PCM SSE values");
const delta=sse.map(x=>sub(x,rawSSE));
for(let j=0;j<E.L.length;j++){
const law=E.L[j],expected=sum(t.masses[law].map((w,k)=>mul(w,delta[k]))),qualityDelta=div(sub(Z,expected),D);
const row=q.attribution[0].quality_and_fees[law].expected_modality_quality.find(x=>x.context===context&&x.mode===2);
need(row&&eq(sub(F(row.expected),F(row.raw_input_floor)),qualityDelta)&&row.passed===(cmp(expected,Z)<=0),
"exact independent actual audio row");
const at=context*3+j;
audio.push({context,video_id:t.item.video_id,law,raw_SSE:P(rawSSE),leaf_delta_SSE:delta.map(P),
actual_expected_delta_SSE:P(expected),actual_margin_MSE:P(div(sub(Z,expected),R(8000))),actual_quality_delta:P(qualityDelta),actual_pass:row.passed,
unrounded_preproposal_margin_MSE:rec.native_MSE_proxy_margins[j],
reported_affine_margin_MSE:d.native_MSE_affine_residuals[at],
reported_scaled_affine_margin:d.scaled_affine_residuals[at],
proxy_rows_are_not_actual_integer_gradients:true});
}
let best=null,argmin=null;
for(const root of[R(1,16),R(3,4)])for(const left of[R(1,16),R(3,4)])for(const right of[R(1,16),R(3,4)]){
const a=add(mul(left,delta[1]),mul(sub(R(1),left),div(add(delta[2],delta[3]),R(2))));
const bb=add(mul(right,delta[4]),mul(sub(R(1),right),div(add(delta[5],delta[6]),R(2))));
const value=mul(div(sub(R(1),root),R(2)),add(a,bb));
if(best===null||cmp(value,best)<0){best=value;argmin=[root,left,right];}
}
treeBounds.push({context,video_id:t.item.video_id,minimum_expected_delta_SSE:P(best),argmin_stop:argmin.map(P),
strictly_positive:cmp(best,Z)>0,scope:"Only STOP probabilities relaxed independently in[1/16,3/4]; actual allocation/output/state tree fixed. Not all policy or shared-generator feasibility."});
rounding.push({context,video_id:t.item.video_id,analyses:rec.conditional_root_rounding_bounds,
scope:"These are the two observed original preproposal root heads, before the shared-head update. They do not bound candidate/new-feedback errors."});
}
const differences=[];
for(let price=0;price<3;price++)for(const law of E.L){
const old=b.attribution[price].quality_and_fees[law],now=q.attribution[price].quality_and_fees[law];
const dg=sub(F(now.expected_joint_quality),F(old.expected_joint_quality)),df=sub(F(now.expected_fee),F(old.expected_fee)),
dn=sub(dg,df),oldMean=b.prices[price].laws[law].mean,newMean=q.prices[price].laws[law].mean;
const dm=oldMean&&newMean?[sub(F(newMean[0]),F(oldMean[1])),sub(F(newMean[1]),F(oldMean[0]))]:null;
const oldNdu=b.prices[price].laws[law].NDU,newNdu=q.prices[price].laws[law].NDU;
const du=oldNdu&&newNdu?[sub(F(newNdu[0]),F(oldNdu[1])),sub(F(newNdu[1]),F(oldNdu[0]))]:null;
need(eq(dg,F(st.gross_joint_quality_change[law])),"actual gross change equals independent whole candidate attribution");
let roundError=null;if(dm){need(eq(dm[0],dm[1]),"exact physical mean");roundError=sub(dm[0],dn);
need(cmp(roundError,R(-1,1n<<32n))>=0&&cmp(roundError,R(1,1n<<32n))<=0,"two exact Q32 terminal mean error budgets");}
differences.push({scale:q.prices[price].scale,law,gross_change:P(dg),fee_change:P(df),unrounded_net_change:P(dn),
mean_difference:dm?.map(P)??null,NDU_difference:du?.map(P)??null,Q32_mean_difference_error:roundError?P(roundError):null,
display_only:{gross:Number(dg[0])/Number(dg[1]),fee:Number(df[0])/Number(df[1]),
mean:dm?Number(dm[0][0])/Number(dm[0][1]):null,NDU_low:du?Number(du[0][0])/Number(du[0][1]):null}});
}
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),v=d.multipliers,gram=d.normalized_Gram,offset=d.normalized_constraint_offsets;
need(v.length===24&&gram.length===24&&offset.length===24&&v.every(x=>Number.isFinite(x)&&x>=0),"finite reported dual data");
const gv=gram.map(row=>dot(row,v)),lambdaC=dot(v,offset),lambdaGram=dot(v,gv);
const numericNecessaryScore=lambdaC+d.trust_radius*Math.sqrt(Math.max(0,lambdaGram));
return{schema:"hepta.r2.actual-audio-diagnosis.v1",passed:true,checks,primitive_work:E.counters(),
inputs:{cohort:I.pinText(cohortText),qualification:I.pinText(qualificationText),inner:I.pinText(innerText),
before:I.pinText(beforeQualificationText),adapter:I.pinText(adapterSource),math:I.pinText(mathSource)},
native_job:q.native_job,probe_id:q.probe_id,status:q.scientific_status,accepted:q.accepted,actual_eligible:q.logical_eligible,
actual_audio_failures:audio.filter(x=>!x.actual_pass).map(x=>({context:x.context,law:x.law})),
audio_rows:audio,fixed_actual_tree_stop_relaxation:treeBounds,quality_fee_objective_differences:differences,
source_conditional_rounding_records:rounding,
reported_dual:{iterations:d.iterations,chosen_iteration:d.chosen_iteration,stop_reason:d.stop_reason,
proxy_affine_feasible_estimated:d.proxy_affine_feasible_estimated,scaled_residuals:d.scaled_affine_residuals,
estimated_primal:d.estimated_primal,estimated_dual:d.estimated_dual,estimated_gap:d.estimated_gap_if_estimated_feasible,
reported_data_necessary_score_estimate:numericNecessaryScore,strict_infeasibility_proved:false,
scope:"Simple arithmetic on reported finite64 offsets/Gram/multipliers only. No rerun solver, no qualified Jacobian/Gram error bound and no actual feasibility theorem."},
parameter_subspace:q.verified_shared_parameter_subspace,proposal:st.proposal,public_grouping:q.public_grouping,
media_ledger:q.per_context_media_ledger_summary,
all_preregistered_constraints_preserved:true,full_media_cold_qualified:false,new_native_model_or_optimizer_calls:0};
}
