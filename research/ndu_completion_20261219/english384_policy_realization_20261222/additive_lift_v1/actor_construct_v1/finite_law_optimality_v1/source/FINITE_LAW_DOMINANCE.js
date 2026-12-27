"use strict";
function summarizeFiniteLawDominance(result,createAuditArithmetic) {
  const A=createAuditArithmetic(),rows=result.choice_intervals;
  A.need(result.complete&&result.first_error===null&&rows.length===240,"accepted complete verification");
  const live=new Set(Object.keys(result.baseline_nodes));
  let minimum=null,activeMinimum=null,active=0;
  const selected={},activeSelected={};
  for(const row of rows){
    const d=A.read(row.strict_dominance_margin);
    A.need(A.cmp(d,A.zero)>0&&row.strict,"every selected action strictly dominates");
    if(minimum===null||A.cmp(d,A.read(minimum.strict_dominance_margin))<0)minimum=row;
    selected[row.selected]=(selected[row.selected]||0)+1;
    if(live.has(row.gid)){
      active++;activeSelected[row.selected]=(activeSelected[row.selected]||0)+1;
      if(activeMinimum===null||A.cmp(d,A.read(activeMinimum.strict_dominance_margin))<0)activeMinimum=row;
    }
  }
  A.need(active===result.baseline.counts.choice,"active choice coverage");
  A.need(result.baseline.teacher_node_interval_differences.length===0,"active intervals all identical");
  A.need(result.conclusion.precommitted_fixed_program_comparisons.every(x=>x.strict),"fixed programs strictly below baseline");
  return {
    schema:"hepta.FIT64.finite-law-dominance-summary.v1",complete:true,
    all_choices:rows.length,active_choices:active,all_selected_slots:selected,
    active_selected_slots:activeSelected,minimum_strict_margin:minimum,
    minimum_active_strict_margin:activeMinimum,
    numerical_value_enclosure_width:result.conclusion.optimality_gap_upper,
    exact_finite_law_policy_optimality:{
      proved_by:"Strict action interval dominance and backward induction on the original finite forest.",
      true_incumbent_value_equals_nodewise_optimal_value:true,
      true_policy_regret:["0","1"],
      true_value_itself_is_not_evaluated_exactly:true,
      nonnegative_risk_budgets_include_incumbent:true
    },
    work:A.snapshot()
  };
}
return {summarizeFiniteLawDominance};
