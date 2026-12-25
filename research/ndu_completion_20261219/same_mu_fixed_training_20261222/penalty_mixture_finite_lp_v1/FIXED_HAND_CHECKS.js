"use strict";
// Fixed rational proof examples; no model, exp/log, LP, IO or H.
// run_penalty_hand_checks() is the sole callable entry; no implicit execution.
function run_penalty_hand_checks() {
  const work={rational_ops:0,comparisons:0,gcd_steps:0,max_integer_bits:0};
  const rows=[];
  function integer(n) {
    const a=n<0n?-n:n,bits=a===0n?0:a.toString(2).length;
    work.max_integer_bits=Math.max(work.max_integer_bits,bits);
    if(bits>512)throw Error("fixed_integer_cap");
    return n;
  }
  function q(n,d=1n) {
    n=integer(BigInt(n));d=integer(BigInt(d));
    if(d===0n)throw Error("zero_denominator");
    if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n,b=d;
    while(b!==0n){const r=a%b;a=b;b=r;if(++work.gcd_steps>10000)throw Error("gcd_cap");}
    return {n:n/a,d:d/a};
  }
  function op(kind,a,b) {
    if(++work.rational_ops>2000)throw Error("rational_cap");
    if(kind==="add")return q(integer(integer(a.n*b.d)+integer(b.n*a.d)),integer(a.d*b.d));
    if(kind==="sub")return q(integer(integer(a.n*b.d)-integer(b.n*a.d)),integer(a.d*b.d));
    if(kind==="mul")return q(integer(a.n*b.n),integer(a.d*b.d));
    if(kind==="div")return q(integer(a.n*b.d),integer(a.d*b.n));
    throw Error("operation");
  }
  const add=(a,b)=>op("add",a,b),sub=(a,b)=>op("sub",a,b);
  const mul=(a,b)=>op("mul",a,b),div=(a,b)=>op("div",a,b);
  function cmp(a,b) {
    if(++work.comparisons>500)throw Error("comparison_cap");
    const d=integer(integer(a.n*b.d)-integer(b.n*a.d));return d<0n?-1:d>0n?1:0;
  }
  const eq=(a,b)=>{if(cmp(a,b)!==0)throw Error("wrong_expected_rational");};
  const lt=(a,b)=>{if(cmp(a,b)>=0)throw Error("expected_strict_less");};
  const zero=q(0),one=q(1),eps=q(1,512);
  const sum=a=>a.reduce(add,zero),mean=a=>div(sum(a),q(a.length));
  const maximum=a=>a.reduce((x,y)=>cmp(x,y)>=0?x:y);
  const support=a=>add(mul(sub(one,eps),mean(a)),mul(eps,maximum(a)));
  const violation=a=>maximum([zero,...a]);
  const save=(name,values)=>rows.push({name,values,status:"hand_identity_passed"});
  const g=[q(-1),q(3,2),q(1,4)],gamma=q(2);
  const cap=mul(gamma,violation(g));eq(cap,q(3));
  eq(mul(gamma,g[1]),cap);eq(sub(cap,zero),q(3));
  save("C01_exact_cap_and_zero_iterate_gap",{sup_increment:cap,zero_iterate_gap:cap});
  const neg=mul(gamma,violation([q(-2),q(-1)]));eq(neg,zero);
  eq(mul(zero,violation(g)),zero);
  save("C02_nonpositive_rows_and_zero_cap",{nonpositive:neg,zero_cap:zero});
  const at1=G=>add(q(-1),G);
  eq(at1(q(1,2)),q(-1,2));eq(at1(one),zero);eq(at1(q(2)),one);
  save("C03_equal_threshold_has_infeasible_tie",{below:at1(q(1,2)),equal:at1(one),above:at1(q(2))});
  const theta=q(1,8),v2=mul(theta,theta),p4=add(sub(zero,theta),mul(q(4),v2));
  eq(v2,q(1,64));eq(p4,q(-1,16));lt(p4,zero);
  save("C04_no_finite_threshold_one_fixed_witness",{Gamma:q(4),theta,violation:v2,penalty:p4});
  const v=q(1,4),P=add(sub(zero,v),mul(q(2),v));
  eq(P,v);eq(div(P,sub(q(2),one)),v);
  save("C05_penalty_error_bound_equality",{excess:P,violation_bound:v});
  const mb=[one,q(1,2)],mn=[q(7,8),q(5,8)];
  const absolute=sub(support(mn),support(mb)),relative=support(mn.map((x,i)=>sub(x,mb[i])));
  eq(absolute,q(-1,4096));eq(relative,q(1,4096));
  save("C06_same_mu_is_not_difference_of_worst",{absolute_worst_change:absolute,same_mu_support:relative});
  const d=[one,q(-1)],alpha=q(1,16),scaled=support(d.map(x=>mul(alpha,x)));
  eq(scaled,q(1,8192));eq(scaled,mul(alpha,support(d)));
  save("C07_positive_constant_mixture_still_violates",{support:scaled});
  const contextual=support([zero,q(-1)]);eq(contextual,q(-511,1024));
  save("C08_observed_context_weights_are_different",{support:contextual});
  const opposite=[q(-1),one],combined=d.map((x,i)=>div(add(x,opposite[i]),q(2)));
  eq(support(d),eps);eq(support(opposite),eps);eq(support(combined),zero);
  const mixtureObjective=mean([q(9,10),q(9,10)]);lt(mixtureObjective,one);
  save("C09_two_bad_columns_can_repair",{hard_support:support(combined),objective:mixtureObjective});
  const cert=[add(one,mul(q(1,2),zero)),add(q(1,2),mul(q(1,2),one))];
  eq(cert[0],one);eq(cert[1],one);
  save("C10_dual_certificate_no_uniform_improvement",{column_lower_bounds:cert,baseline:one});
  const populationDelta=sub(mean([one,one,q(7,10)]),one),constraintDelta=support([zero,zero]);
  eq(populationDelta,q(-1,10));eq(constraintDelta,zero);
  save("C11_P_improvement_is_not_strict_C_improvement",{populationDelta,constraintDelta});
  const overhead=sub(q(1,10),q(1,20));eq(overhead,q(1,20));lt(zero,overhead);
  save("C12_dispatch_cost_breaks_old_homogeneity",{actual_cost_delta:overhead});
  const oldSquare=mean([mul(q(-1),q(-1)),mul(one,one)]),mid=mean([q(-1),one]);
  eq(oldSquare,one);eq(mul(mid,mid),zero);
  save("C13_parameter_average_is_not_law_average",{law_value:oldSquare,parameter_value:mul(mid,mid)});
  const meanCost=mean([q(10000),q(26000)]);eq(meanCost,q(18000));lt(meanCost,q(26000));
  save("C14_expected_budget_is_not_path_budget",{meanCost,maxCost:q(26000)});
  const continuous=[q(0),q(2,3),q(1,3)];
  eq(sub(continuous[1],mul(q(2),continuous[2])),zero);
  const integerGrid=[[2,0,0],[1,1,0],[1,0,1],[0,2,0],[0,1,1],[0,0,2]];
  const feasible=integerGrid.filter(w=>w[1]===2*w[2]);
  if(feasible.length!==1||feasible[0][0]!==2)throw Error("grid_counterexample");
  save("C15_positive_continuous_mixture_without_grid_point",{continuous,grid_denominator:2,only_feasible_counts:feasible});
  const optimistic=q(9,10),conservative=one,gap=sub(conservative,optimistic);
  eq(gap,q(1,10));
  save("C16_interval_optimistic_gap_is_unresolved",{GL:q(-1),GU:one,optimistic,conservative,gap});
  if(rows.length!==16)throw Error("fixed_case_count");
  const result={schema:"ndu.same-mu.penalty-policy.fixed-hand-checks.v1",
    scope:"Sixteen fixed rational identities and matrix counterexamples; not model or LP execution",
    completed:16,results:rows,work,
    new_model:0,new_AD:0,new_exp:0,new_log:0,new_LP:0,new_H:0,
    costs_design_only:{full_forward_MAC:1078*646432,leaf_exp_upper:1078*320,
      five_added_four_metric_folds:5*1078*2558},
    limits:{integer_bits:512,rational_ops:2000,comparisons:500,gcd_steps:10000}};
  return JSON.parse(JSON.stringify(result,(_,v)=>typeof v==="bigint"?v.toString():v));
}
