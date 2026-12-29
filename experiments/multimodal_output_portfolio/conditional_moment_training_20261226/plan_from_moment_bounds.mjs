export default function planFromMomentBounds(input) {
  const absolute=x=>x<0n?-x:x,gcd=(a,b)=>{a=absolute(a);while(b){const t=a%b;a=b;b=t;}return a;};
  const rational=(n,d=1n)=>{if(d<=0n)throw Error("positive denominator required");const g=gcd(n,d);const nn=n/g,dd=d/g;if(absolute(nn).toString(2).length>16384||dd.toString(2).length>16384)throw Error("arithmetic precision cap; this is not infeasibility");return[nn,dd];};
  const read=x=>{if(!x||typeof x.numerator!=="string"||typeof x.denominator!=="string"||!/^-?\d{1,1234}$/.test(x.numerator)||!/^[1-9]\d{0,1233}$/.test(x.denominator))throw Error("bounded rational strings required");const q=rational(BigInt(x.numerator),BigInt(x.denominator));if(absolute(q[0]).toString(2).length>4096||q[1].toString(2).length>4096)throw Error("rational bit cap");return q;};
  const plus=(a,b)=>rational(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),times=(a,b)=>rational(a[0]*b[0],a[1]*b[1]),compare=(a,b)=>a[0]*b[1]-b[0]*a[1],encode=x=>({numerator:String(x[0]),denominator:String(x[1])}),zero=rational(0n),one=rational(1n);
  const interval=x=>{const lo=read(x.lower),hi=read(x.upper);if(lo[0]<=0n||compare(lo,hi)>0n)throw Error("positive ordered moment interval required");return[lo,hi];};
  if(typeof input.law_id!=="string"||!input.law_id||input.law_id.length>256||!Array.isArray(input.contexts)||input.contexts.length<1||input.contexts.length>256)throw Error("bounded frozen context law required");
  const riskEta=read(input.risk_eta);if(riskEta[0]<=0n)throw Error("positive frozen eta required");
  let total=zero,candidateLower=zero,candidateUpper=zero,baselineLower=zero,baselineUpper=zero,optimalLower=zero;const selected=[],ids=new Set();
  for(const row of input.contexts){
    if(typeof row.id!=="string"||!/^[A-Za-z0-9_.-]{1,64}$/.test(row.id)||ids.has(row.id))throw Error("unique context id");ids.add(row.id);
    const p=read(row.probability);if(p[0]<=0n)throw Error("positive context mass");total=plus(total,p);
    const base=interval(row.baseline),factor=interval(row.extra_cost_exponential_factor);if(compare(factor[0],one)<0n)throw Error("nonnegative incremental cost factor required");
    if(!Array.isArray(row.legal_actions)||row.legal_actions.length<1||row.legal_actions.length>64)throw Error("bounded complete legal action list");
    let chosen=null,bestLower=null;const aids=new Set();
    for(const a of row.legal_actions){
      if(typeof a.id!=="string"||!/^[A-Za-z0-9_.-]{1,64}$/.test(a.id)||aids.has(a.id))throw Error("unique action id");aids.add(a.id);const m=interval(a.moment);
      if(chosen===null||compare(m[1],chosen.interval[1])<0n||(compare(m[1],chosen.interval[1])===0n&&a.id<chosen.id))chosen={id:a.id,interval:m};
      if(bestLower===null||compare(m[0],bestLower)<0n)bestLower=m[0];
    }
    candidateLower=plus(candidateLower,times(p,times(factor[0],chosen.interval[0])));candidateUpper=plus(candidateUpper,times(p,times(factor[1],chosen.interval[1])));
    baselineLower=plus(baselineLower,times(p,base[0]));baselineUpper=plus(baselineUpper,times(p,base[1]));
    optimalLower=plus(optimalLower,times(p,times(factor[0],bestLower)));
    selected.push({context:row.id,action:chosen.id,probability:encode(p)});
  }
  if(compare(total,one)!==0n)throw Error("probabilities must sum to one exactly");
  const ratio=rational(candidateUpper[0]*optimalLower[1],candidateUpper[1]*optimalLower[0]);
  return{schema:"ndu.conditional-moment-plan.v1",law_id:input.law_id,risk_eta:encode(riskEta),selected,candidate_moment:{lower:encode(candidateLower),upper:encode(candidateUpper)},baseline_moment:{lower:encode(baselineLower),upper:encode(baselineUpper)},same_paid_action_class_optimal_moment_lower:encode(optimalLower),CE_regret_ratio_upper:encode(ratio),CE_regret_formula:"log(CE_regret_ratio_upper)/eta; eta is the same positive frozen risk parameter used to construct every moment and cost factor",moment_noninferiority_under_input_bounds:compare(candidateUpper,baselineLower)<=0n,strict_under_input_bounds:compare(candidateUpper,baselineLower)<0n,status:compare(candidateUpper,baselineLower)<=0n?"CONFIRMED_UNDER_INPUT_BOUNDS":"UNCONFIRMED",scope:"Finite frozen context law with separable per-context feasibility and no additional cross-context constraints, complete legal action menu, valid simultaneous conditional moment bounds and included routing cost. No calibration, new model execution, physical budget admission or general recursive-NDU optimality is established by this arithmetic."};
}
