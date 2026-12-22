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

function certifyStopCeilings(material,assessment,compact){
 const {F,add,sub,mul,div,eq,le,sum,pair,value}=rationalTools(),f=x=>F(...x);let checks=0;
 const check=(v,m)=>{checks++;if(!v)throw Error(m);},same=(a,b,m)=>check(eq(a,b),m),min=xs=>xs.reduce((a,b)=>le(a,b)?a:b),max=xs=>xs.reduce((a,b)=>le(a,b)?b:a);
 const top1=F(49,64),top2=F(45,64),childStopCap=F(12,16),meanCap=add(mul(childStopCap,top1),mul(sub(F(1),childStopCap),top2));
 same(meanCap,F(3,4),"original fee/coverage universal continuation mean ceiling");
 for(let k=1;k<=12;k++)check(le(add(mul(F(k,16),top1),mul(F(16-k,16),top2)),meanCap),"every legal child STOP count");
 for(const n of compact.nodes)check(n.anchor_counts.length===5&&n.anchor_counts.every(x=>x>=1)&&n.anchor_counts.reduce((a,b)=>a+b)===16,"actual original five-action coverage");
 const h=x=>add(mul(F(9,8),x),div(mul(mul(x,x),x),F(64)));
 check(le(meanCap,h(F(2,3)))&&!eq(meanCap,h(F(2,3))),"NDU continuation CE strictly below2/3");
 const tightRhs=sub(meanCap,F(3,16384));same(tightRhs,F(12285,16384),"perfect-quality variance penalty at maximal STOP share");
 for(let k=1;k<=12;k++){const p=F(k,16),mu=add(top2,mul(p,F(1,16))),variance=mul(mul(p,sub(F(1),p)),F(1,256)),rhs=sub(mu,div(variance,F(4)));check(le(rhs,tightRhs),"all integer child STOP shares respect tight NDU rhs ceiling");}
 check(le(F(0),F(63,1024)),"positive derivative (63+2p)/1024 for every continuous p in[0,3/4]");
 const grid=1n<<80n;let il=0n,iu=grid;while(iu-il>1n){const im=(il+iu)>>1n;if(le(h(F(im,grid)),tightRhs))il=im;else iu=im;}
 const tightInterval=[F(il,grid),eq(h(F(il,grid)),tightRhs)?F(il,grid):F(iu,grid)];
 check(le(h(tightInterval[0]),tightRhs)&&le(tightRhs,h(tightInterval[1])),"exact80bit tight conditional NDU upper envelope");
 const roots=[],conditionalRows=[],videoRows=[],rootGaps=[],childGaps=[];
 function rounded(x){check(x[0]>=0n,"positive upper Q32");let q=x[0]/x[1],r=x[0]%x[1];return q+(2n*r>x[1]||2n*r===x[1]&&q%2n!==0n?1n:0n);}
 for(const c of material.contexts){
  const root=f(c.leaves[0].phi),gap=sub(root,meanCap);check(le(F(0),gap)&&!eq(F(0),gap),"every actual frozen root STOP exceeds universal continuation mean cap");
  roots.push({context:c.context,root_phi:pair(root),mean_ceiling_gap:pair(gap),NDU_2over3_ceiling_gap:pair(sub(root,F(2,3)))});

  for(const leaf of c.leaves){
   const expectedFee=leaf.depth===0?F(5,32):leaf.depth===1?F(15,64):F(19,64);
   same(f(leaf.fee),expectedFee,"all584 original depth fees");
   check(leaf.qualities.every(q=>le(F(0),f(q))&&le(f(q),F(1))),"all actual bounded modality qualities");
   check(le(f(leaf.joint_quality),F(1)),"actual bounded joint quality");
   if(leaf.depth===1)check(le(f(leaf.phi),top1),"actual depth1 Q32 ceiling");
   if(leaf.depth===2)check(le(f(leaf.phi),top2),"actual depth2 Q32 ceiling");
  }
  for(const [law,obj] of Object.entries(assessment.laws))for(let b=0;b<c.branches.length;b++){
   const branch=c.branches[b],ids=[branch.stop_leaf,...branch.refine_leaves.flat()],masses=ids.map(i=>f(obj.leaf_probabilities[c.context][i])),total=sum(masses),stop=div(masses[0],total),actualMean=div(sum(ids.map((l,i)=>mul(masses[i],f(c.leaves[l].phi)))),total);
   check(le(stop,childStopCap),"actual conditional STOP share respects original coverage ceiling");
   check(le(actualMean,meanCap),"all actual law/branch means below universal ceiling");
   conditionalRows.push({law,context:c.context,branch:b,stop_share:pair(stop),actual_conditional_mean:pair(actualMean)});
  }
  const caps=c.leaves.map(l=>{
   if(!(l.depth===2&&l.path[2]===3))return f(l.phi);
   const qs=l.qualities.map(f);qs[3]=F(1);
   const Q=add(div(sum(qs),F(8)),div(min(qs),F(2))),cap=F(rounded(mul(sub(Q,f(l.fee)),F(4294967296))),4294967296);
   check(le(f(l.phi),cap),"perfect terminal video bounds actual utility");
   videoRows.push({context:c.context,leaf:l.leaf,unchanged_nonvideo_qualities:l.qualities.slice(0,3),perfect_video_joint_quality:pair(Q),Q32_utility_cap:pair(cap)});
   return cap;
  });
  const rg=sub(root,max(caps.slice(1)));check(le(F(0),rg)&&!eq(F(0),rg),"frozen root dominates every video-perfect continuation leaf");rootGaps.push({context:c.context,gap:pair(rg)});
  c.branches.forEach((br,b)=>{const cg=sub(f(c.leaves[br.stop_leaf].phi),max(br.refine_leaves.flat().map(l=>caps[l])));check(le(F(0),cg)&&!eq(F(0),cg),"every frozen child STOP dominates all video-perfect refinement leaves");childGaps.push({context:c.context,branch:b,gap:pair(cg)});});
 }
 check(roots.length===8&&conditionalRows.length===192&&videoRows.length===128&&childGaps.length===64,"complete original contexts/laws/video paths");

 return {schema:"hepta-n11-original-fee-coverage-stop-ceiling-certificate-v1",checks,
  universal_bounds:{per_modality_quality_upper:["1","1"],joint_quality_formula:"sum(q_m)/8+min(q_m)/2",joint_quality_upper:["1","1"],
   original_depth0_fee:["5","32"],original_depth1_fee:["15","64"],original_depth2_fee:["19","64"],
   depth1_Q32_net_utility_upper:pair(top1),depth2_Q32_net_utility_upper:pair(top2),
   original_per_action_coverage_lower:["1","16"],child_STOP_probability_upper:pair(childStopCap),
   any_continuation_physical_mean_upper:pair(meanCap),NDU_child_CE_strict_upper:["2","3"],tight_NDU_rhs_upper:pair(tightRhs),tight_NDU_CE_upper_interval:tightInterval.map(pair),h_of_2over3:pair(h(F(2,3))),
   rounding_reason:"The exact upper rewards49/64 and45/64 are Q32-representable. Monotone ties-to-even Q32 rounding cannot exceed these ceilings.",
   coverage_reason:"Legacy counts give each of5 legal actions at least1/16. continuous_q=(1+11p_a)/16 and fine64_q=(2^60+11w_a)/2^64 give the same lower base; p lies in the simplex and nonnegative integer w sums to2^60. Hence child STOP share is at most12/16 for every original law.",
   tight_NDU_reason:"Local NDU is increasing in each eligible leaf utility. Replacing all depth1 leaves by49/64 and all depth2 leaves by45/64 yields mean45/64+p/16 and variance p(1-p)/256. Its rhs derivative is(63+2p)/1024>0, so p<=3/4 gives rhs<=12285/16384 and C<=h^-1(12285/16384).",
   NDU_reason:"variance>=0 and h(u)=9u/8+u^3/64>=u for u in[0,1] imply C=h^-1(mean-variance/4)<=mean<=3/4. Since h(2/3)=163/216>3/4, C<2/3. Conditional public groups are positive mixtures of these branch laws and retain the same mean ceiling."},
  benchmark_necessary_thresholds:{strictly_nontrivial_mean_requires_root_phi_below:["3","4"],strictly_nontrivial_NDU_requires_root_phi_below_tight_ceiling:tightInterval.map(pair),early_joint_quality_mean_conservative_upper:pair(add(F(29,32),F(1,1n<<33n))),early_joint_quality_NDU_conservative_upper:pair(add(add(tightInterval[1],F(5,32)),F(1,1n<<33n))),necessary_not_sufficient:true,all_old_contexts_fail_both_root_conditions:true},
  actual_roots:roots,minimum_actual_root_mean_ceiling_gap:pair(min(roots.map(x=>f(x.mean_ceiling_gap)))),
  minimum_actual_root_tight_NDU_ceiling_gap:pair(sub(min(roots.map(x=>f(x.root_phi))),tightInterval[1])),
  minimum_actual_root_NDU_2over3_ceiling_gap:pair(min(roots.map(x=>f(x.NDU_2over3_ceiling_gap)))),
  all192_actual_law_branch_crosschecks:conditionalRows,
  video_only_frozen_early_family:{all128_terminal_video_quality_replaced_by_upper1:true,rows:videoRows,
   all64_frozen_child_STOP_exceed_every_video_perfect_second_refinement:true,
   minimum_child_gap:pair(min(childGaps.map(x=>f(x.gap)))),minimum_root_gap:pair(min(rootGaps.map(x=>f(x.gap)))),
   child_gaps:childGaps,root_gaps:rootGaps,
   scope:"Only terminal video qualities may change; every earlier payload and nonvideo outcome is fixed. This ceiling permits perfect video at every terminal independently, a superset of what the shared generator or original sphere can realize."},
  implications:["With the actual root STOP payloads frozen, original fees, quality ceiling and5-action coverage force every continuation mean below every root STOP utility, even if all future output qualities could be1.","At an independently controllable root allocation, a legal move of mass from continuation to STOP improves both original mean and original recursive NDU.","This explains strong common stopping pressure. It does not prove that a simultaneous maximum-STOP policy is realizable by the original shared115 parameters or is a global optimizer under all coupled constraints.","Within forced continuation tails, NDU and mean can still prefer different incomparable feasible improvements. The independently certified unequal utility-derivative ratios are not a generator reachability proof.","The video-only frozen-early family has the stronger child-level stopping ceiling above; unlimited video-head improvement cannot overcome these child cost gaps while the other actual outcomes stay fixed."],
  scope_exclusions:["No change to the completed benchmark, costs, quality floors, original sphere, coverage, public-state rules or old gates.","No claim about a global shared-weight family that changes the frozen root early payloads.","No nonlinear parameter-space, F32 kernel, native actual96 or portfolio-global-optimality certificate.","A separate preregistered raw-task benchmark may test nontrivial dynamic decisions; that is not a posthoc repair or relabeling of this experiment."],
  new_model_calls:0,new_actual_target_optimizer_trajectories:0,new_native_runs:0,new_cloud_runs:0};
}
return certifyStopCeilings;
