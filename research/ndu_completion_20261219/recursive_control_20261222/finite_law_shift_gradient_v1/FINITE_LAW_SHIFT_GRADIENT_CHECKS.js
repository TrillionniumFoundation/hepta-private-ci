"use strict";
/* Fixed rational fixture candidate. Loading returns the entry; it does not run it. */
function runLawShiftNduGradientFixtureV1() {
  const limits = {bits:128, arithmetic:2048, gcd_steps:16384, guards:32768, assertions:128};
  const work = {guards:0, arithmetic:0, gcd_steps:0, assertions:0, max_bits:0,
                flow_calls:0, parameter_points:0, trajectory_terms:0};
  const checks = [], values = {}, points = [];
  let first_error = null;
  function need(ok, name) {
    work.guards++;
    if (work.guards > limits.guards) throw new Error("guard_budget");
    if (!ok) throw new Error(name);
  }
  function bit(n) {
    need(typeof n === "bigint", "bigint_type");
    const s = n.toString(2), b = n === 0n ? 0 : s.length - (s[0] === "-" ? 1 : 0);
    work.max_bits = Math.max(work.max_bits, b);
    need(b <= limits.bits, "integer_bit_budget");
    return b;
  }
  function charge() {
    work.arithmetic++;
    need(work.arithmetic <= limits.arithmetic, "arithmetic_budget");
  }
  function neg(a) { bit(a); charge(); const v = -a; bit(v); return v; }
  function addI(a,b) {
    need(Math.max(bit(a),bit(b)) + 1 <= limits.bits, "add_preflight_bits");
    charge(); const v = a+b; bit(v); return v;
  }
  function mulI(a,b) {
    const ab=bit(a), bb=bit(b);
    need(a===0n || b===0n || ab+bb<=limits.bits, "multiply_preflight_bits");
    charge(); const v=a*b; bit(v); return v;
  }
  function divI(a,b) {
    bit(a); bit(b); need(b!==0n, "integer_zero_divisor");
    charge(); const v=a/b; bit(v); return v;
  }
  function absI(a) { return a<0n ? neg(a) : a; }
  function gcd(a,b) {
    a=absI(a); b=absI(b);
    while (b!==0n) {
      work.gcd_steps++; need(work.gcd_steps<=limits.gcd_steps, "gcd_budget");
      const r=a%b; bit(r); a=b; b=r;
    }
    return a;
  }
  function R(n,d=1n) {
    bit(n); bit(d); need(d!==0n, "rational_zero_denominator");
    if(d<0n){n=neg(n);d=neg(d);}
    const g=gcd(n,d); need(g>0n, "positive_gcd");
    return Object.freeze({n:divI(n,g),d:divI(d,g)});
  }
  function A(a,b) { return R(addI(mulI(a.n,b.d),mulI(b.n,a.d)),mulI(a.d,b.d)); }
  function N(a) { return R(neg(a.n),a.d); }
  function S(a,b) { return A(a,N(b)); }
  function M(a,b) { return R(mulI(a.n,b.n),mulI(a.d,b.d)); }
  function D(a,b) {
    need(b.n!==0n, "rational_zero_divisor");
    return R(mulI(a.n,b.d),mulI(a.d,b.n));
  }
  function EQ(a,b) { return a.n===b.n && a.d===b.d; }
  function LE(a,b) { return mulI(a.n,b.d)<=mulI(b.n,a.d); }
  function ABS(a) { return a.n<0n?N(a):a; }
  function word(a) { return a.n.toString()+"/"+a.d.toString(); }
  function CHECK(name, ok) {
    work.assertions++; need(work.assertions<=limits.assertions,"assertion_budget");
    checks.push({name, passed:!!ok}); need(ok,"assertion:"+name);
  }
  function F(e,y) {
    work.flow_calls++;
    const den=A(R(4n),M(S(R(1n),e),y));
    need(den.n>0n,"flow_positive_denominator");
    return D(M(M(R(4n),e),y),den);
  }
  function FM(e,y) {
    const den=A(R(4n),M(S(R(1n),e),y));
    need(den.n>0n,"derivative_positive_denominator");
    return D(M(R(16n),e),M(den,den));
  }
  function FE(e,y) {
    const den=A(R(4n),M(S(R(1n),e),y));
    need(den.n>0n,"derivative_positive_denominator");
    return D(M(M(R(4n),y),A(y,R(4n))),M(den,den));
  }
  function closed(theta) {
    const t2=M(theta,theta);
    return D(S(S(R(-384n),M(R(336n),theta)),M(R(60n),t2)),
             A(A(R(128n),M(R(64n),theta)),M(R(15n),t2)));
  }
  function point(theta, name) {
    work.parameter_points++;
    const x=theta, p1=A(R(1n,2n),x), p0=S(R(1n,2n),x);
    const cost=A(R(1n,8n),D(x,R(4n)));
    const reward0=A(R(-7n,8n),x), reward1=S(reward0,R(2n));
    const g0=S(reward0,cost), g1=S(reward1,cost);
    const mean=A(M(p0,g0),M(p1,g1)), e=A(R(2n),D(x,R(2n)));
    const inner=F(e,mean), global=F(R(3n,2n),inner), independent=closed(theta);
    points.push({name,theta:word(theta),x:word(x),p0:word(p0),p1:word(p1),
                 cost:word(cost),g0:word(g0),g1:word(g1),mean:word(mean),
                 E:word(e),inner:word(inner),global:word(global),closed:word(independent)});
    CHECK(name+":theta_domain",LE(R(-1n,8n),theta)&&LE(theta,R(1n,8n)));
    CHECK(name+":normalized_positive_law",EQ(A(p0,p1),R(1n))&&p0.n>0n&&p1.n>0n);
    CHECK(name+":risk_budget",LE(p1,R(5n,8n)));
    CHECK(name+":full_fee_bound",LE(R(3n,32n),cost)&&LE(cost,R(5n,32n)));
    CHECK(name+":terminal_box",LE(R(-4n),g0)&&LE(g0,R(0n))&&LE(R(-4n),g1)&&LE(g1,R(0n)));
    CHECK(name+":declared_E_domain",LE(R(31n,16n),e)&&LE(e,R(33n,16n)));
    CHECK(name+":mean_identity",EQ(mean,S(R(-2n),M(R(5n,4n),theta))));
    CHECK(name+":recursive_vs_closed",EQ(global,independent));
    CHECK(name+":value_box",LE(R(-4n),global)&&LE(global,R(0n)));
    return {x,cost,p0,p1,g0,g1,mean,e,inner,global};
  }
  try {
    need(arguments.length===0,"fixed_no_argument_fixture");
    const zero=point(R(0n),"theta0");
    const L=FM(zero.e,zero.mean), H=FE(zero.e,zero.mean);
    const P=FM(R(3n,2n),zero.inner), gamma=M(P,L);
    const encoderDot=R(1n), costDot=R(1n,4n), gDot=S(encoderDot,costDot);
    const p0Dot=R(-1n), p1Dot=R(1n), eDot=R(1n,2n);
    const within=A(M(zero.p0,gDot),M(zero.p1,gDot));
    const law=A(M(p0Dot,zero.g0),M(p1Dot,zero.g1));
    const meanDot=A(within,law);
    const full=M(P,A(M(L,meanDot),M(H,eDot)));
    const wrong=M(P,A(M(L,within),M(H,eDot)));
    const score0=D(p0Dot,zero.p0), score1=D(p1Dot,zero.p1);
    const likelihood=A(M(M(zero.p0,zero.g0),score0),M(M(zero.p1,zero.g1),score1));
    const duration=M(P,M(H,eDot));
    const components={
      decoder:M(gamma,encoderDot), fee:N(M(gamma,costDot)),
      duration, law:M(gamma,law)
    };
    values.gradient={
      encoder_dot:word(encoderDot),cost_dot:word(costDot),terminal_dot:word(gDot),
      p0_dot:word(p0Dot),p1_dot:word(p1Dot),E_dot:word(eDot),
      L_inner:word(L),H_inner:word(H),L_prefix:word(P),Gamma_terminal:word(gamma),
      within_law_mean_dot:word(within),law_mean_dot:word(law),full_mean_dot:word(meanDot),
      score0:word(score0),score1:word(score1),full:word(full),without_score:word(wrong),
      components:Object.fromEntries(Object.entries(components).map(([k,v])=>[k,word(v)]))
    };
    CHECK("theta0_global_value",EQ(zero.global,R(-3n)));
    CHECK("inner_derivative",EQ(L,R(8n,9n)));
    CHECK("flow_E_derivative",EQ(H,R(-4n,9n)));
    CHECK("prefix_derivative",EQ(P,R(27n,32n)));
    CHECK("within_law_term",EQ(within,R(3n,4n)));
    CHECK("nonzero_law_term",EQ(law,R(-2n)));
    CHECK("likelihood_identity",EQ(likelihood,law));
    CHECK("scores_centered",EQ(A(M(zero.p0,score0),M(zero.p1,score1)),R(0n)));
    CHECK("full_mean_derivative",EQ(meanDot,R(-5n,4n)));
    CHECK("full_gradient",EQ(full,R(-9n,8n)));
    CHECK("missing_score_wrong_gradient",EQ(wrong,R(3n,8n)));
    CHECK("direction_flip",full.n<0n&&wrong.n>0n);
    CHECK("all_components_equal_gradient",
      EQ(A(A(components.decoder,components.fee),A(components.duration,components.law)),full));
    let enumeration=R(0n), enumerationWrong=R(0n);
    const trajectory=[];
    for(const row of [
      {branch:0,p:zero.p0,g:zero.g0,score:score0},
      {branch:1,p:zero.p1,g:zero.g1,score:score1}
    ]){
      work.trajectory_terms++;
      const pathWithin=A(M(gamma,gDot),duration);
      const pathScore=M(gamma,M(row.g,row.score)), pathTotal=A(pathWithin,pathScore);
      trajectory.push({branch:row.branch,p:word(row.p),score:word(row.score),
                       without_score:word(pathWithin),score_term:word(pathScore),total:word(pathTotal)});
      enumeration=A(enumeration,M(row.p,pathTotal));
      enumerationWrong=A(enumerationWrong,M(row.p,pathWithin));
    }
    values.trajectory_enumeration={rows:trajectory,gradient:word(enumeration),without_score:word(enumerationWrong)};
    CHECK("complete_trajectory_chain_rule",EQ(enumeration,full));
    CHECK("complete_trajectory_missing_score",EQ(enumerationWrong,wrong));
    const h=R(1n,65536n), twiceH=M(R(2n),h);
    const plus=point(h,"theta_plus"), minus=point(N(h),"theta_minus");
    function affineSlope(x,y){return D(S(x,y),twiceH);}
    CHECK("encoder_initial_derivative",EQ(affineSlope(plus.x,minus.x),encoderDot));
    CHECK("probability_derivative",EQ(affineSlope(plus.p1,minus.p1),p1Dot));
    CHECK("fee_derivative",EQ(affineSlope(plus.cost,minus.cost),costDot));
    CHECK("decoder_minus_fee_derivative0",EQ(affineSlope(plus.g0,minus.g0),gDot));
    CHECK("decoder_minus_fee_derivative1",EQ(affineSlope(plus.g1,minus.g1),gDot));
    CHECK("duration_via_E_derivative",EQ(affineSlope(plus.e,minus.e),eDot));
    const central=D(S(plus.global,minus.global),twiceH), h2=M(h,h);
    const exactCentral=D(S(R(-18432n),M(R(1200n),h2)),
                         A(S(R(16384n),M(R(256n),h2)),M(R(225n),M(h2,h2))));
    const radius=D(h2,R(8n)), error=ABS(S(central,full));
    const lo=S(central,radius), hi=A(central,radius);
    values.finite_difference={
      h:word(h),central:word(central),independent_closed_central:word(exactCentral),
      exact_error:word(error),radius:word(radius),lower:word(lo),upper:word(hi),
      analytic_derivative:word(full),wrong_derivative:word(wrong)
    };
    CHECK("finite_difference_closed_identity",EQ(central,exactCentral));
    CHECK("finite_difference_strict_error_bound",LE(error,radius)&&!EQ(error,radius));
    CHECK("analytic_gradient_in_interval",LE(lo,full)&&LE(full,hi));
    CHECK("whole_interval_negative",hi.n<0n);
    CHECK("wrong_gradient_excluded",wrong.n>0n&&!LE(wrong,hi));
    CHECK("declared_deadline_upper",LE(R(33n,16n),R(3n)));
    CHECK("fixed_point_count",work.parameter_points===3);
    CHECK("fixed_flow_count",work.flow_calls===6);
    CHECK("two_complete_public_trajectories",work.trajectory_terms===2);
  } catch(e) {
    first_error={type:e&&e.name?String(e.name):"Error",message:String(e&&e.message?e.message:e)};
  }
  return {
    schema:"finite-law-shift-ndu-gradient-fixed-v1",
    complete:first_error===null,first_error,fixtures:1,limits,work,checks,points,values,
    scope:{mathematical_fixture:true,model_or_fit_calls:0,scientific_data_reads:0,H_calls:0,
           exponent_or_log_calls:0,root_law_and_assessment_fixed:true,
           full_parameter_law_shift:true,old_scientific_experiments_replayed:0}
  };
}
return {runLawShiftNduGradientFixtureV1};
