(function reviewG002(j,meta,h){
 const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x),eq=(a,b)=>stable(a)===stable(b);let checks=0;const check=(v,k)=>{checks++;if(!v)throw Error(k);};
 const rat=q=>[BigInt(q[0]),BigInt(q[1])],lte=(a,b)=>a[0]*b[1]<=b[0]*a[1],positive=a=>a[0]>0n&&a[1]>0n;
 const lift=x=>{const b=new ArrayBuffer(8),v=new DataView(b);v.setFloat64(0,x,false);const hi=v.getUint32(0,false),lo=v.getUint32(4,false),e=(hi>>>20)&2047;check(e!==2047,"finite");const sig=BigInt(hi&0xfffff)*4294967296n+BigInt(lo)+(e===0?0n:4503599627370496n);const ex=e===0?-1074:e-1075;return [((hi>>>31)?-1n:1n)*sig*(ex>=0?1n<<BigInt(ex):1n),ex>=0?1n:1n<<BigInt(-ex)];};
 const mean=xs=>{const fs=xs.map(lift);let den=fs.reduce((a,b)=>a>b[1]?a:b[1],1n);return [fs.reduce((z,[n,d])=>z+n*(den/d),0n),den*BigInt(xs.length)];};
 check(j.passed&&j.execution_complete&&j.primary_error===null&&j.final_write_error===null&&j.integrity_errors.length===0,"science complete");
 check(eq(j.actual_work,j.expected_actual_work_for_completed_prefix),"full work");check(eq(j.actual_gate_work,j.expected_gate_work),"gate work");check(eq(j.actual_density_certificate_work,j.expected_density_work),"density work");
 check(j.implicit_forward_attempts===21&&j.implicit_backward_attempts===6&&j.scalar_iterations===1680&&j.integer_sqrt_calls===43,"scalar work");
 check(j.test_forward_calls===0&&j.validation_forward_calls===0&&!j.heldout_used_for_selection&&j.training_only,"training only");
 check(!j.simultaneous_multimodal_joint_law&&j.strata.task_mixture&&!j.strata.same_event_joint_multimodal_law,"mixture scope");
 check(j.arms.length===2&&j.recorded_strict_parameter_edits===2&&j.candidates_completed===12,"paired counts");
 const [a,b]=j.arms;check(eq(a.initial_parameter_identities,b.initial_parameter_identities),"44 initial registry equality");check(eq(a.final_parameter_identities,b.final_parameter_identities),"44 final registry equality");
 check(Object.keys(a.final_parameter_identities).length===44,"44 full-state registry");
 check(eq(a.direction.actual_direction_identities,b.direction.actual_direction_identities),"36 direction registry equality");
 check(Object.keys(a.direction.actual_direction_identities).length===36,"36 active registry");
 check(eq(a.direction.gradient_f_identities,b.direction.gradient_f_identities)&&eq(a.gradients.global_u_identities,b.gradients.global_u_identities)&&eq(a.gradients.stratum_gradient_identities,b.gradients.stratum_gradient_identities),"F/U/H registry equality");
 check(eq(a.final_train,b.final_train)&&eq(a.parameter_movements,b.parameter_movements),"full final leaves and movements equality");
 check(b.direction.multipliers_exact.length===5&&b.direction.multipliers_exact.every(x=>BigInt(x[0])===0n),"QP multipliers exactly zero");
 check(b.direction.actual_positive_tau_constraints_met.every(Boolean)&&positive(rat(b.direction.actual_gF_dot_d)),"ascent and five constraints");
 const r=[];
 for(const arm of j.arms){
  check(arm.direction.qualified&&arm.accepted_updates===1&&arm.update.accepted&&arm.update.chosen_trial===1&&arm.update.trials.length===6,"accepted trial");
  check(Object.keys(arm.parameter_movements.inactive_squared_l2_by_tensor).length===8&&Object.values(arm.parameter_movements.inactive_squared_l2_by_tensor).every(x=>x===0),"8 inactive unchanged");
  const old=meta["CURRENT."+arm.arm+".g001.json"],cur=meta["CURRENT."+arm.arm+".g002.json"];
  check(eq(cur.parameter_buffer_identities,arm.final_parameter_identities)&&eq(old.parameter_buffer_identities,arm.initial_parameter_identities),"actual current metadata linked");
  check(cur.logical_generation===2&&old.logical_generation===1&&cur.value_identity_sha256!==old.value_identity_sha256,"one generation changed");
  const chosen=arm.update.trials[1];
  check(chosen.candidate_full_state.sha256===cur.full_state.sha256&&chosen.candidate_value_identity_sha256===cur.value_identity_sha256,"accepted full PT bound");
  for(let z=0;z<6;z++){const t=arm.update.trials[z];check(t.trial===z&&t.eta===2**(-6-z),"predeclared trial menu");check(t.unrounded_waveform_MSE_error_bridge_qualified===false&&t.numeric_scope==="exact_lift_of_machine_MSE_and_continuation_leaves","machine-leaf scope");const gain=t.F_gain_interval.map(rat);check(lte(gain[0],gain[1]),"gain interval ordered");if(t.global_NDU_gate)check(positive(gain[0])&&lte(rat(t.required_F_gain),gain[0]),"strict original F margin");}
  check(!arm.update.trials[0].accepted&&arm.update.trials.slice(1).every(t=>t.accepted),"all six outcomes retained");
  const image=arm.final_train.content.image.per_example_mse,speech=arm.final_train.content.speech.per_example_mse;
  check(image.length===64&&speech.length===64&&arm.final_train.content.continuation.length===128,"all128 final leaves");
  for(const [k,xs]of [["image",image],["speech",speech]]){const v=mean(xs),q=rat(chosen.candidate_loss_means[k]);check(v[0]*q[1]===q[0]*v[1],"64 final mean exact binary lift "+k);}
  const speechCover=arm.gradients.per_stratum_covered_indices.slice(1).flat().sort((x,y)=>x-y);
  check(eq(speechCover,Array.from({length:64},(_,i)=>i)),"all speech exactly once across quartiles");
  for(let z=0;z<5;z++){check(eq([...arm.gradients.per_stratum_covered_indices[z]].sort((x,y)=>x-y),[...j.strata.rows[z].indices].sort((x,y)=>x-y)),"frozen coverage same");const xs=(z===0?image:speech),indices=j.strata.rows[z].indices,got=mean(indices.map(i=>xs[i])),saved=rat(chosen.stratum_candidate_means[z]);check(got[0]*saved[1]===saved[0]*got[1],"stratum exact final mean");check(lte(saved,rat(chosen.stratum_old_means[z])),"five finite nonregression");}
  r.push({arm:arm.arm,accepted_trial:1,eta:chosen.eta,g001:old.value_identity_sha256,g002:cur.value_identity_sha256,old_NDU:arm.update.old_value.value,final_NDU:arm.update.final_value.value,old_image_MSE:Number(chosen.old_loss_means.image[0])/Number(chosen.old_loss_means.image[1]),old_speech_MSE:Number(chosen.old_loss_means.speech[0])/Number(chosen.old_loss_means.speech[1]),final_image_MSE:arm.final_train.content.image.mean_mse,final_speech_MSE:arm.final_train.content.speech.mean_mse});
 }
 const baselines=j.baselines.rows.map(x=>({name:x.name,image_MSE:x.content.image.mean_mse,speech_MSE:x.content.speech.mean_mse,NDU:x.common_ndu_objective.value}));
 return {schema:"hepta.r381.g002.root-saved-metadata-and-exact-leaf-review.v1",passed:true,checks,arms:r,baseline:baselines,actual_work:j.actual_work,source_result_pin:h.pin(load("r381_colab_science_result_text")),independent_full_PT_tensor_storage_review:"PENDING; identical saved registries are not independently read tensor bytes",findings:{QP_additional_benefit_observed:false,QP_multiplier_count:5,QP_all_multipliers_zero:true,actual_direction_registries_equal:true,final_parameter_registries_equal:true,final_all128_leaves_equal:true,beats_silence_speech_mean:true,beats_mean_speech_baseline:false,five_training_strata_nonregression_at_machine_leaves:true,fresh_generalization_test:false,true_joint_multimodal_law:false,unrounded_waveform_MSE_error_bridge:false},root_new_model:0,root_new_backward:0,root_new_sqrt:0,root_new_H:0,all_original_blockers_closed:false};
})
