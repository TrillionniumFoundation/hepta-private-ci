// Independent retained-result checks; never invokes solveCostShare.
function verifyCostShareFixtures(cases,results) {
  "use strict";
  const checks=[],work={rational_operations:0,gcd_steps:0};
  const hard={assertions:10000,rational_operations:200000,gcd_steps:2000000,
    intermediate_bits:4097,cases:15,history_per_case:129,coordinates:3};
  const ck=(name,ok)=>{if(checks.length>=hard.assertions)throw Error("check budget");
    checks.push({name,ok:!!ok});if(!ok)throw Error(name);};
  const abs=x=>x<0n?-x:x;
  function Q(n,d=1n){
    if(++work.rational_operations>hard.rational_operations)throw Error("rational work");
    if(abs(n).toString(2).length>hard.intermediate_bits
      ||abs(d).toString(2).length>hard.intermediate_bits)throw Error("integer size");
    if(d===0n)throw Error("zero denominator");
    if(d<0n){n=-n;d=-d;}
    let a=abs(n),b=d;
    while(b!==0n){if(++work.gcd_steps>hard.gcd_steps)throw Error("gcd work");
      const r=a%b;a=b;b=r;}
    return {n:n/a,d:d/a};
  }
  function P(s){if(typeof s!=="string"||s.length>700
    ||!/^(-?(0|[1-9][0-9]*))(\/[1-9][0-9]*)?$/.test(s))throw Error("fraction");
    const p=s.split("/");return Q(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);}
  const T=x=>x.d===1n?String(x.n):x.n+"/"+x.d;
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
  const sub=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
  const mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const div=(a,b)=>Q(a.n*b.d,a.d*b.n);
  const cmp=(a,b)=>{const x=a.n*b.d-b.n*a.d;return x<0n?-1:x>0n?1:0;};
  const sum=xs=>xs.reduce(add,Q(0n)),dot=(a,b)=>sum(a.map((v,i)=>mul(v,b[i])));
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const Z=Q(0n),O=Q(1n);
  ck("exact fixture/result count",cases.length===hard.cases&&results.length===hard.cases);
  for(let index=0;index<cases.length;index++){
    const f=cases[index],r=results[index],n=f.input.A.length,e=f.expected,name=f.name;
    ck(name+": bounded case",n<=hard.coordinates&&r.history.length<=hard.history_per_case);
    ck(name+": expected state",e.allowed_statuses?e.allowed_statuses.includes(r.status):r.status===e.status);
    if(e.reason!==undefined)ck(name+": expected reason",r.reason===e.reason);
    ck(name+": no model/RNG/external solver",r.model_calls===0&&r.random_draws===0&&r.external_solver_calls===0);
    if(e.complete_prefix!==undefined)ck(name+": preserved prefix presence",(r.last_complete!==null)===e.complete_prefix);
    if(r.limits){ck(name+": resource caps",r.work.operations<=r.limits.operations
      &&r.work.gcd_steps<=r.limits.gcd_steps&&r.work.history_bytes<=r.limits.history_bytes);}
    ck(name+": actual evaluation counts",r.work.evaluations===r.history.length
      &&r.work.updates<=r.work.evaluations);
    if(!r.last_complete){ck(name+": no invented completion",r.history.length===0);continue;}
    const A=f.input.A.map(P),c=f.input.c.map(P),l=f.input.l.map(P),D=P(f.input.D);
    const R=sub(O,sum(l)),vertices=l.map((_,j)=>{
      const q=l.map((v,i)=>i===j?add(v,R):v),C=dot(c,q);
      return q.map((v,i)=>div(mul(c[i],v),C));
    });
    const counts=Array(n).fill(0n);let previousChosen=null,previousLower=Z,previousBest=null;
    for(let k=0;k<r.history.length;k++){
      const row=r.history[k],q=row.q.map(P),t=row.t.map(P),p=name+": k"+k;
      ck(p+": exact chronological index",row.iteration===k);
      ck(p+": probability mass",cmp(sum(q),O)===0);
      for(let i=0;i<n;i++)ck(p+": floor "+i,cmp(q[i],l[i])>=0);
      const C=dot(c,q),S=sum(A.map((v,i)=>div(v,q[i]))),F=mul(C,add(S,D));
      ck(p+": original objective",T(F)===row.objective);
      ck(p+": exact transformation",same(t.map(T),q.map((v,i)=>T(div(mul(c[i],v),C)))));
      ck(p+": cost-share mass",cmp(sum(t),O)===0);
      const H=sum(t.map((v,i)=>div(v,c[i])));
      const gradient=t.map((v,i)=>sub(Z,add(div(mul(A[i],c[i]),mul(v,v)),div(D,mul(c[i],mul(H,H))))));
      const scores=vertices.map(v=>dot(gradient,v));
      let choice=0;for(let j=1;j<n;j++)if(cmp(scores[j],scores[choice])<0)choice=j;
      const G=sub(dot(gradient,t),scores[choice]);
      ck(p+": direct full-dot linear minimum",choice===row.chosen_vertex&&T(G)===row.linear_gap&&cmp(G,Z)>=0);
      let lower=sub(F,G);if(cmp(lower,Z)<0)lower=Z;
      if(cmp(lower,previousLower)>0)previousLower=lower;
      if(previousBest===null||cmp(F,previousBest)<0)previousBest=F;
      ck(p+": accumulated exact bounds",T(previousLower)===row.global_lower&&T(previousBest)===row.best_upper&&T(sub(previousBest,previousLower))===row.global_gap);
      if(k>0)counts[previousChosen]+=BigInt(k);
      ck(p+": integer vertex weight prefix",same(counts.map(String),row.vertex_counts));
      if(k>0){const total=Q(BigInt(k)*BigInt(k+1)/2n),want=Array.from({length:n},(_,i)=>
        div(sum(vertices.map((v,j)=>mul(Q(counts[j]),v[i]))),total));
        ck(p+": closed-form iterate",same(want.map(T),t.map(T)));}
      previousChosen=choice;
      if(same(f.input.A,["1","2"])&&same(f.input.c,["1","3"])&&f.input.D==="0"){
        const low=sub(previousLower,P("7")),high=sub(previousBest,P("7"));
        ck(p+": exact irrational optimum enclosed",(cmp(low,Z)<=0||cmp(mul(low,low),P("24"))<=0)
          &&cmp(high,Z)>=0&&cmp(mul(high,high),P("24"))>=0);
      }
    }
    const last=r.last_complete,end=r.history[r.history.length-1],best=r.history[last.candidate.iteration];
    ck(name+": final bounds are retained",last.lower_bound===end.global_lower&&last.upper_bound===end.best_upper&&last.absolute_gap===end.global_gap);
    ck(name+": actual best candidate",same(last.candidate.q,best.q)&&same(last.candidate.t,best.t)&&last.candidate.objective===last.upper_bound);
    if(e.iterations!==undefined)ck(name+": exact iterations",last.iterations===e.iterations);
    if(e.q)ck(name+": known exact minimizer",same(last.candidate.q,e.q));
    if(e.objective)ck(name+": known exact optimum",last.lower_bound===e.objective&&last.upper_bound===e.objective);
    if(e.gradient)ck(name+": exact gradient",same(last.candidate.gradient,e.gradient));
    if(r.solved)ck(name+": achieved stated tolerance",cmp(P(last.absolute_gap),P(f.input.tolerance))<=0);
  }
  return {schema:"hepta.fixed-batch-cost-share-independent-checks.v1",complete:true,
    checks:checks.length,work,limits:hard,check_rows:checks,
    additional_solver_calls:0,model_calls:0,random_draws:0};
}
