function verifyStrictHBoundary(report, regression) {
let checks=0,steps=0,inverses=0,laws=0;
const check=(n,b)=>{checks++;if(!b)throw Error(n);};
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
const Q=(n,d=1n)=>{if(d<=0n)throw Error("nonpositive denominator");const g=gcd(n,d);return[n/g,d/g];};
const F=x=>{if(!x||!/^-?\d+$/.test(x.numerator)||!/^\d+$/.test(x.denominator))throw Error("fraction");return Q(BigInt(x.numerator),BigInt(x.denominator));};
const add=(x,y)=>Q(x[0]*y[1]+y[0]*x[1],x[1]*y[1]);
const sub=(x,y)=>Q(x[0]*y[1]-y[0]*x[1],x[1]*y[1]);
const mul=(x,y)=>Q(x[0]*y[0],x[1]*y[1]);
const div=(x,y)=>{if(y[0]<=0n)throw Error("nonpositive divisor");return Q(x[0]*y[1],x[1]*y[0]);};
const eq=(x,y)=>x[0]*y[1]===y[0]*x[1],le=(x,y)=>x[0]*y[1]<=y[0]*x[1],lt=(x,y)=>x[0]*y[1]<y[0]*x[1];
const min=(x,y)=>le(x,y)?x:y,max=(x,y)=>le(x,y)?y:x;
const floor=x=>x[0]>=0n?x[0]/x[1]:-((-x[0]+x[1]-1n)/x[1]);
const ceil=x=>-floor(Q(-x[0],x[1]));
const pair=x=>[F(x[0]),F(x[1])],peq=(x,y)=>eq(x[0],y[0])&&eq(x[1],y[1]);
const zero=Q(0n),one=Q(1n),two=Q(2n),four=Q(4n),rho=Q(5764607523034235n,1n<<58n),b=Q(5764607523034235n,1n<<60n),beta=Q(3602879701896397n,1n<<55n);
const profileA=add(one,rho),sourceA=add(profileA,Q(5n,1n<<58n));
const profiles={PROFILE_PARAMETER_REAL_LIFT:profileA,SOURCE_COEFFICIENT_REAL_LIFT:sourceA};
const work=w=>{check("work budget",w.operations<=w.operation_limit&&w.operation_limit===1000000);check("integer budget",w.maximum_integer_bits<=w.integer_bits_limit&&w.integer_bits_limit===16384);};
function verifyInverse(r) {
inverses++;const a=profiles[r.target];check("target",!!a);const m=sub(a,b),rhs=pair(r.rhs),p=r.work.working_bits,S=1n<<BigInt(p),tol=F(r.tolerance);
const down=x=>Q(floor(mul(x,Q(S))),S),up=x=>Q(ceil(mul(x,Q(S))),S);
check("status",r.status==="ENCLOSED");check("precision",p>=40&&p<=152&&eq(tol,Q(1n,1n<<BigInt(p-24))));
check("rhs order",le(rhs[0],rhs[1]));check("rhs width",le(sub(rhs[1],rhs[0]),div(mul(m,tol),four)));
check("domain",le(pair(r.domain_lower_h_interval)[1],rhs[0])&&le(rhs[1],zero));
let cur=[Q(-4n),zero];
for(let i=0;i<r.steps.length;i++){steps++;const s=r.steps[i],c=div(add(cur[0],cur[1]),two),h=pair(s.h_interval);let next;
check("index and before",s.iteration===i&&peq(pair(s.before),cur));check("middle",eq(F(s.middle),c));
check("H width",le(h[0],h[1])&&le(sub(h[1],h[0]),Q(128n,S)));
if(s.branch==="ROOT_RIGHT"){check("right sign",lt(h[1],rhs[0]));next=[max(cur[0],down(c)),cur[1]];}
else if(s.branch==="ROOT_LEFT"){check("left sign",lt(rhs[1],h[0]));next=[cur[0],min(cur[1],up(c))];}
else if(s.branch==="OVERLAP_SLOPE"){check("overlap",le(rhs[0],h[1])&&le(h[0],rhs[1]));next=[max(cur[0],down(add(c,div(sub(rhs[0],h[1]),m)))),min(cur[1],up(add(c,div(sub(rhs[1],h[0]),m))))];}
else throw Error("unknown inverse branch");
check("after",peq(pair(s.after),next));check("nested",le(cur[0],next[0])&&le(next[0],next[1])&&le(next[1],cur[1]));cur=next;
}
check("final",peq(cur,pair(r.bracket)));check("width",eq(sub(cur[1],cur[0]),F(r.width))&&le(F(r.width),tol));
check("iteration count",r.iterations===r.steps.length&&r.iterations<=p-24+8);work(r.work);return cur;
}


check("boundary complete",report.status==="COMPLETE"&&report.cases_started===18&&report.cases_completed===18&&report.rows.length===18);
check("fraction contracts",report.external_fraction_bits===2048&&report.internal_fraction_bits===4096);
const ids=new Set(),counts={};let predicates=0;
const bitlen=x=>(x<0n?-x:x).toString(2).length;
const anchors={near_minus_one:{x:add(Q(-1n),Q(1n,1n<<2047n)),a:Q(-1n),index:3},near_zero:{x:Q(-1n,1n<<2047n),a:zero,index:6},near_minus_four:{x:add(Q(-4n),Q(1n,1n<<2046n)),a:Q(-4n),index:0}};
for(const row of report.rows){
 check("unique boundary id",!ids.has(row.id));ids.add(row.id);check("complete boundary row",row.status==="COMPLETE");counts[row.kind]=(counts[row.kind]||0)+1;
 for(const c of row.checks){check("saved boundary predicate",c.passed===true);predicates++;}
 if(row.kind==="MAX_EXTERNAL_H"){
  const target=Object.keys(profiles).find(t=>row.id.startsWith("H_"+t+"_"));
  check("fixed boundary H target",Boolean(target));
  const label=row.id.slice(("H_"+target+"_").length),spec=anchors[label];
  check("fixed boundary H point",Boolean(spec)&&eq(F(row.x),spec.x)&&eq(F(row.anchor),spec.a));
  const x=F(row.x);check("2048-bit admission",Math.max(bitlen(x[0]),bitlen(x[1]))===2048);
  const candidate=pair(row.candidate),reference=pair(row.anchor_reference_192),bridge=pair(row.slope_bridge_192);
  const delta=sub(x,spec.a),m=sub(profiles[target],b),M=add(profiles[target],b),S=1n<<192n;
  const down=v=>Q(floor(mul(v,Q(S))),S),up=v=>Q(ceil(mul(v,Q(S))),S);
  const exact=[down(add(reference[0],min(mul(m,delta),mul(M,delta)))),up(add(reference[1],max(mul(m,delta),mul(M,delta))))];
  check("exact outward slope bridge",peq(bridge,exact));
  check("bridge within returned H",le(candidate[0],bridge[0])&&le(bridge[0],bridge[1])&&le(bridge[1],candidate[1]));
  check("152-bit H width",le(sub(candidate[1],candidate[0]),Q(128n,1n<<152n)));
  const older=regression.rows.find(r=>r.id==="H_"+target+"_"+spec.index),coarse=pair(older.reference_160);
  check("same anchor reference containment",le(coarse[0],reference[0])&&le(reference[0],reference[1])&&le(reference[1],coarse[1]));
  const T=1n<<160n;check("same 160-bit reference envelope",peq([Q(floor(mul(reference[0],Q(T))),T),Q(ceil(mul(reference[1],Q(T))),T)],coarse));
  check("fresh worst-precision engine",row.work.working_bits===152&&row.work.h_calls===1);work(row.work);
 }else if(row.kind==="MAX_EXTERNAL_INVERSE"){
  const r=row.inverse,target=r.target;check("fixed inverse target id",row.id.startsWith("I_"+target+"_"));
  const low=add(Q(-1n),Q(1n,1n<<2047n)),high=row.id.endsWith("_point")?low:add(Q(-1n),Q(1n,1n<<2046n));
  check("fixed boundary rhs",peq(pair(r.rhs),[low,high]));
  check("rhs bit record",row.input_bits.length===2&&row.input_bits[0]===2048&&row.input_bits[1]===(row.id.endsWith("_point")?2048:2047));
  check("128 output bits",r.work.working_bits===152&&eq(F(r.tolerance),Q(1n,1n<<128n)));
  verifyInverse(r);
 }else if(row.kind==="EXPECTED_EXTERNAL_REJECTION"){
  check("explicit external rejection",row.error_type==="IntervalFailure"&&row.error==="external rational exceeds 2048-bit contract");
 }else throw Error("unknown boundary case");
}
check("boundary case counts",counts.MAX_EXTERNAL_H===6&&counts.MAX_EXTERNAL_INVERSE===4&&counts.EXPECTED_EXTERNAL_REJECTION===8);
check("boundary saved predicates",predicates===3708&&report.predicate_checks===3708);
return {schema:"strict-h-v2-independent-saved-boundary-review-v1",status:"PASS",root_predicate_checks:checks,worker_predicate_checks:predicates,cases:18,inverse_traces:inverses,recorded_inverse_steps:steps,external_max_bit_H_points:6,explicit_external_rejections:8,new_h_calls:0,new_isqrt_calls:0,new_model_calls:0,new_provider_calls:0,scope:"Exact saved-rational boundary identities, slope bridges, reference-envelope consistency, complete inverse traces; source-bound reference formulas reviewed separately."};
}
