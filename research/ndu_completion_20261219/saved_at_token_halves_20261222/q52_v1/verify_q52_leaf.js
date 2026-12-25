function verifyQuantizedAtLeafLaw(input,candidate,catalog,rewardStudy){
  "use strict";
  const D=1n<<208n,G=1n<<160n;
  const need=(b,k)=>{if(!b)throw Error(k);},caps={leaf_rows:640,weighted_mass_terms:5760,rational_operations:10000,gcd_steps:500000,integer_checks:300000,vertices:2};
  const work=Object.fromEntries(Object.keys(caps).map(k=>[k,0]));
  function hit(k){need(work[k]<caps[k],"cap:"+k);work[k]++;}
  function I(n){hit("integer_checks");need((n<0n?-n:n).toString(2).length<=16384,"integer_bits");return n;}
  function R(n,d=1n){hit("rational_operations");I(n);I(d);need(d>0n,"den");let a=n<0n?-n:n,b=d;while(b){hit("gcd_steps");[a,b]=[b,a%b];}return [n/a,d/a];}
  const signedHex=s=>{need(typeof s==="string"&&/^-?0x[0-9a-f]+$/.test(s),"signed_hex");return I(s[0]==="-"?-BigInt(s.slice(1)):BigInt(s));};
  const read=o=>R(BigInt(o.n),BigInt(o.d)),oldR=o=>R(signedHex(o.numerator_hex),signedHex(o.denominator_hex));
  const add=(a,b)=>R(I(a[0]*b[1]+b[0]*a[1]),I(a[1]*b[1]));
  const sub=(a,b)=>R(I(a[0]*b[1]-b[0]*a[1]),I(a[1]*b[1]));
  const mul=(a,b)=>R(I(a[0]*b[0]),I(a[1]*b[1]));
  const div=(a,b)=>{need(b[0]>0n,"positive_divisor");return R(I(a[0]*b[1]),I(a[1]*b[0]));};
  const cmp=(a,b)=>{const n=I(a[0]*b[1]-b[0]*a[1]);return n<0n?-1:n>0n?1:0;};
  const json=a=>({n:String(a[0]),d:String(a[1])}),hex=n=>"0x"+n.toString(16);
  const fold=(xs,w)=>add(mul(xs[0],w[0]),mul(xs[1],w[1]));
  try {
  need(candidate.schema==="hepta.saved-at-token-halves.q52-point.v1"&&candidate.validated===true&&catalog.passed===true&&rewardStudy.passed===true,"inputs_completed");
  const x=candidate.point.map(read),one=R(1n),zero=R(0n);
  const marginals=[[x[0],sub(sub(one,x[0]),x[1]),x[1]],[x[2],sub(sub(one,x[2]),x[3]),x[3]]];
  need(marginals.every(ms=>ms.every(r=>r[0]>=0n)),"nonnegative_marginals");
  const weights=[];for(let a=0;a<3;a++)for(let b=0;b<3;b++)weights.push(mul(marginals[0][a],marginals[1][b]));
  need(weights.reduce((a,b)=>add(a,b),zero)[0]===weights.reduce((a,b)=>add(a,b),zero)[1],"root_sum1");
  let rootDen=1n;
  for(const r of weights){let a=rootDen,b=r[1];while(b){hit("gcd_steps");[a,b]=[b,a%b];}rootDen=I(rootDen/a*r[1]);}
  const wn=weights.map(r=>I(r[0]*(rootDen/r[1]))),den=I(D*rootDen),contexts=[],raw=[];
  for(let ctx=0;ctx<2;ctx++){
    const score=rewardStudy.groups[2+ctx].result;
    need(score.policy==="mean600"&&score.index===ctx&&score.identity===[1059,205][ctx],"fixed_mean_context");
    const laws=Array.from({length:9},(_,c)=>catalog.new_law_tables.find(z=>z.column===c&&z.index===ctx));
    need(laws.every(l=>l&&l.source_original_law_sha256===score.binding.law_sha256&&l.mass_denominator_hex==="0x"+D.toString(16)),"law_score_binding");
    const numerators=[],grouped=new Map();let total=0n,p=0n,q=0n,cost=0n,ml=0n,mh=0n;
    for(let k=0;k<320;k++){
      hit("leaf_rows");const r=score.leaves[k];need(r.leaf_index===k&&r.score_evaluated===true,"leaf_identity");
      let n=0n;for(let a=0;a<9;a++){hit("weighted_mass_terms");n=I(n+I(wn[a]*BigInt(laws[a].complete_leaf_mass_numerators_hex[k])));}
      need(n>=0n,"nonnegative_terminal_mass");numerators.push(n);total=I(total+n);
      const lo=BigInt(r.exponential160.lo),hi=BigInt(r.exponential160.hi),pn=BigInt(r.pixel_numerator_hex),qn=BigInt(r.quality_numerator_hex),cn=BigInt(r.observed_linear_mac);
      p=I(p+n*pn);q=I(q+n*qn);cost=I(cost+n*cn);ml=I(ml+n*lo);mh=I(mh+n*hi);
      const key=r.argument_numerator_hex,c=I(n-BigInt(r.numerator_hex)*rootDen);let z=grouped.get(key);
      if(!z){z={c:0n,lo,hi};grouped.set(key,z);}z.c=I(z.c+c);if(lo>z.lo)z.lo=lo;if(hi<z.hi)z.hi=hi;need(z.lo<=z.hi,"shared_exp_intersection");
    }
    need(total===den,"complete_normalization");
    let dl=0n,dh=0n;for(const z of grouped.values()){dl=I(dl+z.c*(z.c>=0n?z.lo:z.hi));dh=I(dh+z.c*(z.c>=0n?z.hi:z.lo));}
    const pden=BigInt(score.pixel_denominator_hex),newScores={negative_quality:R(-q,den*pden),pixel:R(p,den*pden),raw_linear_mac:R(cost,den),normalized_linear_mac:R(cost,den*18000n)};
    const delta={moment:[R(dl,den*G),R(dh,den*G)]};
    for(const name of Object.keys(newScores)){const z=sub(newScores[name],oldR(score.expectations[name]));delta[name]=[z,z];}
    for(const name of Object.keys(delta)){
      const cs=input.coefficientByContext[ctx].coefficients,fromCoefficients=[zero,zero];
      for(let j=0;j<4;j++){fromCoefficients[0]=add(fromCoefficients[0],mul(x[j],read(cs[j][name].lo)));fromCoefficients[1]=add(fromCoefficients[1],mul(x[j],read(cs[j][name].hi)));}
      need(cmp(fromCoefficients[0],delta[name][0])<=0&&cmp(delta[name][1],fromCoefficients[1])<=0,"independent_leaf_vs_coefficient_enclosure:"+name);
    }
    const absoluteM=[R(ml,den*G),R(mh,den*G)],baseM=[R(BigInt(score.reward_moment160.lo),G),R(BigInt(score.reward_moment160.hi),G)];
    raw.push({delta,absoluteM,baseM});
    contexts.push({index:ctx,identity:score.identity,source_law_sha256:score.binding.law_sha256,
      mass_denominator_hex:hex(den),complete_leaf_mass_numerators_hex:numerators.map(hex),positive_leaves:numerators.filter(n=>n>0n).length,
      normalization_exact:true,absolute_root_moment:{lo:json(absoluteM[0]),hi:json(absoluteM[1])},
      scores:Object.fromEntries(Object.entries(newScores).map(([k,v])=>[k,json(v)])),
      delta:Object.fromEntries(Object.entries(delta).map(([k,v])=>[k,{lo:json(v[0]),hi:json(v[1])}]))});
  }
  const weightsMu=[[R(513n,1024n),R(511n,1024n)],[R(511n,1024n),R(513n,1024n)]],vertices=[],supports={};let maxRatioLo=null,maxRatioHi=null;
  for(let v=0;v<2;v++){
    hit("vertices");const w=weightsMu[v],differences={};
    for(const name of Object.keys(raw[0].delta)){
      const lo=fold(raw.map(r=>r.delta[name][0]),w),hi=fold(raw.map(r=>r.delta[name][1]),w);
      differences[name]={lo:json(lo),hi:json(hi)};
      if(!supports[name])supports[name]={lo,hi};else{if(cmp(lo,supports[name].lo)>0)supports[name].lo=lo;if(cmp(hi,supports[name].hi)>0)supports[name].hi=hi;}
    }
    const rl=div(fold(raw.map(r=>r.absoluteM[0]),w),fold(raw.map(r=>r.baseM[1]),w)),rh=div(fold(raw.map(r=>r.absoluteM[1]),w),fold(raw.map(r=>r.baseM[0]),w));
    if(maxRatioLo===null||cmp(rl,maxRatioLo)>0)maxRatioLo=rl;if(maxRatioHi===null||cmp(rh,maxRatioHi)>0)maxRatioHi=rh;
    vertices.push({identity:[1059,205][v],differences,ratio:{lo:json(rl),hi:json(rh)}});
  }
  const uniform=[R(1n,2n),R(1n,2n)],uniformDelta=[fold(raw.map(r=>r.delta.moment[0]),uniform),fold(raw.map(r=>r.delta.moment[1]),uniform)];
  need(cmp(read(candidate.bound.lo),uniformDelta[0])<=0&&cmp(uniformDelta[1],read(candidate.bound.hi))<=0,"full_leaf_objective_in_fixed_point_bound");
  need(Object.values(supports).every(z=>z.hi[0]<=0n)&&supports.moment.hi[0]<0n,"mean_reference_gates_and_strict_gain");
  need(work.leaf_rows===640&&work.weighted_mass_terms===5760&&work.vertices===2,"fixed_complete_work");
  return {schema:"hepta.saved-at-token-halves.q52-full-leaf-verification.v1",passed:true,
    root_weights:weights.map(json),marginals:marginals.map(ms=>ms.map(json)),contexts,vertices,
    supports:Object.fromEntries(Object.entries(supports).map(([k,v])=>[k,{lo:json(v.lo),hi:json(v.hi)}])),
    uniform_root_moment:{lo:json(fold(raw.map(r=>r.absoluteM[0]),uniform)),hi:json(fold(raw.map(r=>r.absoluteM[1]),uniform))},
    uniform_delta:{lo:json(uniformDelta[0]),hi:json(uniformDelta[1])},
    worst_same_mu_ratio:{lo:json(maxRatioLo),hi:json(maxRatioHi)},
    worst_same_mu_CE_gain:{lo:json(div(sub(one,maxRatioHi),R(5n))),hi:json(div(sub(one,maxRatioLo),mul(R(5n),maxRatioLo)))},
    profile:"counterfactual_fixed_linear_MAC",selector_coin_cost:null,physical_execution_verified:false,
    new_exp:0,new_log:0,new_model:0,work,caps};
  } catch(error) {return {schema:"hepta.saved-at-token-halves.q52-full-leaf-verification.v1",passed:false,first_error:{type:error.name,message:String(error.message)},work,caps,new_model:0,new_exp:0,new_log:0};}
}
