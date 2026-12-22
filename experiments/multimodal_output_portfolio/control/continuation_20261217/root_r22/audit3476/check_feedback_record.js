function checkFeedbackSavedBinding(protocol,bindings,execution,result,pinText,sources){
 let checks=0;const need=(c,m)=>{checks++;if(!c)throw Error(m);};
 const oldManifest=new Map(execution.input_manifest.map(x=>[x.path,x]));
 need(protocol.schema==="hcsn.qvi.forward-feedback-editing.protocol.v4"&&execution.all_phases_succeeded===true,"retained record schemas/status");
 need(pinText(sources.protocol).sha256===execution.input_archive.protocol_sha256,"archived protocol identity");
 for(const r of bindings){const old=oldManifest.get(r.path);need(!!old&&old.sha256===r.expected_sha256,"archive manifest reports sealed original "+r.path);}
 const old=oldManifest.get("tools/hcsn/qvi_sensitivity_20261221/training_common.rs"),now=bindings.find(x=>x.path===old.path);
 need(old.size===5014&&now.bytes===4953&&old.sha256!==now.sha256,"actual historical/current source distinction");
 need(pinText(sources.runner).sha256===oldManifest.get("tools/hcsn/feedback_edit_20261221/run_feedback_edit.py").sha256,"same actual runner source");
 need(execution.new_compilation===false&&execution.worker_reused===true&&execution.baseline_reexecuted===false,"reported reused work");
 need(result.execution_completed===true&&result.adaptive_continuation===true,"reported adaptive completion");
 need(result.probes.length===4&&JSON.stringify(result.probes.map(x=>x.factor))===JSON.stringify(protocol.direction.factors),"fixed four factors");
 let acceptable=[];for(let i=0;i<4;i++){const p=result.probes[i];need(p.index===i&&p.coefficients_finite===true,"retained probe identity");
  need(p.patch.forbidden_changes===0&&p.patch.mutable_parameters===32,"retained patch boundary");
  need(p.fit.examples===256&&p.fit.omitted_forward_examples===256&&p.fit.retained_forward_examples===0,"actual reported fit counts");
  const ok=p.fit.mean_ce<result.initial_fit.mean_ce-1e-10&&p.fit.correct>=195;need(ok===p.acceptable,"saved actual acceptance gate");
  need(p.ce_decrease===result.initial_fit.mean_ce-p.fit.mean_ce&&p.correct_change===p.fit.correct-result.initial_fit.correct,"saved metric differences");
  need(JSON.stringify(p.raw_fit_reference)===JSON.stringify(result.initial_fit),"same reused baseline");if(ok)acceptable.push(p);
 }
 acceptable.sort((a,b)=>a.fit.mean_ce-b.fit.mean_ce||a.index-b.index);const chosen=acceptable[0];
 need(chosen.index===result.chosen_index&&chosen.factor===result.chosen_factor&&acceptable.length===result.acceptable_probe_count,"same fit-only selection");
 need(JSON.stringify(chosen.fit)===JSON.stringify(result.final_fit)&&chosen.model_sha256===result.final_model_sha256,"retained selected output binding");
 need(result.mutable_parameter_changes===32&&result.frozen_parameter_changes===0,"retained final parameter boundary");
 need(result.development_evaluations===1&&result.final_development.examples===1495,"final development once");
 need(result.worker_counters.omitted_forward_examples===4*256+1495&&result.worker_calls===10,"new worker counts");
 need(Object.entries(result.worker_counters).every(([k,v])=>k==="omitted_forward_examples"||v===0),"no recorded forced/derivative worker operations");
 need(result.body_bp_jvp_vjp_calls===0&&result.regression_solves===0,"new phase counts only");
 need(result.verified_parent_costs.complete_end_to_end_wall_seconds===null,"unknown historical duration retained");
 return{schema:"hepta.R21.feedback-fixed-record-binding.v1",checks,seal_entries:bindings.length,current_matches:bindings.filter(x=>x.match).length,
  current_mismatches:bindings.filter(x=>!x.match).length,archived_manifest_reports_all_original_seals:true,
  old_training_common_bytes:5014,current_training_common_bytes:4953,archived_source_bytes_independently_extracted:false,
  exact_new_forward_count:2519,chosen_factor:-1,reported_fit_ce_decrease:result.initial_fit.mean_ce-result.final_fit.mean_ce,
  parent_end_to_end_duration_unknown:true,native_runs:0,models_run:0,scope:"Exact retained-record/source consistency; not fresh model or nested-archive execution."};
}
