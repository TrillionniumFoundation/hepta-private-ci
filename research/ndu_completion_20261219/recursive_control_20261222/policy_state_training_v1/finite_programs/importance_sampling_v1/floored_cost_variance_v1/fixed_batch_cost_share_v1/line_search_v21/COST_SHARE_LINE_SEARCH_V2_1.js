// Exact rational safeguarded line-search solver for C(q) * (S(q) + D), D >= 0.
// No model, RNG, clock, filesystem, network, or external solver calls.
function solveCostShareLineSearch(input) {
  "use strict";
  const HARD = {branches:32, iterations:1024, operations:2000000,
    gcd_steps:10000000, reduced_bits:1024, history_bytes:1048576, line_bisections:32};
  const DEFAULT = {iterations:128, operations:1000000,
    gcd_steps:5000000, reduced_bits:512, history_bytes:262144, line_bisections:24};
  const work = {operations:0, gcd_steps:0, max_reduced_bits:0,
    max_intermediate_bits:0, evaluations:0, updates:0, history_bytes:0,
    line_searches:0, trial_attempts:0, trial_returns:0, bisections:0};
  let limits=null, domainValidated=false, checkpoint=null, pendingStep=null;
  const history=[];
  class Invalid extends Error {}
  class Exhausted extends Error {}
  const fail=(ok,message)=>{if(!ok)throw new Invalid(message);};
  const invariant=(ok,message)=>{if(!ok)throw new Error(message);};
  const abs=n=>n<0n?-n:n;
  const bits=n=>abs(n).toString(2).length;
  const Z=Object.freeze({n:0n,d:1n}),O=Object.freeze({n:1n,d:1n});
  function op() {
    if(work.operations>=limits.operations)throw new Exhausted("rational_operations");
    work.operations++;
  }
  function intermediate(n) {
    const size=bits(n);
    work.max_intermediate_bits=Math.max(work.max_intermediate_bits,size);
    if(size>2*limits.reduced_bits+1)throw new Exhausted("intermediate_bits");
    return n;
  }
  function Q(n,d=1n) {
    op();intermediate(n);intermediate(d);
    invariant(d!==0n,"zero denominator");
    if(d<0n){n=-n;d=-d;}
    let a=abs(n),b=d;
    while(b!==0n){
      if(work.gcd_steps>=limits.gcd_steps)throw new Exhausted("gcd_steps");
      work.gcd_steps++;
      const r=a%b;a=b;b=r;
    }
    n/=a;d/=a;
    const size=Math.max(bits(n),bits(d));
    work.max_reduced_bits=Math.max(work.max_reduced_bits,size);
    if(size>limits.reduced_bits)throw new Exhausted("reduced_bits");
    return Object.freeze({n,d});
  }
  const text=q=>q.d===1n?String(q.n):q.n+"/"+q.d;
  function parse(s) {
    fail(typeof s==="string"&&s.length<=80
      &&/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s),
      "canonical fraction required");
    const p=s.split("/"),q=Q(BigInt(p[0]),p.length===2?BigInt(p[1]):1n);
    fail(text(q)===s,"noncanonical fraction");
    return q;
  }
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
  const sub=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
  const mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const div=(a,b)=>{invariant(b.n!==0n,"division by zero");return Q(a.n*b.d,a.d*b.n);};
  const sq=a=>mul(a,a);
  function cmp(a,b) {
    op();const x=intermediate(a.n*b.d),y=intermediate(b.n*a.d);
    return x<y?-1:x>y?1:0;
  }
  const sum=xs=>xs.reduce(add,Z);
  const dot=(a,b)=>sum(a.map((v,i)=>mul(v,b[i])));
  const vector=xs=>xs.map(text);
  const finish=(status,reason=null)=>({
    schema:"hepta.fixed-batch-cost-share-line-search.v2.1",status,reason,
    solved:status==="optimal_within_tolerance",domain_validated:domainValidated,
    limits,work:{...work},last_complete:checkpoint,history,pending_step:pendingStep,
    model_calls:0,random_draws:0,external_solver_calls:0});
  try {
    fail(input!==null&&typeof input==="object"&&!Array.isArray(input),"input object");
    fail(Object.keys(input).every(k=>["A","c","l","D","tolerance","initial_q","limits"].includes(k)),
      "unknown input field");
    const requested=input.limits===undefined?{}:input.limits;
    fail(requested!==null&&typeof requested==="object"&&!Array.isArray(requested),
      "limits object");
    fail(Object.keys(requested).every(k=>Object.hasOwn(DEFAULT,k)),"unknown limit");
    limits={...DEFAULT,...requested};
    for(const k of Object.keys(DEFAULT)){
      fail(Number.isSafeInteger(limits[k])&&limits[k]>=
        (["iterations","line_bisections"].includes(k)?0:k==="reduced_bits"?32:1)&&limits[k]<=HARD[k],
        "bounded integer limit:"+k);
    }
    fail(Array.isArray(input.A)&&input.A.length>=1&&input.A.length<=HARD.branches,
      "bounded branch count");
    const N=input.A.length;
    fail(Array.isArray(input.c)&&Array.isArray(input.l)
      &&input.c.length===N&&input.l.length===N,"parallel coefficient arrays");
    const A=input.A.map(parse),c=input.c.map(parse),l=input.l.map(parse);
    const D=parse(input.D),epsilon=parse(input.tolerance);
    fail(A.every(x=>cmp(x,Z)>=0)&&c.every(x=>cmp(x,Z)>0)
      &&l.every(x=>cmp(x,Z)>0)&&cmp(D,Z)>=0&&cmp(epsilon,Z)>=0,
      "coefficient domain");
    const Lambda=sum(l);
    fail(cmp(Lambda,O)<0,"floor mass must be below one");
    const R=sub(O,Lambda),C0=dot(c,l),B=A.map((x,i)=>mul(x,c[i]));
    const reciprocal=c.map(x=>div(O,x));
    let q0;
    if(input.initial_q!==undefined){
      fail(Array.isArray(input.initial_q)&&input.initial_q.length===N,
        "initial probability shape");
      q0=input.initial_q.map(parse);
    }else{
      const residual=div(R,Q(BigInt(N)));
      q0=l.map(x=>add(x,residual));
    }
    fail(cmp(sum(q0),O)===0&&q0.every((x,i)=>cmp(x,l[i])>=0),
      "feasible initial probability");
    domainValidated=true;
    const vertexCosts=c.map(x=>add(C0,mul(R,x)));
    const vertices=c.map((_,j)=>c.map((ci,i)=>
      div(mul(ci,i===j?add(l[i],R):l[i]),vertexCosts[j])));
    const cost0=dot(c,q0);
    let t=q0.map((qi,i)=>div(mul(c[i],qi),cost0));
    let precedingStep=null;
    let globalLower=Z,best=null,bestValue=null;

    function evaluate(point) {
      invariant(cmp(sum(point),O)===0&&point.every(x=>cmp(x,Z)>0),
        "cost share simplex invariant");
      const H=dot(reciprocal,point);
      invariant(cmp(H,Z)>0,"positive cost reciprocal");
      const q=point.map((x,i)=>div(mul(reciprocal[i],x),H));
      invariant(cmp(sum(q),O)===0&&q.every((x,i)=>cmp(x,l[i])>=0),
        "inverse mapping preserves all floors");
      const C=dot(c,q),S=sum(A.map((x,i)=>div(x,q[i])));
      const value=add(sum(B.map((x,i)=>div(x,point[i]))),div(D,H));
      invariant(cmp(value,mul(C,add(S,D)))===0,
        "transformed and original objectives agree");
      const gradient=B.map((x,i)=>sub(Z,add(div(x,sq(point[i])),
        div(mul(D,reciprocal[i]),sq(H)))));
      const numerator=dot(gradient,c.map((x,i)=>mul(x,l[i])));
      const vertexScores=c.map((ci,i)=>div(
        add(numerator,mul(R,mul(ci,gradient[i]))),vertexCosts[i]));
      let chosen=0;
      for(let i=1;i<N;i++)if(cmp(vertexScores[i],vertexScores[chosen])<0)chosen=i;
      invariant(cmp(dot(gradient,vertices[chosen]),vertexScores[chosen])===0,
        "explicit linear minimization vertex score");
      const G=sub(dot(gradient,point),vertexScores[chosen]);
      invariant(cmp(G,Z)>=0,"convex linear gap nonnegative");
      const tangentLower=sub(value,G);
      const lower=cmp(tangentLower,Z)>0?tangentLower:Z;
      return {point,q,H,C,S,value,gradient,vertexScores,chosen,G,lower};
    }
    function lineSearch(r,k) {
      pendingStep={from_iteration:k,status:"in_progress",chosen_vertex:r.chosen,
        bracket:{lower:"0",upper:"1",derivative_lower:text(sub(Z,r.G)),
          derivative_upper:null,root_bracketed:false},bisections:0};
      work.line_searches++;
      const direction=vertices[r.chosen].map((x,i)=>sub(x,r.point[i]));
      const deltaH=dot(reciprocal,direction);
      function trial(gamma) {
        work.trial_attempts++;
        const point=r.point.map((x,i)=>add(x,mul(gamma,direction[i])));
        invariant(point.every(x=>cmp(x,Z)>0),"positive segment coordinates");
        const H=dot(reciprocal,point);
        invariant(cmp(H,Z)>0,"positive segment reciprocal cost");
        const value=add(sum(B.map((x,i)=>div(x,point[i]))),div(D,H));
        const derivative=sub(Z,add(
          sum(B.map((x,i)=>div(mul(x,direction[i]),sq(point[i])))),
          div(mul(D,deltaH),sq(H))));
        const out={gamma,point,H,value,derivative};
        pendingStep.last_returned_trial={
          gamma:text(gamma),point:vector(point),H:text(H),
          value:text(value),derivative:text(derivative)};
        work.trial_returns++;return out;
      }
      let low={gamma:Z,point:r.point,H:r.H,value:r.value,derivative:sub(Z,r.G)};
      let high=trial(O),kind;
      invariant(cmp(low.derivative,Z)<0,"unsolved iterate has a descent direction");
      const highSign=cmp(high.derivative,Z);
      function recordBracket(bracketed) {
        pendingStep.bracket={lower:text(low.gamma),upper:text(high.gamma),
          derivative_lower:text(low.derivative),derivative_upper:text(high.derivative),
          lower_value:text(low.value),upper_value:text(high.value),
          root_bracketed:bracketed};
      }
      if(highSign<=0){
        kind="right_endpoint";recordBracket(false);
      }else{
        kind="stationary_bracket";recordBracket(true);
        for(let j=0;j<limits.line_bisections;j++){
          const middle=trial(div(add(low.gamma,high.gamma),Q(2n)));
          const sign=cmp(middle.derivative,Z);
          if(sign===0){low=middle;high=middle;kind="stationary_exact";}
          else if(sign<0)low=middle;
          else high=middle;
          work.bisections++;pendingStep.bisections++;
          recordBracket(true);
          if(sign===0)break;
        }
      }
      const standardGamma=Q(2n,BigInt(k+2));
      let standard;
      if(cmp(standardGamma,low.gamma)===0)standard=low;
      else if(cmp(standardGamma,high.gamma)===0)standard=high;
      else standard=trial(standardGamma);
      const candidates=[
        {tag:"current",item:{gamma:Z,point:r.point,H:r.H,value:r.value}},
        {tag:"lower",item:low},{tag:"upper",item:high},{tag:"standard",item:standard}];
      let selected=candidates[0];
      for(const candidate of candidates)
        if(cmp(candidate.item.value,selected.item.value)<0)selected=candidate;
      invariant(cmp(selected.item.value,standard.value)<=0
        &&cmp(selected.item.value,r.value)<=0,"safeguarded monotone step");
      const step={...pendingStep,status:"complete",kind,
        initial_value:text(r.value),selected_from:selected.tag,
        selected_gamma:text(selected.item.gamma),selected_value:text(selected.item.value),
        standard_gamma:text(standardGamma),standard_value:text(standard.value)};
      return {point:selected.item.point,step};
    }
    for(let k=0;k<=limits.iterations;k++){
      const r=evaluate(t);
      const nextLower=cmp(r.lower,globalLower)>0?r.lower:globalLower;
      const nextBestValue=best===null||cmp(r.value,bestValue)<0?r.value:bestValue;
      const candidate={iteration:k,q:vector(r.q),t:vector(r.point),
        H:text(r.H),C:text(r.C),S:text(r.S),objective:text(r.value),
        gradient:vector(r.gradient),vertex_scores:vector(r.vertexScores),
        linear_gap:text(r.G),linear_min_vertex:r.chosen};
      const nextBest=best===null||cmp(r.value,bestValue)<0?candidate:best;
      const gap=sub(nextBestValue,nextLower);
      invariant(cmp(gap,Z)>=0,"global bounds consistent");
      const entry={iteration:k,q:candidate.q,t:candidate.t,
        objective:candidate.objective,linear_gap:candidate.linear_gap,
        chosen_vertex:r.chosen,preceding_step:precedingStep,
        global_lower:text(nextLower),best_upper:text(nextBestValue),
        global_gap:text(gap)};
      const entryBytes=JSON.stringify(entry).length+1;
      if(work.history_bytes+entryBytes>limits.history_bytes)
        throw new Exhausted("history_bytes");
      const converged=cmp(gap,epsilon)<=0;
      globalLower=nextLower;bestValue=nextBestValue;best=nextBest;
      history.push(entry);work.history_bytes+=entryBytes;work.evaluations++;
      pendingStep=null;
      checkpoint={iterations:k,lower_bound:text(globalLower),
        upper_bound:text(bestValue),absolute_gap:text(gap),candidate:best,
        exact_rational_bounds:true,all_original_floors_preserved:true};
      if(converged)return finish("optimal_within_tolerance");
      if(k===limits.iterations)return finish("budget_exhausted","iterations");
      const next=lineSearch(r,k);
      t=next.point;precedingStep=next.step;pendingStep=next.step;
      work.updates++;
    }
    throw new Error("unreachable iteration exit");
  }catch(error){
    if(error instanceof Invalid)return finish("invalid_input",error.message);
    if(error instanceof Exhausted)return finish("budget_exhausted",error.message);
    return finish("internal_error",String(error&&error.message||error).slice(0,512));
  }
}
