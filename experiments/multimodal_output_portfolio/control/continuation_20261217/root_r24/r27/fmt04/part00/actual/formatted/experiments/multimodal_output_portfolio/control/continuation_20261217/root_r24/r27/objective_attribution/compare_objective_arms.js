function compareR3ObjectiveArms(bundles,I,B,mathSource,adapterSource){
 const J=eval("("+adapterSource+")")(I,mathSource),E=J.E,{R,F,P,add,sub,mul,div,cmp,eq,local,sum,Z,O}=E;
 let checks=0;function need(x,s){checks++;if(!x)throw Error(s);}const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b),samePin=(a,b)=>a.bytes===b.bytes&&a.sha256===b.sha256&&a.git_blob===b.git_blob;
 need(I.pinText(mathSource).git_blob==="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"&&I.pinText(adapterSource).git_blob==="e21913fd7b3bda0849385da1a3660c43765e6242","original exact mathematical functions unchanged");
 const mp=["0699cdb7a9eb6807502394b10a99c204defea883","ecbeef4df889a587cca157d4af744e01721ccee9","d84572a560c6805c34565e84c14db3bc58d49324","69fde7b4e95f0504b60ebc8c08c6867f2f5757a9"];
 const qp=["39124131c8588af3d24547328e593a036267138c","e22f2777c3d6ad84dc293ebbf00dc9f55b297da1","732a739cc5a674b15345986ca9a5ba2ae0d91d75","866ee55cc9d61887f4120c97aa5bc02f103b943e"];
 need(bundles.length===4,"four complete actual candidates");
 const data=bundles.map((v,i)=>{
  const map=JSON.parse(v.mapText),q=JSON.parse(v.qualificationText),c=JSON.parse(v.cohortText),a=JSON.parse(v.auditText),bytes=B.b64decode(v.candidateBase64),pin=B.pinBytes(bytes);
  need(I.pinText(v.mapText).git_blob===mp[i]&&I.pinText(v.qualificationText).git_blob===qp[i],"full fixed map and independently replayed qualification "+i);
  need(samePin(I.pinText(v.cohortText),q.cohort_decoded)&&samePin(I.pinText(v.auditText),q.audit_decoded),"full actual decoded gzip originals "+i);
  need(samePin(pin,q.candidate)&&samePin(pin,map.restored_files.find(x=>x.path==="work/R3_CANDIDATE.f32").pin),"full actual candidate bytes "+i);
  need(q.passed&&q.accepted&&q.logical_eligible&&q.prices.length===3&&q.prices.every(x=>x.eligible&&x.quality_passed===96),"actual all-price accepted point "+i);
  need(a.contexts.length===8&&c.items.length===8&&a.contexts.every(x=>x.payloads.length===28&&x.leaves.length===7&&x.nodes.length===3),"complete eight contexts and224 occurrences "+i);
  need(c.checkpoint_sha256===pin.sha256&&a.family===c.family&&q.allocation_family===c.family,"actual family and checkpoint "+i);
  return{map,q,c,a,bytes,pin,trees:J.compact(c.items,c.family)};
 });
 function unrounded(trees,scalePair,law,arm){
  const fees=[10,25,39].map(n=>mul(R(n,64),F(scalePair)));let lo=Z,hi=Z,flat=Z;
  for(let c=0;c<8;c++){
   const t=trees[c],weights=t.masses[law],vs=t.joint.map((x,j)=>sub(x,fees[J.DEPTHS[j]]));
   for(const x of vs)need(cmp(x,Z)>=0&&cmp(x,O)<=0,"diagnostic unrounded reward remains original domain");
   flat=add(flat,div(sum(weights.map((w,j)=>mul(w,vs[j]))),R(8)));
   const lower=[vs[0]],upper=[vs[0]],outer=[weights[0]],groups=new Map();
   for(let n=0;n<2;n++){const k=t.item.child_classes[n],entry=groups.get(k)||{node:t.item.nodes[n+1],indices:[]};need(same(entry.node,t.item.nodes[n+1]),"same actor on diagnostic public alias");entry.indices.push(1+3*n,2+3*n,3+3*n);groups.set(k,entry);}
   for(const x of groups.values()){const w=x.indices.map(j=>weights[j]),v=x.indices.map(j=>vs[j]),r=local(v,w,arm);lower.push(r.box[0]);upper.push(r.box[1]);outer.push(sum(w));}
   need(eq(sum(outer),O),"complete diagnostic probability mass");const a=local(lower,outer,arm),b=lower.every((x,j)=>eq(x,upper[j]))?a:local(upper,outer,arm);
   lo=add(lo,div(a.box[0],R(8)));hi=add(hi,div(b.box[1],R(8)));
  }
  if(arm==="mean")need(eq(lo,flat)&&eq(hi,flat),"unrounded recursive mean equals exact flat");
  return[lo,hi];
 }
 function f32distance(a,b){const av=new DataView(a.buffer,a.byteOffset,a.byteLength),bv=new DataView(b.buffer,b.byteOffset,b.byteLength);let words=0,bytes=0,sq=0n;
  const units=u=>{const e=(u>>>23)&255,m=u&0x7fffff;need(e!==255,"finite full original candidate");const z=e?BigInt(m+0x800000)<<BigInt(e-1):BigInt(m);return u>>>31?-z:z;};
  for(let j=0;j<827123;j++){const u=av.getUint32(4*j,true),v=bv.getUint32(4*j,true);if(u!==v){words++;const d=units(u)-units(v);sq+=d*d;}}
  for(let j=0;j<a.length;j++)bytes+=a[j]!==b[j];return{different_words:words,different_bytes:bytes,squared_distance:P(R(sq,1n<<298n))};
 }
 const pairs=[];
 for(const [left,right]of [[0,1],[2,3]]){
  const a=data[left],b=data[right],media=[],head=[],qualities=[],nodeChanges={},controlChanges={};let equalMedia=0;
  need(a.c.family===b.c.family,"same allocation family within arm pair");
  for(const k of["public_history_sha256","policy_f32_hex","state_f32_hex","normalized_represented_probabilities","integer_counts"])nodeChanges[k]=[];
  for(const k of["feedback_f32_hex","input_state_f32_hex","pre_state_f32_hex","allocation_counts"])controlChanges[k]=[];
  for(let c=0;c<8;c++){
   const x=a.a.contexts[c],y=b.a.contexts[c];need(x.video_id===y.video_id&&same(x.beta,y.beta),"same actual context/beta");
   for(let j=0;j<28;j++){
    const p=x.payloads[j],q=y.payloads[j];need(p.mode===q.mode&&p.bytes===q.bytes,"same media type and full size");
    const row={context:c,video_id:x.video_id,instance:j,mode:p.mode};
    if(p.sha256===q.sha256)equalMedia++;else media.push({...row,left_sha256:p.sha256,right_sha256:q.sha256});
    if(p.head_f32_sha256!==q.head_f32_sha256)head.push({...row,left_head:p.head_f32_sha256,right_head:q.head_f32_sha256});
   }
   for(let n=0;n<3;n++){for(const k of Object.keys(nodeChanges))if(!same(x.nodes[n][k],y.nodes[n][k]))nodeChanges[k].push({context:c,node:n});
    for(const k of Object.keys(controlChanges))if(!same(x.controls[n][k],y.controls[n][k]))controlChanges[k].push({context:c,node:n});}
   for(let j=0;j<7;j++)for(let mode=0;mode<4;mode++){
    const d=sub(F(y.leaves[j].quality[mode]),F(x.leaves[j].quality[mode]));if(d[0]!==0n)qualities.push({context:c,video_id:x.video_id,leaf:j,mode,left:x.leaves[j].quality[mode],right:y.leaves[j].quality[mode],right_minus_left:P(d),point:E.point(d)});
   }
   need(same(a.c.items[c].child_classes,b.c.items[c].child_classes)&&a.c.items[c].root_class===b.c.items[c].root_class,"same full public equivalence relation, not same digest");
   for(const law of E.L)need(same(a.trees[c].masses[law].map(P),b.trees[c].masses[law].map(P)),"all exact leaf probability masses equal "+law);
  }
  const rows=[],phiChecks=[];let strictRegisteredAdvantage=0;
  for(let s=0;s<3;s++){
   const scale=E.SCALES[s],fees=[10,25,39].map(n=>mul(R(n,64),F(scale)));
   for(const fee of fees)need(mul(fee,R(1n<<32n))[1]===1n,"all registered fee shifts are integral Q32 units");
   for(let c=0;c<8;c++)for(let j=0;j<7;j++){
    const x=sub(a.trees[c].joint[j],fees[J.DEPTHS[j]]),y=sub(b.trees[c].joint[j],fees[J.DEPTHS[j]]);
    const px=E.rounded32(x),py=E.rounded32(y);need(eq(px,py),"actual Q32 leaves equal at every price");
    if(!eq(x,y))phiChecks.push({scale,context:c,leaf:j,left_reward:P(x),right_reward:P(y),right_minus_left:P(sub(y,x)),same_phi:P(px)});
   }
   for(const law of E.L)for(const arm of E.ARMS){
    const objectiveKey=arm==="mean"?"mean":"NDU",qa=a.q.prices[s].laws[law][objectiveKey],qb=b.q.prices[s].laws[law][objectiveKey];need(Array.isArray(qa)&&Array.isArray(qb)&&qa.length===2&&qb.length===2,"complete registered objective intervals");need(same(qa,qb),"all registered mean/NDU intervals exactly equal");
    const ua=unrounded(a.trees,scale,law,arm),ub=unrounded(b.trees,scale,law,arm),difference=[sub(ub[0],ua[1]),sub(ub[1],ua[0])];
    const attrA=F(a.q.attribution[s].quality_and_fees[law].expected_fee),attrB=F(b.q.attribution[s].quality_and_fees[law].expected_fee);
    need(eq(attrA,attrB),"same full actual fees");
    if(arm==="mean"){need(eq(ua[0],F(a.q.attribution[s].quality_and_fees[law].expected_unrounded_net))&&eq(ub[0],F(b.q.attribution[s].quality_and_fees[law].expected_unrounded_net)),"unrounded mean independently matches original exact attribution");}
    rows.push({scale,law,objective:objectiveKey,implicit_profile:arm,registered_interval:qa,registered_right_minus_left_exact:["0","1"],unrounded_left_interval:ua.map(P),unrounded_right_interval:ub.map(P),unrounded_right_minus_left_interval:difference.map(P),unrounded_difference_point_interval:difference.map(E.point),unrounded_sign:cmp(difference[0],Z)>0?"positive":cmp(difference[1],Z)<0?"negative":"unresolved",fee_difference:P(sub(attrB,attrA)),diagnostic_changes_no_registered_gate:true});
   }
  }
  pairs.push({left_probe:left,right_probe:right,family:a.c.family,left_arm:a.q.arm,right_arm:b.q.arm,parameter_difference:f32distance(a.bytes,b.bytes),serialized_media_descriptor_equal:equalMedia,serialized_media_descriptor_different:media.length,media_differences:media,head_f32_hash_differences:head,quality_differences:qualities,node_changes:nodeChanges,control_changes:controlChanges,public_partition_relation_equal:true,actual_probability_masses_equal_all3laws:true,registered_Q32_leaf_values_equal_all3prices:true,registered_mean_and_NDU_equal_as_functions_of_identical_inputs:true,registered_score_comparisons:rows.length,registered_strict_advantage:strictRegisteredAdvantage,changed_raw_rewards_with_same_phi:phiChecks,rows,full_media_bytewise_cross_candidate_comparison:false});
 }
 return{schema:"hepta.r3.objective-arm-actual-quantization-diagnostic.v1",complete:true,checks,source_scope:{math:I.pinText(mathSource),adapter:I.pinText(adapterSource),mathematical_functions_modified:false,new_native_calls:0,new_model_calls:0,old_results_or_gates_modified:false,unrounded_results_are_diagnostics_only:true},inputs:bundles.map((x,i)=>({probe:i,map:I.pinText(x.mapText),qualification:I.pinText(x.qualificationText),cohort:I.pinText(x.cohortText),audit:I.pinText(x.auditText),candidate:data[i].pin})),pairs,exact_diagnostic_work:E.counters(),interpretation:"Registered objective equality is due to equal Q32 terminal values, exact masses and public equivalence relation; media bytes are not all equal. Unrounded scalar/recursive diagnostic values do not replace frozen acceptance."};
}