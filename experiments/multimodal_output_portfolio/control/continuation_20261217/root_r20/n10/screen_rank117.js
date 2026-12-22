function screenAndRankOriginalCatalog(c,m,certificate){
 let checks=0;function need(v,s){checks++;if(!v)throw Error(s);}
 const cmp=(a,b)=>{const d=BigInt(a[0])*BigInt(b[1])-BigInt(b[0])*BigInt(a[1]);return d<0n?-1:d>0n?1:0;};
 const difference=(a,b)=>{let n=BigInt(a[0])*BigInt(b[1])-BigInt(b[0])*BigInt(a[1]),d=BigInt(a[1])*BigInt(b[1]),x=n<0n?-n:n,y=d;while(y){let q=x%y;x=y;y=q;}return[String(n/x),String(d/x)];};
 const idOrder=(a,b)=>a.id<b.id?-1:a.id>b.id?1:0;
 const events=[null];for(let a=0;a<5;a++)for(let b=0;b<5;b++)if(a!==b)events.push([a,b]);
 need(c.schema==="N8.counterfactual-fixed-outcome-two-stage-count-catalog.v1"&&c.rows.length===441&&c.complete_count_tables===441&&c.events===21,"whole original441 catalog");
 need(m.nodes.length===72&&m.node_count===72&&m.exact_feature_groups===59,"whole actual compact");
 need(certificate.status==="EXACT_RATIONAL_CERTIFICATE_FOR_FROZEN_REAL_CHART_ONLY"&&
      certificate.input_scope.fixed_generator&&certificate.input_scope.original_theta0_policy_ball&&
      cmp(certificate.conclusion.each_nonstop_probability_at_least,["16","175"])===0&&
      cmp(certificate.conclusion.each_nonstop_probability_at_least,["1","11"])>0,
      "fixed real chart necessary lower bound");
 const ids=new Set(),retained=[],rejected=[],rootKeep=new Set(),childKeep=new Set();
 for(let index=0;index<c.rows.length;index++){
  const row=c.rows[index],ri=Math.floor(index/21),ci=index%21;
  need(row.id==="root_"+ri+"_child_"+ci&&!ids.has(row.id),"whole ordered unique catalogue");
  ids.add(row.id);
  need(JSON.stringify(row.root_event)===JSON.stringify(events[ri])&&JSON.stringify(row.child_event)===JSON.stringify(events[ci]),"original fixed two-event menu");
  need(row.mean.length===2&&row.fee.length===2&&row.NDU.length===2&&cmp(row.NDU[0],row.NDU[1])<=0,"whole original objective rows");
  need(row.cost_at_most_anchor===(cmp(row.fee,c.baseline_fee)<=0)&&row.original_legacy32_pass===(row.quality_failure_count===0),"original gates unchanged");
  const bitsets=[0n,0n,0n,0n],aliasCounts=new Map();let count=0,first=null;
  for(let n=0;n<72;n++){
   const node=m.nodes[n],event=node.node===0?row.root_event:row.child_event,k=node.anchor_counts.slice();
   need(node.context===Math.floor(n/9)&&node.node===n%9,"original72 order");
   if(event){k[event[0]]--;k[event[1]]++;}
   need(k.length===5&&k.every(x=>Number.isInteger(x)&&x>=1)&&k.reduce((a,b)=>a+b,0)===16,"legal original transferred counts");
   const signature=JSON.stringify(k);if(!aliasCounts.has(node.feature_group))aliasCounts.set(node.feature_group,signature);
   need(aliasCounts.get(node.feature_group)===signature,"whole alias target counts consistent");
   for(let a=0;a<4;a++)if(k[a]===1){
    bitsets[a]|=1n<<BigInt(n);count++;
    if(first===null)first={node:n,context:node.context,stage_node:node.node,action:a,count:1};
   }
  }
  if(count){rejected.push({id:row.id,original_row_index:index,root_event:row.root_event,child_event:row.child_event,
    necessary_count1_rows:count,first_witness:first,all_node_witness_bitsets_by_action:bitsets.map(v=>v.toString(16).padStart(18,"0")),
    exclusion_scope:"fixed exact real policy chart in unchanged original ball",F32_kernel_exclusion_claimed:false});}
  else{retained.push(row);rootKeep.add(ri);childKeep.add(ci);}
 }
 need(retained.length===117&&rejected.length===324&&rootKeep.size===13&&childKeep.size===9,"complete necessary screening");
 function rank(rows){
  const mean=rows.slice().sort((a,b)=>-cmp(a.mean,b.mean)||idOrder(a,b));
  const ndu=rows.slice().sort((a,b)=>-cmp(a.NDU[0],b.NDU[0])||idOrder(a,b));
  const fee=rows.slice().sort((a,b)=>cmp(a.fee,b.fee)||idOrder(a,b));
  const possible=ndu.filter(r=>cmp(r.NDU[1],ndu[0].NDU[0])>=0);
  const otherUpper=ndu.slice(1).map(r=>r.NDU[1]).reduce((a,b)=>cmp(a,b)>=0?a:b);
  return{mean_ids:mean.map(r=>r.id),NDU_lower_bound_order_ids:ndu.map(r=>r.id),fee_ids:fee.map(r=>r.id),
   exact_mean_maximizers:mean.filter(r=>cmp(r.mean,mean[0].mean)===0).map(r=>r.id),
   possible_NDU_maximizers:possible.map(r=>r.id),unique_NDU_maximum_interval_certified:possible.length===1,
   best_NDU_over_all_other_upper_gap:difference(ndu[0].NDU[0],otherUpper),
   exact_resource_minimizers:fee.filter(r=>cmp(r.fee,fee[0].fee)===0).map(r=>r.id),
   NDU_adjacent_comparisons:ndu.slice(0,-1).map((r,i)=>({above:r.id,below:ndu[i+1].id,
     strictly_interval_separated:cmp(r.NDU[0],ndu[i+1].NDU[1])>0,
     lower_minus_other_upper:difference(r.NDU[0],ndu[i+1].NDU[1])}))};
 }
 const eligible=retained.filter(r=>r.original_legacy32_pass&&r.cost_at_most_anchor),
       allRanking=rank(retained),qualifiedRanking=rank(eligible);
 need(eligible.length===38,"all original legacy32-plus-fee qualified rows");
 need(qualifiedRanking.exact_mean_maximizers.length===1&&qualifiedRanking.exact_mean_maximizers[0]==="root_8_child_4"&&
      qualifiedRanking.unique_NDU_maximum_interval_certified&&qualifiedRanking.possible_NDU_maximizers[0]==="root_8_child_4",
      "new common strongest complete qualified117 catalogue winner");
 const winner=retained.find(r=>r.id==="root_8_child_4"),targetCounts=m.nodes.map(node=>{
  const k=node.anchor_counts.slice(),e=node.node===0?winner.root_event:winner.child_event;
  if(e){k[e[0]]--;k[e[1]]++;}return k;});
 const old=[["J","root_16_child_8","a8100bb6c211dce669e34b379a92be5662bb59b9",56],
 ["A","root_16_child_4","b35a122b043cda51a7dd23da868c9dafd804694a",8],
 ["B","root_4_child_8","b552346536a0c27ee2f0412434d41435605cbd61",48],
 ["R","root_12_child_12","8e24f534bbd926c7a8242875a522209455e35393",72]].map(([label,id,pin,count])=>{
  const row=rejected.find(r=>r.id===id);need(row&&row.necessary_count1_rows===count,"all original four failed targets retained");
  return{label,catalogue_id:id,original_actual_failure_blob:pin,necessary_count1_rows:count,actual_failure_unchanged:true};});
 let crossing=null;
 for(const a of eligible){for(const b of eligible){
  if(cmp(a.mean,b.mean)>0&&cmp(b.NDU[0],a.NDU[1])>0){
   crossing={mean_preferred:a.id,NDU_preferred:b.id,mean_loss:difference(b.mean,a.mean),
    NDU_gain_lower:difference(b.NDU[0],a.NDU[1]),same_exact_fee:cmp(a.fee,b.fee)===0};break;}}
  if(crossing)break;
 }
 return{schema:"N10.necessary-screened-complete-original-catalogue.v1",
  status:"COUNTERFACTUAL_RANKING_AND_NEW_TARGET_COUNTS_FROZEN_NOT_SHARED_THETA_FEASIBILITY",
  checks,original_count_tables:441,necessary_screen_retained:117,necessary_screen_rejected:324,
  root_event_indices:[...rootKeep].sort((a,b)=>a-b),child_event_indices:[...childKeep].sort((a,b)=>a-b),
  original_legacy32_and_fee_qualified:eligible.length,baseline_fee:c.baseline_fee,
  original_rows_for_all117:retained,all324_rejections:rejected,all117_rankings:allRanking,
  original_legacy32_fee_qualified_rankings:qualifiedRanking,
  old_four_actual_failures_preserved:old,qualified_preference_crossing_witness:crossing,
  frozen_next_proposal_target:{label:"necessary_screened_common_catalogue_winner_v1",catalogue_id:winner.id,
   root_event:winner.root_event,child_event:winner.child_event,mean:winner.mean,NDU:winner.NDU,fee:winner.fee,
   all72_target_counts:targetCounts,selection_frozen_before_new_solver:true,
   cell_selection:"finite guarded-cell union required; no award mask frozen by this ranking",
   original_guard:["1","4096"],original_global_radius_squared:["1","64"]},
  scope:"Re-rank the whole previously verified441 exact counterfactual catalogue using a proven necessary real-chart screen. Original rational objectives, quality rows, fee and all rejected witnesses preserved. This is not a fresh raw-outcome replay or shared-policy solve.",
  limits:{all96_original_quality_pass_claimed:false,continuous_and_fine64_fee_pass_claimed:false,
   remaining117_reachable_claimed:false,chosen_count_target_reachable_claimed:false,
   any_single_cell_failure_implies_counts_infeasibility:false,
   new_solver_model_encoder_native_or_cloud_calls:0,global_unrestricted_optimum_claimed:false,automatic_adoption:false}};
}
