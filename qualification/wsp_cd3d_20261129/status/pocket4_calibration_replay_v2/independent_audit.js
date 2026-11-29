"use strict";
/* Post-hoc audit of already archived JSON and already published replay outputs.
   It does not call the replay source, fit a calibrator, run a network, read a
   checkpoint, collect rows, or alter any weight. */
function auditArchivedCalibrationRecords(candidate, envelope) {
  const check=(ok,msg)=>{if(!ok)throw new Error(msg);};
  const close=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=1e-12;
  const r=envelope.result;
  check(envelope.status==="PASS" && r.status==="PASS_ARCHIVED_TRAINING_PROBABILITY_REPLAY","published replay PASS");
  check(candidate.candidate_id===r.candidate_id && candidate.adapter_sha256===r.adapter_sha256,"candidate and adapter identity");
  check(r.training_only===true && r.held_out===false && r.new_independent_rows===0,"training-only scope");
  const parent=candidate.parent_price_forward_receipts,initial=candidate.initial_child_price_forward_receipts,child=candidate.final_price_raw_forward_receipts;
  check(parent.length===32&&initial.length===32&&child.length===32,"32 original ordered rows");
  const ids=[],labelCounts=Array(7).fill(0);
  let originalValuesCompared=0;
  for(let i=0;i<32;i++) {
    check(parent[i].training_row_id===child[i].training_row_id&&initial[i].training_row_id===child[i].training_row_id,"ordered row identities");
    check(parent[i].price_input_id===child[i].price_input_id&&initial[i].price_input_id===child[i].price_input_id,"ordered input identities");
    const y=child[i].target_class;
    check(Number.isInteger(y)&&0<=y&&y<7,"saved target class");
    ids.push(child[i].training_row_id);labelCounts[y]++;
    check(parent[i].raw_probs.length===7&&initial[i].raw_probs.length===7&&child[i].raw_probs.length===7,"saved probability vector widths");
    for(let j=0;j<7;j++){check(parent[i].raw_probs[j]===initial[i].raw_probs[j],"initial child/parent equality");originalValuesCompared++;}
  }
  check(new Set(ids).size===32,"unique original training rows");
  check(JSON.stringify(labelCounts)===JSON.stringify([0,5,8,9,5,4,1]),"frozen label counts");
  const names=["raw_parent","raw_child","calibrated_parent","calibrated_child","train_prior","uniform"];
  check(JSON.stringify(r.arms.map(x=>x.name))===JSON.stringify(names),"six original arms");
  const arms=Object.fromEntries(r.arms.map(x=>[x.name,x])), summaries=[], maximumRowMetricErrors={brier:0,nll:0};
  let scoreRows=0,scoreProbabilityValues=0,maxRawSumError=0;
  for(const name of names) {
    const arm=arms[name];check(arm.rows===32&&arm.detail.length===32,"complete arm detail");
    let brier=0,nll=0,hits=0;const predictions=Array(7).fill(0);
    for(let i=0;i<32;i++) {
      const row=arm.detail[i],p=row.probabilities,y=child[i].target_class;
      check(row.training_row_id===ids[i]&&row.target_class===y,"arm row/target binding");
      check(p.length===7&&p.every(v=>Number.isFinite(v)&&v>=0)&&p[y]>0,"valid stored arm probabilities");
      const sum=p.reduce((a,b)=>a+b,0);
      if(name.startsWith("raw_"))maxRawSumError=Math.max(maxRawSumError,Math.abs(sum-1));
      else check(close(sum,1),"normalized postprocessor or baseline");
      const squareSum=p.reduce((a,b)=>a+b*b,0);
      const bs=1-2*p[y]+squareSum; // Independent expanded Brier identity.
      const loss=-Math.log(p[y]);
      const first=p.indexOf(Math.max(...p));
      check(close(bs,row.brier)&&close(loss,row.nll)&&first===row.first_argmax,"stored per-row metric/first-argmax");
      maximumRowMetricErrors.brier=Math.max(maximumRowMetricErrors.brier,Math.abs(bs-row.brier));
      maximumRowMetricErrors.nll=Math.max(maximumRowMetricErrors.nll,Math.abs(loss-row.nll));
      brier+=bs;nll+=loss;hits+=first===y?1:0;predictions[first]++;
      scoreRows++;scoreProbabilityValues+=7;
    }
    check(close(brier/32,arm.mean_brier)&&close(nll/32,arm.mean_nll)&&hits===arm.hits,"full arm aggregate");
    summaries.push({name,rows:32,mean_brier:arm.mean_brier,mean_nll:arm.mean_nll,hits,first_argmax_counts:predictions});
  }
  const prior=labelCounts.map(x=>(x+1)/39);
  let fixedCalibratorApplications=0,maxArchivedCalibratorOutputError=0;
  for(let i=0;i<32;i++)for(let j=0;j<7;j++) {
    check(arms.raw_parent.detail[i].probabilities[j]===parent[i].raw_probs[j],"raw parent serialized values unchanged");
    check(arms.raw_child.detail[i].probabilities[j]===child[i].raw_probs[j],"raw child serialized values unchanged");
    check(close(arms.train_prior.detail[i].probabilities[j],prior[j]),"saved prior arm");
    check(close(arms.uniform.detail[i].probabilities[j],1/7),"saved uniform arm");
  }
  const calibrationSummaries=[];
  for(const [role,rows,cal] of [
    ["parent",parent,candidate.parent_calibration_comparator.calibration],
    ["child",child,candidate.price_calibration]]) {
    const alpha=cal.model_weight,mean=cal.mean_training_raw_probs,fit=r.fits[role];
    check(alpha>0&&alpha<cal.model_weight_max&&mean.length===7,"specific saved interior solution");
    check(close(alpha,fit.alpha)&&close(cal.model_weight_max,fit.bound)&&close(cal.quadratic_numerator,fit.numerator)&&close(cal.quadratic_denominator,fit.denominator),"saved fit metadata");
    check(cal.quadratic_denominator>0&&cal.train_prior_probs.every((x,j)=>close(x,prior[j])),"nondegenerate specific saved law");
    const intercept=prior.map((x,j)=>x-alpha*mean[j]);
    check(intercept.every(x=>x>0),"strictly positive intercept: clipping/nextafter branch inactive here");
    check(close(alpha+intercept.reduce((a,b)=>a+b,0),1),"column-stochastic affine probability map");
    for(let i=0;i<32;i++) {
      const norm=rows[i].raw_probs.reduce((a,b)=>a+b,0);
      check(norm>0,"positive original probability sum");
      const q=rows[i].raw_probs.map((x,j)=>intercept[j]+alpha*(x/norm));
      const total=q.reduce((a,b)=>a+b,0);
      const observed=arms["calibrated_"+role].detail[i].probabilities;
      for(let j=0;j<7;j++) {
        const expected=q[j]/total;
        check(close(expected,observed[j]),"published output equals fixed already-archived calibrator");
        maxArchivedCalibratorOutputError=Math.max(maxArchivedCalibratorOutputError,Math.abs(expected-observed[j]));
      }
      fixedCalibratorApplications++;
    }
    calibrationSummaries.push({role,archived_alpha:alpha,archived_upper_bound:cal.model_weight_max,
      minimum_intercept:Math.min(...intercept),mean_bound_branch_inactive:true,
      positive_covariance:cal.quadratic_numerator>0,denominator:cal.quadratic_denominator,
      new_fit:false,all_argmax_equal_to_training_majority:arms["calibrated_"+role].detail.every(x=>x.first_argmax===3)});
  }
  const comparisons=[];
  for(const comp of r.comparisons) {
    check(names.includes(comp.left)&&names.includes(comp.right)&&comp.paired_rows.length===32,"declared paired comparison");
    let better=0,worse=0,tied=0,changed=0,maxp=0,sumB=0,sumN=0;
    const a=arms[comp.left],b=arms[comp.right];
    for(let i=0;i<32;i++) {
      const x=a.detail[i],y=b.detail[i],stored=comp.paired_rows[i],db=x.brier-y.brier,dn=x.nll-y.nll;
      check(stored.training_row_id===ids[i]&&close(stored.brier_reduction,db)&&close(stored.nll_reduction,dn),"saved paired row arithmetic");
      if(db>0)better++;else if(db<0)worse++;else tied++;
      changed+=x.first_argmax!==y.first_argmax?1:0;sumB+=db;sumN+=dn;
      for(let j=0;j<7;j++)maxp=Math.max(maxp,Math.abs(x.probabilities[j]-y.probabilities[j]));
    }
    check(close(a.mean_brier-b.mean_brier,comp.mean_brier_reduction)&&close(sumB/32,comp.mean_brier_reduction),"mean paired Brier");
    check(close(a.mean_nll-b.mean_nll,comp.mean_nll_reduction)&&close(sumN/32,comp.mean_nll_reduction),"mean paired NLL");
    check(better===comp.improvedBrier&&worse===comp.worseBrier&&tied===comp.tiedBrier&&changed===comp.changedArgmax&&b.hits-a.hits===comp.hit_gain&&close(maxp,comp.maxProbabilityDifference),"paired counts/max displacement");
    const {paired_rows,...summary}=comp;comparisons.push(summary);
  }
  check(candidate.steps.length===64&&candidate.steps.every(s=>s.applied===true&&s.action_optimizer_update===false&&s.training_examples===2),"original 64 applied PRICE updates");
  const epochRows=[];
  for(let epoch=1;epoch<=4;epoch++) {
    const steps=candidate.steps.filter(s=>s.epoch===epoch),seen=steps.flatMap(s=>s.training_row_ids);
    check(steps.length===16&&seen.length===32&&new Set(seen).size===32&&seen.every(id=>ids.includes(id)),"same 32 PRICE rows in every epoch");
    epochRows.push({epoch,steps:steps.length,examples:seen.length,unique_rows:new Set(seen).size});
  }
  check(candidate.pretrained_base_unchanged===true&&candidate.profile.organ_adapter==="FROZEN_IDENTITY","saved training scope");
  check(candidate.adapter_sha256==="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0","trained child distinct from direct-last candidate");
  return {
    schema:"hepta.pocket4.archived-calibration-independent-record-audit.v1",
    status:"PASS_FIXED_ORIGINAL_RECORDS",
    candidate_id:r.candidate_id,adapter_sha256:r.adapter_sha256,
    sources_are_frozen_original_and_published_result:true,
    rows:32,classes:7,label_counts:labelCounts,
    six_arm_rows_recomputed:scoreRows,stored_arm_probability_entries_examined:scoreProbabilityValues,
    original_initial_parent_probability_equalities:originalValuesCompared,
    fixed_archived_calibrator_applications:fixedCalibratorApplications,
    calibrator_fits:0,replay_source_function_invocations:0,new_model_forwards:0,
    new_independent_rows:0,new_checkpoint_reads:0,new_weight_mutations:0,new_remote_processes:0,
    source_label_scope:"Already archived training labels are read from JSON; this is not zero label inspection and does not read a held-out cohort.",
    score_check_tolerance:1e-12,maximumRowMetricErrors,maxRawSumError,maxArchivedCalibratorOutputError,
    calibrationSummaries,summaries,comparisons,
    price_training:{applied_steps:64,epochs:epochRows,unique_rows:32,total_example_exposures:128,
      original_total_job_seconds:candidate.wall_seconds,
      time_scope:"Original total includes preparation, measurements and ACT; no isolated PRICE timing or speedup is inferred."},
    diagnostic:{
      calibrated_argmax_constant_class:3,calibrated_hits:9,constant_prior_hits:9,
      raw_class0_predictions:20,observed_training_class0_targets:0,
      statement:"On this saved training cohort, calibration supplies the dominant probability correction; both calibrated models make exactly the same constant majority-class decisions. Conditional probability modulation above the prior is small but nonzero, and training's additional calibrated gain is much smaller.",
      no_claims:["generalization","trading PnL","causal proof of a state/First-Passage/Belief defect","unrestricted direct-weight replacement","zero conditional signal","PRICE-only end-to-end speedup","statistical significance"]
    }
  };
}
