"use strict";
function runFrozenGlobalAdjoint(factories,inputs,plan) {
  const state={schema:"hepta.FIT64.true-global-adjoint-result.v1",complete:false,stage:"create_meters",
    first_error:null,no_H_execution:true,no_new_parameter_candidate:true,no_Reader_calls:true,
    no_risk_or_model_improvement_claim:true,objective:"unrounded late-reveal finite Mobius recursion",
    plan,raw_models:{},baseline:{point:null,reverse:null,box:null,differences:[]},
    late:{point:null,reverse:null,box:null},early:{point:null,reverse:null},shared:{point:null,reverse:null},
    checks:{},work:{},failure_prefix:null};
  let A=null,I=null,M=null,E=null,V=null;
  try {
    A=factories.createAuditArithmetic();I=factories.createAdjointIntervals(A);
    M=factories.createFiniteAdjointModelTools(A,I);E=factories.createFiniteAdjointEvaluator(A,I,M);
    V=factories.createAdjointVerification();
    state.stage="compile_fixed_models";const h=A.read(plan.baseline.half_width);
    const raw={
      baseline:M.baseline(inputs.graph,inputs.lifecycle,inputs.ndu),
      late:M.actorTiming(false),early:M.actorTiming(true),shared:M.sharedChild()
    };
    state.raw_models=raw;
    const models=Object.fromEntries(Object.entries(raw).map(([key,value])=>[key,M.compile(value,h)]));
    state.model_counts=Object.fromEntries(Object.entries(models).map(([key,m])=>[key,{
      nodes:m.postorder.length,edges:m.edge_count,dimension:m.dimension,
      services:m.postorder.filter(id=>m.nodes[id].kind==="service").length
    }]));
    A.need(state.model_counts.baseline.services===336,"272 original and 64 prefix services");
    const zero=k=>Array.from({length:k},()=>A.zero);
    state.stage="baseline_primal";
    const base=E.primal(models.baseline,zero(6),true);state.baseline.point=E.packPoint(base);
    state.stage="baseline_reverse";state.baseline.reverse=E.packReverse(E.reverse(models.baseline,base));
    state.stage="baseline_whole_neighborhood_jet";state.baseline.box=E.packBox(E.boxJet(models.baseline));
    for(const axis of plan.baseline.central_difference_axes){
      const row={axis,minus:null,plus:null};state.baseline.differences.push(row);
      state.stage="baseline_central_minus_"+axis;
      const minus=zero(6);minus[axis]=A.neg(h);row.minus=E.packPoint(E.primal(models.baseline,minus,false));
      state.stage="baseline_central_plus_"+axis;
      const plus=zero(6);plus[axis]=h;row.plus=E.packPoint(E.primal(models.baseline,plus,false));
    }
    state.stage="late_actor_primal";
    const late=E.primal(models.late,zero(1),true);state.late.point=E.packPoint(late);
    state.stage="late_actor_reverse";state.late.reverse=E.packReverse(E.reverse(models.late,late));
    state.stage="late_actor_whole_neighborhood_jet";state.late.box=E.packBox(E.boxJet(models.late));
    state.stage="early_actor_primal";
    const early=E.primal(models.early,zero(1),true);state.early.point=E.packPoint(early);
    state.stage="early_actor_reverse";state.early.reverse=E.packReverse(E.reverse(models.early,early));
    state.stage="shared_child_primal";
    const shared=E.primal(models.shared,zero(1),true);state.shared.point=E.packPoint(shared);
    state.stage="shared_child_reverse";state.shared.reverse=E.packReverse(E.reverse(models.shared,shared));
    state.stage="independent_baseline_checks";state.checks.baseline=V.baseline(state.baseline,inputs.ndu,inputs.lifecycle);
    state.stage="independent_actor_checks";state.checks.actor=V.actor(state.late,state.early);
    state.stage="independent_shared_child_checks";state.checks.shared=V.shared(state.shared);
    state.stage="independent_quantizer_boundary";state.checks.quantizer=V.quantizer();
    state.stage="independent_actual_counters";state.checks.counters=V.counters(E.snapshot(),A.snapshot(),I.snapshot());
    state.complete=true;state.stage="completed";
  } catch(error) {
    state.first_error={name:String(error&&error.name||"Error"),message:String(error&&error.message||error),stage:state.stage};
  } finally {
    if(A)state.work.exact=A.snapshot();
    if(I)state.work.intervals=I.snapshot();
    if(E){state.work.evaluator=E.snapshot();state.failure_prefix=E.prefix();}
    if(V)state.work.independent_checker=V.snapshot();
  }
  return state;
}
return {runFrozenGlobalAdjoint};
