"use strict";
function runJointLawReference(plan) {
 const result={schema:"hepta.joint-law-confidence-compression-result.v1",complete:false,confidence:[],compression:[],allocation:null,first_error:null,scope:plan.scope};
 const work={rational_operations:0,gcd_steps:0,max_integer_bits:0,exp_terms:0,confidence_cases:0,compression_cases:0,assertions:0};
 let stage="admission";
 function ck(v,s){work.assertions++;if(!v)throw Error(s);}
 function guard(x){const bits=(x<0n?-x:x).toString(2).length;work.max_integer_bits=Math.max(work.max_integer_bits,bits);if(bits>plan.caps.integer_bits)throw Error("integer bit cap");return x;}
 function rat(n,d=1n){if(++work.rational_operations>plan.caps.rational_operations)throw Error("rational operation cap");guard(n);guard(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){if(++work.gcd_steps>plan.caps.gcd_steps)throw Error("gcd cap");[a,b]=[b,a%b];}return {n:n/a,d:d/a};}
 const z=rat(0n),one=rat(1n),four=rat(4n);
 const read=a=>rat(BigInt(a[0]),BigInt(a[1])),pack=a=>[String(a.n),String(a.d)],same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const add=(a,b)=>rat(guard(a.n*b.d+b.n*a.d),guard(a.d*b.d)),neg=a=>rat(-a.n,a.d),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>rat(guard(a.n*b.n),guard(a.d*b.d)),div=(a,b)=>rat(guard(a.n*b.d),guard(a.d*b.n)),cmp=(a,b)=>guard(a.n*b.d-b.n*a.d),abs=a=>a.n<0n?neg(a):a;
 const min=(a,b)=>cmp(a,b)<=0n?a:b,max=(a,b)=>cmp(a,b)>=0n?a:b,ceil=a=>{ck(a.n>=0n,"nonnegative ceil");return a.n/a.d+(a.n%a.d===0n?0n:1n);};
 const eq=(a,b,s)=>ck(cmp(a,b)===0n,s);
 function expBounds(x){
  ck(cmp(x,z)>=0n&&cmp(x,rat(BigInt(plan.caps.exp_x_max)))<=0n,"fixed exponent domain");
  let term=one,sum=one;for(let k=1;k<=plan.caps.exp_terms;k++){term=div(mul(term,x),rat(BigInt(k)));sum=add(sum,term);work.exp_terms++;}
  const next=div(mul(term,x),rat(65n)),tail=div(next,sub(one,div(x,rat(66n))));
  return [sum,add(sum,tail)];
 }
 function confidence(c){
  work.confidence_cases++;ck(work.confidence_cases<=plan.caps.confidence_cases,"confidence count");
  const row={name:c.name,status:"started",K:c.K,n:c.n,epsilon:c.epsilon,delta:c.delta,alpha:c.alpha,complete_support:c.complete_support,predictable_selection:c.predictable_selection,numerical:null};
  result.confidence.push(row);
  if(!c.complete_support){row.status="support_unavailable";return row;}
  if(!c.predictable_selection){row.status="sampling_contract_unavailable";return row;}
  ck(Number.isSafeInteger(c.K)&&c.K>=1&&c.K<=plan.caps.support&&Number.isSafeInteger(c.n)&&c.n>=0&&c.n<=plan.caps.source_total,"finite profile dimensions");
  const eps=read(c.epsilon),delta=read(c.delta),alpha=read(c.alpha);
  ck(cmp(eps,z)>=0n&&cmp(eps,one)<=0n&&cmp(delta,z)>0n&&cmp(delta,one)<0n&&cmp(alpha,z)>0n&&cmp(alpha,one)<=0n,"confidence scalar domain");
  if(c.K===1){ck(eps.n===0n&&c.n>0,"complete singleton exact request");row.status="exact_complete_singleton";return row;}
  if(c.n===0||cmp(eps,one)===0n){ck(cmp(eps,one)===0n,"no sample full radius");row.status="vacuous_full_radius";return row;}
  const n=BigInt(c.n),C=(1n<<BigInt(c.K))-2n,level=div(mul(delta,alpha),rat(n*(n+1n))),x=mul(rat(2n*n),mul(eps,eps)),E=expBounds(x);
  const failure=[div(rat(C),E[1]),div(rat(C),E[0])];
  row.numerical={subset_count:String(C),alpha_spent_at_n:pack(level),exponent:pack(x),exp_interval:E.map(pack),failure_union_bound_interval:failure.map(pack)};
  row.status=cmp(failure[1],level)<=0n?"qualified":cmp(failure[0],level)>0n?"insufficient_bound":"unresolved_probability_bound";
  return row;
 }
 function flow(E,y){return div(mul(mul(four,E),y),add(four,mul(sub(one,E),y)));}
 function compression(c){
  work.compression_cases++;ck(work.compression_cases<=plan.caps.compression_cases,"compression count");
  const row={name:c.name,status:"started",slots:c.slots,counts:c.counts,full_support_size:c.counts.length,production_registered:false,legacy_world_identity_adopted:false};
  result.compression.push(row);
  ck(Number.isSafeInteger(c.slots)&&c.slots>=1&&c.slots<=plan.caps.slots&&c.counts.length>=1&&c.counts.length<=plan.caps.support,"compression structural cap");
  ck(c.counts.every(n=>Number.isSafeInteger(n)&&n>=0),"nonnegative exact counts");
  const n=c.counts.reduce((a,b)=>a+BigInt(b),0n),D=BigInt(c.slots);row.total=String(n);
  if(n===0n){row.status="no_empirical_law";return row;}
  if(n>BigInt(plan.caps.source_total)){row.status="sample_cap";return row;}
  const slots=c.counts.map(v=>BigInt(v)*D/n),remainders=c.counts.map((v,i)=>({i,remainder:BigInt(v)*D%n}));
  const left=D-slots.reduce((a,b)=>a+b,0n);ck(left>=0n&&left<=BigInt(c.counts.length),"bounded largest remainder");
  remainders.sort((a,b)=>a.remainder===b.remainder?a.i-b.i:a.remainder>b.remainder?-1:1);
  for(let i=0;i<Number(left);i++)slots[remainders[i].i]++;
  ck(slots.reduce((a,b)=>a+b,0n)===D,"exact slot conservation");
  let distance=0n;const signed=[];
  c.counts.forEach((v,i)=>{const d=D*BigInt(v)-n*slots[i];signed.push(d);distance+=d<0n?-d:d;ck((d<0n?-d:d)<n,"each probability error below one slot");if(v===0)ck(slots[i]===0n,"zero empirical atom stays zero");});
  const tv=rat(distance,2n*n*D),positives=slots.filter(v=>v>0n).length;
  row.compressed_counts=slots.map(Number);row.canonical_atom_order=c.counts.map((_,i)=>"atom_"+String(i).padStart(3,"0"));row.positive_atoms=positives;row.exact_compression_tv=pack(tv);
  row.status=positives<=plan.caps.production_atoms?"compressed":"atom_cap_exceeded";
  row.numeric_mass_cap_pass=true;row.production_atom_cap_pass=positives<=plan.caps.production_atoms;
  ck(cmp(tv,one)<=0n&&cmp(tv,rat(BigInt(c.counts.length),2n*D))<0n,"exact TV finite range bound");
  const values=c.counts.map((_,i)=>rat([-4n,-3n,-1n,0n][i%4])),E=read(plan.flow_E);let meanP=z,meanQ=z,dual=z;
  for(let i=0;i<c.counts.length;i++){
   const p=rat(BigInt(c.counts[i]),n),q=rat(slots[i],D);meanP=add(meanP,mul(p,values[i]));meanQ=add(meanQ,mul(q,values[i]));
   const dualValue=rat(signed[i]>0n?-4n:0n);dual=add(dual,mul(sub(p,q),dualValue));
  }
  eq(abs(dual),mul(four,tv),"TV dual witness exactly reaches range times TV");
  const fp=flow(E,meanP),fq=flow(E,meanQ),radius=mul(mul(four,E),tv),interval=[max(rat(-4n),sub(fq,radius)),min(z,add(fq,radius))];
  ck(cmp(abs(sub(meanP,meanQ)),mul(four,tv))<=0n&&cmp(interval[0],fp)<=0n&&cmp(fp,interval[1])<=0n,"empirical-to-compressed Riccati envelope");
  row.flow_check={E:plan.flow_E,empirical_mean:pack(meanP),compressed_mean:pack(meanQ),empirical_flow:pack(fp),compressed_flow:pack(fq),compression_radius:pack(radius),enclosure:interval.map(pack),dual_witness_difference:pack(dual)};
  if(c.confidence){
   const bound=result.confidence.find(v=>v.name===c.confidence);ck(bound&&bound.status==="qualified"&&bound.n===Number(n)&&bound.K===c.counts.length,"same complete statistical cell and count");
   const rho=min(one,add(read(bound.epsilon),tv)),r=mul(mul(four,E),rho),Q32=1n<<32n,rounded=rat(ceil(mul(r,rat(Q32))),Q32);
   row.statistical_composition={confidence_case:c.confidence,statistical_radius:bound.epsilon,compression_radius:pack(tv),total_tv_upper:pack(rho),flow_radius_exact:pack(r),flow_radius_outward_q32:pack(rounded),sampling_assumptions_empirically_verified:false};
  }
  return row;
 }
 function integerRoot(n){let lo=0n,hi=n+1n;for(let i=0;i<256&&hi-lo>1n;i++){const m=(hi+lo)/2n;if(m*m<=n)lo=m;else hi=m;}ck(lo*lo===n,"exact squared objective cross term");return lo;}
 try{
  ck(plan.schema==="hepta.joint-law-confidence-compression-plan.v1"&&plan.confidence.length===12&&plan.compression.length===10&&plan.caps.exp_terms===64,"frozen workload");
  for(const c of plan.confidence){stage="confidence:"+c.name;const row=confidence(c);ck(row.status===c.expected,"declared confidence outcome");}
  for(const c of plan.compression){stage="compression:"+c.name;const row=compression(c);ck(row.status===c.expected,"declared compression outcome");
   if(c.expected_counts){ck(same(row.compressed_counts,c.expected_counts),"independent frozen largest-remainder expectation");eq(read(row.exact_compression_tv),read(c.expected_tv),"frozen exact TV expectation");}}
  stage="allocation";
  const a=plan.allocation.weights.map(BigInt),c=plan.allocation.costs.map(BigInt),n=plan.allocation.expected_counts.map(BigInt),other=plan.allocation.comparison_counts.map(BigInt),B=BigInt(plan.allocation.budget);
  ck(a.length===2&&c.length===2&&n.every(v=>v>0n),"fixed two-cell allocation");
  ck(n.reduce((s,v,i)=>s+c[i]*v,0n)===B&&other.reduce((s,v,i)=>s+c[i]*v,0n)===B,"same actual synthetic budget");
  eq(rat(a[0]*a[0],c[0]*c[0]*n[0]**3n),rat(a[1]*a[1],c[1]*c[1]*n[1]**3n),"KKT derivative ratios");
  const square=ns=>add(add(rat(a[0]*a[0],ns[0]),rat(a[1]*a[1],ns[1])),rat(2n*a[0]*a[1],integerRoot(ns[0]*ns[1])));
  const opt=square(n),comparison=square(other);eq(opt,read(plan.allocation.expected_squared_objectives[0]),"optimal analytic squared objective");eq(comparison,read(plan.allocation.expected_squared_objectives[1]),"equal allocation analytic squared objective");ck(cmp(opt,comparison)<0n,"strict finite allocation improvement for frozen coefficients");
  result.allocation={counts:n.map(String),comparison_counts:other.map(String),cost:B.toString(),squared_objective:pack(opt),comparison_squared_objective:pack(comparison),true_NDU_or_model_improvement_claimed:false};
  result.complete=true;
 }catch(e){result.first_error={stage,name:e.name,message:String(e.message)};}
 result.actual_work=work;return result;
}
return {runJointLawReference};