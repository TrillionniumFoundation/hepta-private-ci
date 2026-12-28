return function runObservationTimingReferenceV3() {
"use strict";
const started=Date.now(), limits={milliseconds:10000,q_calls:30000,gcd_steps:200000,max_bits:4096,cases:64};
let qCalls=0,gcdSteps=0,maxBits=0;
const checks=[],cases=[];
let currentCase=null;
try {
function tick(){if(Date.now()-started>limits.milliseconds)throw Error("reference time bound");}
function bits(a){const n=(a<0n?-a:a).toString(2).length;maxBits=Math.max(maxBits,n);if(n>limits.max_bits)throw Error("integer bound");}
function q(n,d=1n){tick();qCalls++;if(qCalls>limits.q_calls)throw Error("rational bound");n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}bits(n);bits(d);let a=n<0n?-n:n,b=d;while(b){if(++gcdSteps>limits.gcd_steps)throw Error("gcd bound");const t=a%b;a=b;b=t;}return {n:n/a,d:d/a};}
const add=(a,b)=>q(a.n*b.d+b.n*a.d,a.d*b.d);
const sub=(a,b)=>q(a.n*b.d-b.n*a.d,a.d*b.d);
const mul=(a,b)=>q(a.n*b.n,a.d*b.d);
const div=(a,b)=>q(a.n*b.d,a.d*b.n);
const cmp=(a,b)=>{tick();const l=a.n*b.d,r=b.n*a.d;bits(l);bits(r);return l<r?-1:l>r?1:0;};
const eq=(a,b)=>cmp(a,b)===0;
const pack=a=>a.n.toString()+"/"+a.d.toString();
const zero=q(0),one=q(1),two=q(2),four=q(4);
function check(id,passed){checks.push({id,passed:!!passed});if(!passed)throw Error("failed: "+id);}
function phi(e,v){if(cmp(e,one)<0||cmp(v,q(-4))<0||cmp(v,zero)>0)throw Error("flow domain");return div(mul(mul(four,e),v),sub(four,mul(sub(e,one),v)));}
function avg(xs){return div(xs.reduce(add,zero),q(xs.length));}
function variance(xs){const m=avg(xs);return avg(xs.map(x=>mul(sub(x,m),sub(x,m))));}
function posterior(ys,groups){const seen=new Set(),expanded=[];for(const group of groups){const v=avg(group.map(i=>{if(!Number.isInteger(i)||i<0||i>=ys.length||seen.has(i))throw Error("partition");seen.add(i);return ys[i];}));for(const i of group)expanded[i]=v;}if(seen.size!==ys.length)throw Error("incomplete partition");return expanded;}
function bounds(e0,e1,varm){return {
 lower:div(mul(sub(e1,one),varm),mul(mul(four,e0),mul(e1,e1))),
 upper:div(mul(mul(mul(e0,e1),sub(e1,one)),varm),four)
};}
function timing(name,e0,e1,ys,groups){
 currentCase={name,stage:"started"};
 if(cases.length>=limits.cases)throw Error("case bound");
 const ms=posterior(ys,groups),mu=avg(ys),mbar=avg(ms),varm=variance(ms);
 const beforeOuter=avg(ms.map(v=>phi(e1,v))),early=phi(e0,beforeOuter),late=phi(mul(e0,e1),mu),gap=sub(early,late),bound=bounds(e0,e1,varm);
 check(name+":mean",eq(mu,mbar));
 check(name+":semigroup",eq(phi(e0,phi(e1,mu)),late));
 check(name+":Jensen",cmp(gap,zero)>=0);
 check(name+":lower",cmp(gap,bound.lower)>=0);
 check(name+":upper",cmp(gap,bound.upper)<=0);
 check(name+":strict_iff", (cmp(gap,zero)>0)===(cmp(e1,one)>0&&cmp(varm,zero)>0));
 const c={name,e0:pack(e0),e1:pack(e1),ys:ys.map(pack),groups,mean:pack(mu),posterior:ms.map(pack),variance:pack(varm),early:pack(early),late:pack(late),gap:pack(gap),bounds:{lower:pack(bound.lower),upper:pack(bound.upper)}};cases.push(c);
 currentCase=null;
 return {ms,varm,early,late,gap,beforeOuter};
}
const ys=[q(-4),q(-3),q(-1),q(0)],parts=[[[0,1,2,3]],[[0,1],[2,3]],[[0],[1],[2],[3]]];
for(const a of [q(1),q(5,4),q(2)])for(const b of [q(1),q(5,4),q(2)]){
 const runs=parts.map((p,i)=>timing("signal:"+pack(a)+":"+pack(b)+":"+i,a,b,ys,p));
 for(let i=1;i<runs.length;i++){const dvar=sub(runs[i].varm,runs[i-1].varm),gap=sub(runs[i].early,runs[i-1].early),bd=bounds(a,b,dvar);
 check("refinement:"+pack(a)+":"+pack(b)+":"+i,cmp(gap,bd.lower)>=0&&cmp(gap,bd.upper)<=0);
 }
}
const core=timing("exact-two-world",two,two,[q(-4),zero],[[0],[1]]);
const sure=phi(q(4),q(-3,2));
check("counterexample early",eq(core.early,q(-8,3)));
check("counterexample late",eq(core.late,q(-16,5)));
check("counterexample gap",eq(core.gap,q(8,15)));
check("sure value",eq(sure,q(-48,17)));
check("strict action flip",cmp(core.early,sure)>0&&cmp(sure,core.late)>0);
check("policy regret",eq(sub(core.early,sure),q(8,51)));
check("positive shared cost",eq(sub(add(q(-4),q(1,8)),q(1,8)),q(-4))&&eq(sub(add(zero,q(1,8)),q(1,8)),zero));
timing("constant-terminal",q(5,4),q(2),[q(-3,2),q(-3,2)],[[0],[1]]);
function expInterval(x,n){
 if(cmp(x,zero)<0||cmp(x,one)>0||n!==24)throw Error("Taylor domain");
 let term=one,sum=one;
 for(let i=1;i<=n;i++){term=div(mul(term,x),q(i));sum=add(sum,term);}
 const firstOmitted=div(mul(term,x),q(n+1));
 const tail=div(firstOmitted,sub(one,div(x,q(n+2))));
 return {lo:sum,hi:add(sum,tail),tail,terms:n};
}
currentCase={name:"canonical-p00-duration-one-two",stage:"started"};
const exponent=q(1,16),e=expInterval(exponent,24),ee={lo:mul(e.lo,e.lo),hi:mul(e.hi,e.hi)};
function flowInterval(exp,v){return {lo:phi(exp.hi,v),hi:phi(exp.lo,v)};}
const actualEarly=flowInterval(e,q(-2)),actualLate=flowInterval(ee,q(-2)),actualSure=flowInterval(ee,q(-63,32));
check("canonical exponent",eq(div(q(4),q(64)),exponent));
check("canonical positive interval",cmp(e.lo,one)>0&&cmp(e.hi,two)<0);
check("canonical Taylor width",cmp(e.tail,q(1,1n<<120n))<0);
check("canonical early beats sure",cmp(actualEarly.lo,actualSure.hi)>0);
check("canonical sure beats late",cmp(actualSure.lo,actualLate.hi)>0);
const intervalPack=x=>({lower:pack(x.lo),upper:pack(x.hi)});
cases.push({name:"canonical-p00-duration-one-two",preference_q32_axes:["0","0"],per_edge_duration:1,collapsed_duration:2,exponent:pack(exponent),exp_interval:intervalPack(e),Taylor_terms:24,Taylor_tail_bound:pack(e.tail),early:intervalPack(actualEarly),late:intervalPack(actualLate),sure_terminal:"-63/32",sure:intervalPack(actualSure),early_minus_late:{lower:pack(sub(actualEarly.lo,actualLate.hi)),upper:pack(sub(actualEarly.hi,actualLate.lo))},regret_lower:pack(sub(actualEarly.lo,actualSure.hi)),kind:"independent rational enclosure, not a Rust/HIA invocation"});
currentCase=null;
check("all assertions",checks.every(x=>x.passed));
return {schema:"hepta.ndu.observation-timing.reference-result.v3",complete:true,first_error:null,current_case:currentCase,scope:"finite fixed-policy information timing and two-action counterexamples",source_execution_count_for_this_run:1,limits,work:{q_calls:qCalls,gcd_steps:gcdSteps,max_integer_bits:maxBits,elapsed_ms:Date.now()-started},cases,assertions:checks,passed:checks.filter(x=>x.passed).length,failed:checks.filter(x=>!x.passed).length,RNG_calls:0,H_starts:0,Rust_invocations:0,native_invocations:0,model_training_steps:0};
} catch(error) {
return {schema:"hepta.ndu.observation-timing.reference-result.v3",complete:false,first_error:String(error),current_case:currentCase,scope:"finite fixed-policy information timing and two-action counterexamples",source_execution_count_for_this_run:1,limits,work:{q_calls:qCalls,gcd_steps:gcdSteps,max_integer_bits:maxBits,elapsed_ms:Date.now()-started},cases,assertions:checks,passed:checks.filter(x=>x.passed).length,failed:checks.filter(x=>!x.passed).length,RNG_calls:0,H_starts:0,Rust_invocations:0,native_invocations:0,model_training_steps:0};
}
};