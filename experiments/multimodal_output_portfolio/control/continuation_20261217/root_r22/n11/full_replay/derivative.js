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

function certifyActualNduUtilityDerivatives(material,assessment){
 const {F,add,sub,mul,div,square,eq,le,sum,pair,value}=rationalTools(),f=x=>F(...x);
 let checks=0;const check=(v,m)=>{checks++;if(!v)throw Error(m);},same=(a,b,m)=>check(eq(a,b),m);
 const h=x=>add(mul(F(9,8),x),div(mul(square(x),x),F(64))),hp=x=>add(F(9,8),mul(F(3,64),square(x)));
 const scale=(p,x)=>x.map(v=>mul(p,v)),intervalProduct=(a,b)=>[mul(a[0],b[0]),mul(a[1],b[1])];
 function local(cert){
  const x=cert.values.map(f),w=cert.weights.map(f),normalizer=sum(w),p=w.map(z=>div(z,normalizer)),mu=sum(x.map((v,i)=>mul(p[i],v))),variance=sum(x.map((v,i)=>mul(p[i],square(sub(v,mu))))),rhs=sub(mu,div(variance,F(4))),C=cert.value_interval.map(f);
  same(normalizer,f(cert.normalizer),"actual local normalizer");same(mu,f(cert.mean),"actual local mean");same(variance,f(cert.variance),"actual local variance");same(rhs,f(cert.rhs),"actual local rhs");
  check(le(F(0),C[0])&&le(C[0],C[1])&&le(C[1],F(1)),"local utility interval");
  check(le(h(C[0]),rhs)&&le(rhs,h(C[1])),"exact inverse interval");
  check(le(sub(C[1],C[0]),F(1,1n<<80n)),"original inverse resolution");
  check(x.every(v=>le(F(0),v)&&le(v,F(1)))&&p.every(v=>le(F(0),v)),"actual local monotonicity domain");
  same(sum(p),F(1),"local weights normalized");
  const factors=x.map(v=>sub(F(1),div(sub(v,mu),F(2))));
  check(factors.every(v=>le(F(1,2),v)),"positive utility derivatives");
  const ratios=factors.map(k=>[div(k,hp(C[1])),div(k,hp(C[0]))]);
  return {x,p,mu,variance,rhs,C,factors,ratios};
 }
 const profile=assessment.laws.legacy_hamilton16.profiles.implicit_cubic_q8over9,rows=[];
 for(const root of profile.root_public_classes){
  const c=root.contexts[0],prior=f(root.prior),L=local(root.root_lower_evaluation),U=local(root.root_upper_evaluation),C=root.value_interval.map(f);
  same(C[0],L.C[0],"actual root inverse lower");same(C[1],U.C[1],"actual root inverse upper");
  check(L.x.length===root.groups.length+1,"root all actual groups");
  L.p.forEach((v,i)=>same(v,U.p[i],"root lower/upper fixed weights"));
  const rootFactors=L.x.map((x,i)=>[sub(F(1),div(sub(U.x[i],L.mu),F(2))),sub(F(1),div(sub(x,U.mu),F(2)))]);
  const rootRatios=rootFactors.map(k=>[div(k[0],hp(C[1])),div(k[1],hp(C[0]))]);
  const addRow=(leaf,ratio,mass,chain)=>{
   const actual=material.contexts[c].leaves[leaf],physical=mul(prior,f(actual.physical_mass));same(mass,physical,"actual global mean derivative physical mass");
   check(le(F(0),ratio[0])&&!eq(F(0),ratio[0])&&le(ratio[0],ratio[1]),"strictly positive derivative enclosure");
   const q=actual.qualities.map(f),qmin=q.reduce((a,b)=>le(a,b)?a:b),mins=q.map((v,i)=>eq(v,qmin)?i:null).filter(i=>i!==null);
   rows.push({context:c,leaf,depth:actual.depth,path:actual.path,phi:actual.phi,physical_mass:pair(physical),
    NDU_per_mean_derivative_interval:ratio.map(pair),NDU_derivative_interval:scale(physical,ratio).map(pair),
    terminal_video_leaf:actual.depth===2&&actual.path[2]===3,unique_minimum_modality:mins.length===1?mins[0]:null,
    smooth_video_joint_quality_slope:mins.length===1?pair(F(mins[0]===3?5:1,8)):null,chain});
  };
  addRow(0,rootRatios[0],mul(prior,L.p[0]),{root_slot:0,conditional_slot:null});
  root.groups.forEach((g,j)=>{const inner=local(g.local);
   same(L.x[j+1],inner.C[0],"actual child inverse lower");same(U.x[j+1],inner.C[1],"actual child inverse upper");
   g.members.forEach(([cc,leaf],i)=>{check(cc===c,"actual grouped root context");same(inner.x[i],f(material.contexts[c].leaves[leaf].phi),"actual grouped utility");
    addRow(leaf,intervalProduct(rootRatios[j+1],inner.ratios[i]),mul(prior,mul(L.p[j+1],inner.p[i])),{root_slot:j+1,conditional_slot:i,public_sha256:g.public_sha256});
   });
  });
 }
 check(rows.length===584&&new Set(rows.map(x=>x.context+":"+x.leaf)).size===584,"all original leaves differentiated");
 function extreme(rs){
  const lo=rs.reduce((a,b)=>le(f(a.NDU_per_mean_derivative_interval[1]),f(b.NDU_per_mean_derivative_interval[1]))?a:b);
  const hi=rs.reduce((a,b)=>le(f(a.NDU_per_mean_derivative_interval[0]),f(b.NDU_per_mean_derivative_interval[0]))?b:a);
  const gap=sub(f(hi.NDU_per_mean_derivative_interval[0]),f(lo.NDU_per_mean_derivative_interval[1]));
  const ratio=div(f(hi.NDU_per_mean_derivative_interval[0]),f(lo.NDU_per_mean_derivative_interval[1]));
  check(le(F(0),gap)&&!eq(F(0),gap),"actual strictly distinct marginal preference ratios");
  return {lower_ratio_witness:lo,higher_ratio_witness:hi,strict_ratio_gap_lower:pair(gap),gain_ratio_threshold_lower:pair(ratio),
   approximate:{lower:lo.NDU_per_mean_derivative_interval.map(x=>value(f(x))),higher:hi.NDU_per_mean_derivative_interval.map(x=>value(f(x))),gap_lower:value(gap),threshold_lower:value(ratio)}};
 }
 const overall=extreme(rows),terminal=extreme(rows.filter(x=>x.terminal_video_leaf));
 return {schema:"hepta-n11-fixed-law-actual-utility-derivative-certificate-v1",checks,status:"exact_rational_interval_enclosure_of_utility_space_derivatives",
  primitive:"C = h^{-1}(mu - variance/4), h(C) = 9*C/8 + C^3/64",local_derivative:"dC/dx_i = p_i * (1 - (x_i-mu)/2) / (9/8 + 3*C^2/64)",
  original_probability_law:"legacy_hamilton16",context_prior:["1","8"],rows,
  all584_derivatives_strictly_positive:true,overall_distinct_ratios:overall,within_actual128_terminal_video_leaves:terminal,
  interpretation:{nonproportional_utility_objectives:true,same_generator_parameter_gradient_not_established:true,
   feasible_generator_event_pair_not_established:true,hard_F32_codec_gradient_not_claimed:true,
   conditional_separation:"If admissible nonnegative utility improvements A and B concentrate on the lower- and higher-ratio directions respectively, and 1 < DeltaMean(A)/DeltaMean(B) < certified_ratio_lower, then for sufficiently small smooth utility improvements mean prefers A and NDU prefers B. Actual finite quantized generator events still require exact forward evaluation; this is not an actual candidate or an actual mean-arm comparison."},
  new_model_calls:0,new_optimization:0,new_native_runs:0};
}
return certifyActualNduUtilityDerivatives;