"use strict";
function runFiniteLawAudit(input,modules,H) {
  const A=modules.createAuditArithmetic(),G=modules.createFiniteGraphAudit(A,H);
  const result={schema:"hepta.FIT64.finite-law-independent-Bellman-audit.v1",
    complete:false,first_error:null,no_H_execution:true,no_parameter_updates:true,
    no_encoder_or_Reader_execution:true,scope:"Frozen FIT64 nominal law, original graph, tasks, costs and clock."};
  try {
    const {graph:g,teacher:t,policy:p,selected:s,zero:z,lifecycle:l,ndu:b,actualResult:r,provenance}=input;
    result.structure=G.structure(g,p);
    const scalar=G.bellman(g,t,p),episodes={};
    result.scalar_nodes=Object.fromEntries(Object.entries(scalar.values).map(([id,v])=>[id,G.packed(v)]));
    result.choice_intervals=scalar.choices;
    for(const program of Object.keys(g.roots)){
      const pref=t.prefix_nodes[program];
      G.same(pref.P0_held,[0,0],"common prefix P0");
      A.need(pref.duration_units===2&&pref.postprefix_deadline===9&&pref.episode_deadline===11&&
        pref.no_controller_during_common_prefix&&pref.prefix_fees_already_in_terminal_G_not_charged_twice,"prefix scope");
      episodes[program]=G.prefixes(g,program,scalar.values,pref,t.postprefix[program],t.episode[program]);
    }
    result.scalar_episodes=Object.fromEntries(Object.entries(episodes).map(([k,v])=>[k,{
      postprefix:G.packed(v.postprefix),episode:G.packed(v.episode),
      prefix_L:v.prefix_L.map(x=>({visible:x.visible,mass:x.mass,result:G.packed(x.result)})),
      prefix_R:v.prefix_R.map(x=>({visible:x.visible,mass:x.mass,children:x.children,result:G.packed(x.result)}))}]));
    result.zero_continuations=modules.auditZeroContinuations(A,G,g,z);
    const baseline=modules.auditActualBaseline(A,G,H,g,t,p,s,l,b,r,provenance);
    result.baseline_nodes=Object.fromEntries(Object.entries(baseline.values).map(([id,v])=>[id,G.packed(v)]));
    result.baseline={actual_H:baseline.actual_H,counts:baseline.counts,service_by_kind:baseline.serviceByKind,
      selected_slots:baseline.chosenSlots,terminal_errors:baseline.terminalRisks,
      world_costs:baseline.worldCosts,teacher_node_interval_differences:baseline.teacherValueDifferences,
      postprefix:G.packed(baseline.prefix.postprefix),episode:G.packed(baseline.prefix.episode)};
    const oracle=episodes.queried.episode.value,incumbent=baseline.prefix.episode.value;
    const gap=A.sub(oracle[1],incumbent[0]);
    A.need(A.cmp(gap,A.zero)>=0,"nonnegative admissible gap");
    const relevant=new Set(Object.keys(l.nodes));
    const unresolved=scalar.choices.filter(x=>!x.strict);
    const reachedUnresolved=unresolved.filter(x=>relevant.has(x.gid));
    const programs=Object.entries(episodes).filter(([k])=>k!=="queried").map(([k,v])=>{
      const margin=A.sub(incumbent[0],v.episode.value[1]);
      return {program:k,incumbent_lower_minus_program_upper:A.pack(margin),strict:A.cmp(margin,A.zero)>0};
    });
    result.conclusion={
      scalar_oracle_value:A.packInterval(oracle),actual_incumbent_value:A.packInterval(incumbent),
      intervals_identical:A.equal(oracle[0],incumbent[0])&&A.equal(oracle[1],incumbent[1]),
      optimality_gap_upper:A.pack(gap),positive_enclosure_gap:A.cmp(gap,A.zero)>0,
      risk_constraint_incumbent:[["0","1"],["0","1"]],
      unresolved_choices:unresolved,reached_unresolved_choices:reachedUnresolved,
      precommitted_fixed_program_comparisons:programs,
      exact_optimality_not_inferred_from_interval_equality:true,
      new_strict_NDU_gain_proved:false,
      arbitrary_generation_task_optimality_claimed:false,
      free_I0_program_switching_included:false
    };
    result.complete=true;
  } catch(e) {
    result.first_error={name:e.name,message:String(e.message)};
  } finally {
    result.work=A.snapshot();result.limits=A.limits;
  }
  return result;
}
return {runFiniteLawAudit};
