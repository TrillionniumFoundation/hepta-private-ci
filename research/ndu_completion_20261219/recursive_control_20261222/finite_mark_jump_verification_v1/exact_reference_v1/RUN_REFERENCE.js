"use strict";
return (function jumpRiccatiReferenceV1() {
  const LIMITS = {"q_constructions":20000,"integer_operations":200000,"gcd_steps":200000,"comparisons":10000,"integer_bits":4096,"polynomial_calls":2000,"polynomial_terms":16,"polynomial_input_terms":64,"absolute_exponent":8,"exponential_calls":1,"exponential_terms":24,"checks":96,"cases":6,"wall_ms":10000,"output_bytes":65536};
  const INPUT = {"schema":"hepta.jump-riccati.reference-input.v1","scope":"fixed mathematical designs; not production utility or environment-model measurements","exponential":{"argument":"1/1","terms":24},"A":{"horizon":"1/1","total_hazard":"1/1","driver_k_ratio":"1/1","done":"0/1","timeout":"-1/1","candidate":"-1/1"},"B":{"horizon":"1/1","total_hazard":"1/1","driver_k_ratio":"-2/1","low":"-1/1","high_done":"0/1","high_timeout":"-1/1","expected_profile_admission":false},"C":{"horizon":"1/1","theta_base":"2/1","theta_neighborhood":["3/2","5/2"],"done":"0/1","timeout":"-1/1","driver":"0/1","common_stop":"min(first Done,1)"},"D":{"horizon":"1/1","total_hazard":"1/1","mark_hazards":["1/2","1/2"],"actions":2,"gross":[["0/1","-1/1"],["-1/1","0/1"]],"mark_fees":["0/1","1/1"],"timeout":"-2/1","fee_binding":"public mark, never selected action","admissibility":"predictable pre-mark action; no optional stop"},"M_positive":{"E":"4/1","outcomes":["-1/1","-3/1"],"probabilities":["1/2","1/2"]},"M_zero":{"E":"1/1","outcomes":["-1/1","-3/1"],"probabilities":["1/2","1/2"]}};
  const TRUTH = {"schema":"hepta.jump-riccati.independent-truth.v1","status":"hand-derived symbolic and rational expectations; unexecuted","polynomial_encoding":"triples [base_exponent,time_exponent,canonical rational coefficient]","A":{"value":[[-2,0,"-1/1"]],"gap":[[-2,0,"1/1"],[0,0,"-1/1"]],"wrong_boundary":[[-1,0,"1/1"],[0,0,"-1/1"]],"mean_multiplier":[[0,0,"1/1"]]},"B":{"low":[[0,0,"-1/1"]],"high":[[1,0,"-1/1"]],"jump_factor":"-1/1","terminal_differences":["1/1","0/1"]},"C":{"parameter_value":[[-1,0,"-1/1"]],"parameter_derivative":[[-1,0,"1/1"]],"base_value":[[-2,0,"-1/1"]],"base_derivative":[[-2,0,"1/1"]],"fixed_path_derivative":"0/1","mean_duration":"1/2","wrong_mean_duration_value":"0/1"},"D":{"done_mean":["-1/1","-1/1"],"legal":[[0,0,"-1/1"],[-1,0,"-1/1"]],"clairvoyant":[[0,0,"-1/2"],[-1,0,"-3/2"]],"advantage":[[0,0,"1/2"],[-1,0,"-1/2"]],"double_fee":[[0,0,"-3/2"],[-1,0,"-1/2"]],"expected_fee":[[0,0,"1/2"],[-1,0,"-1/2"]],"net_rows":[["0/1","-2/1"],["-1/1","-1/1"]]},"M_positive":{"lower":"-16/5","upper":"-272/91","wrong":"-80/23","lower_minus_wrong":"32/115","mean_q":"-5/3"},"M_zero":{"value":"-2/1","wrong":"-5/2","q_correction":"2/3","value_minus_wrong":"1/2"}};

  const work = {
    q_attempts: 0, q_completed: 0, integer_attempts: 0,
    gcd_attempts: 0, comparisons: 0, polynomial_calls: 0,
    max_observed_bits: 0, max_preflight_bits: 0,
    max_polynomial_terms: 0, exp_calls: 0, series_terms: 0
  };
  const checks = [], cases = {};
  let phase = "initial", prefix = {}, started = 0, lastClock = 0;
  let exponentialWitness = null;
  function fail(message) { throw Error(message); }
  function clock() {
    const now = Date.now();
    if (!Number.isSafeInteger(now) || now < lastClock) fail("clock_not_monotone");
    lastClock = now;
    if (now - started > LIMITS.wall_ms) fail("wall_time_budget");
  }
  function count(key, cap) {
    work[key]++;
    if (work[key] > cap) fail("budget:" + key);
    if ((work.integer_attempts & 255) === 0) clock();
  }
  const magnitude = x => x < 0n ? -x : x;
  const bits = x => magnitude(x).toString(2).length;
  function observed(x) {
    const n = bits(x);
    work.max_observed_bits = Math.max(work.max_observed_bits, n);
    if (n > LIMITS.integer_bits) fail("observed_integer_bit_budget");
    return x;
  }
  function preflight(n) {
    work.max_preflight_bits = Math.max(work.max_preflight_bits, n);
    if (n > LIMITS.integer_bits) fail("preflight_integer_bit_budget");
  }
  function iadd(a, b) {
    count("integer_attempts", LIMITS.integer_operations);
    preflight(Math.max(bits(a), bits(b)) + 1);
    return observed(a + b);
  }
  function ineg(a) {
    count("integer_attempts", LIMITS.integer_operations);
    return observed(-a);
  }
  function imul(a, b) {
    count("integer_attempts", LIMITS.integer_operations);
    preflight(a === 0n || b === 0n ? 1 : bits(a) + bits(b));
    return observed(a * b);
  }
  function idiv(a, b) {
    count("integer_attempts", LIMITS.integer_operations);
    if (b === 0n) fail("integer_division_by_zero");
    return observed(a / b);
  }
  function gcd(a, b) {
    a = magnitude(a); b = magnitude(b);
    while (b !== 0n) {
      count("gcd_attempts", LIMITS.gcd_steps);
      count("integer_attempts", LIMITS.integer_operations);
      const r = observed(a % b); a = b; b = r;
    }
    return a;
  }
  function Q(n, d = 1n) {
    count("q_attempts", LIMITS.q_constructions);
    observed(n); observed(d);
    if (d === 0n) fail("zero_rational_denominator");
    if (d < 0n) { n = ineg(n); d = ineg(d); }
    const g = gcd(n, d), out = { n: idiv(n, g), d: idiv(d, g) };
    work.q_completed++;
    return Object.freeze(out);
  }
  const add = (a,b) => Q(iadd(imul(a.n,b.d), imul(b.n,a.d)), imul(a.d,b.d));
  const neg = a => Q(ineg(a.n), a.d);
  const sub = (a,b) => add(a, neg(b));
  const mul = (a,b) => Q(imul(a.n,b.n), imul(a.d,b.d));
  const div = (a,b) => Q(imul(a.n,b.d), imul(a.d,b.n));
  function cmp(a,b) {
    count("comparisons", LIMITS.comparisons);
    const d = iadd(imul(a.n,b.d), ineg(imul(b.n,a.d)));
    return d < 0n ? -1 : d > 0n ? 1 : 0;
  }
  const show = a => a.n.toString() + "/" + a.d.toString();
  function read(s) {
    if (typeof s !== "string" || s.length > 256 || !/^-?(0|[1-9][0-9]*)\/[1-9][0-9]*$/.test(s)) fail("fraction_text");
    const [n,d] = s.split("/"), a = Q(BigInt(n), BigInt(d));
    if (show(a) !== s) fail("noncanonical_fraction");
    return a;
  }
  function check(name, pass) {
    if (name.length > 96 || checks.length >= LIMITS.checks) fail("check_output_budget");
    checks.push({ name, pass: !!pass });
    if (!pass) fail("check:" + name);
  }
  function retain(data) {
    if (JSON.stringify(data).length > 4096) fail("prefix_output_budget");
    prefix = data;
  }
  function saveCase(id, data) {
    if (Object.hasOwn(cases,id) || Object.keys(cases).length >= LIMITS.cases) fail("case_count_budget");
    if (JSON.stringify(data).length > 4096) fail("case_output_budget");
    cases[id] = data; prefix = {};
  }

  function poly(terms) {
    count("polynomial_calls", LIMITS.polynomial_calls);
    if (terms.length > LIMITS.polynomial_input_terms) fail("polynomial_input_budget");
    const map = new Map();
    for (const [p,t,c] of terms) {
      if (!Number.isSafeInteger(p) || !Number.isSafeInteger(t) ||
          Math.abs(p) > LIMITS.absolute_exponent || Math.abs(t) > LIMITS.absolute_exponent) fail("polynomial_exponent_domain");
      const key = p + "," + t, old = map.get(key);
      map.set(key, [p,t,old ? add(old[2],c) : c]);
    }
    const out = [...map.values()].filter(x => x[2].n !== 0n).sort((a,b) => a[0]-b[0] || a[1]-b[1]);
    work.max_polynomial_terms = Math.max(work.max_polynomial_terms,out.length);
    if (out.length > LIMITS.polynomial_terms) fail("polynomial_term_budget");
    return out;
  }
  const scalar = a => poly([[0,0,a]]);
  const monomial = (p,t,c) => poly([[p,t,c]]);
  const pAdd = (a,b) => poly([...a,...b]);
  const pNeg = a => poly(a.map(([p,t,c]) => [p,t,neg(c)]));
  const pSub = (a,b) => pAdd(a,pNeg(b));
  function pMul(a,b) {
    if (a.length*b.length > LIMITS.polynomial_input_terms) fail("polynomial_product_budget");
    const terms = [];
    for (const [p,t,c] of a) for (const [q,u,d] of b) terms.push([p+q,t+u,mul(c,d)]);
    return poly(terms);
  }
  const pScale = (a,c) => poly(a.map(([p,t,d]) => [p,t,mul(c,d)]));
  const dTimeUnitRate = a => poly(a.map(([p,t,c]) => [p,t,mul(c,Q(BigInt(t)))]));
  const atTimeZero = a => poly(a.map(([p,t,c]) => [p,0,c]));
  const atTimeOneUnitRate = a => poly(a.map(([p,t,c]) => [p+t,0,c]));
  function integrateTimeUnitRate(a) {
    const terms = [];
    for (const [p,t,c] of a) {
      if (t === 0) terms.push([p,0,c]);
      else { const d = div(c,Q(BigInt(t))); terms.push([p+t,0,d],[p,0,neg(d)]); }
    }
    return poly(terms);
  }
  function dThetaAtTimeZero(a) {
    if (a.some(x => x[1] !== 0)) fail("theta_derivative_requires_no_time_symbol");
    return poly(a.map(([p,t,c]) => [p,0,mul(c,Q(BigInt(p)))]));
  }
  function substituteThetaBaseTwo(a) {
    if (a.some(x => x[1] !== 0)) fail("theta_substitution_requires_no_time_symbol");
    return poly(a.map(([p,t,c]) => [2*p,0,c]));
  }
  function pEqual(a,b) {
    return a.length === b.length && a.every((x,i) =>
      x[0] === b[i][0] && x[1] === b[i][1] && cmp(x[2],b[i][2]) === 0);
  }
  const pRead = rows => poly(rows.map(([p,t,c]) => [p,t,read(c)]));
  const pShow = a => a.map(([p,t,c]) => ({ base_power:p,time_power:t,coefficient:show(c) }));
  function expectPoly(name,a,rows) { check(name,pEqual(a,pRead(rows))); }
  function expectQ(name,a,s) { check(name,cmp(a,read(s)) === 0); }

  function interval(lo,hi) {
    if (cmp(lo,hi) > 0) fail("reversed_interval");
    return { lo,hi };
  }
  const point = a => ({ lo:a,hi:a });
  const iAdd = (a,b) => interval(add(a.lo,b.lo),add(a.hi,b.hi));
  const iNeg = a => interval(neg(a.hi),neg(a.lo));
  function iMul(a,b) {
    const v = [mul(a.lo,b.lo),mul(a.lo,b.hi),mul(a.hi,b.lo),mul(a.hi,b.hi)];
    let lo=v[0],hi=v[0];
    for (const x of v.slice(1)) { if (cmp(x,lo)<0) lo=x; if (cmp(x,hi)>0) hi=x; }
    return interval(lo,hi);
  }
  function iInv(a) {
    if (cmp(a.lo,Q(0n)) <= 0) fail("positive_interval_required");
    return interval(div(Q(1n),a.hi),div(Q(1n),a.lo));
  }
  function iPower(a,p) {
    if (!Number.isSafeInteger(p) || Math.abs(p)>LIMITS.absolute_exponent) fail("interval_power_domain");
    if (p<0) { a=iInv(a); p=-p; }
    let out=point(Q(1n));
    for (let k=0;k<p;k++) out=iMul(out,a);
    return out;
  }
  function evaluateBase(a,E) {
    if (a.some(x=>x[1]!==0)) fail("interval_evaluation_requires_no_time_symbol");
    let out=point(Q(0n));
    for (const [p,t,c] of a) out=iAdd(out,iMul(point(c),iPower(E,p)));
    return out;
  }
  const iShow = a => [show(a.lo),show(a.hi)];
  function expOneBounds() {
    work.exp_calls++;
    if (work.exp_calls>LIMITS.exponential_calls) fail("exponential_call_budget");
    let term=Q(1n),sum=Q(1n);
    for (let k=1;k<=LIMITS.exponential_terms;k++) {
      term=div(term,Q(BigInt(k))); sum=add(sum,term); work.series_terms++;
    }
    const next=div(term,Q(BigInt(LIMITS.exponential_terms+1)));
    const ratio=Q(1n,BigInt(LIMITS.exponential_terms+2));
    const tail=div(next,sub(Q(1n),ratio));
    return { enclosure:interval(sum,add(sum,tail)),last:term,next,tail,ratio };
  }
  function flow(E,y) {
    if (cmp(E,Q(1n))<0 || cmp(y,Q(-4n))<0 || cmp(y,Q(0n))>0) fail("flow_domain");
    const d=add(Q(4n),mul(sub(Q(1n),E),y));
    if (cmp(d,Q(0n))<=0) fail("flow_denominator");
    return div(mul(mul(Q(4n),E),y),d);
  }
  function mobius(y) {
    if (cmp(y,Q(-4n))<=0 || cmp(y,Q(0n))>0) fail("mobius_domain");
    return div(y,add(Q(4n),y));
  }
  function inverseMobius(q) {
    if (cmp(q,Q(0n))>0) fail("inverse_mobius_domain");
    return div(mul(Q(4n),q),sub(Q(1n),q));
  }
  function result(complete,error) {
    const err=error===null ? null : {
      name:String(error.name||"Error").slice(0,128),
      message:String(error.message||error).slice(0,1024),
      message_was_truncated:String(error.message||error).length>1024
    };
    return {
      schema:"hepta.jump-riccati.reference.actual.v1",complete,firstError:err,
      limits:LIMITS,work:{...work},checks,cases,phase,current_prefix:prefix,
      exponential_witness:exponentialWitness,
      cooperative_wall_ms:lastClock-started,
      scope:"six fixed mathematical designs; no production/model/H/native/old-entry calls",
      output_contract:"ASCII labels; <=96 checks, <=6 cases of <=4096 chars, prefix<=4096 chars; capture ceiling 65536 bytes"
    };
  }

  try {
    started=Date.now(); lastClock=started; clock();
    const zero=Q(0n),one=Q(1n),two=Q(2n),half=Q(1n,2n);
    check("fixed_exp_argument_and_terms",INPUT.exponential.argument==="1/1" && INPUT.exponential.terms===LIMITS.exponential_terms);
    const exp=expOneBounds(), E=exp.enclosure;
    exponentialWitness={argument:"1/1",terms:LIMITS.exponential_terms,enclosure:iShow(E),last_term:show(exp.last),first_omitted:show(exp.next),tail_ratio:show(exp.ratio),tail_bound:show(exp.tail)};
    check("exp_one_lower_above_one",cmp(E.lo,one)>0);
    check("exp_one_upper_below_three",cmp(E.hi,Q(3n))<0);
    const survival=monomial(-1,0,one), done=pSub(scalar(one),survival);

    phase="A";
    const a=INPUT.A, lambdaA=read(a.total_hazard), ratioA=read(a.driver_k_ratio);
    const factorA=add(one,ratioA), timeoutA=read(a.timeout), candidateA=read(a.candidate);
    const valueA=monomial(-2,2,timeoutA);
    const rateA=mul(lambdaA,factorA);
    check("A_fixed_unit_horizon_and_hazard",a.horizon==="1/1" && cmp(lambdaA,one)===0);
    expectQ("A_positive_jump_factor",factorA,"2/1");
    check("A_pending_ODE",pEqual(pSub(dTimeUnitRate(valueA),pScale(valueA,rateA)),poly([])));
    check("A_terminal_timeout",pEqual(atTimeOneUnitRate(valueA),scalar(timeoutA)));
    expectPoly("A_initial_value",atTimeZero(valueA),TRUTH.A.value);
    const densityA=monomial(0,-1,lambdaA), gammaPending=monomial(0,-1,one);
    const gammaDone=pScale(gammaPending,factorA), xiA=sub(candidateA,read(a.done));
    const boundaryA=integrateTimeUnitRate(pScale(pMul(densityA,gammaDone),xiA));
    const gapA=pSub(scalar(candidateA),atTimeZero(valueA));
    const wrongA=integrateTimeUnitRate(pScale(densityA,xiA));
    retain({value:pShow(atTimeZero(valueA)),boundary:pShow(boundaryA),gap:pShow(gapA),wrong:pShow(wrongA)});
    check("A_density_integral_equals_independent_ODE_gap",pEqual(boundaryA,gapA));
    expectPoly("A_expected_boundary",boundaryA,TRUTH.A.gap);
    expectPoly("A_continuous_only_boundary",wrongA,TRUTH.A.wrong_boundary);
    const aWrongDifference=evaluateBase(pSub(boundaryA,wrongA),E);
    check("A_continuous_only_formula_strictly_wrong",cmp(aWrongDifference.hi,zero)<0);
    const gammaMean=pAdd(pMul(survival,atTimeOneUnitRate(gammaPending)),integrateTimeUnitRate(pMul(densityA,gammaDone)));
    expectPoly("A_multiplier_mean_one",gammaMean,TRUTH.A.mean_multiplier);
    saveCase("A",{...prefix,profile_admitted:true,multiplier_mean:pShow(gammaMean),value_interval:iShow(evaluateBase(atTimeZero(valueA),E)),correct_minus_wrong_interval:iShow(aWrongDifference)});

    phase="B";
    const b=INPUT.B, factorB=add(one,read(b.driver_k_ratio));
    const lowB=read(b.low), highB=monomial(1,-1,read(b.high_timeout));
    const rateB=mul(read(b.total_hazard),factorB);
    check("B_fixed_unit_horizon_and_hazard",b.horizon==="1/1" && b.total_hazard==="1/1");
    expectQ("B_negative_jump_factor",factorB,TRUTH.B.jump_factor);
    check("B_profile_rejected",cmp(factorB,zero)<=0 && b.expected_profile_admission===false);
    check("B_terminal_order_done",cmp(read(b.high_done),lowB)>=0);
    check("B_terminal_order_timeout",cmp(read(b.high_timeout),lowB)>=0);
    check("B_pending_ODE",pEqual(pSub(dTimeUnitRate(highB),pScale(highB,rateB)),poly([])));
    check("B_terminal_timeout",pEqual(atTimeOneUnitRate(highB),scalar(read(b.high_timeout))));
    expectPoly("B_high_initial_value",atTimeZero(highB),TRUTH.B.high);
    expectPoly("B_low_initial_value",scalar(lowB),TRUTH.B.low);
    const highBInterval=evaluateBase(atTimeZero(highB),E);
    retain({profile_admitted:false,jump_factor:show(factorB),high:pShow(atTimeZero(highB)),low:show(lowB),high_interval:iShow(highBInterval)});
    check("B_values_reverse_terminal_order",cmp(highBInterval.hi,lowB)<0);
    saveCase("B",prefix);

    phase="C";
    const c=INPUT.C, theta=read(c.theta_base);
    check("C_fixed_base_and_horizon",cmp(theta,two)===0 && c.horizon==="1/1" && c.driver==="0/1");
    check("C_common_positive_neighborhood",cmp(read(c.theta_neighborhood[0]),zero)>0 && cmp(read(c.theta_neighborhood[0]),theta)<0 && cmp(theta,read(c.theta_neighborhood[1]))<0);
    // Here E=exp(theta), z=exp(theta*t); never use the unit-rate integral on nonzero z powers.
    const valueC=monomial(-1,0,read(c.timeout)), derivativeC=dThetaAtTimeZero(valueC);
    const survivalTheta=monomial(0,-1,one), jumpValueTheta=monomial(-1,1,one);
    const lawIntegrand=pMul(survivalTheta,jumpValueTheta);
    check("C_compensator_integrand_constant_in_time",lawIntegrand.every(x=>x[1]===0));
    const compensatorC=lawIntegrand; // T=1 and lambda_dot=1, so integrate this constant only.
    const scoreC=pScale(monomial(-1,0,one),mul(read(c.timeout),neg(one)));
    expectPoly("C_parameter_value",valueC,TRUTH.C.parameter_value);
    expectPoly("C_symbolic_intensity_derivative",derivativeC,TRUTH.C.parameter_derivative);
    check("C_compensator_matches_analytic_derivative",pEqual(compensatorC,derivativeC));
    check("C_timeout_score_matches_analytic_derivative",pEqual(scoreC,derivativeC));
    const valueCBase=substituteThetaBaseTwo(valueC), derivativeCBase=substituteThetaBaseTwo(derivativeC);
    expectPoly("C_base_value",valueCBase,TRUTH.C.base_value);
    expectPoly("C_base_derivative",derivativeCBase,TRUTH.C.base_derivative);
    const cDerivativeInterval=evaluateBase(derivativeCBase,E), cValueInterval=evaluateBase(valueCBase,E);
    const meanDuration=div(one,theta), pathDerivative=read(TRUTH.C.fixed_path_derivative);
    retain({basis:"E=exp(theta),z=exp(theta*t)",parameter_value:pShow(valueC),derivative:pShow(derivativeC),compensator:pShow(compensatorC),score:pShow(scoreC)});
    expectQ("C_mean_duration",meanDuration,TRUTH.C.mean_duration);
    check("C_frozen_path_misses_positive_law_derivative",cmp(pathDerivative,zero)===0 && cmp(cDerivativeInterval.lo,zero)>0);
    check("C_mean_duration_makes_incorrect_certain_done",cmp(meanDuration,one)<0 && cmp(read(c.done),read(TRUTH.C.wrong_mean_duration_value))===0 && cmp(cValueInterval.hi,read(c.done))<0);
    saveCase("C",{...prefix,base_value_interval:iShow(cValueInterval),base_derivative_interval:iShow(cDerivativeInterval),mean_duration:show(meanDuration),fixed_path_derivative:show(pathDerivative)});

    phase="D";
    const d=INPUT.D, rates=d.mark_hazards.map(read), total=read(d.total_hazard);
    check("D_total_hazard_and_horizon",cmp(add(rates[0],rates[1]),total)===0 && cmp(total,one)===0 && d.horizon==="1/1");
    const weights=rates.map(x=>div(x,total)), fees=d.mark_fees.map(read), gross=d.gross.map(row=>row.map(read));
    const nets=gross.map(row=>row.map((g,j)=>sub(g,fees[j])));
    const mean=row=>add(mul(weights[0],row[0]),mul(weights[1],row[1]));
    const means=nets.map(mean);
    for(let i=0;i<2;i++) for(let j=0;j<2;j++) expectQ("D_net_"+i+"_"+j,nets[i][j],TRUTH.D.net_rows[i][j]);
    for(let i=0;i<2;i++) expectQ("D_done_mean_"+i,means[i],TRUTH.D.done_mean[i]);
    const valuation=m=>pAdd(pScale(done,m),pScale(survival,read(d.timeout)));
    const legalD=valuation(means[0]), otherD=valuation(means[1]);
    const clairD=valuation(mean([nets[0][0],nets[1][1]]));
    const doubleNets=gross.map(row=>row.map((g,j)=>sub(g,mul(two,fees[j]))));
    const doubleD=valuation(mean(doubleNets[0])), feeD=pScale(done,mean(fees));
    const advantageD=pSub(clairD,legalD);
    retain({net_rows:nets.map(row=>row.map(show)),legal:pShow(legalD),clairvoyant:pShow(clairD),double_fee:pShow(doubleD),expected_fee:pShow(feeD)});
    check("D_two_legal_actions_agree",pEqual(legalD,otherD));
    expectPoly("D_legal_value",legalD,TRUTH.D.legal);
    expectPoly("D_illegal_future_mark_value",clairD,TRUTH.D.clairvoyant);
    expectPoly("D_illegal_advantage",advantageD,TRUTH.D.advantage);
    expectPoly("D_double_fee_value",doubleD,TRUTH.D.double_fee);
    expectPoly("D_expected_fee",feeD,TRUTH.D.expected_fee);
    check("D_double_charge_loss_equals_paid_fee",pEqual(pSub(legalD,doubleD),feeD));
    const dAdvantageInterval=evaluateBase(advantageD,E);
    check("D_clairvoyant_advantage_strictly_positive",cmp(dAdvantageInterval.lo,zero)>0);
    check("D_future_mark_selector_not_admissible",d.admissibility==="predictable pre-mark action; no optional stop" && d.fee_binding==="public mark, never selected action");
    saveCase("D",{...prefix,clairvoyant_admitted:false,advantage_interval:iShow(dAdvantageInterval)});

    phase="M_positive";
    const mp=INPUT.M_positive, ep=read(mp.E), yp=mp.outcomes.map(read), wp=mp.probabilities.map(read);
    check("M_positive_probability_mass",cmp(add(wp[0],wp[1]),one)===0 && wp.every(x=>cmp(x,zero)>0));
    const ypMean=add(mul(wp[0],yp[0]),mul(wp[1],yp[1]));
    const lowerM=flow(ep,ypMean);
    const upperM=add(mul(wp[0],flow(ep,yp[0])),mul(wp[1],flow(ep,yp[1])));
    const meanQ=add(mul(wp[0],mobius(yp[0])),mul(wp[1],mobius(yp[1])));
    const wrongM=inverseMobius(mul(ep,meanQ)), wrongGap=sub(lowerM,wrongM);
    retain({lower:show(lowerM),upper:show(upperM),wrong:show(wrongM),mean_q:show(meanQ)});
    expectQ("M_positive_exact_lower",lowerM,TRUTH.M_positive.lower);
    expectQ("M_positive_exact_upper",upperM,TRUTH.M_positive.upper);
    expectQ("M_positive_mean_q",meanQ,TRUTH.M_positive.mean_q);
    expectQ("M_positive_wrong_transform",wrongM,TRUTH.M_positive.wrong);
    expectQ("M_positive_exclusion_gap",wrongGap,TRUTH.M_positive.lower_minus_wrong);
    check("M_positive_wrong_below_valid_interval",cmp(wrongM,lowerM)<0 && cmp(lowerM,upperM)<=0);
    saveCase("M_positive",{...prefix,lower_minus_wrong:show(wrongGap),true_bsde_value_computed:false});

    phase="M_zero";
    const mz=INPUT.M_zero, ez=read(mz.E), yz=mz.outcomes.map(read), wz=mz.probabilities.map(read);
    check("M_zero_unit_flow_and_mass",cmp(ez,one)===0 && cmp(add(wz[0],wz[1]),one)===0 && wz.every(x=>cmp(x,zero)>0));
    const valueZ=add(mul(wz[0],yz[0]),mul(wz[1],yz[1]));
    const meanQZ=add(mul(wz[0],mobius(yz[0])),mul(wz[1],mobius(yz[1])));
    const wrongZ=inverseMobius(meanQZ), correctionZ=sub(mobius(valueZ),meanQZ);
    const lowerZ=flow(ez,valueZ),upperZ=add(mul(wz[0],flow(ez,yz[0])),mul(wz[1],flow(ez,yz[1])));
    retain({value:show(valueZ),wrong:show(wrongZ),required_q_correction:show(correctionZ)});
    expectQ("M_zero_true_value",valueZ,TRUTH.M_zero.value);
    expectQ("M_zero_wrong_transform",wrongZ,TRUTH.M_zero.wrong);
    expectQ("M_zero_required_Ito_correction",correctionZ,TRUTH.M_zero.q_correction);
    expectQ("M_zero_value_gap",sub(valueZ,wrongZ),TRUTH.M_zero.value_minus_wrong);
    check("M_zero_bounds_equal_value_not_zero",cmp(lowerZ,valueZ)===0 && cmp(upperZ,valueZ)===0 && cmp(valueZ,zero)!==0);
    saveCase("M_zero",{...prefix,lower:show(lowerZ),upper:show(upperZ),Z_or_quadratic_variation_simulated:false});

    phase="complete";
    check("six_fixed_cases_complete",Object.keys(cases).length===LIMITS.cases);
    check("one_positive_series_only",work.exp_calls===1 && work.series_terms===24);
    clock();
    return result(true,null);
  } catch (error) {
    return result(false,error);
  }
})();
