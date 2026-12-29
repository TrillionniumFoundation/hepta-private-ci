function deriveSavedGeneratorMargins(readback) {
  function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;}
  function Q(n,d=1n){if(d<=0n)throw Error("positive denominator");const g=gcd(n,d);return{n:n/g,d:d/g};}
  const from=r=>Q(BigInt(r.numerator),BigInt(r.denominator));
  const plus=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
  const minus=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
  const times=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const compare=(a,b)=>a.n*b.d-b.n*a.d;
  const rec=a=>({numerator:a.n.toString(),denominator:a.d.toString()});
  function dec(a){
    const scale=10n**18n;
    let lo=a.n*scale/a.d;
    if(a.n<0n&&(a.n*scale)%a.d!==0n)lo--;
    const hi=lo+((a.n*scale)%a.d===0n?0n:1n);
    function show(v){const sign=v<0n?"-":"";v=v<0n?-v:v;return sign+(v/scale).toString()+"."+(v%scale).toString().padStart(18,"0");}
    return{lower:show(lo),upper:show(hi)};
  }
  const full=a=>({...rec(a),outward_decimal_18:dec(a)});
  if(readback.status!=="PASSED_EXACT_SAVED_WORD_CHECK"||readback.scalar_gross_words_checked!==84)throw Error("prior independent readback required");
  const baseline=from(readback.saved_baseline),price=Q(1n,2000n);
  const cmin=times(Q(209n,32n),price),excess=times(Q(113n,32n),price);
  const necessary_mean_max=plus(baseline,cmin);
  const rows=readback.rows.map(r=>({snapshot:r.snapshot,
    current_mean_context_max:full(from(r.average_max_gross)),
    mean_max_required_to_reach_fixed_baseline:full(necessary_mean_max),
    necessary_increase_from_snapshot:full(minus(necessary_mean_max,from(r.average_max_gross)))}));
  const final=readback.rows.find(r=>r.snapshot==="final");
  if(!final||final.maxima.some(m=>m.paths.length!==1||m.paths[0].length!==0))throw Error("saved final maxima are not both root");
  const root0=from(final.maxima[0].gross),root1=from(final.maxima[1].gross);
  const mu=times(Q(1n,2n),plus(root0,root1));
  const range=minus(root0,root1);
  if(range.n<0n)throw Error("declared root order differs");
  const jmax=times(Q(1n,2n),times(range,range));
  const staticUpper=minus(mu,times(Q(3n),price)),staticLower=minus(staticUpper,jmax);
  const deployedEmitUpper=minus(mu,times(Q(4n),price)),deployedEmitLower=minus(deployedEmitUpper,jmax);
  if(compare(deployedEmitLower,baseline)<=0n)throw Error("derived no-floor counterfactual lower bound does not exceed history");
  return{schema:"hepta.generator-floor.saved-word-margin.v2",
   scope:"Derived real inequalities from already checked exact dyadic terminal CE words; no new generator, C0, exp/log, policy deployment or qualification run.",
   historical_baseline:full(baseline),floor_mean_extra_units_vs_same_generator_static:full(Q(113n,32n)),
   floor_extra_fee_vs_same_generator_static:full(excess),snapshot_necessary_margins:rows,
   saved_final:{root_gross_minimum:full(root1),
    simple_same_generator_static_emit3_ce_lower:full(minus(root1,times(Q(3n),price))),
    simple_same_generator_static_emit3_minus_history_lower:full(minus(minus(root1,times(Q(3n),price)),baseline)),
    root_gross_range:full(range),
    hoeffding_context_risk_gap_upper:full(jmax),
    same_generator_static_emit3_ce_lower:full(staticLower),same_generator_static_emit3_ce_upper:full(staticUpper),
    new_no_floor_contract_dynamic_root_emit4_ce_lower:full(deployedEmitLower),
    new_no_floor_contract_dynamic_root_emit4_ce_upper:full(deployedEmitUpper),
    new_no_floor_root_emit4_minus_historical_baseline_lower:full(minus(deployedEmitLower,baseline)),
    same_generator_emit3_exceeds_dynamic_root_emit4_by_exact:full(price),
    original_floor_dynamic_below_same_generator_static_by_at_least:full(excess)},
   new_models:0,new_implicit:0,new_exp_log:0,old_contract_modified:false,
   new_contract_not_implemented_or_executed:true};
}
