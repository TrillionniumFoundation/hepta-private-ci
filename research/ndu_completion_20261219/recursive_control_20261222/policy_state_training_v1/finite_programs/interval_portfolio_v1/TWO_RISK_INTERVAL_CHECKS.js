"use strict";

/** Declared analytic intervals; this fixture does not estimate statistical coverage. */
function runTwoRiskIntervalChecks(createInterval, createExact) {
  const solver = createInterval(createExact), checks = [], cases = {};
  function eq(name, actual, expected) {
    const pass = JSON.stringify(actual) === JSON.stringify(expected);
    checks.push({ name, pass, actual, expected });
    if (!pass) throw Error("check_failed:" + name);
  }
  function rejects(name, fn, expected) {
    let message = null;
    try { fn(); } catch (e) { message = String(e.message); }
    eq(name, message, expected);
  }
  const bounds = (lower, upper = lower) => ({ lower, upper });
  const canonical = {
    normalizedMomentFloor: "1/2", budgets: ["1/10","1/10"],
    programs: [
      { id: "a", moment: bounds("27/50","14/25"), risks: [bounds("39/100","41/100"),bounds(0)] },
      { id: "b", moment: bounds("27/50","14/25"), risks: [bounds(0),bounds("39/100","41/100")] },
      { id: "safe", moment: bounds("99/100",1), risks: [bounds(0),bounds(0)] }
    ]
  };
  cases.interval = solver.solve(canonical);
  eq("interval_feasible_status", cases.interval.status, "robust_feasible");
  eq("coverage_is_an_explicit_condition", cases.interval.conditionalOnSimultaneousCoverage, true);
  eq("conservative_weights", cases.interval.candidate, [
    {id:"a",weight:"10/41"},{id:"b",weight:"10/41"},{id:"safe",weight:"21/41"}]);
  eq("lower_moment", cases.interval.lowerMoment, "987/1300");
  eq("upper_moment", cases.interval.upperMoment, "161/205");
  eq("exact_ce_log_ratio", cases.interval.ceRegret.exactLogRatio, "5980/5781");
  eq("conservative_upper_risks", cases.interval.riskUpperBounds, ["1/10","1/10"]);
  eq("optimistic_prices", cases.interval.optimistic.dual.lambda, ["15/13","15/13"]);
  eq("conservative_prices", cases.interval.conservative.dual.lambda, ["44/41","44/41"]);

  const exactInput = { programs: [
    {id:"a",moment:"11/20",risks:["2/5",0]},
    {id:"b",moment:"11/20",risks:[0,"2/5"]},
    {id:"safe",moment:1,risks:[0,0]}
  ], budgets: ["1/10","1/10"] };
  const truth = createExact();
  cases.trueOptimum = truth.solve(exactInput);
  eq("true_optimum", cases.trueOptimum.moment, "31/40");
  function multiply(left, right) {
    const [an,ad="1"] = left.split("/"), [bn,bd="1"] = right.split("/");
    let n = BigInt(an)*BigInt(bn), d = BigInt(ad)*BigInt(bd), a=n<0n?-n:n, b=d;
    while(b!==0n){const r=a%b;a=b;b=r;}n/=a;d/=a;
    return d===1n?String(n):String(n)+"/"+String(d);
  }
  const aWeight = cases.interval.candidate.find(x=>x.id==="a").weight;
  const optimisticA = cases.interval.optimistic.support.find(x=>x.id==="a").weight;
  eq("conservative_true_risk", multiply(aWeight,"2/5"), "4/41");
  eq("optimistic_choice_exceeds_true_budget", multiply(optimisticA,"2/5"), "4/39");
  const pointInput = { normalizedMomentFloor:"1/2", budgets:exactInput.budgets,
    programs:exactInput.programs.map(p=>({id:p.id,moment:bounds(p.moment),risks:p.risks.map(r=>bounds(r))})) };
  cases.point = solver.solve(pointInput);
  eq("zero_width_status", cases.point.status, "robust_feasible");
  eq("zero_width_value", [cases.point.lowerMoment,cases.point.upperMoment], ["31/40","31/40"]);
  eq("zero_width_ratio", cases.point.ceRegret.exactLogRatio, "1");
  eq("zero_width_weights", cases.point.candidate, cases.trueOptimum.support);

  const oneProgram = { normalizedMomentFloor:"1/2", budgets:[0,0],
    programs:[{id:"one",moment:bounds("1/2"),risks:[bounds(0,"1/10"),bounds(0)]}] };
  cases.noCandidate = solver.solve(oneProgram);
  eq("upper_infeasibility_is_not_true_infeasibility", cases.noCandidate.status, "no_robust_candidate");
  eq("no_robust_candidate_returns_no_weights", cases.noCandidate.candidate, null);
  eq("no_robust_candidate_keeps_lower_bound", cases.noCandidate.lowerMoment, "1/2");
  eq("optimistic_problem_still_feasible", cases.noCandidate.optimistic.status, "optimal");
  const impossible = { normalizedMomentFloor:"1/2", budgets:["1/10",0],
    programs:[{id:"one",moment:bounds("1/2"),risks:[bounds("1/5","2/5"),bounds(0)]}] };
  cases.infeasible = solver.solve(impossible);
  eq("lower_infeasible_conditional_status", cases.infeasible.status, "infeasible_under_interval_coverage");
  eq("lower_infeasible_returns_no_candidate", cases.infeasible.candidate, null);
  eq("lower_infeasible_does_not_need_upper_solve", cases.infeasible.conservative, null);

  const clipped = { normalizedMomentFloor:"1/2", budgets:[0,0],
    programs:[{id:"one",moment:bounds(0,"3/4"),risks:[bounds(0),bounds(0)]}] };
  cases.clipped = solver.solve(clipped);
  eq("analytic_moment_floor_clips_lower", cases.clipped.lowerMoment, "1/2");
  eq("floor_clipping_keeps_upper", cases.clipped.upperMoment, "3/4");
  eq("floor_clipping_gap_ratio", cases.clipped.ceRegret.exactLogRatio, "3/2");
  const beforeRejections = solver.work;
  rejects("zero_floor_rejected",()=>solver.solve({...clipped,normalizedMomentFloor:0}),"normalized_moment_floor_range");
  rejects("noninteger_number_rejected",()=>solver.solve({...clipped,normalizedMomentFloor:0.5}),"integer_or_fraction_required");
  rejects("negative_budget_not_clamped",()=>solver.solve({...clipped,budgets:[-1,0]}),"risk_budget_range");
  rejects("empty_interval_rejected",()=>solver.solve({...clipped,programs:[
    {id:"one",moment:bounds("1/4"),risks:[bounds(0),bounds(0)]}]}),"moment_interval_empty");
  rejects("inverted_risk_interval_rejected",()=>solver.solve({...clipped,programs:[
    {id:"one",moment:bounds("1/2"),risks:[bounds("1/2","1/4"),bounds(0)]}]}),"risk_interval_range");
  rejects("risk_above_one_rejected",()=>solver.solve({...clipped,programs:[
    {id:"one",moment:bounds("1/2"),risks:[bounds(0,2),bounds(0)]}]}),"risk_interval_range");
  rejects("duplicate_program_rejected",()=>solver.solve({...clipped,programs:[...clipped.programs,...clipped.programs]}),"duplicate_program_id");
  eq("rejected_inputs_start_no_lp", [solver.work.lowerSolves,solver.work.upperSolves],
    [beforeRejections.lowerSolves,beforeRejections.upperSolves]);
  eq("actual_lp_call_counts", [solver.work.lowerSolves,solver.work.upperSolves], [5,4]);
  eq("work_snapshots_frozen", Object.isFrozen(solver.work)&&Object.isFrozen(solver.work.exactSolver), true);
  const snapshot=solver.work, savedCount=snapshot.rationalConstructions;
  eq("cannot_reset_wrapper_work_cap", Reflect.set(snapshot,"rationalConstructions",0), false);
  eq("private_work_count_unchanged", solver.work.rationalConstructions, savedCount);
  let errorDriverCalls=0;
  const fault=createInterval(()=>({solve(){errorDriverCalls++;throw Error("arithmetic_budget");},work:Object.freeze({})}));
  cases.lowerInterrupted=fault.solve(clipped);
  eq("lower_exhaustion_is_incomplete",cases.lowerInterrupted.status,"incomplete");
  eq("lower_exhaustion_stage",cases.lowerInterrupted.stage,"optimistic");
  eq("lower_exhaustion_reason",cases.lowerInterrupted.reason,"arithmetic_budget");
  eq("lower_exhaustion_retains_prior_floor",cases.lowerInterrupted.lowerMoment,"1/2");
  eq("lower_exhaustion_has_no_candidate_or_completed_lp",
    [cases.lowerInterrupted.candidate,cases.lowerInterrupted.optimistic,cases.lowerInterrupted.conservative],
    [null,null,null]);
  eq("lower_fault_test_double_called_once",errorDriverCalls,1);
  const partialExact=createExact();let partialDriverCalls=0;
  const partial=createInterval(()=>({solve(input){
    partialDriverCalls++;if(partialDriverCalls===2)throw Error("arithmetic_budget");
    return partialExact.solve(input);
  },get work(){return partialExact.work;}}));
  cases.upperInterrupted=partial.solve(canonical);
  eq("upper_exhaustion_is_incomplete",cases.upperInterrupted.status,"incomplete");
  eq("upper_exhaustion_stage",cases.upperInterrupted.stage,"conservative");
  eq("upper_exhaustion_reason",cases.upperInterrupted.reason,"arithmetic_budget");
  eq("upper_exhaustion_preserves_completed_lower",cases.upperInterrupted.lowerMoment,"987/1300");
  eq("upper_exhaustion_preserves_optimistic_lp",cases.upperInterrupted.optimistic,cases.interval.optimistic);
  eq("upper_exhaustion_qualifies_no_candidate",cases.upperInterrupted.candidate,null);
  eq("upper_exhaustion_keeps_unfinished_upper_null",cases.upperInterrupted.conservative,null);
  eq("upper_fault_driver_exactly_two_calls",partialDriverCalls,2);
  return {schema:"hepta.ndu.two-risk-interval-portfolio-checks.v1",
    scope:"Declared finite interval inputs and exact LPs; no confidence coverage experiment, sampler, model or dispatch.",
    checksPassed:checks.filter(x=>x.pass).length,checksTotal:checks.length,
    intervalWork:solver.work,truthWork:truth.work,partialExactWork:partialExact.work,exactLpSolves:11,
    testDoubleDriverCalls:errorDriverCalls+partialDriverCalls,injectedFailureCalls:2,
    oldFixtureInvocations:0,randomDraws:0,modelForwards:0,trainingUpdates:0,remoteCalls:0,cases,checks};
}
