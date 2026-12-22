function compareR2ActualPublicFeedback(beforeCohortText,afterCohortText,beforeReceiptText,afterReceiptText,I){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const a=JSON.parse(beforeCohortText),b=JSON.parse(afterCohortText),qa=JSON.parse(beforeReceiptText),qb=JSON.parse(afterReceiptText);
need(qa.schema==="hepta.r1.completed-baseline-independent.v1"&&qa.passed&&qa.logical_eligible&&
qb.schema==="hepta.r2.completed-probe-independent.v1"&&qb.passed&&qb.candidate_assessment_completed&&
qb.all_output_bytes_received_and_verified&&same(I.pinText(beforeCohortText),qa.cohort_decoded)&&
same(I.pinText(afterCohortText),qb.cohort_decoded)&&same(I.pinText(beforeReceiptText),qb.accepted_before_receipt),
"whole actual initializer/candidate qualified objects");
need(a.family===b.family&&a.family===qa.allocation_family&&b.family===qb.allocation_family&&
same(a.beta,["0","1"])&&same(b.beta,["1","64"])&&a.items.length===8&&b.items.length===8&&
same(a.context_ids,b.context_ids)&&a.checkpoint_sha256===qb.current.sha256&&
b.checkpoint_sha256===qb.candidate.sha256,"same family and original shared checkpoint/registered gate transition");
function diffWords(x,y,n,label){
 need(typeof x==="string"&&typeof y==="string"&&x.length===8*n&&y.length===8*n&&
 /^[0-9a-f]+$/.test(x)&&/^[0-9a-f]+$/.test(y),"whole finite word strings "+label);
 const changes=[];
 for(let j=0;j<n;j++){
  const ax=x.slice(j*8,j*8+8),bx=y.slice(j*8,j*8+8);
  const read=h=>{const z=new Uint8Array(4);for(let k=0;k<4;k++)z[k]=parseInt(h.slice(2*k,2*k+2),16);
   const dv=new DataView(z.buffer);return {word:dv.getUint32(0,true),value:dv.getFloat32(0,true)};};
  const av=read(ax),bv=read(bx);
  need((av.word&0x7f800000)!==0x7f800000&&(bv.word&0x7f800000)!==0x7f800000,"finite recorded F32 "+label);
  if(ax!==bx)changes.push({index:j,before_hex:ax,after_hex:bx,display_only_difference:bv.value-av.value});
 }
 return {words:n,equal:changes.length===0,changed_words:changes.length,changes};
}
const rows=[],totals={node_state_changed_words:0,policy_changed_words:0,pre_state_changed_words:0,
 child_feedback_changed_words:0,node_public_hash_changes:0,child_public_hash_changes:0,
 allocation_changes:0,represented_law_changes:0,integer_count_changes:0};
const oldRoots=new Set(),newRoots=new Set(),oldChildren=new Set(),newChildren=new Set();
for(let context=0;context<8;context++){
 const x=a.items[context],y=b.items[context];
 need(x.video_id===y.video_id&&x.family===y.family&&x.nodes.length===3&&y.nodes.length===3&&
 x.controls.length===3&&y.controls.length===3&&x.child_feedback_f32_hex.length===2&&
 y.child_feedback_f32_hex.length===2,"same three-node seven-leaf context");
 need(same(x.leaf_quality[0],y.leaf_quality[0]),"same actual raw-root quality");
 const rootFeedback=diffWords(x.root_feedback_f32_hex,y.root_feedback_f32_hex,16,"root feedback");
 const childFeedback=x.child_feedback_f32_hex.map((v,j)=>diffWords(v,y.child_feedback_f32_hex[j],16,"child feedback"));
 const nodes=[],controls=[];
 for(let j=0;j<3;j++){
  const u=x.nodes[j],v=y.nodes[j],state=diffWords(u.state_f32_hex,v.state_f32_hex,16,"public latent"),
   policy=diffWords(u.policy_f32_hex,v.policy_f32_hex,5,"actor probabilities");
  const sameLaw=same(u.normalized_represented_probabilities,v.normalized_represented_probabilities),
   sameCounts=same(u.integer_counts,v.integer_counts),sameAllocation=same(x.allocations[j],y.allocations[j]),
   sameHistory=u.public_history_sha256===v.public_history_sha256;
  need(same(u.legal_actions,v.legal_actions)&&same(u.completed_modalities,v.completed_modalities)&&
   u.remaining_refines===v.remaining_refines,"same native action domain");
  const cu=x.controls[j],cv=y.controls[j];
  need(same(cu.allocation_counts,x.allocations[j])&&same(cv.allocation_counts,y.allocations[j])&&
   cu.remaining===cv.remaining,"actual control/allocation ledger");
  const inputState=diffWords(cu.input_state_f32_hex,cv.input_state_f32_hex,16,"control public state"),
   feedback=diffWords(cu.feedback_f32_hex,cv.feedback_f32_hex,16,"control feedback"),
   pre=diffWords(cu.pre_state_f32_hex,cv.pre_state_f32_hex,16,"pre transition");
  nodes.push({node:j,state,policy,represented_probabilities_equal:sameLaw,integer_counts_equal:sameCounts,
   allocation_equal:sameAllocation,public_history_equal:sameHistory,
   before_history:u.public_history_sha256,after_history:v.public_history_sha256});
  controls.push({node:j,input_state:inputState,feedback,pre_state:pre});
  totals.node_state_changed_words+=state.changed_words;totals.policy_changed_words+=policy.changed_words;
  totals.pre_state_changed_words+=pre.changed_words;totals.node_public_hash_changes+=!sameHistory;
  totals.child_public_hash_changes+=(j>0&&!sameHistory);totals.allocation_changes+=!sameAllocation;
  totals.represented_law_changes+=!sameLaw;totals.integer_count_changes+=!sameCounts;
  (j===0?oldRoots:oldChildren).add(u.public_history_sha256);
  (j===0?newRoots:newChildren).add(v.public_history_sha256);
 }
 childFeedback.forEach(v=>totals.child_feedback_changed_words+=v.changed_words);
 rows.push({context,video_id:x.video_id,root_feedback:rootFeedback,child_feedback:childFeedback,nodes,controls});
}
need(oldRoots.size===qa.public_grouping.root_classes&&newRoots.size===qb.public_grouping.root_classes&&
 oldChildren.size===qa.public_grouping.child_classes&&newChildren.size===qb.public_grouping.child_classes,
 "actual digest classes independently counted");
const feeComparison=[];
for(let p=0;p<3;p++)for(const law of ["continuous_q","fine64_q","legacy_hamilton16"]){
 const fa=qa.attribution[p].quality_and_fees[law].expected_fee,fb=qb.attribution[p].quality_and_fees[law].expected_fee;
 feeComparison.push({scale:qb.prices[p].scale,law,before:fa,after:fb,exactly_equal:same(fa,fb)});
}
return {schema:"hepta.r2.actual-public-feedback-comparison.v1",passed:true,checks,
 inputs:{before_cohort:I.pinText(beforeCohortText),after_cohort:I.pinText(afterCohortText),
 before_receipt:I.pinText(beforeReceiptText),after_receipt:I.pinText(afterReceiptText)},
 totals,public_classes:{before_roots:oldRoots.size,after_roots:newRoots.size,
 before_children:oldChildren.size,after_children:newChildren.size},rows,fee_comparison:feeComparison,
 scope:"Pointwise whole F32 words and exact reported rational records from actual qualified trees. Public digest splitting is separate from compressed latent/actor changes. No all-state F32 error theorem, no causal NDU attribution and no new controller.",
 new_model_calls:0,new_native_calls:0,new_optimizer_calls:0,full_media_cold_qualified:false};
}