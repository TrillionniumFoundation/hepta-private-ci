function nduVarianceStudyV1() {
  const started = Date.now(), checks = [], configurations = [], graphs = [];
  let operations = 0, gcdSteps = 0, leaves = 0;
  const need = (b, n) => { if (!b) throw Error(n); };
  function rawBound(n) { need(typeof n === "bigint" && n.toString(2).length <= 8192, "rational raw bound"); }
  function R(n, d = 1n) {
    n = BigInt(n); d = BigInt(d); rawBound(n); rawBound(d);
    need(d !== 0n && ++operations <= 2000000, "rational work/domain bound");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b) { need(++gcdSteps <= 5000000, "gcd work bound"); const t = a % b; a = b; b = t; }
    n /= a; d /= a; need(n.toString(2).length <= 4096 && d.toString(2).length <= 4096, "reduced bit bound");
    return { n, d };
  }
  const add = (a,b) => R(a.n*b.d+b.n*a.d,a.d*b.d);
  const neg = a => R(-a.n,a.d), sub = (a,b) => add(a,neg(b));
  const mul = (a,b) => R(a.n*b.n,a.d*b.d);
  const div = (a,b) => R(a.n*b.d,a.d*b.n);
  const pow = (a,n) => { need(Number.isInteger(n)&&n>=0&&n<=64,"power bound"); return R(a.n**BigInt(n),a.d**BigInt(n)); };
  const eq = (a,b) => a.n===b.n && a.d===b.d, le = (a,b) => a.n*b.d<=b.n*a.d;
  const str = a => a.n.toString()+"/"+a.d.toString();
  const Z=R(0), O=R(1), TWO=R(2), FOUR=R(4), SIXTEEN=R(16);
  const square = a => mul(a,a), sum = a => a.reduce(add,Z);
  function check(name,actual,expected) {
    const passed = typeof actual==="boolean" ? actual===expected : eq(actual,expected);
    checks.push({name,passed,actual:typeof actual==="boolean"?actual:str(actual),expected:typeof expected==="boolean"?expected:str(expected)});
    need(passed,name);
  }
  const D=(v,g=Z)=>({v,g});
  const da=(a,b)=>D(add(a.v,b.v),add(a.g,b.g));
  const dn=a=>D(neg(a.v),neg(a.g)), ds=(a,b)=>da(a,dn(b));
  const dm=(a,b)=>D(mul(a.v,b.v),add(mul(a.g,b.v),mul(a.v,b.g)));
  const dd=(a,b)=>D(div(a.v,b.v),div(sub(mul(a.g,b.v),mul(a.v,b.g)),square(b.v)));
  const flowDual=(E,m)=>dd(dm(dm(D(FOUR),E),m),ds(D(FOUR),dm(ds(E,D(O)),m)));
  function kernel(E,mu,s2) {
    const p=div(O,E), r=sub(O,p), a=sub(O,mul(r,mu)), b=sub(O,mul(r,s2));
    const T=x=>div(square(p),square(sub(O,mul(r,x))));
    const L=mul(E,T(mu)), H=neg(mul(FOUR,mul(mul(mu,sub(O,mu)),T(mu))));
    const L2=div(O,square(b)), H2=mul(SIXTEEN,mul(mul(s2,add(sub(O,mul(TWO,mu)),s2)),T(s2)));
    const LH=neg(mul(FOUR,mul(E,mul(mul(mu,sub(O,mu)),T(s2)))));
    return {p,r,T,L,H,L2,H2,LH};
  }
  function conditional(E,mu,s2,n,b1,b2,ep) {
    const L=mul(E,pow(mu,n)), H=neg(mul(FOUR,mul(pow(mu,n+1),sub(O,mu))));
    const L2=mul(square(E),pow(s2,n));
    const H2=mul(SIXTEEN,mul(pow(s2,n+1),add(sub(O,mul(TWO,mu)),s2)));
    const LH=neg(mul(FOUR,mul(E,mul(pow(s2,n),mul(mu,sub(O,mu))))));
    const G=add(mul(L,b1),mul(H,ep));
    const G2=sum([mul(L2,b2),mul(TWO,mul(LH,mul(b1,ep))),mul(H2,square(ep))]);
    return {L,H,L2,H2,LH,G,G2};
  }




  const protocol={schema:"hepta.ndu.variance-study.protocol.v1",grid_denominator:1024,grid_min:256,grid_max:768,
    initial_index:512,steps:80,batch:32,learning_rate:0.03,baseline_decay:0.9,
    seeds:[101,211,307,401,503,601,701,809,907,1009,1103,1201,1301,1409,1511,1601],
    methods:["complete_no_baseline","complete_value_oracle","complete_optimal_oracle","complete_past_fitted","omitted_law","exact_gradient"],
    per_geometric_coin_cap:64,per_sample_max_geometric_coins:128,per_sample_max_product_factors:126,per_integer_rejection_cap:16,global_rng_cap:5000000,
    selection:"All six fixed methods, all sixteen fixed seeds; no tuning or selective reruns.",
    scope:"Finite two-branch scalar model; binary64 training and deterministic pseudorandom streams. No natural model."};
  function baselineReference(theta) {
    const ps=[theta,sub(O,theta)],pd=[O,neg(O)];
    const ys=[neg(add(O,theta)),add(R(-3),theta)],yg=[neg(O),O];
    const E=add(R(11,8),div(theta,FOUR)),ep=R(1,4),s=ps.map((p,i)=>div(pd[i],p));
    const us=ys.map(y=>div(add(y,FOUR),FOUR)),mu=sum(us.map((u,i)=>mul(ps[i],u)));
    const s2=sum(us.map((u,i)=>mul(ps[i],square(u)))),k=kernel(E,mu,s2);
    const B=ys.map((y,i)=>add(yg[i],mul(y,s[i]))),m=sum(ys.map((y,i)=>mul(ps[i],y)));
    const b1=sum(B.map((b,i)=>mul(ps[i],b))),a=sum(s.map((v,i)=>mul(ps[i],square(v))));
    const z=sum(s.map((v,i)=>mul(ps[i],mul(v,B[i])))),opt=div(z,a);
    const clamp=x=>le(x,R(-4))?R(-4):le(Z,x)?Z:x;
    const boundedOpt=clamp(opt),tag="baseline theta="+str(theta);
    const direct=flowDual(D(E,ep),D(m,b1));
    const moments=c=>{
      const bs=B.map((b,i)=>sub(b,mul(c,s[i]))),b2=sum(bs.map((b,i)=>mul(ps[i],square(b))));
      const gm=add(mul(k.L,b1),mul(k.H,ep));
      const g2=sum([mul(k.L2,b2),mul(TWO,mul(k.LH,mul(b1,ep))),mul(k.H2,square(ep))]);
      return {bs,b2,g:gm,g2,variance:sub(g2,square(gm))};
    };
    const best=moments(opt),cs=[Z,R(-4),m,boundedOpt,clamp(sub(opt,R(1,2))),clamp(add(opt,R(1,2)))];
    check(tag+" score mean zero",sum(s.map((v,i)=>mul(ps[i],v))),Z);
    check(tag+" analytic optimum inside contract",le(R(-4),opt)&&le(opt,Z),true);
    const rows=[];


    for(let ci=0;ci<cs.length;ci++){
      const c=cs[ci],v=moments(c),name=tag+" c["+ci+"]="+str(c);
      check(name+" B mean",sum(v.bs.map((b,i)=>mul(ps[i],b))),b1);
      check(name+" full derivative",v.g,direct.g);
      check(name+" optimal variance gap",sub(v.variance,best.variance),mul(k.L2,mul(a,square(sub(c,opt)))));
      check(name+" nonnegative variance",le(Z,v.variance),true);
      let eg=Z,eg2=Z,mass=Z,bounded=true;
      for(let i=0;i<2;i++)for(let j=0;j<2;j++)for(let l=0;l<2;l++)for(let q=0;q<2;q++){
        const w=mul(ps[i],mul(ps[j],mul(ps[l],ps[q])));
        const L=mul(E,us[i]),H=neg(mul(FOUR,mul(us[i],mul(us[j],sub(O,us[l])))));
        const g=add(mul(L,v.bs[q]),mul(H,ep));
        mass=add(mass,w);eg=add(eg,mul(w,g));eg2=add(eg2,mul(w,square(g)));
        bounded=bounded&&le(R(-4),sub(ys[q],c))&&le(sub(ys[q],c),FOUR);
        need(++leaves<=10000,"baseline finite enumeration cap");
      }
      const cond=conditional(E,mu,s2,1,b1,v.b2,ep);
      check(name+" new joint baseline mass",mass,O);check(name+" new joint gradient",eg,cond.G);
      check(name+" new joint gradient moment",eg2,cond.G2);check(name+" baseline sample bound",bounded,true);
      rows.push({c:str(c),B2:str(v.b2),gradient:str(v.g),variance:str(v.variance)});
    }
    const wrong=mul(k.H,ep);
    check(tag+" current single sample fit removes full B",sum(B.map((b,i)=>mul(ps[i],sub(b,mul(div(b,s[i]),s[i]))))),Z);
    if(eq(theta,R(1,2))){
      check("half variance raw",moments(Z).variance,R(927732,30625));
      check("half variance value oracle",moments(m).variance,R(42996,30625));
      check("half variance optimum",best.variance,R(6132,30625));
      check("half optimum",opt,R(-5,2));check("half same-sample fit biased",wrong,R(-4,25));
    }
    configurations.push({theta:str(theta),optimal_c:str(opt),score_second_moment:str(a),complete_gradient:str(direct.g),
      same_sample_fitted_mean:str(wrong),baselines:rows});
  }
  function boundaryReference() {
    for(const opt of [R(2),R(-6)]){
      const cl=le(Z,opt)?Z:R(-4);
      for(const c of [R(-4),R(-2),Z]){
        const diff=sub(square(sub(c,opt)),square(sub(cl,opt)));
        const expansion=add(square(sub(c,cl)),mul(TWO,mul(sub(cl,opt),sub(c,cl))));
        check("projection "+str(opt)+" at "+str(c),diff,expansion);
        check("projection nonnegative "+str(opt)+" at "+str(c),le(Z,diff),true);
      }
    }
  }


  let totalRng=0;
  const trials=[];
  function randomStream(seed,work){
    const mix=x=>{x=(x^(x>>>16))>>>0;x=Math.imul(x,0x7feb352d)>>>0;x=(x^(x>>>15))>>>0;x=Math.imul(x,0x846ca68b)>>>0;return (x^(x>>>16))>>>0;};
    const rot=(x,k)=>((x<<k)|(x>>>(32-k)))>>>0;
    let a=mix(seed),b=mix(seed+0x9e3779b9),c=mix(seed+2*0x9e3779b9),d=mix(seed+3*0x9e3779b9);
    need((a|b|c|d)!==0,"nonzero PRNG state");
    function word(){
      need(++totalRng<=protocol.global_rng_cap,"global RNG cap");work.rng_words++;
      const answer=Math.imul(rot(Math.imul(b,5)>>>0,7),9)>>>0,t=(b<<9)>>>0;
      c=(c^a)>>>0;d=(d^b)>>>0;b=(b^c)>>>0;a=(a^d)>>>0;c=(c^t)>>>0;d=rot(d,11);
      return answer;
    }
    return bound=>{
      need(Number.isInteger(bound)&&bound>0&&bound<=65536,"integer sampler bound");
      const limit=Math.floor(4294967296/bound)*bound;
      for(let i=0;i<protocol.per_integer_rejection_cap;i++){const v=word();if(v<limit)return v%bound;work.integer_rejections++;}
      throw Error("integer rejection cap, retained failure");
    };
  }
  function emptyWork(){return {rng_words:0,integer_rejections:0,geometric_coins:0,gradient_samples:0,
    branch_evaluations:0,value_evaluations:0,path_derivatives:0,oracle_branch_evaluations:0,baseline_fit_samples:0,updates:0};}
  function oracle(index,work){
    const theta=index/1024,ps=[theta,1-theta],ys=[-1-theta,-3+theta],gs=[-1,1],scores=[1/theta,-1/(1-theta)];
    if(work){work.branch_evaluations+=2;work.value_evaluations+=2;work.path_derivatives+=2;work.oracle_branch_evaluations+=2;}
    const m=ps[0]*ys[0]+ps[1]*ys[1],mg=3-4*theta,E=11/8+theta/4,den=4-(E-1)*m;
    const gradient=16*E*mg/(den*den)+m*(m+4)/(den*den);
    const a=ps[0]*scores[0]**2+ps[1]*scores[1]**2;
    const z=ps.reduce((v,p,i)=>v+p*scores[i]*(gs[i]+ys[i]*scores[i]),0);
    return {m,gradient,optimal_c:Math.max(-4,Math.min(0,z/a)),value:4*E*m/den};
  }


  function sample(index,baseline,method,uniform,work,active){
    const theta=index/1024,E=(5632+index)/4096;
    const branch=withGradient=>{
      active.stage="conditional branch";const j=uniform(1024)<index?0:1;
      work.branch_evaluations++;work.value_evaluations++;if(withGradient)work.path_derivatives++;
      return {y:j===0?-1-theta:-3+theta,g:j===0?-1:1,s:j===0?1/theta:-1/(1-theta)};
    };
    const A=branch(true),B=A.g+A.y*A.s,bc=method==="omitted_law"?A.g:B-baseline*A.s;
    function geometric(){
      active.stage="geometric";
      for(let k=1;k<=protocol.per_geometric_coin_cap;k++){work.geometric_coins++;if(uniform(5632+index)<4096)return k;}
      throw Error("geometric coin cap, retained failure");
    }
    const n=geometric()+geometric()-2;let product=1;
    for(let j=0;j<n;j++)product*=(branch(false).y+4)/4;
    const u1=(branch(false).y+4)/4,u2=(branch(false).y+4)/4;
    const L=E*product,H=-4*product*u1*(1-u2),g=L*bc+H/4;
    need(Number.isFinite(g),"finite sample");work.gradient_samples++;active.stage="completed";
    return {g,sB:A.s*B,s2:A.s*A.s};
  }
  function exactValue(index){
    const t=R(index,1024),m=add(R(-3),sub(mul(R(3),t),mul(TWO,square(t))));
    return flowDual(D(add(R(11,8),div(t,FOUR))),D(m)).v;
  }
  function train(method,seed){
    const work=emptyWork(),uniform=randomStream(seed,work),trace=[],active={stage:"initial",step:0,sample:0};
    let index=protocol.initial_index,fitNum=0,fitDen=0,baseline=-2;
    const result={method,seed,complete:false,first_error:null,trace,work,active};
    trials.push(result);
    try {
      for(let step=0;step<protocol.steps;step++){
        active.step=step;active.sample=0;const before=index;
        const priorRng=work.rng_words,priorBranches=work.branch_evaluations;
        const c=method==="complete_past_fitted"?baseline:method==="complete_value_oracle"?oracle(index,work).m:
          method==="complete_optimal_oracle"?oracle(index,work).optimal_c:0;
        let sumG=0,sumG2=0,numerator=0,denominator=0,count=0;
        if(method==="exact_gradient"){sumG=oracle(index,work).gradient;sumG2=sumG*sumG;count=1;}
        else for(let b=0;b<protocol.batch;b++){
          active.sample=b;const x=sample(index,c,method,uniform,work,active);
          sumG+=x.g;sumG2+=x.g*x.g;numerator+=x.sB;denominator+=x.s2;count++;
        }
        const mean=sumG/count,variance=count>1?Math.max(0,(sumG2-sumG*sumG/count)/(count-1)):0;
        index=Math.max(protocol.grid_min,Math.min(protocol.grid_max,Math.round(before+1024*protocol.learning_rate*mean)));
        if(method==="complete_past_fitted"){
          fitNum=protocol.baseline_decay*fitNum+numerator/count;fitDen=protocol.baseline_decay*fitDen+denominator/count;
          baseline=fitDen>1e-12?Math.max(-4,Math.min(0,fitNum/fitDen)):-2;work.baseline_fit_samples+=count;
        }
        work.updates++;trace.push([step,before,c,mean,variance,index,baseline,
          work.rng_words-priorRng,work.branch_evaluations-priorBranches,work.branch_evaluations,work.rng_words]);
      }
      result.final_index=index;result.final_value_exact=str(exactValue(index));result.complete=true;
    }catch(error){result.complete=false;result.first_error=String(error);result.final_index=index;result.final_value_exact=null;}
    return result;
  }


  try {
    for(const theta of [R(1,4),R(1,3),R(1,2),R(2,3),R(3,4)])baselineReference(theta);
    boundaryReference();
    let optimum=null;const grid=[];
    for(let i=protocol.grid_min;i<=protocol.grid_max;i++){
      const v=exactValue(i);grid.push({index:i,value:str(v)});
      if(optimum===null||le(optimum.v,v))optimum={index:i,v};
    }
    for(const method of protocol.methods)for(const seed of protocol.seeds)train(method,seed);
    const numeric=q=>Number(q.n)/Number(q.d),summary=[];
    for(const method of protocol.methods){
      const runs=trials.filter(t=>t.method===method),done=runs.filter(t=>t.complete);
      const gaps=done.map(t=>numeric(sub(optimum.v,exactValue(t.final_index))));
      const mean=gaps.length?gaps.reduce((a,b)=>a+b,0)/gaps.length:null;
      const variance=gaps.length>1?gaps.reduce((a,b)=>a+(b-mean)**2,0)/(gaps.length-1):0;
      summary.push({method,started:runs.length,completed:done.length,failures:runs.length-done.length,
        mean_final_gap:mean,seed_standard_error:gaps.length?Math.sqrt(variance/gaps.length):null,
        min_final_gap:gaps.length?Math.min(...gaps):null,max_final_gap:gaps.length?Math.max(...gaps):null,
        mean_final_index:done.length?done.reduce((a,b)=>a+b.final_index,0)/done.length:null,
        total_branch_evaluations:runs.reduce((a,b)=>a+b.work.branch_evaluations,0),
        total_gradient_samples:runs.reduce((a,b)=>a+b.work.gradient_samples,0),
        total_oracle_branches:runs.reduce((a,b)=>a+b.work.oracle_branch_evaluations,0),
        total_rng_words:runs.reduce((a,b)=>a+b.work.rng_words,0)});
    }
    for(const t of trials)t.final_gap_exact=str(sub(optimum.v,exactValue(t.final_index)));
    const complete=trials.length===96&&trials.every(t=>t.complete);
    return {schema:"hepta.ndu.variance-study.result.v1",complete,protocol,checks,passed:checks.filter(x=>x.passed).length,
      failed:checks.filter(x=>!x.passed).length,configurations,finite_joint_leaves:leaves,rational_operations:operations,gcd_steps:gcdSteps,
      grid,optimum:{index:optimum.index,theta:optimum.index/1024,value_exact:str(optimum.v)},
      initial_value_exact:str(exactValue(protocol.initial_index)),summary,trials,total_rng_words:totalRng,
      trace_columns:["step","theta_index_before","fixed_baseline","gradient_batch_mean","gradient_sample_variance","theta_index_after",
        "past_fitted_baseline_for_next_step","step_rng_words","step_branch_evaluations","cumulative_branch_evaluations","cumulative_rng_words"],
      raw_elapsed_ms:Date.now()-started,H_calls:0,natural_model_calls:0,physical_training_speedup_measured:false,
      oracle_cost_policy:"Each complete two-branch oracle evaluation charges two branch/value/path-derivative evaluations.",
      failure_policy:"All started trials and completed step rows retained; hard-cap failures are not accepted gradient samples.",
      arithmetic:"Exact BigInt rational reference; binary64 updates, fixed grid projection, deterministic xoshiro128** streams."};
  }catch(error){
    return {schema:"hepta.ndu.variance-study.result.v1",complete:false,first_error:String(error),protocol,checks,configurations,trials,
      finite_joint_leaves:leaves,rational_operations:operations,gcd_steps:gcdSteps,total_rng_words:totalRng,raw_elapsed_ms:Date.now()-started};
  }
}
