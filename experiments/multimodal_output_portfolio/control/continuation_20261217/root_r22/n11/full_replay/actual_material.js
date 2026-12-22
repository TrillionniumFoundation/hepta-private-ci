function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}

function extractN7PreferenceMaterial(assessment, envelope, seedTrees, featureReport, selection, compact){
 const {F,add,sub,mul,div,eq,le,sum,pair,value}=rationalTools();
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);};
 const f=x=>F(...x),same=(a,b,m)=>check(eq(a,b),m),less=(a,b)=>le(a,b)&&!eq(a,b);
 const min=xs=>xs.reduce((a,b)=>le(a,b)?a:b),max=xs=>xs.reduce((a,b)=>le(a,b)?b:a);
 const rounded=x=>{check(x[0]>=0n,"positive Q32");let q=x[0]/x[1],r=x[0]%x[1];return q+(2n*r>x[1]||2n*r===x[1]&&q%2n!==0n?1n:0n);};
 const r=envelope.result;check(envelope.exit_code===0&&r.warm_scientific_accepted===true,"actual warm accepted");
 check(r.full_tree_guard.passed&&r.probe_guard.passed&&r.full_tree_guard.all584_leaf_Q32_checked,"full native guard");
 check(assessment.domain_failures.length===0&&assessment.incomplete_paths.length===0,"actual assessment domain");
 check(seedTrees.length===8&&compact.nodes.length===72,"actual dimensions");
 check(featureReport.actual_all152_head_and_payload_hashes_equal===true&&featureReport.features.length===152,"actual head/features check");
 check(selection.selected_count===207&&selection.selected.length===207&&selection.scan.distinct_rows_with_one_rounded_event===207,"actual selection");
 check(Object.values(selection.scan.greedy_skip_counts).every(x=>x===0),"no selection budget skip");
 const profile=assessment.laws.legacy_hamilton16.profiles.implicit_cubic_q8over9;
 const changed=new Map(r.full_tree_guard.strict_positive_probability_Q32_leaves.map(x=>[x.context+":"+x.leaf,x]));
 const probes=new Map(r.probe_guard.all_terminal_integer_SSE.map(x=>[x.context+":"+x.payload_id,x]));
 check(changed.size===128&&probes.size===128,"actual changed/SSE cardinalities");
 const phi=Array.from({length:8},()=>Array(73).fill(null));
 const roots=Array(8).fill(null);
 for(const root of profile.root_public_classes){
  check(root.contexts.length===1,"one actual context per root");const c=root.contexts[0];
  check(!roots[c],"unique root");roots[c]=root;
  same(f(root.prior),F(1,8),"original context prior");
  check(root.root_public_sha256===compact.nodes.find(x=>x.context===c&&x.node===0).public_history_sha256,"compact root identity");
  phi[c][0]=f(root.root_lower_evaluation.values[0]);
  for(const g of root.groups){check(!g.zero_reach&&g.members.length===g.local.values.length,"complete positive group");
   for(let k=0;k<g.members.length;k++){const [cc,l]=g.members[k];check(cc===c&&l>0&&l<73&&phi[c][l]===null,"unique conditional member");phi[c][l]=f(g.local.values[k]);}
  }
 }
 const contexts=[],rootGaps=[],childGaps=[];let globalMean=F(0),reconstructedChanged=0,qualityChecks=0;
 const expectedFees={};
 for(let c=0;c<8;c++){
  const tree=seedTrees[c];check(phi[c].every(x=>x!==null)&&tree.leaves.length===73&&tree.payloads.length===76,"whole leaves/payloads");
  check(tree.initial_public_sha256===roots[c].root_public_sha256,"saved public root");
  const qs=tree.payloads.map(x=>f(x.quality));
  for(const [key,p] of probes){if(p.context!==c)continue;check(tree.payloads[p.payload_id].mode==="video","video SSE target");
   same(qs[p.payload_id],sub(F(1),F(p.SSE_before,799027200)),"original video SSE");
   qs[p.payload_id]=sub(F(1),F(p.SSE_after,799027200));
   check(p.SSE_after<=p.SSE_before&&p.selected_worse_count===0&&p.unselected_changed_count===0,"actual nondecrease");
  }
  const leaves=[];
  for(let l=0;l<73;l++){
   const old=tree.leaves[l],qualities=old.payload_ids.map(p=>qs[p]);
   const quality=add(div(sum(qualities),F(8)),div(min(qualities),F(2)));
   const reward=sub(quality,f(old.fee)),raw=rounded(mul(reward,F(4294967296)));
   same(phi[c][l],F(raw,4294967296),"actual assessment Q32");
   check(le(F(0),phi[c][l])&&le(phi[c][l],F(1)),"actual utility domain");
   const ch=changed.get(c+":"+l);if(ch){
    check(raw===BigInt(ch.candidate_q32)&&BigInt(old.reward_q32_raw)===BigInt(ch.original_q32)&&old.count===ch.count,"changed actual record");
    check(raw>BigInt(old.reward_q32_raw),"strict listed change");reconstructedChanged++;
   }else check(raw===BigInt(old.reward_q32_raw),"unlisted exact Q32");
   const mass=F(old.count,tree.integer_total);same(mass,f(assessment.laws.legacy_hamilton16.leaf_probabilities[c][l]),"actual integer leaf mass");
   globalMean=add(globalMean,mul(F(1,8),mul(mass,phi[c][l])));
   leaves.push({leaf:l,depth:old.depth,path:old.path,payload_ids:old.payload_ids,count:old.count,physical_mass:pair(mass),fee:old.fee,qualities:qualities.map(pair),joint_quality:pair(quality),reward:pair(reward),phi:pair(phi[c][l]),phi_q32:String(raw),original_phi_q32:String(old.reward_q32_raw)});
  }
  same(sum(leaves.map(x=>f(x.physical_mass))),F(1),"physical leaf law normalized");
  const rootGap=sub(phi[c][0],max(phi[c].slice(1)));check(less(F(0),rootGap),"root STOP strictly dominates all continuation leaf utilities");rootGaps.push({context:c,gap:pair(rootGap)});
  for(let b=0;b<tree.first_branches.length;b++){
   const br=tree.first_branches[b],ids=br.refine_leaves.flat();
   check(ids.length===8,"complete second refinement");
   const gap=sub(phi[c][br.stop_leaf],max(ids.map(l=>phi[c][l])));check(less(F(0),gap),"child STOP strictly dominates each refinement leaf utility");
   childGaps.push({context:c,branch:b,stop_leaf:br.stop_leaf,second_refine_leaves:ids,gap:pair(gap)});
  }
  contexts.push({context:c,root_public_sha256:roots[c].root_public_sha256,leaves,branches:tree.first_branches.map(x=>({first_action:x.first_action,public_key:x.public_key,stop_leaf:x.stop_leaf,refine_leaves:x.refine_leaves}))});
 }
 same(globalMean,f(assessment.laws.legacy_hamilton16.profiles.mean.interval[0]),"whole actual mean lower");
 same(globalMean,f(assessment.laws.legacy_hamilton16.profiles.mean.interval[1]),"whole actual mean upper");
 check(reconstructedChanged===128,"all changed records consumed");
 for(const [law,obj] of Object.entries(assessment.laws)){
  check(obj.available&&obj.quality.length===32&&obj.leaf_probabilities.length===8,"all actual law rows");
  let fee=F(0);
  for(let c=0;c<8;c++){
   same(sum(obj.leaf_probabilities[c].map(f)),F(1),"law normalized");
   fee=add(fee,mul(F(1,8),sum(contexts[c].leaves.map((x,l)=>mul(f(x.fee),f(obj.leaf_probabilities[c][l]))))));
  }
  expectedFees[law]=pair(fee);
  for(const row of obj.quality){
   const q=sum(contexts[row.context].leaves.map((x,l)=>mul(f(x.qualities[row.modality]),f(obj.leaf_probabilities[row.context][l]))));
   same(q,f(row.expected),"original actual quality row");check(row.passed&&le(f(row.floor),q),"original actual quality floor");qualityChecks++;
  }
 }
 check(qualityChecks===96,"all actual 96 quality rows reconstructed");
 return {schema:"hepta-n11-actual-n7-utility-feature-material-v1",checks,
  status:"whole_actual_data_reconstruction_only",
  contexts,physical_mean:pair(globalMean),actual_ndu_interval:profile.interval,expected_fees:expectedFees,
  stop_dominance:{all8_root_stop_exceed_every_continuation_leaf:true,all64_child_stop_exceed_every_second_refine_leaf:true,
   minimum_root_gap:pair(min(rootGaps.map(x=>f(x.gap)))),minimum_child_gap:pair(min(childGaps.map(x=>f(x.gap)))),root_gaps:rootGaps,child_gaps:childGaps},
  actual_feature_report:{actual_all152_head_and_payload_hashes_equal:featureReport.actual_all152_head_and_payload_hashes_equal,calls:featureReport.calls,features:featureReport.features,
   scope:"Actual thetaF features remain the same under the actual N7 head-bias-only update because its full-tree guard fixes all head arguments, earlier public payloads and policy states; this does not fix future candidate features automatically."},
  actual_event_selection:{selected_count:selection.selected_count,scan:selection.scan,all_deltas_relative_to_same_thetaF:selection.all_deltas_relative_to_same_thetaF,
   actual_joint_step_L2_squared:selection.actual_joint_step_L2_squared,original_theta0_L2_squared_before:selection.original_theta0_L2_squared_before,original_theta0_L2_squared_after:selection.original_theta0_L2_squared_after,
   selected:selection.selected},
  objective_arm_scope:{compatibility_label:r.compatibility_label,compatibility_label_is_objective_arm_claim:r.compatibility_label_is_objective_arm_claim,three_arm_comparison_claimed:r.three_arm_comparison_claimed,global_optimum_claimed:r.global_optimum_claimed},
  counters:{actual_data_Q32_reconstructions:584,actual_video_SSE_reconstructions:128,original_quality_rows:qualityChecks,actual_changed_Q32:reconstructedChanged,new_model_calls:0,new_encoder_calls:0,new_optimization:0,new_native_runs:0,new_cloud_runs:0},
  limitations:["Mathematical replay of whole received actual evidence, not a fresh native evaluation.","The actual selection's mean_lambda_1 label is not an independently optimized mean baseline.","No actual future generator event, reachability, numerical optimization or objective advantage is established."]};
}
return extractN7PreferenceMaterial;