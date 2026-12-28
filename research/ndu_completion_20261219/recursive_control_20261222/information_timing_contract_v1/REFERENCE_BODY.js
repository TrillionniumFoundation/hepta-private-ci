function verifyInformationTimingV1() {
  "use strict";
  const results = [];
  let rationalOperations = 0, maxReducedBits = 0;
  const bits = x => (x < 0n ? -x : x).toString(2).length;
  function q(n, d = 1n) {
    n = BigInt(n); d = BigInt(d);
    if (d === 0n) throw new Error("zero denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b) { const r = a % b; a = b; b = r; }
    const g = a || 1n;
    n /= g; d /= g;
    maxReducedBits = Math.max(maxReducedBits, bits(n), bits(d));
    return { n, d };
  }
  const add = (a,b) => { rationalOperations++; return q(a.n*b.d+b.n*a.d,a.d*b.d); };
  const neg = a => q(-a.n,a.d);
  const sub = (a,b) => add(a,neg(b));
  const mul = (a,b) => { rationalOperations++; return q(a.n*b.n,a.d*b.d); };
  const div = (a,b) => { rationalOperations++; return q(a.n*b.d,a.d*b.n); };
  const cmp = (a,b) => { const d=a.n*b.d-b.n*a.d; return d<0n?-1:d>0n?1:0; };
  const serial = a => a.n.toString()+"/"+a.d.toString();
  const one=q(1), two=q(2), four=q(4), eight=q(8);
  function flow(e,y) { return div(mul(mul(four,e),y),sub(four,mul(sub(e,one),y))); }
  function check(label, pass, detail) {
    results.push({label,pass,...(detail===undefined?{}:{detail})});
    if (!pass) throw new Error("failed: "+label);
  }
  const R=[q(1),q(17,16),q(9,8)];
  const S=[q(1),q(9,8),q(9,7),q(23,16),q(3,2),q(13,8),q(5,3)];
  const Y=[q(-4),q(-3),q(-2),q(-31,16),q(-1),q(0)];
  for (let i=0;i<R.length;i++) for (let j=0;j<S.length;j++) {
    const r=R[i],s=S[j],e=mul(r,s),tag=i+":"+j;
    for (let k=0;k<Y.length;k++) {
      check("flow-semigroup:"+tag+":"+k,
        cmp(flow(r,flow(s,Y[k])),flow(e,Y[k]))===0);
    }
    const early=flow(r,div(add(flow(s,q(-1)),flow(s,q(-3))),two));
    const late=flow(e,q(-2)), b=flow(e,q(-31,16));
    const den=add(mul(add(mul(q(3),e),q(5)),s),add(mul(q(5),e),q(3)));
    const earlyClosed=neg(div(mul(mul(four,e),add(mul(q(3),s),q(5))),den));
    const lateClosed=neg(div(mul(four,e),add(e,one)));
    const bClosed=neg(div(mul(q(124),e),add(mul(q(31),e),q(33))));
    const earlyMinusLate=div(mul(mul(eight,e),sub(s,one)),mul(den,add(e,one)));
    const bMinusLate=div(mul(eight,e),mul(add(e,one),add(mul(q(31),e),q(33))));
    const earlyMinusB=div(mul(mul(q(32),e),sub(mul(q(7),s),q(9))),
      mul(den,add(mul(q(31),e),q(33))));
    check("early-formula:"+tag,cmp(early,earlyClosed)===0);
    check("late-formula:"+tag,cmp(late,lateClosed)===0);
    check("competitor-formula:"+tag,cmp(b,bClosed)===0);
    check("revelation-gap:"+tag,cmp(sub(early,late),earlyMinusLate)===0);
    check("late-action-gap:"+tag,cmp(sub(b,late),bMinusLate)===0);
    check("early-action-gap:"+tag,cmp(sub(early,b),earlyMinusB)===0);
    check("revelation-sign:"+tag,cmp(early,late)===cmp(s,one));
    check("early-action-threshold:"+tag,cmp(early,b)===cmp(s,q(9,7)));
    check("deterministic-beats-late:"+tag,cmp(b,late)>0);
  }
  const eLo=q(13,8),eHi=q(5,3),sLo=q(23,16);
  const expHalfLower=add(add(one,q(1,2)),add(q(1,8),q(1,48)));
  const expHalfUpper=add(expHalfLower,q(5,1728));
  check("exp-half-lower-polynomial",cmp(expHalfLower,eLo)>0);
  check("exp-half-geometric-tail-upper",cmp(expHalfUpper,eHi)<0);
  check("reveal-seven-ticks-exceeds-threshold",cmp(sLo,q(9,7))>0);
  const denHi=add(mul(add(mul(q(3),eHi),q(5)),eHi),add(mul(q(5),eHi),q(3)));
  check("denominator-bound",cmp(denHi,q(28))===0);
  const lateGapBound=div(mul(eight,eLo),mul(add(eHi,one),add(mul(q(31),eHi),q(33))));
  const earlyGapBound=div(mul(mul(q(32),eLo),sub(mul(q(7),sLo),q(9))),
    mul(denHi,add(mul(q(31),eHi),q(33))));
  check("late-gap-exact-bound",cmp(lateGapBound,q(117,2032))===0);
  check("early-gap-exact-bound",cmp(earlyGapBound,q(663,28448))===0);
  check("both-gaps-positive",cmp(lateGapBound,q(0))>0&&cmp(earlyGapBound,q(0))>0);
  check("dyadic-terminal-Q32",q(-31,16).n*(1n<<32n)%q(-31,16).d===0n);
  check("fixed-clock-domain",1+7===8&&8<=9&&8<=11);
  return {
    schema:"hepta.ndu.information-timing.rational-reference.v1",
    passed:results.every(x=>x.pass),checks:results.length,
    configurations:R.length*S.length,
    rational_operations:rationalOperations,max_reduced_bits:maxReducedBits,
    exact_bounds:{deterministic_minus_late:serial(lateGapBound),early_minus_deterministic:serial(earlyGapBound)},
    actual_profile:{preference_axes:[0,0],total_duration:8,revelation_tick:1,
      stochastic_terminal:["-1","-3"],integer_counts:[1,1],deterministic_terminal:"-31/16",fees:0},
    scope:{arithmetic:"exact rational BigInt",exponential_evaluation:false,
      native_calls:0,model_calls:0,prior_reference_entries:0,
      kind:"new finite checks of the accompanying algebra; no Rust/HIA execution"},
    results
  };
}
if (typeof module !== "undefined") module.exports = { verifyInformationTimingV1 };
