function verifyShadow(packet) {
 const members=new Map(packet.members.map(m=>[m.name,m.content]));
 const result=JSON.parse(members.get("SHADOW_RESULT.actual.json"));
 const original=JSON.parse(members.get("RESULT.original.json"));
 const freeze=JSON.parse(members.get("SHADOW_FREEZE.json"));
 const owner=JSON.parse(members.get("shadow_owner_v1/OWNER_RECEIPT.json"));
 let checks=0;const check=(value,label)=>{checks++;if(!value)throw Error(label);};
 const rat=x=>{check(Array.isArray(x)&&x.length===2&&/^-?\d+$/.test(x[0])&&/^\d+$/.test(x[1]),"rational shape");const p=[BigInt(x[0]),BigInt(x[1])];check(p[1]>0n,"positive denominator");return p;};
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const diff=(a,b)=>[a[0]*b[1]-b[0]*a[1],a[1]*b[1]];
 check(result.passed&&result.primary_error===null&&result.integrity_errors.length===0&&result.final_write_error===null,"clean saved audit");
 check(owner.returncode===0&&owner.new_model_or_root===false,"owner completed");
 check(JSON.stringify(result.before)===JSON.stringify(result.after),"unchanged audit inputs");
 for(const pin of freeze.inputs)check(JSON.stringify(result.before[pin.name])===JSON.stringify({bytes:pin.bytes,sha256:pin.sha256}),"frozen input "+pin.name);
 const baseline=Object.fromEntries(Object.entries(result.audit.baseline_mean_MSE).map(([k,v])=>[k,rat(v)]));
 const updates=new Map();for(const arm of original.arms)for(const u of arm.updates)updates.set(arm.arm+".update."+u.step,u);
 check(updates.size===24,"24 original basepoints");
 const counts={trials:0,selected:0,relative_pass:0,baseline_pass:0,three_gate_pass:0,invalid_basepoints:0,unexecuted:0};
 const groups=new Map();
 for(const row of result.audit.all_observed_trials){
  counts.trials++;const u=updates.get(row.label);check(!!u,"original label");
  const t=u.trials[row.trial];check(!!t&&t.trial===row.trial&&t.generation===row.candidate_generation&&u.generation===row.old_generation,"candidate identity");
  const global=t.observed_F_gain>=t.required_F_gain;
  check(global===t.accepted&&global===row.recorded_global_machine_F_gate,"saved global gate");
  let rel=true,base=true,inc=true;
  for(const kind of ["image","speech"]){
   const old=rat(row.old_loss_means[kind]),next=rat(row.candidate_loss_means[kind]),delta=rat(row.loss_change[kind]);
   check(eq(delta,diff(next,old)),"exact loss difference");
   check(row.relative_nonregression_gate[kind]===le(next,old),"relative sign");
   check(row.baseline_gate[kind]===le(next,baseline[kind]),"absolute sign");
   check(row.incumbent_baseline_feasible[kind]===le(old,baseline[kind]),"incumbent sign");
   rel=rel&&le(next,old);base=base&&le(next,baseline[kind]);inc=inc&&le(old,baseline[kind]);
  }
  check(row.quality_full_policy_domain_valid===inc&&row.three_pointwise_predicates_pass===(global&&rel&&base),"joined predicates");
  check(row.no_counterfactual_new_trajectory_claim===true,"scope");
  counts.selected+=Number(global);counts.relative_pass+=Number(rel);counts.baseline_pass+=Number(base);counts.three_gate_pass+=Number(global&&rel&&base);
  if(!groups.has(row.label))groups.set(row.label,[]);groups.get(row.label).push(row);
 }
 check(counts.trials===72&&counts.selected===24,"executed menu counts");
 for(const [label,rows] of groups){
  const step=result.audit.per_step[label],u=updates.get(label);
  check(rows.length===u.trials.length&&step.observed_trials===rows.length,"prefix length");
  check(rows.every((r,i)=>r.trial===i),"ordered prefix");
  check(rows.at(-1).recorded_global_machine_F_gate&&rows.filter(r=>r.recorded_global_machine_F_gate).length===1,"first accept last");
  check(step.original_selected===rows.at(-1).trial,"same selected");
  const suffix=Array.from({length:6-rows.length},(_,i)=>rows.length+i);
  check(JSON.stringify(step.never_executed_later_trials)===JSON.stringify(suffix),"unexecuted suffix retained");
  check(step.incumbent_domain_valid===false,"incumbent infeasible");
  counts.invalid_basepoints++;counts.unexecuted+=suffix.length;
 }
 check(counts.relative_pass===12&&counts.baseline_pass===0&&counts.three_gate_pass===0&&counts.invalid_basepoints===24&&counts.unexecuted===72,"reported gate totals");
 check(Object.values(result.audit.new_work).every(n=>n===0),"no scientific replay");
 return {schema:"hepta.saved-old-quality-shadow.root-relations.v1",passed:true,checks,counts,
 scope:"Independent exact BigInt rational sign/difference checks on the saved shadow report joined to the original RESULT and frozen input identities. The original 5513 EVENT rows were read by the primary saved audit; this second check does not reread those source rows.",
 new_models:0,new_training:0,new_roots:0,new_sqrt:0,new_provider_calls:0};
}
