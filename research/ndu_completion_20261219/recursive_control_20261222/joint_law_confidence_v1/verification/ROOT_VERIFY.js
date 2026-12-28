"use strict";
function reviewJointLaw(h,source,actual) {
 const out={schema:"hepta.joint-law-root-review.v1",passed:false,checks:0,confidence_cases:0,compression_cases:0,tight_exp_checks:0,first_error:null,new_H:0,new_Rust:0,new_model:0,new_samples:0,original_entry_reexecuted:false};
 const ck=(v,s)=>{out.checks++;if(!v)throw Error(s);};
 const equal=(a,b,s)=>ck(JSON.stringify(a)===JSON.stringify(b),s);
 const members=b=>{const m={};for(const f of b.payloads){ck(m[f.name]===undefined,"unique member "+f.name);ck(f.encoding==="utf-8","utf8 member");const v=h.utf8(f.content);ck(v.length===f.bytes&&h.sha256(v)===f.sha256,"pin "+f.name);m[f.name]=f.content;}return m;};
 let ops=0;
 function q(n,d=1n){if(++ops>100000)throw Error("root operation cap");if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return [n/a,d/a];}
 const R=v=>q(BigInt(v[0]),BigInt(v[1])),I=v=>q(BigInt(v)),A=(a,b)=>q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),N=a=>[-a[0],a[1]],S=(a,b)=>A(a,N(b)),M=(a,b)=>q(a[0]*b[0],a[1]*b[1]),D=(a,b)=>q(a[0]*b[1],a[1]*b[0]),C=(a,b)=>a[0]*b[1]-b[0]*a[1],abs=a=>a[0]<0n?N(a):a;
 const eq=(a,b,s)=>ck(C(a,b)===0n,s),le=(a,b,s)=>ck(C(a,b)<=0n,s),z=I(0),one=I(1),four=I(4),minimum=(a,b)=>C(a,b)<0n?a:b,maximum=(a,b)=>C(a,b)>0n?a:b;
 const power=(a,n)=>q(a[0]**BigInt(n),a[1]**BigInt(n));
 function taylor(x,n) {
  const fac=[1n];for(let k=1;k<=n+1;k++)fac.push(fac[k-1]*BigInt(k));
  let value=q(1n,fac[n]);
  for(let k=n-1;k>=0;k--)value=A(M(value,x),q(1n,fac[k]));
  const tail=D(D(power(x,n+1),q(fac[n+1])),S(one,D(x,I(n+2))));
  return [value,A(value,tail)];
 }
 const flow=(E,y)=>S(D(M(four,A(y,four)),A(four,M(S(one,E),y))),four);
 try{
  const sm=members(source),am=members(actual);
  ck(source.actual===null&&actual.actual.entry_attempts===1&&actual.actual.complete,"original source and entry state");
  for(const [name,content] of Object.entries(sm))ck(am[name]===content,"unchanged frozen source "+name);
  const p=JSON.parse(sm["FIXED_PLAN.json"]),r=JSON.parse(am["actual/RESULT.json"]),e=JSON.parse(am["actual/EXECUTION.json"]),request=JSON.parse(sm["REQUEST.json"]);
  ck(r.complete&&r.first_error===null&&e.complete&&e.entry_attempts===1,"original reference completed once");
  ck(request.entry_attempts===0&&request.actual===null&&request.source_frozen_before_entry,"request frozen before entry");
  ck(e.result.bytes===h.utf8(am["actual/RESULT.json"]).length&&e.result.sha256===h.sha256(h.utf8(am["actual/RESULT.json"])),"execution result binding");
  ck(e.source.blob==="14f6c1a8e654af9f1e7e2e6a697e14e79f1969fc"&&e.source.entry_attempts===0&&e.source.full_readback_equal,"execution source binding");
  equal(e.scope,p.scope,"execution scope");equal(r.scope,p.scope,"result scope");
  ck(Object.entries(p.scope).every(([k,v])=>typeof v==="boolean"?!v:v===0),"no physical or production activity");
  ck(r.confidence.length===12&&r.compression.length===10&&p.caps.production_atoms===32&&p.caps.slots===64,"frozen cardinalities and native cap");
  for(let i=0;i<p.confidence.length;i++){
   const c=p.confidence[i],a=r.confidence[i];out.confidence_cases++;
   for(const k of ["name","K","n","epsilon","delta","alpha","complete_support","predictable_selection"])equal(a[k],c[k],"confidence input "+k);
   ck(a.status===c.expected,"declared confidence status");
   let expected;
   if(!c.complete_support)expected="support_unavailable";
   else if(!c.predictable_selection)expected="sampling_contract_unavailable";
   else if(c.K===1)expected="exact_complete_singleton";
   else if(c.n===0||C(R(c.epsilon),one)===0n)expected="vacuous_full_radius";
   else{
    const eps=R(c.epsilon),x=M(I(2*c.n),M(eps,eps)),level=D(M(R(c.delta),R(c.alpha)),I(c.n*(c.n+1))),subsets=(1n<<BigInt(c.K))-2n;
    const coarse=taylor(x,64),tight=taylor(x,96),b=a.numerical;out.tight_exp_checks++;
    ck(b!==null&&b.subset_count===String(subsets),"complete nontrivial subset count");
    eq(R(b.alpha_spent_at_n),level,"per-cell per-count level");eq(R(b.exponent),x,"concentration exponent");
    for(let k=0;k<2;k++)eq(R(b.exp_interval[k]),coarse[k],"original exp64 endpoint");
    le(coarse[0],tight[0],"tight96 lower within64");le(tight[1],coarse[1],"tight96 upper within64");
    const lower=D(I(subsets),coarse[1]),upper=D(I(subsets),coarse[0]);
    eq(R(b.failure_union_bound_interval[0]),lower,"union lower");eq(R(b.failure_union_bound_interval[1]),upper,"union upper");
    expected=C(upper,level)<=0n?"qualified":C(lower,level)>0n?"insufficient_bound":"unresolved_probability_bound";
    if(expected==="qualified")le(D(I(subsets),tight[0]),level,"independent tight confidence qualification");
    if(expected==="insufficient_bound")ck(C(D(I(subsets),tight[1]),level)>0n,"independent tight insufficiency");
   }
   ck(a.status===expected,"independent confidence disposition");
   if(a.numerical===null)ck(["support_unavailable","sampling_contract_unavailable","exact_complete_singleton","vacuous_full_radius"].includes(a.status),"non-numerical refusal or exact bound");
  }
  for(let i=0;i<p.compression.length;i++){
   const c=p.compression[i],a=r.compression[i];out.compression_cases++;
   equal(a.counts,c.counts,"original counts");ck(a.name===c.name&&a.slots===c.slots&&a.full_support_size===c.counts.length,"compression identity");
   ck(a.production_registered===false&&a.legacy_world_identity_adopted===false,"no synthetic world adoption");
   const n=c.counts.reduce((s,x)=>s+BigInt(x),0n),den=BigInt(c.slots);
   ck(a.total===String(n)&&a.status===c.expected,"total and planned status");
   if(n===0n){ck(a.status==="no_empirical_law"&&a.compressed_counts===undefined,"zero law unavailable");continue;}
   if(n>16384n){ck(a.status==="sample_cap"&&a.compressed_counts===undefined,"sample cap");continue;}
   const atoms=c.counts.map((v,index)=>({index,quotient:BigInt(v)*den/n,remainder:BigInt(v)*den%n}));
   const extra=Number(den-atoms.reduce((s,v)=>s+v.quotient,0n));
   const order=atoms.slice().sort((l,r)=>l.remainder===r.remainder?l.index-r.index:l.remainder>r.remainder?-1:1);
   const allocation=atoms.map(v=>v.quotient);for(let j=0;j<extra;j++)allocation[order[j].index]++;
   equal(a.compressed_counts,allocation.map(Number),"independent exact apportionment");
   equal(a.canonical_atom_order,c.counts.map((_,j)=>"atom_"+String(j).padStart(3,"0")),"tie order");
   ck(allocation.reduce((s,v)=>s+v,0n)===den,"compressed total");
   let positive=z,negative=z,meanP=z,meanQ=z,dual=z;
   for(let j=0;j<c.counts.length;j++){
    const pj=q(BigInt(c.counts[j]),n),qj=q(allocation[j],den),difference=S(pj,qj),value=I([-4,-3,-1,0][j%4]);
    le(abs(difference),q(1n,den),"per-atom allocation bound");
    if(c.counts[j]===0)ck(allocation[j]===0n,"zero empirical atom retained at zero");
    if(C(difference,z)>0n){positive=A(positive,difference);dual=A(dual,M(I(-4),difference));}else negative=A(negative,N(difference));
    meanP=A(meanP,M(pj,value));meanQ=A(meanQ,M(qj,value));
   }
   eq(positive,negative,"signed probability mass conservation");eq(R(a.exact_compression_tv),positive,"TV as positive mass");
   eq(R(c.expected_tv),positive,"analytic TV");equal(c.expected_counts,allocation.map(Number),"frozen expected apportionment");
   const count=allocation.filter(v=>v>0n).length;
   ck(a.positive_atoms===count&&a.production_atom_cap_pass===(count<=32)&&a.numeric_mass_cap_pass===true,"distinct mass and atom bounds");
   ck(a.status===(count<=32?"compressed":"atom_cap_exceeded"),"current native atom cap");
   const E=R(p.flow_E),fp=flow(E,meanP),fq=flow(E,meanQ),radius=M(M(four,E),positive),lo=maximum(I(-4),S(fq,radius)),hi=minimum(z,A(fq,radius)),f=a.flow_check;
   for(const [name,value] of [["empirical_mean",meanP],["compressed_mean",meanQ],["empirical_flow",fp],["compressed_flow",fq],["compression_radius",radius],["dual_witness_difference",dual]])eq(R(f[name]),value,"flow identity "+name);
   eq(R(f.enclosure[0]),lo,"flow lower");eq(R(f.enclosure[1]),hi,"flow upper");le(lo,fp,"true empirical flow lower inclusion");le(fp,hi,"true empirical flow upper inclusion");
   eq(abs(dual),M(four,positive),"exact TV dual extremum");le(abs(S(meanP,meanQ)),M(four,positive),"bounded-value transport");
   if(c.confidence){
    const b=r.confidence.find(v=>v.name===c.confidence),joined=a.statistical_composition;
    ck(b.status==="qualified"&&BigInt(b.n)===n&&b.K===c.counts.length,"matched statistical cell");
    const rho=minimum(one,A(R(b.epsilon),positive)),exactRadius=M(M(four,E),rho),Q=1n<<32n,scaled=M(exactRadius,q(Q)),ceil=scaled[0]/scaled[1]+(scaled[0]%scaled[1]===0n?0n:1n),rounded=q(ceil,Q);
    eq(R(joined.total_tv_upper),rho,"TV triangle sum");eq(R(joined.flow_radius_exact),exactRadius,"joined flow radius");eq(R(joined.flow_radius_outward_q32),rounded,"Q32 outward radius");
    le(exactRadius,rounded,"rounded covers exact");ck(C(S(rounded,exactRadius),q(1n,Q))<0n,"rounding overhead below one tick");
    ck(joined.sampling_assumptions_empirically_verified===false,"sampling contract remains an assumption");
   }else ck(a.statistical_composition===undefined,"no invented statistical join");
  }
  const al=p.allocation,x=al.expected_counts.map(BigInt),v=al.comparison_counts.map(BigInt),weights=al.weights.map(BigInt),costs=al.costs.map(BigInt);
  ck(x.reduce((s,n,i)=>s+costs[i]*n,0n)===BigInt(al.budget),"allocation feasible budget");
  eq(q(weights[0]**2n,costs[0]**2n*x[0]**3n),q(weights[1]**2n,costs[1]**2n*x[1]**3n),"squared positive KKT ratios");
  const first=q(25n,18n),second=q(9n,5n);eq(R(r.allocation.squared_objective),first,"analytic objective optimum");eq(R(r.allocation.comparison_squared_objective),second,"analytic equal-allocation objective");ck(C(first,second)<0n,"strict error-budget improvement");
  equal(r.allocation.counts,x.map(String),"actual selected counts");equal(r.allocation.comparison_counts,v.map(String),"actual comparison counts");
  ck(r.allocation.true_NDU_or_model_improvement_claimed===false,"no synthetic objective-to-model improvement inference");
  ck(r.actual_work.exp_terms===out.tight_exp_checks*64&&r.actual_work.confidence_cases===12&&r.actual_work.compression_cases===10,"original bounded work totals");
  ck(r.actual_work.rational_operations<=p.caps.rational_operations&&r.actual_work.gcd_steps<=p.caps.gcd_steps&&r.actual_work.max_integer_bits<=p.caps.integer_bits,"original work within frozen caps");
  out.passed=true;
 }catch(e){out.first_error={name:e.name,message:String(e.message)};}
 out.root_rational_operations=ops;return out;
}
return {reviewJointLaw};