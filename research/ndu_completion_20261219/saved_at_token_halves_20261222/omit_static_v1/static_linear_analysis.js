function staticAtLinearAnalysis(q52NodeLaw,q52Leaf,rewardStudy){
  "use strict";
  const need=(b,k)=>{if(!b)throw Error(k);},D=1n<<208n,G=1n<<160n;
  const work={leaf_rows:0,rational_operations:0,gcd_steps:0},caps={leaf_rows:640,rational_operations:1000,gcd_steps:100000};
  function hit(k){need(work[k]<caps[k],"cap:"+k);work[k]++;}
  function R(n,d=1n){hit("rational_operations");need(d>0n&&(n<0n?-n:n).toString(2).length<=16384&&d.toString(2).length<=16384,"fraction_domain");let a=n<0n?-n:n,b=d;while(b){hit("gcd_steps");[a,b]=[b,a%b];}return [n/a,d/a];}
  const read=o=>R(BigInt(o.n),BigInt(o.d)),add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>R(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),divide=(a,b)=>{need(b[0]>0n,"positive_divisor");return R(a[0]*b[1],a[1]*b[0]);};
  const json=a=>({n:String(a[0]),d:String(a[1])}),fold=(a,w)=>add(mul(a[0],w[0]),mul(a[1],w[1]));
  need(q52NodeLaw.passed===true&&q52Leaf.passed===true&&rewardStudy.passed===true,"source_acceptance");
  const x=R(1440n*5902958103587057n,1n<<70n),fLo=sub(R(1n),x),fHi=divide(R(1n),add(R(1n),x));
  need(fLo[0]>0n,"positive_elementary_factor");
  const raw=[],contexts=[];
  for(let ctx=0;ctx<2;ctx++){
    const law=q52NodeLaw.contexts[ctx],leaf=q52Leaf.contexts[ctx],score=rewardStudy.groups[2+ctx].result;
    need(law.index===ctx&&leaf.index===ctx&&score.index===ctx&&law.source_law_sha256===score.binding.law_sha256&&BigInt(law.mass_denominator_hex)===D,"context_binding");
    let pT=0n,tLo=0n,tHi=0n,nLo=0n,nHi=0n;
    for(let k=0;k<320;k++){
      hit("leaf_rows");const n=BigInt(law.complete_leaf_mass_numerators_hex[k]),r=score.leaves[k];
      if(k>=10&&k<210){pT+=n;tLo+=n*BigInt(r.exponential160.lo);tHi+=n*BigInt(r.exponential160.hi);}
      else{nLo+=n*BigInt(r.exponential160.lo);nHi+=n*BigInt(r.exponential160.hi);}
    }
    const save=R(288n*pT,D),newMAC=sub(read(leaf.scores.raw_linear_mac),save);
    const difference=sub(read(leaf.delta.raw_linear_mac.hi),save);
    const M=[add(R(nLo,D*G),mul(fLo,R(tLo,D*G))),add(R(nHi,D*G),mul(fHi,R(tHi,D*G)))];
    raw.push({save,difference,M});
    contexts.push({index:ctx,identity:law.identity,Pr_A0_T:json(R(pT,D)),structural_linear_MAC_removed:json(save),
      prospective_expected_linear_MAC:json(newMAC),prospective_delta_MAC_vs_mean:json(difference),
      elementary_moment_bound_if_exact_specialization_and_only_fixed_linear_fee:{lo:json(M[0]),hi:json(M[1])}});
  }
  const weights=[[R(513n,1024n),R(511n,1024n)],[R(511n,1024n),R(513n,1024n)]];
  const vertices=weights.map((w,v)=>({identity:[1059,205][v],structural_saving:json(fold(raw.map(r=>r.save),w)),delta_MAC:json(fold(raw.map(r=>r.difference),w))}));
  return {schema:"hepta.saved-at-token-halves.static-head-linear-analysis.v1",
    analysis_completed:true,static_specialization_executed:false,conditions:["same admitted frozen model/input/runtime operators","same common-prefix and output values","same conditional at-ticket law","only fixed linear-MAC fee in this bound"],
    per_T_or_TI_path_removed:{linear_mac:288,linear_bias_add:3,softmax:3,sub:97,div:96,sort:10,gather:1,copy:107,predicates:3,float_export:99,scalar_flags:2,q52_calls:1,q52_ratio_reserved:3,q52_div_reserved:3},
    old_at_events_removed:17,new_controller_events:null,new_controller_physical_cost:null,
    route_MAC:{original:{STOP:6080,T:9568,TI:14496,I:11296,IT:14496},prospective_static:{STOP:6080,T:9280,TI:14208,I:11296,IT:14496}},
    existing_ticket_counts_unchanged:{STOP:2,T:4,TI:4,I:3,IT:4},
    exponential_factor:{argument:"-1440*fee",x:json(x),lo:json(fLo),hi:json(fHi),proof:"1-x <= exp(-x) <= 1/(1+x) for 0<=x<1; no exp call"},
    contexts,vertices,uniform_structural_MAC_saving:json(fold(raw.map(r=>r.save),[R(1n,2n),R(1n,2n)])),
    work,caps,new_model:0,new_exp:0,new_log:0,wall:null,memory:null,all_physical_fees:null};
}