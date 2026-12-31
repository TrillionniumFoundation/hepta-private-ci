function verifyStrictHReport(report) {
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

check("complete",report.status==="COMPLETE"&&report.cases_started===42&&report.cases_completed===42&&report.rows.length===42);
check("scope",report.model_calls===0&&report.torch_imports===0&&report.optimizer_updates===0&&report.provider_calls===0&&report.hia_calls===0&&!report.machine_risk_equality_established&&!report.unrounded_waveform_mse_established&&!report.full_recursive_value_interval_established);
const counts={},ids=new Set();let predicates=0;
for(const row of report.rows){check("unique id",!ids.has(row.id));ids.add(row.id);check("complete row",row.status==="COMPLETE");counts[row.kind]=(counts[row.kind]||0)+1;
for(const c of row.checks){check("saved predicate "+c.name,c.passed===true);predicates++;}
if(row.kind==="H_ANCHOR"){const c=pair(row.candidate),r=pair(row.reference_160);check("independent enclosure",le(c[0],r[0])&&le(r[0],r[1])&&le(r[1],c[1]));check("candidate bound",le(sub(c[1],c[0]),Q(128n,1n<<104n)));check("reference budget",row.reference_work.operations<=10000&&row.reference_work.maximum_integer_bits<=262144&&row.reference_work.configured_positive_cosh_terms===33&&row.reference_work.configured_atanh_terms===48);work(row.candidate_work);}
if(row.inverse){const q=verifyInverse(row.inverse);if(row.kind==="ANCHOR_ROUNDTRIP")check("roundtrip",le(q[0],F(row.x))&&le(F(row.x),q[1]));}
if(row.kind==="SYNTHETIC_SAVED_WORD_LAW"){
laws++;const l=row.law,ps=l.probabilities.map(F),ys=l.payoffs.map(F),mu=F(l.mean),v=F(l.variance),delta=F(l.delta),psi=pair(l.psi_interval),rate=F(l.rate),sum=xs=>xs.reduce(add,zero);
const mean=sum(ps.map((p,i)=>mul(p,ys[i]))),variance=sum(ps.map((p,i)=>mul(p,mul(sub(ys[i],mean),sub(ys[i],mean)))));
check("law mass",eq(sum(ps),one)&&ps.every(p=>le(zero,p)));
check("law moments",eq(mean,mu)&&eq(variance,v)&&le(zero,v));
check("law coefficients",eq(F(l.beta),beta)&&eq(delta,one)&&le(rate,zero));
const square=add(one,div(v,delta));check("saved sqrt",le(zero,psi[0])&&le(mul(psi[0],psi[0]),square)&&le(square,mul(psi[1],psi[1])));
const rhs=[add(sub(mu,mul(mul(beta,delta),sub(psi[1],one))),mul(delta,rate)),add(sub(mu,mul(mul(beta,delta),sub(psi[0],one))),mul(delta,rate))];
check("saved RHS",peq(rhs,pair(l.rhs_interval))&&peq(rhs,pair(row.inverse.rhs)));check("law isqrt count",l.isqrt_calls===1);
}
if(row.kind==="EXPECTED_REJECTION")check("rejection",row.rejection_type==="IntervalFailure"&&typeof row.rejection==="string"&&row.rejection.length>0);
}
check("kinds",JSON.stringify(counts)===JSON.stringify({H_ANCHOR:14,RATIONAL_RHS:8,ANCHOR_ROUNDTRIP:4,SYNTHETIC_SAVED_WORD_LAW:3,EXPECTED_REJECTION:12,FIXED_PROFILE_IDENTITY:1}));
check("predicate count",predicates===6311&&predicates===report.predicate_checks);check("inverse count",inverses===15);check("isqrt count",laws===3&&report.completed_saved_law_isqrt_calls===3);
const positiveWork=report.rows.flatMap(r=>[r.candidate_work,r.rhs_work,r.inverse?.work].filter(Boolean));
return {schema:"strict-h-independent-saved-arithmetic-root-review-v1",status:"PASS",root_predicate_checks:checks,worker_predicate_checks:predicates,cases:42,inverse_traces:inverses,recorded_inverse_steps:steps,saved_law_rational_rechecks:laws,new_h_calls:0,new_isqrt_calls:0,new_model_calls:0,new_provider_calls:0,retained_positive_case_h_calls:positiveWork.reduce((n,w)=>n+w.h_calls,0),retained_positive_case_grid_operations:positiveWork.reduce((n,w)=>n+w.operations,0),all_menu_arithmetic_operation_count_claimed:false,scope:"Fixed scalar menu and saved rational/trace relations; expected-rejection paths do not retain every engine counter; no full DAG, machine-risk or real-waveform equivalence."};
}
