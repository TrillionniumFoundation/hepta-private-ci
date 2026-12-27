// Independent retained-result checks; never invokes any optimizer.
function verifyCostShareLineSearch(cases,results) {
  "use strict";
  const checks=[],work={rational_operations:0,gcd_steps:0};
  const hard={assertions:10000,rational_operations:200000,gcd_steps:2000000,
    intermediate_bits:4097,cases:21,history_per_case:129,coordinates:4};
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
    const p=s.split("/"),q=Q(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);
    if(T(q)!==s)throw Error("noncanonical fraction");return q;}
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
      &&r.work.updates<=r.work.evaluations
      &&r.work.trial_returns<=r.work.trial_attempts
      &&r.work.trial_attempts-r.work.trial_returns<=1
      &&r.work.bisections<=r.work.line_searches*(r.limits?.line_bisections||0));
    ck(name+": retained byte accounting",r.work.history_bytes===
      r.history.reduce((total,row)=>total+JSON.stringify(row).length+1,0));
    if(!r.last_complete){ck(name+": no invented completion",r.history.length===0);continue;}
    const A=f.input.A.map(P),c=f.input.c.map(P),l=f.input.l.map(P),D=P(f.input.D);
    const R=sub(O,sum(l)),vertices=l.map((_,j)=>{
      const q=l.map((v,i)=>i===j?add(v,R):v),C=dot(c,q);
      return q.map((v,i)=>div(mul(c[i],v),C));
    });
    let previousChosen=null,previousPoint=null,previousLower=Z,previousBest=null;
    function objective(point) {
      const H=sum(point.map((x,i)=>div(x,c[i])));
      return add(sum(point.map((x,i)=>div(mul(A[i],c[i]),x))),div(D,H));
    }
    function gradientAt(point) {
      const H=sum(point.map((x,i)=>div(x,c[i])));
      return point.map((x,i)=>sub(Z,add(div(mul(A[i],c[i]),mul(x,x)),
        div(D,mul(c[i],mul(H,H))))));
    }
    function verifyStep(step,point,choice,k,p) {
      ck(p+": step context",step&&step.from_iteration===k&&step.chosen_vertex===choice);
      const direction=vertices[choice].map((x,i)=>sub(x,point[i]));
      const at=gamma=>point.map((x,i)=>add(x,mul(gamma,direction[i])));
      const value=gamma=>objective(at(gamma));
      const derivative=gamma=>dot(gradientAt(at(gamma)),direction);
      const br=step.bracket,lo=P(br.lower),hi=P(br.upper);
      ck(p+": bounded segment",cmp(lo,Z)>=0&&cmp(lo,hi)<=0&&cmp(hi,O)<=0);
      ck(p+": left derivative is exact",T(derivative(lo))===br.derivative_lower);
      ck(p+": bisection count",Number.isSafeInteger(step.bisections)
        &&step.bisections>=0&&step.bisections<=r.limits.line_bisections);
      if(br.derivative_upper===null){
        ck(p+": partial initial bracket",step.status==="in_progress"
          &&br.lower==="0"&&br.upper==="1"&&step.bisections===0
          &&br.root_bracketed===false);
        return null;
      }
      const dlo=derivative(lo),dhi=derivative(hi);
      ck(p+": right derivative is exact",T(dhi)===br.derivative_upper);
      ck(p+": retained endpoint values",T(value(lo))===br.lower_value&&T(value(hi))===br.upper_value);
      if(br.root_bracketed){
        ck(p+": exact stationary-root enclosure",cmp(dlo,Z)<=0&&cmp(dhi,Z)>=0);
        ck(p+": exact dyadic bracket width",cmp(sub(hi,lo),Q(1n,1n<<BigInt(step.bisections)))<=0);
      }else ck(p+": right endpoint minimum",br.upper==="1"&&cmp(dhi,Z)<=0);
      if(step.status!=="complete"){
        ck(p+": identified incomplete step",step.status==="in_progress");
        return null;
      }
      const gamma=P(step.selected_gamma),standard=Q(2n,BigInt(k+2));
      const selectedPoint=at(gamma),selectedValue=objective(selectedPoint);
      ck(p+": step gamma and values",cmp(gamma,Z)>=0&&cmp(gamma,O)<=0
        &&T(selectedValue)===step.selected_value&&T(standard)===step.standard_gamma
        &&T(value(standard))===step.standard_value&&T(objective(point))===step.initial_value);
      const options=[{tag:"current",g:Z},{tag:"lower",g:lo},{tag:"upper",g:hi},{tag:"standard",g:standard}];
      ck(p+": actual chosen comparison candidate",options.some(x=>x.tag===step.selected_from&&cmp(x.g,gamma)===0));
      for(const option of options)
        ck(p+": dominates "+option.tag,cmp(selectedValue,value(option.g))<=0);
      ck(p+": monotone objective",cmp(selectedValue,objective(point))<=0);
      if(step.kind==="stationary_exact")ck(p+": exact stationary step",cmp(lo,hi)===0&&cmp(dlo,Z)===0);
      else ck(p+": classified step",["stationary_bracket","right_endpoint"].includes(step.kind));
      return selectedPoint;
    }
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
      if(k>0){
        const update=verifyStep(row.preceding_step,previousPoint,previousChosen,k-1,p);
        ck(p+": exact line-search iterate",same(update.map(T),t.map(T)));
      }else ck(p+": no invented initial step",row.preceding_step===null);
      previousChosen=choice;previousPoint=t;
      if(same(f.input.A,["1","2"])&&same(f.input.c,["1","3"])&&f.input.D==="0"){
        const low=sub(previousLower,P("7")),high=sub(previousBest,P("7"));
        ck(p+": exact irrational optimum enclosed",(cmp(low,Z)<=0||cmp(mul(low,low),P("24"))<=0)
          &&cmp(high,Z)>=0&&cmp(mul(high,high),P("24"))>=0);
      }
    }
    if(r.pending_step!==null)verifyStep(r.pending_step,previousPoint,previousChosen,
      r.history.length-1,name+": pending");
    const last=r.last_complete,end=r.history[r.history.length-1],best=r.history[last.candidate.iteration];
    ck(name+": final bounds are retained",last.lower_bound===end.global_lower&&last.upper_bound===end.best_upper&&last.absolute_gap===end.global_gap);
    ck(name+": actual best candidate",same(last.candidate.q,best.q)&&same(last.candidate.t,best.t)&&last.candidate.objective===last.upper_bound);
    if(e.iterations!==undefined)ck(name+": exact iterations",last.iterations===e.iterations);
    if(e.maximum_iterations!==undefined)ck(name+": bounded convergence iterations",last.iterations<=e.maximum_iterations);
    if(e.known_optimum!==undefined)ck(name+": known optimum enclosed",
      cmp(P(last.lower_bound),P(e.known_optimum))<=0&&cmp(P(e.known_optimum),P(last.upper_bound))<=0);
    if(e.q)ck(name+": known exact minimizer",same(last.candidate.q,e.q));
    if(e.objective)ck(name+": known exact optimum",last.lower_bound===e.objective&&last.upper_bound===e.objective);
    if(e.gradient)ck(name+": exact gradient",same(last.candidate.gradient,e.gradient));
    if(r.solved)ck(name+": achieved stated tolerance",cmp(P(last.absolute_gap),P(f.input.tolerance))<=0);
  }
  return {schema:"hepta.fixed-batch-cost-share-line-search-independent-checks.v2",complete:true,
    checks:checks.length,work,limits:hard,check_rows:checks,
    additional_solver_calls:0,model_calls:0,random_draws:0};
}
