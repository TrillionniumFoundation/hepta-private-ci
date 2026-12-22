function isolateR2PublicPartition(cohortText,qualificationText,I,adapterSource,mathSource){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
need(I.pinText(cohortText).git_blob==="b76cdb9a469a97763c26b0762f63ad609bbd3b9e"&&I.pinText(qualificationText).git_blob==="32475a1c0551f634fb09fe9963f13c3f11706acf","complete actual R2 probe zero originals");
need(I.pinText(adapterSource).git_blob==="e21913fd7b3bda0849385da1a3660c43765e6242"&&I.pinText(mathSource).git_blob==="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f","unchanged original exact primitives");
const J=eval("("+adapterSource+")")(I,mathSource),E=J.E,{R,F,P,add,sub,mul,div,eq,cmp,local,rounded32,sum}=E,c=JSON.parse(cohortText),q=JSON.parse(qualificationText),trees=J.compact(c.items,c.family),Z=R(0),rows=[];
need(q.schema==="hepta.r2.completed-probe-independent.v1"&&q.passed&&q.candidate_assessment_completed&&q.scientific_status==="HOLD"&&q.public_grouping.child_classes===16&&c.items.every(x=>x.child_classes[0]!==x.child_classes[1]),"actual refined public partition and original negative admission");
function run(t,phis,law,arm,groups){
 const weights=t.masses[law],lo=[phis[0]],hi=[phis[0]],outer=[weights[0]];
 for(const indices of groups){const ws=indices.map(j=>weights[j]),a=local(indices.map(j=>phis[j]),ws,arm);lo.push(a.box[0]);hi.push(a.box[1]);outer.push(sum(ws));}
 const a=local(lo,outer,arm),b=lo.every((v,j)=>eq(v,hi[j]))?a:local(hi,outer,arm);
 return[a.box[0],b.box[1]];
}
for(let p=0;p<3;p++)for(const law of E.L)for(const arm of E.ARMS){
 let fine=[Z,Z],coarse=[Z,Z];const scale=F(q.prices[p].scale),fees=[10,25,39].map(v=>mul(R(v,64),scale));
 for(const t of trees){
  const phis=t.joint.map((v,j)=>rounded32(sub(v,fees[J.DEPTHS[j]])));
  const a=run(t,phis,law,arm,[[1,2,3],[4,5,6]]),b=run(t,phis,law,arm,[[1,2,3,4,5,6]]);
  fine=fine.map((v,k)=>add(v,div(a[k],R(8))));coarse=coarse.map((v,k)=>add(v,div(b[k],R(8))));
 }
 const actual=q.prices[p].laws[law][arm==="mean"?"mean":"NDU"].map(F);
 need(fine.every((v,k)=>eq(v,actual[k])),"full refined interval reproduces actual recorded value");
 const diff=[sub(fine[0],coarse[1]),sub(fine[1],coarse[0])];
 if(arm==="mean")need(eq(diff[0],Z)&&eq(diff[1],Z),"exact mean invariant to this regrouping");

 rows.push({scale:q.prices[p].scale,law,arm,actual_refined_interval:fine.map(P),coarse_same_payoffs_masses_interval:coarse.map(P),
   refined_minus_coarse_interval:diff.map(P),strictly_positive:cmp(diff[0],Z)>0,upper_below_original_margin:cmp(diff[1],R(1,1n<<32n))<0,display_only:diff.map(v=>Number(v[0])/Number(v[1]))});
}
return{schema:"hepta.r2.probe-zero-public-partition-comparison.v1",passed:true,checks,primitive_work:E.counters(),
 inputs:{cohort:I.pinText(cohortText),qualification:I.pinText(qualificationText),adapter:I.pinText(adapterSource),math:I.pinText(mathSource)},
 rows,comparisons:18,actual_child_public_classes:16,coarsened_mathematical_classes:8,
 actual_payoffs_fees_qualities_and_leaf_probabilities_held_fixed:true,mean_exactly_unchanged:true,
 original_actual_eligibility:false,new_native_calls:0,new_model_calls:0,new_encoder_calls:0,new_optimization:0,
 scope:"A mathematical observation-partition counterfactual at fixed actual leaf probabilities and payoffs. It is not a new physically admitted policy, not a change to the original public-history definition, not a causal decomposition across recomputed dynamics, and not media-quality improvement."};
}