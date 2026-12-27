module.exports = function(){
 const c=eval("("+load("rootCodec85")+")")(),J=JSON.stringify,eq=(a,b)=>J(a)===J(b),counts={},failures=[];
 const ck=(k,v)=>{counts[k]=(counts[k]||0)+1;if(!v)failures.push(k)};
 const F=a=>a.map(BigInt),sub=(a,b)=>[a[0]*b[1]-b[0]*a[1],a[1]*b[1]],le=(a,b)=>a[0]*b[1]<=b[0]*a[1],same=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const frac=a=>{let x=a[0]<0n?-a[0]:a[0],y=a[1];while(y){[x,y]=[y,x%y]}return[a[0]/x,a[1]/x].map(String)};
 const g=load("root189_original_graph"),old=load("root189_risk_outputs")["ADAPTER_RESULT.json"],oldReg=old.oracle_result.policy_key_registry;
 const oldId=new Map(oldReg.map(x=>[x.key_id,x])),oldKey=new Map(oldReg.map(x=>[x.canonical_public_key,x])),corners=[[223,1],[222,2],[233,2],[232,1]];
 const keys=corners.map(([id])=>oldId.get(id).canonical_public_key),packet=keys.map(v=>c.parse(v)),roots=new Map(g.roots.queried);
 const keyOf=n=>J({legal:n.legal,query_input_q24:n.query_input_q24,schema:"hepta.fit64.queried-native-slot-table.v1"});
 ck("old_targets",corners.every(([id,a])=>new Map(old.oracle_result.selected_policy.by_key_id).get(id)===String(a)));
 ck("original_all_legal_same_controls",packet.every(p=>p.legal.every(Boolean)&&eq(p.query_input_q24.slice(768),packet[0].query_input_q24.slice(768))));
 const seg=(i,a,b)=>packet[i].query_input_q24.slice(a,b);
 ck("whole_packet_rectangle",eq(seg(0,0,384),seg(1,0,384))&&eq(seg(2,0,384),seg(3,0,384))&&eq(seg(0,384,768),seg(2,384,768))&&eq(seg(1,384,768),seg(3,384,768)));
 const mandatoryChoices=new Map,preseen=new Set,preworlds=new Set,pretodo=g.roots.queried.map(v=>v[0]);
 while(pretodo.length){
  const gid=pretodo.pop();ck("forced_prefix_no_duplicate",!preseen.has(gid));if(preseen.has(gid))continue;preseen.add(gid);
  const n=g.nodes[gid];
  if(n.kind==="choice"){
   ck("first_paid_choice_state",eq(n.state.history,[])&&n.state.t===1);
   ck("first_choice_disjoint_support",n.support.length>0&&n.support.every(w=>!preworlds.has(w)));
   for(const w of n.support)preworlds.add(w);mandatoryChoices.set(gid,n.support.length);continue;
  }
  ck("forced_paid_service_only",n.kind==="service"&&n.duration===1);
  const covered=new Set;
  for(const [child,mass]of n.edges){const s=g.nodes[child].support;ck("forced_service_partition",mass===s.length&&s.length>0&&s.every(w=>!covered.has(w)));for(const w of s)covered.add(w);pretodo.push(child);}
  ck("forced_service_complete_support",covered.size===n.support.length&&n.support.every(w=>covered.has(w)));
 }
 ck("mandatory32_cells64_worlds",mandatoryChoices.size===32&&preworlds.size===64);
 const summary=load("root190_risk4_science_SUMMARY.json").parsed,reviews=[];let upper=null,flows=0,exps=0;
 const getGraph=eval("("+load("root191_validate_selected_graph").replace("return{counts,","return{adapted,counts,")+")");
 for(let i=0;i<4;i++){
  const b=load("root190_risk4_science_BRANCH_0"+i+".json").parsed,r=b.oracle_result,w=r.selected_policy;
  const graphReview=getGraph(b,g,load("root189_original_teacher")),adapted=graphReview.adapted;
  ck("selected_graph_all_checks",graphReview.failures.length===0);
  const changed=Object.entries(g.nodes).filter(([,n])=>n.kind==="choice"&&keyOf(n)===keys[i]);
  ck("single_mandatory_corner",changed.length===1&&mandatoryChoices.get(changed[0][0])===2&&changed[0][1].support.length===2);
  ck("only_intended_restriction",b.audit_original_key_id===corners[i][0]&&b.forbidden_slot===corners[i][1]&&b.original_selected_slot===corners[i][1]&&b.canonical_restricted_key===keys[i]&&eq(b.restricted_choice_gids,changed.map(([id])=>id))&&eq(b.original_native_legal_mask,[true,true,true,true])&&b.restriction_changes_only_oracle_actions);
  for(const[gid,n]of changed){const expected=Object.keys(n.actions).filter(a=>a!==String(b.forbidden_slot)).sort();ck("retained_three_actions",eq(expected,b.retained_search_slots)&&eq(Object.keys(adapted.get(gid).actions).sort(),expected));}
  const structure=new Set,stack=[r.root_node];
  while(stack.length){const id=stack.pop();if(structure.has(id))continue;structure.add(id);const n=adapted.get(id);ck("structure_original_node",!!n);if(!n)continue;if(n.kind==="choice")stack.push(...Object.values(n.actions));else if(n.kind!=="terminal")stack.push(...n.edges.map(v=>v[0]));}
  const choices=[...structure].filter(id=>adapted.get(id).kind==="choice"),reg=new Map(r.policy_key_registry.map(x=>[x.canonical_public_key,x])),byKey=new Map(w.by_key_id);
  ck("complete_structural_table",choices.length===b.structural_choice_nodes&&choices.length===reg.size&&reg.size===byKey.size&&choices.length===Object.keys(w.by_choice_gid).length);
  for(const gid of choices){const n=adapted.get(gid),row=reg.get(keyOf(n)),act=w.by_choice_gid[gid];ck("original_features_mask_action",!!row&&byKey.get(row.key_id)===act&&n.legal[Number(act)]&&Object.hasOwn(n.actions,act)&&eq(row.globally_legal_actions,Object.keys(n.actions).sort()));}
  ck("key_registry_mapping",b.canonical_key_id_join.length===reg.size&&b.canonical_key_id_join.every(v=>{const row=r.policy_key_registry.find(x=>x.key_id===v.branch_key_id);return !!row&&oldKey.get(row.canonical_public_key)?.key_id===v.audit_original_key_id}));
  ck("complete_feasible_oracle",b.complete&&b.first_error===null&&b.oracle_attempts===1&&b.oracle_returns===1&&b.oracle_complete&&r.complete&&b.oracle_status==="optimal_value_enclosed"&&r.status===b.oracle_status&&b.feasibility==="feasible"&&r.feasibility==="feasible");
  ck("verified_separation",r.pasting_certificate.check_completed&&r.pasting_certificate.verified&&!r.pasting_certificate.forced_compatible_mode&&r.pasting_certificate.failures.length===0);
  ck("original_claim_limits",r.exact_optimal_policy_proved===false&&r.unique_argmax_claimed===false&&!b.native_realizability_proved&&!b.parameterized_model_candidate);
  for(const[k,v]of Object.entries(r.work_limits)){const actual=r.work[k.replace(/^max_/,"")];if(actual!==undefined)ck("oracle_work_bound",actual<=v);}
  ck("flow_original_cap",b.kernel_work.complete&&b.kernel_work.first_error===null&&b.kernel_work.flow_calls===r.work.flow_calls&&r.work.flow_calls<=4096&&b.kernel_work.exp_terms===48*r.work.flow_calls&&b.kernel_work.max_bits===2177);
  flows+=r.work.flow_calls;exps+=b.kernel_work.exp_terms;
  const low=F(b.constrained_EP11_enclosure[0]),high=F(b.constrained_EP11_enclosure[1]);upper=upper===null||le(upper,high)?high:upper;
  ck("exact_bound_join",le(low,high)&&eq(b.constrained_EP11_enclosure,r.constrained_value_enclosure)&&same(low,F(w.value_enclosure[0]))&&le(F(w.value_enclosure[1]),high));
  ck("exact_gain_join",same(F(b.gain_vs_free_cheap_EP11[0]),sub(low,F(summary.cheap_EP11_value[1])))&&same(F(b.gain_vs_free_cheap_EP11[1]),sub(high,F(summary.cheap_EP11_value[0])))&&F(b.gain_vs_free_cheap_EP11[0])[0]>0n);
  ck("exact_gap_join",same(F(b.finite_branch_gap_upper),sub(high,low))&&same(F(r.selected_policy_regret_upper),sub(high,low)));
  ck("original_dual_risk_cap",eq(b.budget_error_mass,[10,11])&&eq(r.root_budget,[10,11])&&eq(w.root_error_mass,[10,11]));
  for(const key of ["case_id","audit_original_key_id","forbidden_slot","constrained_EP11_enclosure","gain_vs_free_cheap_EP11","kernel_work","finite_branch_gap_upper","oracle_status"])ck("summary_branch_join",eq(summary.branches[i][key],b[key]));
  reviews.push({case_id:b.case_id,record:summary.branches[i].record,value:b.constrained_EP11_enclosure,gain:b.gain_vs_free_cheap_EP11,risk:w.root_error_mass,structural_choices:choices.length,selected_nodes:graphReview.selected_nodes,kindCounts:graphReview.kindCounts,actionCounts:graphReview.actionCounts,flow_calls:r.work.flow_calls,gap:b.finite_branch_gap_upper,selected_graph_checks:Object.values(graphReview.counts).reduce((a,b)=>a+b,0)});
 }
 const gap=sub(F(old.constrained_EP11_enclosure[0]),upper);
 ck("complete_four_flow_count",flows===9640&&exps===462720&&flows<=16384&&summary.total_flow_calls===flows&&summary.total_exp_terms===exps);
 ck("native_cover_upper_max",same(upper,F(summary.native_upper_bound))&&summary.native_cover_verified&&!summary.native_lower_proved);
 ck("strict_old_table_to_native_gap",gap[0]>0n);
 const out={schema:"hepta.root.four-branch-graph-and-bound-review.v1",accepted:failures.length===0,counts,failures,branches:reviews,check_count:Object.values(counts).reduce((a,b)=>a+b,0),native_upper:frac(upper),old_unrestricted_lower:old.constrained_EP11_enclosure[0],strict_unrestricted_native_gap_lower:frac(gap)};
 store("root191_risk4_graph_bound_review",out);return out;
};
