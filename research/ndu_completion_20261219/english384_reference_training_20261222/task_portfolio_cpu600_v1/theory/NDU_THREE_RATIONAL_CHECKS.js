"use strict";
// Fixed rational examples only. No old scientific data or API is called.
// Factory entry: Function(source)().runNduCounterexamplesV1(), once if authorized.
// Arithmetic counts the guarded +,-,*,/ primitives; gcd remainders have their own meter.
function runNduCounterexamplesV1() {
  const limits = {guards:16384, arithmetic:512, gcd_steps:4096, mobius:10, checks:128, bits:128};
  const work = {guards:0, arithmetic:0, gcd_steps:0, mobius:0, checks:0, max_bits:0};
  const cases = [];
  let current = null;
  function charge(key) {
    if (work[key] >= limits[key]) throw new Error("work_limit:" + key);
    work[key] += 1;
  }
  function requireValue(ok, rule) {
    charge("guards");
    if (!ok) throw new Error(rule);
  }
  function integer(x) {
    requireValue(typeof x === "bigint", "BigInt operand");
    const bits = (x < 0n ? -x : x).toString(2).length;
    work.max_bits = Math.max(work.max_bits, bits);
    requireValue(bits <= limits.bits, "128-bit integer intermediate");
    return x;
  }
  function op(kind, a, b) {
    charge("arithmetic");
    integer(a); integer(b);
    let r;
    if (kind === "+") r = a + b;
    else if (kind === "-") r = a - b;
    else if (kind === "*") r = a * b;
    else {
      requireValue(kind === "/" && b !== 0n, "gcd normalization division");
      r = a / b; // Only q() calls this division, with the exact Euclidean gcd.
    }
    return integer(r);
  }
  function q(n, d = 1n) {
    integer(n); integer(d);
    requireValue(d !== 0n, "nonzero denominator");
    if (d < 0n) { n = op("-", 0n, n); d = op("-", 0n, d); }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) {
      charge("gcd_steps");
      const r = integer(a % b);
      a = b; b = r;
    }
    return {n:op("/", n, a), d:op("/", d, a)};
  }
  function add(a,b) {
    return q(op("+",op("*",a.n,b.d),op("*",b.n,a.d)),op("*",a.d,b.d));
  }
  function sub(a,b) {
    return q(op("-",op("*",a.n,b.d),op("*",b.n,a.d)),op("*",a.d,b.d));
  }
  function mul(a,b) { return q(op("*",a.n,b.n),op("*",a.d,b.d)); }
  function cmp(a,b) {
    const x=op("*",a.n,b.d), y=op("*",b.n,a.d);
    return x < y ? -1 : x > y ? 1 : 0;
  }
  function pair(a) { return [a.n.toString(),a.d.toString()]; }
  function check(name, ok) {
    charge("checks");
    current.checks.push({name,passed:ok===true});
    if (ok !== true) throw new Error("assertion:" + name);
  }
  function equal(name,a,n,d=1n) { check(name,cmp(a,q(n,d))===0); }
  function mean2(a,b) { return mul(add(a,b),q(1n,2n)); }
  function F(E,y) {
    charge("mobius");
    requireValue(E.d>0n && y.d>0n && E.n>=E.d
                 && y.n>=op("*",-4n,y.d) && y.n<=0n,"rational Mobius test domain");
    const numerator=op("*",op("*",4n,E.n),y.n);
    const denominator=op("+",op("*",op("*",4n,E.d),y.d),
                         op("*",op("-",E.d,E.n),y.n));
    requireValue(denominator>0n,"positive Mobius denominator");
    const v=q(numerator,denominator);
    requireValue(v.n>=op("*",-4n,v.d) && v.n<=0n,"invariant value box");
    return v;
  }
  function argmax(values) {
    requireValue(Array.isArray(values) && values.length===2,"fixed two-action menu");
    return cmp(values[1],values[0])>0 ? 1 : 0;
  }
  function begin(id) {
    current={id,complete:false,checks:[],result:{}};
    cases.push(current);
  }
  function finish() { current.complete=true; }
  function mergeBindings(rows) {
    const seen=new Map();
    for (const row of rows) {
      requireValue(row.key==="shared" && (row.action===0 || row.action===1),
                   "fixed binding vocabulary");
      if (seen.has(row.key) && seen.get(row.key)!==row.action)
        return {compatible:false,conflict:{key:row.key,first:seen.get(row.key),next:row.action}};
      seen.set(row.key,row.action);
    }
    return {compatible:true,bindings:Array.from(seen,([key,action])=>({key,action}))};
  }
  try {
    const E2=q(2n), prefixE=q(3n,2n);
    begin("C1_conditional_mean_before_flow_and_interval_transport");
    const y0=q(-4n), y1=q(0n);
    const late=F(E2,mean2(y0,y1));
    const early=mean2(F(E2,y0),F(E2,y1));
    const lo=F(E2,mean2(q(-4n),q(-1n,4n)));
    const hi=F(E2,mean2(q(-15n,4n),q(0n)));
    const width=sub(hi,lo);
    const rootTrue=F(prefixE,late), rootLo=F(prefixE,lo), rootHi=F(prefixE,hi);
    const rootWidth=sub(rootHi,rootLo), recursiveBound=mul(prefixE,width);
    current.result={
      multiplier:pair(E2),child_values:[pair(y0),pair(y1)],
      child_intervals:[[pair(q(-4n)),pair(q(-15n,4n))],[pair(q(-1n,4n)),pair(q(0n))]],
      late:pair(late),early:pair(early),early_minus_late:pair(sub(early,late)),
      interval:[pair(lo),pair(hi)],width:pair(width),
      prefix_multiplier:pair(prefixE),root_true:pair(rootTrue),
      root_interval:[pair(rootLo),pair(rootHi)],root_width:pair(rootWidth),
      recursive_width_bound:pair(recursiveBound)
    };
    equal("late value",late,-8n,3n);
    equal("early value",early,-2n);
    equal("strict order difference",sub(early,late),2n,3n);
    check("orders are different",cmp(late,early)<0);
    equal("parent lower",lo,-136n,49n);
    equal("parent upper",hi,-120n,47n);
    equal("parent width",width,512n,2303n);
    check("parent contains true value",cmp(lo,late)<=0 && cmp(late,hi)<=0);
    check("parent width obeys E times child mean width",cmp(width,q(1n,2n))<=0);
    equal("root true",rootTrue,-3n);
    equal("root lower",rootLo,-34n,11n);
    equal("root upper",rootHi,-90n,31n);
    equal("root width",rootWidth,64n,341n);
    equal("recursive bound",recursiveBound,768n,2303n);
    check("root contains true value",cmp(rootLo,rootTrue)<=0 && cmp(rootTrue,rootHi)<=0);
    check("recursive interval width bound",cmp(rootWidth,recursiveBound)<=0);
    const other=q(-13n,4n), chosen=argmax([rootLo,other]);
    const optimum=[rootTrue,other][argmax([rootTrue,other])];
    const actual=[rootTrue,other][chosen], gap=sub(optimum,actual);
    current.result.max_lower={selected:chosen,other:pair(other),actual:pair(actual),
      optimum:pair(optimum),regret:pair(gap),upper_minus_lower:pair(rootWidth)};
    check("max-lower selects the admitted first action",chosen===0);
    equal("fixed-example regret",gap,0n);
    check("regret fits attained lower and optimum upper",cmp(gap,rootWidth)<=0);
    finish();

    begin("C2_terminal_fee_is_not_cash_translation");
    const left=F(E2,q(-2n)), right=sub(F(E2,q(-1n)),q(1n));
    const feeDifference=sub(left,right);
    current.result={E:pair(E2),y:pair(q(-1n)),fee:pair(q(1n)),
      flow_after_fee:pair(left),fee_after_flow:pair(right),difference:pair(feeDifference)};
    equal("fee inside terminal coordinate",left,-8n,3n);
    equal("fee incorrectly pulled outside",right,-13n,5n);
    equal("nontranslation difference",feeDifference,-1n,15n);
    check("nontranslation is strict",cmp(left,right)<0);
    finish();

    begin("C3_shared_key_sibling_bindings_cannot_be_pasted");
    const payoffs=[[q(0n),q(-1n)],[q(-1n),q(0n)]];
    const branchActions=payoffs.map(argmax);
    const relaxed=mean2(payoffs[0][branchActions[0]],payoffs[1][branchActions[1]]);
    const tables=[0,1].map(action=>({action,
      value:mean2(payoffs[0][action],payoffs[1][action])}));
    const best=tables[argmax(tables.map(x=>x.value))].value;
    const locals=[{key:"shared",action:branchActions[0]},{key:"shared",action:branchActions[1]}];
    const separatelyLegal=locals.map(x=>mergeBindings([x]).compatible);
    const combined=mergeBindings(locals);
    const compatible=mergeBindings([{key:"shared",action:0},{key:"shared",action:0}]);
    current.result={public_branches:["L","R"],integer_masses:[1,1],one_shared_key:"shared",
      payoffs:payoffs.map(row=>row.map(pair)),relaxed_actions:branchActions,
      relaxed_value:pair(relaxed),complete_tables:tables.map(x=>({action:x.action,value:pair(x.value)})),
      compatible_optimum:pair(best),relaxation_gap:pair(sub(relaxed,best)),
      path_local_admission:separatelyLegal,sibling_join:combined,one_legal_join:compatible};
    check("relaxed sibling actions differ",branchActions[0]===0 && branchActions[1]===1);
    equal("nodewise relaxed value",relaxed,0n);
    equal("complete table zero",tables[0].value,-1n,2n);
    equal("complete table one",tables[1].value,-1n,2n);
    equal("compatible optimum",best,-1n,2n);
    equal("strict compatibility gap",sub(relaxed,best),1n,2n);
    check("individual first-key visits pass",separatelyLegal.every(x=>x===true));
    check("global sibling conflict is rejected",combined.compatible===false);
    check("a true constant table is accepted",compatible.compatible===true);
    check("ten rational Mobius evaluations only",work.mobius===10);
    check("exactly three frozen fixtures",cases.length===3);
    finish();
    return {schema:"hepta.ndu-three-rational-checks.v1",complete:true,first_error:null,
      cases,work,limits,scope:"three fixed rational examples; not an old science replay or generalization result",
      original_phase_flow_calls:0,exp_calls:0,model_calls:0,fit_calls:0};
  } catch (error) {
    return {schema:"hepta.ndu-three-rational-checks.v1",complete:false,
      first_error:{case:current===null?null:current.id,message:String(error.message).slice(0,1000)},
      cases,work,limits,original_phase_flow_calls:0,exp_calls:0,model_calls:0,fit_calls:0};
  }
}
return {runNduCounterexamplesV1};
