"use strict";

// Source-only candidate. Function(source)() exposes the entry; it runs no fixture.
function runF2PluginBiasSafeStepV1() {
  const CAP = Object.freeze({
    bits:128, integer_arithmetic:4096, gcd_remainders:8192,
    guards:32768, comparisons:2048, rational_calls:4096,
    assertions:64, flow_attempts:4
  });
  const work = {
    integer_arithmetic:0, gcd_remainders:0, guards:0, comparisons:0,
    rational_calls:0, assertions:0, flow_attempts:0, flow_returns:0,
    max_integer_bits:0
  };
  const out = {
    schema:"f2-plugin-bias-safe-step-math-v1",
    scope:"two exact mathematical fixtures; no model, fit, data, random sampling or H",
    intended_invocations:1, complete:false, first_error:null,
    expected:{fixtures:2,flow_attempts:4,flow_returns:4,assertions:40},
    caps:CAP, fixtures:[], flow_records:[], values:{}, checks:[], work:null
  };
  let phase = "initialize";
  function charge(k) {
    if (work[k] >= CAP[k]) throw Error("work_cap:" + k);
    work[k] += 1;
  }
  function need(ok, message) {
    charge("guards");
    if (!ok) throw Error(message);
  }
  function bits(n) {
    const s = n.toString(2);
    return s === "0" ? 0 : s[0] === "-" ? s.length - 1 : s.length;
  }
  function note(n) {
    need(typeof n === "bigint", "BigInt_required");
    const b = bits(n);
    need(b <= CAP.bits, "integer_bits");
    if (b > work.max_integer_bits) work.max_integer_bits = b;
    return n;
  }
  function iadd(a,b) {
    note(a); note(b);
    need(Math.max(bits(a),bits(b)) + 1 <= CAP.bits, "add_preflight");
    charge("integer_arithmetic"); return note(a+b);
  }
  function isub(a,b) {
    note(a); note(b);
    need(Math.max(bits(a),bits(b)) + 1 <= CAP.bits, "sub_preflight");
    charge("integer_arithmetic"); return note(a-b);
  }
  function imul(a,b) {
    note(a); note(b);
    need(a===0n || b===0n || bits(a)+bits(b)<=CAP.bits, "mul_preflight");
    charge("integer_arithmetic"); return note(a*b);
  }
  function idiv(a,b) {
    note(a); note(b); need(b!==0n, "integer_divisor_zero");
    charge("integer_arithmetic"); return note(a/b);
  }
  function irem(a,b) {
    note(a); note(b); need(b!==0n, "integer_modulus_zero");
    charge("integer_arithmetic"); return note(a%b);
  }
  function ineg(a) {
    note(a); charge("integer_arithmetic"); return note(-a);
  }
  function gcd(a,b) {
    need(a>=0n && b>=0n, "gcd_nonnegative");
    while (b!==0n) {
      need(work.gcd_remainders<CAP.gcd_remainders, "gcd_cap");
      const r = irem(a,b);
      work.gcd_remainders += 1;
      a=b; b=r;
    }
    return a;
  }
  function q(n,d=1n) {
    charge("rational_calls"); note(n); note(d);
    need(d!==0n, "rational_denominator_zero");
    if (n===0n) return Object.freeze({n:0n,d:1n});
    if (d<0n) { n=ineg(n); d=ineg(d); }
    const g=gcd(n<0n ? ineg(n) : n,d);
    return Object.freeze({n:idiv(n,g),d:idiv(d,g)});
  }
  function add(a,b) { return q(iadd(imul(a.n,b.d),imul(b.n,a.d)),imul(a.d,b.d)); }
  function sub(a,b) { return q(isub(imul(a.n,b.d),imul(b.n,a.d)),imul(a.d,b.d)); }
  function mul(a,b) { return q(imul(a.n,b.n),imul(a.d,b.d)); }
  function div(a,b) {
    need(b.n!==0n, "rational_divisor_zero");
    return q(imul(a.n,b.d),imul(a.d,b.n));
  }
  function abs(a) { return a.n<0n ? q(ineg(a.n),a.d) : a; }
  function eq(a,b) { charge("comparisons"); return a.n===b.n && a.d===b.d; }
  function le(a,b) {
    charge("comparisons"); return imul(a.n,b.d)<=imul(b.n,a.d);
  }
  function lt(a,b) {
    charge("comparisons"); return imul(a.n,b.d)<imul(b.n,a.d);
  }
  function show(a) { return a.n.toString()+"/"+a.d.toString(); }
  function value(name,a) { out.values[name]=show(a); return a; }
  function check(id,ok,detail) {
    charge("assertions");
    out.checks.push({id,passed:!!ok,detail:detail===undefined?null:detail});
    need(!!ok,"assertion:"+id);
  }
  function exact(id,a,b) { check(id,eq(a,b),{actual:show(a),expected:show(b)}); }
  function flow2(m) {
    charge("flow_attempts");
    const row={input:show(m),E:"2/1",value:null,slope:null,complete:false};
    out.flow_records.push(row);
    const zero=q(0n),four=q(4n);
    need(le(q(-4n),m)&&le(m,zero),"flow_domain");
    const d=sub(four,m);
    need(le(four,d),"flow_denominator");
    const y=div(mul(q(8n),m),d);
    row.value=show(y);
    const slope=div(q(32n),mul(d,d));
    row.slope=show(slope); row.complete=true;
    work.flow_returns += 1;
    return {y,slope};
  }
  function expectation(xs) {
    need(xs.length===2,"fixed_two_atom_expectation");
    return mul(q(1n,2n),add(xs[0],xs[1]));
  }

  try {
    need(arguments.length===0,"no_external_fixture_inputs");
    phase="fixture_A_nonlinear_plugin_bias";
    const aRecord={id:"A",status:"pending",atoms:2};
    out.fixtures.push(aRecord);
    const zero=q(0n),one=q(1n),two=q(2n),four=q(4n),half=q(1n,2n);
    const x=[q(-4n),zero],scores=[two,q(-2n)];
    const f=[flow2(x[0]),flow2(x[1])];
    const mean=value("mean",expectation(x));
    const variance=value("variance",
      sub(expectation([mul(x[0],x[0]),mul(x[1],x[1])]),mul(mean,mean)));
    const root=flow2(mean);
    value("true_value",root.y);
    const b=value("mean_score_term",expectation([mul(x[0],scores[0]),mul(x[1],scores[1])]));
    const trueGradient=value("true_gradient",mul(root.slope,b));
    const onePlusP=add(one,half);
    const closedGradient=value("closed_gradient",div(q(-8n),mul(onePlusP,onePlusP)));
    const expectedFlow=value("expected_flow",expectation([f[0].y,f[1].y]));
    const valueBias=value("value_bias",sub(expectedFlow,root.y));
    const flowScore=value("flow_then_score",
      expectation([mul(f[0].y,scores[0]),mul(f[1].y,scores[1])]));
    const sameProduct=value("same_sample_product",
      expectation([mul(f[0].slope,mul(x[0],scores[0])),mul(f[1].slope,mul(x[1],scores[1]))]));
    const expectedSlope=value("expected_plugin_slope",expectation([f[0].slope,f[1].slope]));
    const independentProduct=value("independent_product",mul(expectedSlope,b));
    const eMinusOne=sub(two,one);
    const k2=value("K2",div(mul(two,eMinusOne),two));
    const k3=value("K3",div(mul(mul(q(3n),two),mul(eMinusOne,eMinusOne)),q(8n)));
    const valueBound=value("value_bias_upper",div(mul(k2,variance),two));
    const gradientBound=value("independent_gradient_bias_upper",
      div(mul(mul(k3,variance),abs(b)),two));
    const biasFlow=value("flow_score_bias",sub(flowScore,trueGradient));
    const biasSame=value("same_sample_bias",sub(sameProduct,trueGradient));
    const biasIndependent=value("independent_bias",sub(independentProduct,trueGradient));
    exact("A01_law_mass_one",add(half,half),one);
    exact("A02_conditional_mean",mean,q(-2n));
    exact("A03_variance",variance,four);
    exact("A04_nonlinear_true_value",root.y,q(-8n,3n));
    exact("A05_exact_score_term",b,q(-4n));
    exact("A06_true_gradient_flow",trueGradient,q(-32n,9n));
    exact("A07_true_gradient_closed",closedGradient,trueGradient);
    exact("A08_expected_flow",expectedFlow,q(-2n));
    exact("A09_jensen_bias",valueBias,q(2n,3n));
    exact("A10_flow_score",flowScore,q(-4n));
    exact("A11_same_sample_product",sameProduct,q(-2n));
    exact("A12_independent_product",independentProduct,q(-5n));
    exact("A13_flow_score_bias",biasFlow,q(-4n,9n));
    exact("A14_same_sample_bias",biasSame,q(14n,9n));
    exact("A15_independent_bias",biasIndependent,q(-13n,9n));
    exact("A16_plugin_slope",expectedSlope,q(5n,4n));
    exact("A17_K2",k2,one);
    exact("A18_K3",k3,q(3n,4n));
    exact("A19_value_bound",valueBound,two);
    check("A20_value_bias_interval",le(zero,valueBias)&&le(valueBias,valueBound));
    exact("A21_gradient_bound",gradientBound,q(6n));
    check("A22_gradient_bias_in_bound",le(abs(biasIndependent),gradientBound));
    aRecord.status="complete";

    phase="fixture_B_conservative_step";
    const bRecord={id:"B",status:"pending",parameter_domain:["-1/8","1/8"]};
    out.fixtures.push(bRecord);
    const estimatedGradient=q(-7n,2n),epsilon=q(1n,16n),direction=q(-1n);
    const curvature=q(8n),alphaCap=q(1n,8n);
    const gradientError=value("gradient_error",abs(sub(estimatedGradient,trueGradient)));
    const directionNorm=abs(direction),directionNorm2=mul(direction,direction);
    const delta=value("delta",sub(mul(estimatedGradient,direction),mul(epsilon,directionNorm)));
    const alphaStar=value("untruncated_alpha_star",div(delta,mul(curvature,directionNorm2)));
    const alpha=value("chosen_alpha",lt(alphaCap,alphaStar)?alphaCap:alphaStar);
    const thetaNew=value("theta_new",mul(alpha,direction));
    const probabilityNew=value("probability_new",add(half,thetaNew));
    const probabilityMin=sub(half,alphaCap),probabilityMax=add(half,alphaCap);
    const minDenominator=add(one,probabilityMin);
    const hessianMaximum=value("hessian_maximum_on_domain",
      div(q(16n),mul(mul(minDenominator,minDenominator),minDenominator)));
    const newFlow=flow2(mul(q(-4n),probabilityNew));
    value("new_true_value",newFlow.y);
    const gain=value("true_gain",sub(newFlow.y,root.y));
    const lower=value("conservative_gain_lower",
      sub(mul(alpha,delta),div(mul(mul(curvature,mul(alpha,alpha)),directionNorm2),two)));
    const slack=value("true_minus_lower",sub(gain,lower));
    const untruncatedClaim=value("untruncated_formula_not_applicable",
      div(mul(delta,delta),mul(mul(two,curvature),directionNorm2)));
    const uncertainDelta=value("overly_uncertain_delta",
      sub(mul(estimatedGradient,direction),mul(four,directionNorm)));
    exact("B01_actual_gradient_error",gradientError,q(1n,18n));
    check("B02_gradient_error_within_bound",le(gradientError,epsilon));
    exact("B03_safe_direction_delta",delta,q(55n,16n));
    exact("B04_untruncated_alpha_star",alphaStar,q(55n,128n));
    check("B05_alpha_star_outside_legal_cap",lt(alphaCap,alphaStar));
    exact("B06_chosen_alpha",alpha,q(1n,8n));
    exact("B07_theta_new",thetaNew,q(-1n,8n));
    check("B08_probability_interval",
      eq(probabilityNew,q(3n,8n))&&eq(probabilityMin,q(3n,8n))
      &&eq(probabilityMax,q(5n,8n))&&le(probabilityMin,probabilityNew)&&le(probabilityNew,probabilityMax));
    exact("B09_uniform_hessian_maximum",hessianMaximum,q(8192n,1331n));
    check("B10_uniform_hessian_upper",le(hessianMaximum,curvature));
    exact("B11_new_true_value",newFlow.y,q(-24n,11n));
    exact("B12_true_gain",gain,q(16n,33n));
    exact("B13_conservative_lower",lower,q(47n,128n));
    check("B14_lower_strictly_positive",lt(zero,lower));
    check("B15_true_exceeds_lower",eq(slack,q(497n,4224n))&&lt(zero,slack));
    check("B16_untruncated_claim_not_for_capped_step",
      eq(untruncatedClaim,q(3025n,4096n))&&lt(gain,untruncatedClaim));
    check("B17_uncertain_gradient_has_no_positive_guarantee",
      eq(uncertainDelta,q(-1n,2n))&&le(uncertainDelta,zero));
    check("B18_exact_flow_count",work.flow_attempts===4&&work.flow_returns===4);
    bRecord.status="complete";
    phase="final";
    need(out.fixtures.length===2,"fixture_count");
    need(work.assertions===40&&out.checks.length===40,"assertion_count");
    need(out.fixtures.every(x=>x.status==="complete"),"fixture_completion");
    out.complete=true;
  } catch (e) {
    out.first_error={phase,name:String(e&&e.name||"Error"),message:String(e&&e.message||e)};
  }
  out.passed_assertions=out.checks.filter(x=>x.passed).length;
  out.work={...work};
  return out;
}
return Object.freeze({runF2PluginBiasSafeStepV1});
