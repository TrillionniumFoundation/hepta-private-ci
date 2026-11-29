"use strict";
/* Finite replay of the current pocket4 candidate's archived probabilities.
   No model, tensor interpretation, random search, fitting of new model weights,
   network call, or write operation is performed by this function. */
function replayCurrentCandidateCalibration(m) {
  const require = (ok, message) => { if (!ok) throw new Error(message); };
  const finite = x => typeof x === "number" && Number.isFinite(x);
  const norm = p => {
    require(Array.isArray(p) && p.length === 7 && p.every(x => finite(x) && x >= 0), "seven finite nonnegative probabilities");
    const sum = p.reduce((a,b) => a+b, 0);
    require(sum > 0, "positive probability sum");
    return p.map(x => x/sum);
  };
  const close = (x,y) => finite(x) && finite(y) && Math.abs(x-y) <= 1e-12;
  require(m.schema === "heptatrader.laya-resident-candidate.v1", "candidate schema");
  require(m.candidate_id === "8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a", "candidate identity");
  require(m.adapter_sha256 === "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0", "adapter identity");
  const parent=m.parent_price_forward_receipts, initial=m.initial_child_price_forward_receipts, child=m.final_price_raw_forward_receipts;
  require(parent.length===32 && initial.length===32 && child.length===32, "exact original receipt counts");
  const ids=new Set(), counts=Array(7).fill(0), P=[], C=[], labels=[];
  let duplicateInitialProbabilityComparisons=0;
  for(let i=0;i<32;i++){
    const a=parent[i], b=initial[i], c=child[i];
    require(a.training_row_id===b.training_row_id && a.training_row_id===c.training_row_id, "ordered row alignment");
    require(a.price_input_id===b.price_input_id && a.price_input_id===c.price_input_id, "ordered input identity");
    require([a,b,c].every(x=>x.price_input_profile==="LEGACY_RAW_CAUSAL_QUOTES_V1"), "original input profile");
    require(!ids.has(a.training_row_id), "duplicate training row"); ids.add(a.training_row_id);
    require(Number.isInteger(c.target_class) && c.target_class>=0 && c.target_class<7, "target class");
    require(a.raw_probs.length===7 && b.raw_probs.length===7, "seven original values");
    for(let j=0;j<7;j++){ require(a.raw_probs[j]===b.raw_probs[j], "initial child differs from parent"); duplicateInitialProbabilityComparisons++; }
    P.push(norm(a.raw_probs)); C.push(norm(c.raw_probs)); labels.push(c.target_class); counts[c.target_class]++;
  }
  require(JSON.stringify(counts)===JSON.stringify([0,5,8,9,5,4,1]), "frozen class counts");
  const prior=counts.map(x=>(x+1)/39);
  const fit=(probs, archived, role)=>{
    const mean=Array(7).fill(0);
    for(const p of probs) for(let j=0;j<7;j++) mean[j]+=p[j]/32;
    let numerator=0, denominator=0;
    for(let i=0;i<32;i++)for(let j=0;j<7;j++){
      const d=probs[i][j]-mean[j];
      numerator+=d*((labels[i]===j?1:0)-prior[j]);
      denominator+=d*d;
    }
    const bound=Math.min(1,...mean.map((x,j)=>x>0?prior[j]/x:1));
    const alpha=denominator===0?0:Math.min(bound,Math.max(0,numerator/denominator));
    const intercept=prior.map((x,j)=>x-alpha*mean[j]);
    require(intercept.every(x=>x>=0), "nonnegative intercept, no clipping");
    require(close(alpha,archived.model_weight) && close(bound,archived.model_weight_max), role+" archived solution");
    require(close(numerator,archived.quadratic_numerator) && close(denominator,archived.quadratic_denominator), role+" archived quadratic");
    require(mean.every((x,j)=>close(x,archived.mean_training_raw_probs[j])),role+" archived mean");
    require(prior.every((x,j)=>close(x,archived.train_prior_probs[j])),role+" archived prior");
    const outputs=probs.map(p=>alpha===0?prior.slice():norm(p.map((x,j)=>intercept[j]+alpha*x)));
    return {role,alpha,bound,mean,numerator,denominator,intercept,outputs,interior_solution:alpha>0&&alpha<bound,
      predicted_training_brier_gain:(2*alpha*numerator-alpha*alpha*denominator)/32,
      probability_map_column_sum:alpha+intercept.reduce((a,b)=>a+b,0),
      empirical_generalization_estimate:false};
  };
  const parentFit=fit(P,m.parent_calibration_comparator.calibration,"parent");
  const childFit=fit(C,m.price_calibration,"child");
  const score=(name,outputs)=>{
    let brier=0,nll=0,hits=0;const rows=[];
    for(let i=0;i<32;i++){
      const p=outputs[i],y=labels[i]; let bs=0, top=0;
      for(let j=0;j<7;j++){bs+=(p[j]-(j===y?1:0))**2; if(p[j]>p[top])top=j;}
      require(p[y]>0,"positive target probability for NLL");
      const loss=-Math.log(p[y]); brier+=bs;nll+=loss;hits+=top===y?1:0;
      rows.push({training_row_id:child[i].training_row_id,target_class:y,brier:bs,nll:loss,first_argmax:top,probabilities:p});
    }
    return {name,rows:32,mean_brier:brier/32,mean_nll:nll/32,hits,detail:rows};
  };
  const arms=[
    score("raw_parent",parent.map(x=>x.raw_probs.slice())),score("raw_child",child.map(x=>x.raw_probs.slice())),
    score("calibrated_parent",parentFit.outputs),score("calibrated_child",childFit.outputs),
    score("train_prior",Array.from({length:32},()=>prior.slice())),
    score("uniform",Array.from({length:32},()=>Array(7).fill(1/7)))
  ];
  const by=Object.fromEntries(arms.map(x=>[x.name,x]));
  for(const name of ["raw_child","calibrated_child","train_prior","uniform"]){
    const old=m.price_calibration_training_measurement.models[name];
    require(close(by[name].mean_brier,old.mean_brier)&&close(by[name].mean_nll,old.mean_nll)&&by[name].hits===old.hits,"original float64 replay "+name);
  }
  require(close(by.train_prior.mean_brier-by.calibrated_parent.mean_brier,parentFit.predicted_training_brier_gain),"parent quadratic gain");
  require(close(by.train_prior.mean_brier-by.calibrated_child.mean_brier,childFit.predicted_training_brier_gain),"child quadratic gain");
  const compare=(left,right)=>{
    let improvedBrier=0,worseBrier=0,tiedBrier=0,changedArgmax=0,maxProbabilityDifference=0;
    const delta=[];
    for(let i=0;i<32;i++){
      const a=by[left].detail[i],b=by[right].detail[i],d=a.brier-b.brier;
      if(d>0)improvedBrier++;else if(d<0)worseBrier++;else tiedBrier++;
      if(a.first_argmax!==b.first_argmax)changedArgmax++;
      for(let j=0;j<7;j++)maxProbabilityDifference=Math.max(maxProbabilityDifference,Math.abs(a.probabilities[j]-b.probabilities[j]));
      delta.push({training_row_id:a.training_row_id,brier_reduction:d,nll_reduction:a.nll-b.nll});
    }
    return {left,right,mean_brier_reduction:by[left].mean_brier-by[right].mean_brier,
      mean_nll_reduction:by[left].mean_nll-by[right].mean_nll,
      hit_gain:by[right].hits-by[left].hits,improvedBrier,worseBrier,tiedBrier,changedArgmax,maxProbabilityDifference,paired_rows:delta};
  };
  const comparisons=[compare("raw_parent","raw_child"),compare("raw_parent","calibrated_parent"),
    compare("raw_child","calibrated_child"),compare("calibrated_parent","calibrated_child"),
    compare("train_prior","calibrated_parent"),compare("train_prior","calibrated_child")];
  const compactFit=x=>({...x,outputs:undefined});
  return {schema:"hepta.wsp.current-candidate-calibration-replay.v2",status:"PASS_ARCHIVED_TRAINING_PROBABILITY_REPLAY",
    candidate_id:m.candidate_id,adapter_sha256:m.adapter_sha256,rows:32,class_counts:counts,
    original_receipt_sets:3,original_probability_observations:672,unique_parent_and_child_probability_entries:448,
    duplicate_initial_parent_probability_comparisons:duplicateInitialProbabilityComparisons,
    training_only:true,held_out:false,new_independent_rows:0,new_model_forwards:0,new_gradient_steps:0,
    new_weight_mutations:0,new_remote_processes:0,original_producer_parity_tolerance:1e-12,
    mathematical_profile:"JavaScript IEEE754 float64 probability arithmetic. Calibration normalizes serialized-softmax roundoff; raw scoring arms use stored raw probabilities exactly, matching the archived original diagnostic. Original PyTorch float32 measurement fields are retained separately and are not used as exact replay gates.",
    fits:{parent:compactFit(parentFit),child:compactFit(childFit)},arms,comparisons,
    original_native_measurement:m.measurement,original_learning_curve:m.learning_curve.checkpoints,
    original_train_elapsed_seconds:m.wall_seconds,
    historical_cost_note:"Original 100.90378057898488-second training job includes preparation, measurements and ACT phase. Cached-input replay costs must not be compared as an end-to-end speedup. PRICE epoch timestamps and ACT phase are nested, not additive.",
    parameter_scope:{tensor_mask:m.tensor_mask,pretrained_base_unchanged:m.pretrained_base_unchanged,
      organ_adapter:m.profile.organ_adapter,action_target:m.action_training_profile.action_distribution_scope},
    limitation:"Analytic calibration reuses these training labels, including prior fitting; this is a descriptive ablation of a saved job, not independent model quality or a new accepted edit. The affine probability postprocessor is not automatically equivalent to a finite pre-softmax LoRA weight patch."};
}
