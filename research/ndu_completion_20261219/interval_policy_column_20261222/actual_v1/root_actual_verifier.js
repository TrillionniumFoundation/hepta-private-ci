function verifyIntervalActual(fixture) {
  const started=Date.now(), cap=100000; let operations=0, checks=0, maximumBits=0;
  const must=(ok,why)=>{checks++;if(!ok)throw Error(why);};
  const abs=x=>x<0n?-x:x;
  const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
  const norm=(n,d)=>{
    if(++operations>cap||Date.now()-started>5000)throw Error("independent verifier work cap");
    must(d!==0n,"nonzero denominator");if(d<0n){n=-n;d=-d;}
    const g=gcd(n,d);n/=g;d/=g;
    const bits=Math.max(abs(n).toString(2).length,d.toString(2).length);maximumBits=Math.max(maximumBits,bits);
    must(bits<=8192,"independent verifier bit cap");return [n,d];
  };
  const q=p=>{must(Array.isArray(p)&&p.length===2&&p.every(x=>typeof x==="string"&&/^-?(0|[1-9][0-9]*)$/.test(x)&&x.length<2500),"canonical rational pair");const n=BigInt(p[0]),d=BigInt(p[1]);must(d>0n&&gcd(n,d)===1n&&p[0]!=="-0","reduced rational pair");return norm(n,d);};
  const add=(a,b)=>norm(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
  const sub=(a,b)=>norm(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
  const mul=(a,b)=>norm(a[0]*b[0],a[1]*b[1]);
  const div=(a,b)=>norm(a[0]*b[1],a[1]*b[0]);
  const cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;
  const eq=(a,b,label)=>must(cmp(a,b)===0,label);
  const Z=[0n,1n],O=[1n,1n],sum=xs=>xs.reduce(add,Z),dot=(xs,ys)=>sum(xs.map((x,i)=>mul(x,ys[i])));
  const min=xs=>xs.reduce((a,b)=>cmp(a,b)<=0?a:b);
  let LPs=0, optimal=0,infeasible=0,intervalResults=0,vertices=0,dualPoints=0;
  function lp(v) {
    LPs++;const b=q(v.budget),ms=v.columns.map(x=>q(x[1])),cs=v.columns.map(x=>q(x[2]));
    must(v.columns.length>0&&v.columns.length<=8,"finite columns");
    const primal=p=>{
      const x=p.x.map(q);must(x.length===ms.length&&x.every(t=>cmp(t,Z)>=0),"nonnegative weights");
      eq(sum(x),O,"weights sum one");const m=dot(x,ms),cost=dot(x,cs);
      must(cmp(cost,b)<=0,"physical budget");eq(m,q(p.moment),"primal moment");eq(cost,q(p.cost),"primal cost");return m;
    };
    for(const p of v.primal_vertices){primal(p);vertices++;}
    const dual=d=>{
      const lam=q(d.lambda);must(cmp(lam,Z)>=0,"nonnegative multiplier");
      const floor=min(ms.map((m,i)=>add(m,mul(lam,cs[i])))),value=sub(floor,mul(lam,b));
      eq(floor,q(d.floor),"dual floor");eq(value,q(d.value),"dual value");return value;
    };
    for(const d of v.dual_candidates){dual(d);dualPoints++;}
    if(v.status==="optimal"){optimal++;eq(primal(v.optimal),dual(v.dual_optimal),"strong dual equality");}
    else {
      infeasible++;must(v.status==="infeasible"&&v.optimal===null,"explicit infeasible result");
      must(cmp(min(cs),b)>0,"all columns exceed budget");
      const ray=v.dual_ray;eq(q(ray.direction),O,"dual ray direction");
      eq(q(ray.lower_intercept),min(ms),"dual ray intercept");
      eq(q(ray.lower_slope),sub(min(cs),b),"positive dual ray slope");
    }
  }
  must(fixture.cases.length===22,"22 cases");
  for(const row of fixture.cases)must(row.status==="passed","case passed");
  for(const row of fixture.cases.slice(0,10)) {
    const value=row.actual.detail,d=value.new||value;if(!d.optimistic)continue;
    intervalResults++;lp(d.optimistic);lp(d.conservative);
    const lo=d.optimistic,hi=d.conservative;
    if(lo.status==="infeasible")must(d.status==="infeasible_for_all_enclosed_coefficients"&&d.selected_weights===null,"lower infeasibility scope");
    else if(hi.status==="infeasible")must(d.status==="no_certified_feasible_mixture_actual_feasibility_unresolved"&&d.selected_weights===null,"upper infeasibility scope");
    else {
      must(d.status==="conservative_feasible_finite_optimum_enclosed","conservative status");
      const x=d.selected_weights.map(q),cols=d.columns,eta=q(d.eta),L=q(lo.optimal.moment),U=q(hi.optimal.moment);
      must(cmp(eta,Z)>0&&cmp(L,Z)>0&&cmp(U,L)>=0,"positive ordered moment bounds");
      for(let i=0;i<x.length;i++)eq(x[i],q(hi.optimal.x[i]),"selected conservative weights");
      const moments=[dot(x,cols.map(t=>q(t[1]))),dot(x,cols.map(t=>q(t[2])))];
      const costs=[dot(x,cols.map(t=>q(t[3]))),dot(x,cols.map(t=>q(t[4])))];
      for(let i=0;i<2;i++){eq(moments[i],q(d.selected_moment_bounds[i]),"selected moment bound");eq(costs[i],q(d.selected_physical_cost_bounds[i]),"selected cost bound");}
      eq(q(d.true_finite_optimum_bounds[0]),L,"optimum lower");eq(q(d.true_finite_optimum_bounds[1]),U,"optimum upper");
      eq(q(d.CE_suboptimality_upper_without_log),div(sub(div(U,L),O),eta),"CE rational upper");
      must(cmp(costs[1],q(d.budget))<=0,"upper physical cost feasible");
    }
  }
  const r=fixture.cases, unit=1n<<160n;
  eq(q(r[2].actual.detail.true_finite_optimum_bounds[0]),norm(unit+1n,unit),"one 160-bit unit retained");
  eq(q(r[2].actual.detail.selected_weights[1]),O,"one 160-bit unit selects B");
  const eta=r[7].actual.detail;eq(q(eta.eta5),[5n,1n],"F64 eta 5");eq(q(eta.minimum_positive_subnormal),[1n,1n<<1074n],"F64 minimum subnormal");
  for(const index of [8,9]) {
    const d=r[index].actual.detail,col=d.admitted_columns[0],paths=col.leaf_paths;
    eq(sum(paths.map(p=>q(p.physical_mass))),O,"physical support mass");
    eq(sum(paths.map(p=>mul(q(p.physical_mass),[BigInt(p.physical_mac),1n]))),[27n,4n],"complete physical MAC fold");
    must(d.external_decoder_or_numeric_verifier_authenticated===false&&col.information_policy.producer_or_disclosure_authenticated===false,"external authority remains false");
  }
  eq(q(r[8].actual.detail.selected_moment_bounds[0]),norm(unit-1n,unit),"full lower 160-bit evidence");
  eq(q(r[8].actual.detail.selected_moment_bounds[1]),norm(unit+1n,unit),"full upper 160-bit evidence");
  must(LPs===18&&optimal===15&&infeasible===3&&intervalResults===9,"exact actual LP scope");
  return {passed:true,LPs,optimal,infeasible,intervalResults,vertices,dualPoints,rational_operations:operations,checks,maximum_rational_bits:maximumBits,scope:"Independent BigInt recomputation of actual saved interval results; no candidate Python import or new H",model_or_decoder_runs:0};
}
