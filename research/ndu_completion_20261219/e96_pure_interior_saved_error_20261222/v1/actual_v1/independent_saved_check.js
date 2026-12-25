function verifySavedDiagnostic(rows, diagnostic, inputOrder) {
  "use strict";
  const started = Date.now(), limits = {rows:512, prefixes:10, operations:2000000, bits:8192, milliseconds:30000};
  const counts = {operations:0, equalities:0, comparisons:0, fraction_returns:0, maximum_bits:0, rows:0, prefixes:0, vertices:0};
  function need(ok, label) { if (!ok) throw new Error(label); }
  function tick() { need(++counts.operations <= limits.operations, "operation cap"); if (counts.operations % 1024 === 0) need(Date.now()-started < limits.milliseconds, "deadline"); }
  function big(v) {
    need(typeof v === "string" || (typeof v === "number" && Number.isSafeInteger(v)), "exact integer input");
    const s = String(v); need(s.length <= 2500 && /^-?(0x[0-9a-f]+|[0-9]+)$/.test(s), "bounded integer syntax");
    return s.startsWith("-0x") ? -BigInt(s.slice(1)) : BigInt(s);
  }
  function abs(v) { return v < 0n ? -v : v; }
  function q(n, d=1n) {
    tick(); need(typeof n === "bigint" && typeof d === "bigint" && d !== 0n, "integer rational");
    if (d < 0n) { n=-n; d=-d; }
    let a=abs(n), b=d; while(b) { const r=a%b; a=b; b=r; } n/=a; d/=a;
    const bits=Math.max(abs(n).toString(2).length, d.toString(2).length);
    need(bits<=limits.bits,"fraction bit cap"); counts.maximum_bits=Math.max(counts.maximum_bits,bits); counts.fraction_returns++;
    return [n,d];
  }
  function read(v) { need(v && Object.keys(v).sort().join(",")==="denominator_hex,numerator_hex","ratio schema"); const d=big(v.denominator_hex); need(d>0n,"positive denominator"); return q(big(v.numerator_hex),d); }
  function add(a,b) { return q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]); }
  function neg(a) { return q(-a[0],a[1]); }
  function sub(a,b) { return add(a,neg(b)); }
  function mul(a,b) { return q(a[0]*b[0],a[1]*b[1]); }
  function div(a,b) { need(b[0]!==0n,"nonzero divisor"); return q(a[0]*b[1],a[1]*b[0]); }
  function cmp(a,b) { tick(); counts.comparisons++; const v=a[0]*b[1]-b[0]*a[1]; return v<0n?-1:v>0n?1:0; }
  function equal(a,b,label) { counts.equalities++; need(cmp(a,b)===0,label); }
  function check(a,b,label) { equal(a,read(b),label); }
  function sum(vs) { return vs.reduce(add,q(0n)); }
  function maximum(vs) { return vs.reduce((a,b)=>cmp(a,b)>=0?a:b); }
  function minimum(a,b) { return cmp(a,b)<=0?a:b; }
  function maxima(vs,m) { return vs.flatMap((v,i)=>cmp(v,m)===0?[i]:[]); }
  function listEqual(a,b,label) { need(JSON.stringify(a)===JSON.stringify(b),label); }
  function floor(a) { const n=a[0],d=a[1],v=n/d; return n<0n && n%d!==0n?v-1n:v; }
  function ceil(a) { return -floor(neg(a)); }
  function pairCheck(p,s,label) { check(p[0],s.lo,label+" lower"); check(p[1],s.hi,label+" upper"); }
  function record(a) { return {numerator_hex:(a[0]<0n?"-0x":"0x")+abs(a[0]).toString(16),denominator_hex:"0x"+a[1].toString(16)}; }
  const n=512n,Q=1n<<52n,G=1n<<160n,zero=q(0n),one=q(1n);
  need(Array.isArray(rows)&&rows.length===512&&Array.isArray(inputOrder.ids)&&inputOrder.ids.length===512,"complete rows and input order");
  need(new Set(inputOrder.ids).size===512,"unique original input IDs");
  const fixed=diagnostic.fixed_epsilon_diagnostic;
  need(diagnostic.rows===512&&fixed.context_count===512&&fixed.eta===5,"fixed rows eta");
  listEqual(fixed.epsilon,[1,512],"fixed epsilon");
  need(fixed.TV_ball_substitution===false&&fixed.context_set==="(511/512)*uniform_512+(1/512)*simplex_512","fixed contamination polytope");
  const metricNames=["correct","macs","pixel_error","quality","reward"], metrics=Object.fromEntries(metricNames.map(k=>[k,[]]));
  const grids={baseline:[[],[]],candidate:[[],[]]}, meansMac={lo:[],hi:[],bound:[]};
  const negative={CE_lower_nonpositive:0,CE_upper_negative:0,MAC_increases:0,correctness_decreases:0,pixel_error_increases:0,quality_decreases:0,reward_decreases:0};
  for(let i=0;i<rows.length;i++) {
    const r=rows[i]; need(r.input_index===i&&r.identifier===inputOrder.ids[i]&&r.seed===diagnostic.seed&&r.k===diagnostic.k,"row identity/order");
    need(inputOrder.indices[i]===i&&r.CE_evaluation_status==="evaluated","original order and evaluated CE"); counts.rows++;
    for(const k of metricNames) metrics[k].push(read(r.delta[k]));
    for(const role of ["baseline","candidate"]) {
      const v=r.moments[role]; need(v.denominator_power===160,"original moment grid");
      const lo=big(v.lo),hi=big(v.hi); need(0n<lo&&lo<=hi,"positive ordered moment bounds");
      grids[role][0].push(lo); grids[role][1].push(hi);
    }
    const cg=r.conditional_gain; need(cg.denominator_power===160&&big(cg.lo)<=big(cg.hi),"conditional gain bounds");
    negative.CE_lower_nonpositive+=Number(big(cg.lo)<=0n); negative.CE_upper_negative+=Number(big(cg.hi)<0n);
    negative.MAC_increases+=Number(cmp(metrics.macs[i],zero)>0);
    negative.correctness_decreases+=Number(cmp(metrics.correct[i],zero)<0);
    negative.pixel_error_increases+=Number(cmp(metrics.pixel_error[i],zero)>0);
    negative.quality_decreases+=Number(cmp(metrics.quality[i],zero)<0);
    negative.reward_decreases+=Number(cmp(metrics.reward[i],zero)<0);
    const mac=r.MAC; need(mac.prefix_sources.length===10&&mac.new_projection_denominator_power===160,"complete paired MAC prefix/grid");
    let actual=zero,weightSum=zero,lo=0n,hi=0n,p0sum=0n;
    for(let j=0;j<10;j++) {
      const p=mac.prefix_sources[j]; need(p.prefix===j&&p.actor2_T_count.length===2&&p.actor2_T_weight_and_total_hex.length===2,"prefix identity");
      const p0=big(p.p0_count),first=big(p.actor0_I_count); need(p0>=0n&&p0<=Q&&first>=0n&&first<=Q,"upstream counts");
      p0sum+=p0; const weight=q(p0*first,Q*Q); weightSum=add(weightSum,weight);
      const pis=[],qs=[];
      for(let side=0;side<2;side++) {
        const count=big(p.actor2_T_count[side]),wt=p.actor2_T_weight_and_total_hex[side];
        need(count>=0n&&count<=Q&&wt.length===2,"paired count");
        const numerator=big(wt[0]),denominator=big(wt[1]); need(0n<=numerator&&numerator<=denominator&&denominator>0n,"normalized probability");
        const pi=q(numerator,denominator),qi=q(count,Q),e=sub(qi,pi);
        need(cmp(q(abs(e[0]),e[1]),q(3n,2n*Q))<=0,"paired q+ bound"); pis.push(pi); qs.push(qi);
      }
      actual=add(actual,mul(mul(weight,sub(qs[1],qs[0])),q(3200n)));
      const normalized=mul(mul(weight,sub(pis[1],pis[0])),q(3200n)),scaled=mul(normalized,q(G));
      lo+=floor(scaled); hi+=ceil(scaled); counts.prefixes++;
    }
    need(p0sum===Q,"complete physical p0 mass");
    equal(actual,metrics.macs[i],"MAC cheap delta"); check(actual,mac.actual_MAC_delta,"reported paired MAC");
    check(weightSum,mac.upstream_weight_sum,"upstream mass");
    const interval=[q(lo,G),q(hi,G)],bound=mul(weightSum,q(9600n,Q));
    pairCheck(interval,mac.normalized_saved_actor2_delta,"normalized projected MAC");
    need(mac.normalized_sum_is_exact===(lo===hi),"normalized exact status");
    check(sub(interval[1],interval[0]),mac.normalized_sum_rounding_width,"rounding width");
    check(bound,mac.paired_quantization_absolute_bound,"paired quantization bound");
    const residual=[sub(actual,interval[1]),sub(actual,interval[0])];
    const clipped=[maximum([residual[0],neg(bound)]),minimum(residual[1],bound)];
    need(cmp(clipped[0],clipped[1])<=0,"nonempty residual"); pairCheck(residual,mac.paired_quantization_residual_raw,"raw residual"); pairCheck(clipped,mac.paired_quantization_residual,"clipped residual");
    meansMac.lo.push(interval[0]); meansMac.hi.push(interval[1]); meansMac.bound.push(bound);
  }
  for(const k of metricNames) check(div(sum(metrics[k]),q(n)),diagnostic.mean_delta[k],"mean "+k);
  for(const [k,v] of Object.entries(negative)) need(diagnostic.negative_counts[k]===v,"retained negative count "+k);
  const signed={negative_quality_delta:metrics.quality.map(neg),pixel_delta:metrics.pixel_error,MAC_delta:metrics.macs}, hard={};
  for(const [name,vs] of Object.entries(signed)) {
    const s=sum(vs),m=maximum(vs),support=div(add(mul(s,q(511n)),mul(m,q(n))),q(n*n)),saved=fixed.hard[name];
    check(s,saved.sum,"hard sum"); check(m,saved.maximum,"hard maximum"); check(support,saved.support,"hard support");
    listEqual(maxima(vs,m),saved.maximizing_input_indices,"hard maximizers");
    need(saved.nonincrease===(cmp(support,zero)<=0),"hard sign");
    hard[name]={support:record(support),nonincrease:saved.nonincrease,maximizing_input_indices:saved.maximizing_input_indices};
  }
  const totals={}; for(const role of ["baseline","candidate"]) totals[role]=grids[role].map(v=>v.reduce((a,b)=>a+b,0n));
  const ratios=[[],[]],root=fixed.root;
  for(let i=0;i<512;i++) for(let side=0;side<2;side++) {
    const numerator=511n*totals.candidate[side]+n*grids.candidate[side][i],denominator=511n*totals.baseline[1-side]+n*grids.baseline[1-side][i];
    const value=q(numerator,denominator); ratios[side].push(value);
    check(value,root[side===0?"vertex_ratio_lower":"vertex_ratio_upper"][i],"root vertex"); counts.vertices++;
  }
  const rL=maximum(ratios[0]),rU=maximum(ratios[1]); need(cmp(zero,rL)<0&&cmp(rL,rU)<=0,"ordered worst ratio");
  check(rL,root.maximum_ratio_lower,"worst ratio lower"); check(rU,root.maximum_ratio_upper,"worst ratio upper");
  listEqual(maxima(ratios[0],rL),root.maximizing_lower_input_indices,"root lower maximizers");
  listEqual(maxima(ratios[1],rU),root.maximizing_upper_input_indices,"root upper maximizers");
  const gainLower=div(sub(one,rU),q(5n)),gainUpper=div(sub(div(one,rL),one),q(5n));
  check(gainLower,root.gain_lower_without_new_log,"log-free lower"); check(gainUpper,root.gain_upper_without_new_log,"log-free upper");
  const strict=cmp(rU,one)<0?true:cmp(rL,one)>=0?false:null;
  need(root.strict===strict&&fixed.root_status===(strict===true?"certified_strict":strict===false?"certified_not_strict":"unresolved_enclosure"),"root status");
  const all=Object.values(hard).some(v=>!v.nonincrease)||strict===false?false:strict===true?true:null;
  need(fixed.all_four_conditions===all,"four-condition conjunction");
  const interval=[div(sum(meansMac.lo),q(n)),div(sum(meansMac.hi),q(n))],bound=div(sum(meansMac.bound),q(n)),actualMean=div(sum(metrics.macs),q(n));
  pairCheck(interval,diagnostic.mean_MAC.normalized_delta,"mean normalized MAC"); check(bound,diagnostic.mean_MAC.absolute_bound,"mean quantization bound");
  const residual=[sub(actualMean,interval[1]),sub(actualMean,interval[0])],clipped=[maximum([residual[0],neg(bound)]),minimum(residual[1],bound)];
  pairCheck(residual,diagnostic.mean_MAC.paired_quantization_residual_raw,"mean raw residual"); pairCheck(clipped,diagnostic.mean_MAC.paired_quantization_residual,"mean clipped residual");
  need(Date.now()-started<limits.milliseconds,"final deadline");
  return {schema:"hepta.saved-fixed-epsilon.independent-bigint-check.v1",seed:diagnostic.seed,k:diagnostic.k,verified:true,limits,counts,
    root:{strict,gain_lower_without_new_log:record(gainLower),gain_upper_without_new_log:record(gainUpper)},hard,all_four_conditions:all,
    mean_MAC_quantization_bound:record(bound),negative_counts:negative,
    scope:"Exact recomputation from the closed saved 512-row diagnostic, not a new neural forward or authentication of original physical NPZ.",
    new_model_calls:0,new_exp_log_calls:0,new_AD_calls:0,original_Python_H_counters_changed:false};
}
