function runCohortChecks(A,models,files,spec,out) {
  "use strict";
  const zero=A.integer(0),one=A.integer(1),two=A.integer(2),four=A.integer(4);
  const results=new Map(),laws=new Map();
  function check(label,condition,detail=null) {
    A.pulse();
    if (out.checks.length>=2048) throw Error("check_budget");
    out.checks.push({label,passed:!!condition,detail});
    if (!condition) throw Error("assertion_failed:"+label);
  }
  function same(label,x,y) { check(label,A.cmp(x,y)===0,{actual:A.show(x),expected:A.show(y)}); }
  const read=s=>A.read(s);
  const sameText=(label,x,y)=>same(label,read(x),read(y));
  const eq=(label,x,y)=>check(label,JSON.stringify(x)===JSON.stringify(y));
  function alternativeFlow(e,y) {
    const x=A.neg(y);
    return A.neg(A.div(A.mul(A.mul(four,e),x),A.add(four,A.mul(A.sub(e,one),x))));
  }
  function view(name,history="public-A") {
    const row=results.get(name+":"+history);
    if (!row) throw Error("missing_actual_view:"+name+":"+history);
    return row;
  }
  let conditionalDivisions=0,positive=0,unreachable=0,rejections=0;
  for (const item of spec.inputs) {
    A.pulse();
    out.active={phase:"compile",input:item.name,history:null};
    const text=files[item.filename],law=JSON.parse(text);
    laws.set(item.name,law);
    const retained={name:item.name,source_pin:{bytes:item.bytes,sha256:item.sha256},
      compile_returned:false,compile_error:null,summary:null,views:[]};
    out.case_results.push(retained);
    let compiled=null,error=null;
    try { compiled=models.cohort.compile(text,item); }
    catch (caught) { error=caught; }
    if (error!==null) {
      retained.compile_error={name:error.name||"Error",kind:error.kind||null,code:error.code||error.message,
        prefix:error.prefix||null,message:error.message,stack:String(error.stack||"")};
      if (item.rejection===null) throw error;
      check(item.name+":expected_rejection",error.kind===item.rejection.kind && error.code===item.rejection.code);
      check(item.name+":validated_prefix",error.prefix.validated_atoms===item.rejection.validated_atoms);
      check(item.name+":no_compiled_law",compiled===null);
      check(item.name+":no_views",retained.views.length===0);
      rejections++; continue;
    }
    retained.compile_returned=true;
    check(item.name+":not_expected_rejection",item.rejection===null);
    retained.summary=compiled.summary();
    const snapshot=JSON.stringify(retained.summary);
    try { retained.summary.source_pin.sha256="0".repeat(64); } catch (_) {}
    check(item.name+":summary_immutable",JSON.stringify(compiled.summary())===snapshot &&
      Object.isFrozen(retained.summary) && Object.isFrozen(retained.summary.source_pin));
    check(item.name+":unique_original_evidence",retained.summary.unique_evidence_count===law.atoms.length);
    eq(item.name+":source_ids",retained.summary.evidence_ids,law.atoms.map(atom=>atom.evidence_id));
    check(item.name+":no_physical_sampling_claim",retained.summary.physical_observations_claimed===0);
    for (const query of item.queries) {
      out.active={phase:"cohort_solve",input:item.name,history:query.history};
      const current={history:query.history,cohort:null,history_oracle:null};
      retained.views.push(current);
      current.cohort=compiled.solve(query.history);
      out.active.phase="full_history_oracle";
      current.history_oracle=models.oracle.evaluate(text,item,query.history);
      out.active.phase="independent_comparison";
      const c=current.cohort,o=current.history_oracle;
      results.set(item.name+":"+query.history,c);
      const label=item.name+":"+query.history;
      eq(label+":status",c.status,o.status);
      eq(label+":mass",c.conditional_mass,o.conditional_mass);
      if (query.expected===null) {
        check(label+":unreachable",c.status==="unreachable_history" && o.status==="unreachable_history");
        check(label+":no_conditioned_zero_value",c.conditional_value===null && o.conditional_value===null);
        check(label+":zero_unnormalized_only",c.mass_contribution==="0" && o.mass_contribution==="0");
        check(label+":no_generated_nodes",c.ages.length===0 && o.history_nodes.length===0);
        unreachable++; continue;
      }
      check(label+":complete",c.status==="complete" && o.status==="complete");
      sameText(label+":independent_root",c.conditional_value,o.conditional_value);
      sameText(label+":hand_calculated_root",c.conditional_value,query.expected);
      eq(label+":source_binding",c.source_pin,{bytes:item.bytes,sha256:item.sha256,source_id:law.source_id});
      const actualAtoms=law.atoms.filter(atom=>atom.history_id===query.history);
      check(label+":single_source_sample_count",c.unique_conditional_evidence_count===actualAtoms.length);
      check(label+":reference_count_not_new_sample_count",c.evidence_reuse_is_not_new_sampling===true);
      let referenceCount=0;
      for (const age of c.ages) {
        A.pulse(actualAtoms.length+1);
        const expectedAtoms=actualAtoms.filter(atom=>atom.duration_tick>age.age);
        referenceCount+=expectedAtoms.length;
        const nodes=o.history_nodes.filter(node=>node.kind==="pending" && node.tick===age.age);
        eq(label+":age_mass:"+age.age,age.mass,expectedAtoms.length);
        eq(label+":age_evidence:"+age.age,age.cohort_evidence_refs,expectedAtoms.map(atom=>atom.evidence_id));
        if (expectedAtoms.length===0) {
          check(label+":zero_suffix:"+age.age,age.status==="unreachable" && age.conditional_value===null &&
            age.mass_contribution==="0" && nodes.length===0);
          continue;
        }
        check(label+":one_actual_public_history:"+age.age,nodes.length===1);
        eq(label+":history_evidence:"+age.age,nodes[0].evidence_refs,age.cohort_evidence_refs);
        sameText(label+":history_value:"+age.age,age.conditional_value,nodes[0].conditional_value);
        const completed=expectedAtoms.filter(atom=>atom.duration_tick===age.age+1);
        const survivors=expectedAtoms.filter(atom=>atom.duration_tick>age.age+1);
        eq(label+":done_mass:"+age.age,age.done_mass,completed.length);
        eq(label+":survival_mass:"+age.age,age.survival_mass,survivors.length);
        check(label+":mass_partition:"+age.age,age.done_mass+age.survival_mass===age.mass);
        eq(label+":survival_refs:"+age.age,age.survival_evidence_refs,survivors.map(atom=>atom.evidence_id));
      }
      eq(label+":total_cohort_references",c.cohort_reference_count,referenceCount);
      eq(label+":number_of_done_public_groups",c.done_groups.length,o.done_decisions.length);
      const oracleGroups=new Map(o.done_decisions.map(group=>[JSON.stringify(group.public_fields),group]));
      for (const group of c.done_groups) {
        const fields=JSON.parse(group.public_key),other=oracleGroups.get(group.public_key);
        check(label+":group_exists:"+group.public_key,other!==undefined);
        eq(label+":group_evidence:"+group.public_key,group.evidence_refs,other.evidence_refs);
        eq(label+":group_mass:"+group.public_key,group.mass,other.mass);
        eq(label+":group_action:"+group.public_key,group.selected_action,other.selected_action);
        sameText(label+":group_value:"+group.public_key,group.value,other.value);
        eq(label+":all_actions:"+group.public_key,group.actions,other.actions);
        check(label+":no_hidden_atom_in_control_key:"+group.public_key,
          !Object.hasOwn(fields,"evidence_id") && !Object.hasOwn(fields,"terminal_value"));
        check(label+":full_observable_binding:"+group.public_key,
          fields.history_id===query.history && fields.source_id===law.source_id &&
          fields.tick_E===law.tick_E && typeof fields.paid_cost==="string" &&
          typeof fields.next_state==="string" && Number.isSafeInteger(fields.completion_tick));
      }
      conditionalDivisions+=c.conditional_divisions;
      positive++;
    }
  }
  out.active={phase:"fixed_algebraic_checks"};
  const E=two,half=A.read("1/2"),quarter=A.read("1/4");
  const correlated=read(view("duration_correlated").conditional_value);
  const independent=read(view("duration_product_counterfactual").conditional_value);
  const fast=alternativeFlow(E,A.read("-1"));
  const slow=alternativeFlow(A.integer(8),A.read("-3"));
  const early=A.mul(half,A.add(fast,slow));
  const meanDuration=alternativeFlow(four,A.read("-2"));
  const splitLaw=alternativeFlow(E,A.mul(half,A.add(A.read("-2"),alternativeFlow(four,A.read("-2")))));
  same("duration:fast_endpoint",fast,A.read("-8/5"));
  same("duration:slow_endpoint",slow,A.read("-96/25"));
  same("duration:mean_duration_error",meanDuration,A.read("-16/5"));
  same("duration:early_revelation",early,A.read("-68/25"));
  same("duration:split_law",splitLaw,A.read("-104/33"));
  same("duration:constructor_split_law",independent,splitLaw);
  same("duration:early_gap",A.sub(early,correlated),A.read("196/825"));
  same("duration:correlation_gap",A.sub(correlated,independent),A.read("32/165"));
  check("duration:mean_method_reverses_comparison",
    A.cmp(correlated,A.read("-3"))>0 && A.cmp(meanDuration,A.read("-3"))<0);
  check("duration:early_information_reverses_comparison",
    A.cmp(correlated,A.read("-14/5"))<0 && A.cmp(early,A.read("-14/5"))>0);
  const a=read(view("cost_joint_a").conditional_value),b=read(view("cost_joint_b").conditional_value);
  const costA=laws.get("cost_joint_a"),costB=laws.get("cost_joint_b");
  eq("cost:same_gross_marginal",costA.atoms.map(x=>x.terminal_value).sort(),costB.atoms.map(x=>x.terminal_value).sort());
  eq("cost:same_cost_marginal",costA.atoms.map(x=>x.cost).sort(),costB.atoms.map(x=>x.cost).sort());
  const postA=A.mul(half,A.add(alternativeFlow(E,A.read("-1")),alternativeFlow(E,A.read("-3"))));
  const postB=alternativeFlow(E,A.read("-2"));
  same("cost:public_post_value_a",postA,A.read("-88/35"));
  same("cost:public_post_value_b",postB,A.read("-8/3"));
  same("cost:post_information_gap",A.sub(postA,postB),A.read("16/105"));
  same("cost:root_gap",A.sub(a,b),A.read("32/285"));
  same("cost:root_a_from_explicit_post_segment",a,alternativeFlow(E,postA));
  same("cost:root_b_from_explicit_post_segment",b,alternativeFlow(E,postB));
  const productPost=A.mul(quarter,A.add(A.add(alternativeFlow(E,A.read("-1")),
    A.mul(two,alternativeFlow(E,A.read("-2")))),alternativeFlow(E,A.read("-3"))));
  const productRoot=alternativeFlow(E,productPost);
  same("cost:false_product_post",productPost,A.read("-272/105"));
  same("cost:false_product_root",productRoot,A.read("-544/173"));
  check("cost:fixed_marginals_do_not_identify_value",A.cmp(a,productRoot)>0 && A.cmp(productRoot,b)>0);
  const hidden=view("hidden_atoms");
  check("hidden:one_full_public_group",hidden.done_groups.length===1 && hidden.done_groups[0].mass===2);
  eq("hidden:one_public_action",hidden.done_groups[0].selected_action,"take");
  check("hidden:both_actions_have_same_conditional_mean",
    hidden.done_groups[0].actions.every(row=>row.net_mean==="-2"));
  const forbiddenHiddenOracle=alternativeFlow(four,A.read("-1"));
  same("hidden:forbidden_per_atom_oracle",forbiddenHiddenOracle,A.read("-16/7"));
  same("hidden:forbidden_information_gain",A.sub(forbiddenHiddenOracle,read(hidden.conditional_value)),A.read("32/35"));
  const zeroCase=view("zero_hazard");
  check("zero:two_initial_zero_hazards",zeroCase.ages[0].done_mass===0 && zeroCase.ages[1].done_mass===0);
  check("zero:two_zero_suffixes",zeroCase.ages[3].mass===0 && zeroCase.ages[4].mass===0);
  eq("zero:no_zero_mass_conditional_division",zeroCase.conditional_divisions,4);
  const historyA=view("different_histories","public-A"),historyB=view("different_histories","public-B");
  sameText("history:conditional_survival_a",historyA.ages[1].conditional_value,"-48/13");
  sameText("history:conditional_survival_b",historyB.ages[1].conditional_value,"-16/7");
  check("history:same_age_is_not_sufficient",historyA.ages[1].age===historyB.ages[1].age &&
    historyA.ages[1].conditional_value!==historyB.ages[1].conditional_value);
  check("history:unconditional_mixture_not_either_public_history",
    A.cmp(independent,read(historyA.conditional_value))!==0 &&
    A.cmp(independent,read(historyB.conditional_value))!==0);
  const prefix=view("prefix_cost");
  eq("cost:paid_prefix_retained",JSON.parse(prefix.done_groups[0].public_key).paid_cost,"1");
  sameText("cost:net_after_one_total_charge",prefix.done_groups[0].actions[0].net_mean,"-2");
  const pluginOne=early;
  const pluginTwo=A.add(A.mul(quarter,A.add(fast,slow)),A.mul(half,correlated));
  same("plugin:N1_expectation",pluginOne,A.read("-68/25"));
  same("plugin:N2_expectation",pluginTwo,A.read("-2342/825"));
  same("plugin:N1_bias",A.sub(pluginOne,correlated),A.read("196/825"));
  same("plugin:N2_bias",A.sub(pluginTwo,correlated),A.read("98/825"));
  check("plugin:nonnegative_decreasing_bias",A.cmp(pluginOne,pluginTwo)>=0 && A.cmp(pluginTwo,correlated)>=0);
  out.algebraic_witnesses={correct:A.show(correlated),mean_duration:A.show(meanDuration),
    prematurely_revealed_duration:A.show(early),independent_duration_result:A.show(splitLaw),
    cost_joint_a:A.show(a),cost_joint_b:A.show(b),cost_product:A.show(productRoot),
    forbidden_hidden_atom_policy:A.show(forbiddenHiddenOracle),
    plugin_N1:A.show(pluginOne),plugin_N2:A.show(pluginTwo)};
  const expected=spec.expected,cs=models.cohort.statistics(),os=models.oracle.statistics();
  eq("counts:positive_roots",positive,expected.positive_roots);
  eq("counts:unreachable_histories",unreachable,expected.unreachable_histories);
  eq("counts:expected_rejections",rejections,expected.expected_rejections);
  eq("counts:compile_attempts",cs.compile_attempts,expected.compile_attempts);
  eq("counts:compiled_laws",cs.compiled_laws,expected.compiled_laws);
  eq("counts:solve_attempts",cs.solve_attempts,expected.solve_attempts);
  eq("counts:solve_returns",cs.solve_returns,expected.solve_returns);
  eq("counts:core_flow",cs.flow_calls,expected.core_flow_calls);
  eq("counts:oracle_calls",os.calls,expected.solve_attempts);
  eq("counts:oracle_returns",os.returns,expected.solve_returns);
  eq("counts:oracle_transport",os.transport_calls,expected.oracle_transport_calls);
  eq("counts:conditional_divisions",conditionalDivisions,37);
  out.core_counts=cs; out.oracle_counts=os;
}
return {runCohortChecks};
