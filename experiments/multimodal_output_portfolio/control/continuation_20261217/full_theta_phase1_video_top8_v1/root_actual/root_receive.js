function verifyTop8(load){
 const report={checks:0,candidates:[],checked_quality_rows:0,scope:"ROOT complete UTF-8 data reception and exact rational cross-file checks; no new VJP/codec/LP execution"};
 function ck(v,m){report.checks++;if(!v)throw Error(m)}
 const gcd=(a,b)=>{a=a<0n?-a:a;while(b){let t=a%b;a=b;b=t}return a};
 const R=v=>{ck(Array.isArray(v)&&v.length===2,"fraction shape");let a=BigInt(v[0]),b=BigInt(v[1]);ck(b>0n,"fraction denominator");let g=gcd(a,b);return[a/g,b/g]};
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1],cmp=(a,b)=>a[0]*b[1]-b[0]*a[1];
 const add=(a,b)=>R([(a[0]*b[1]+b[0]*a[1]).toString(),(a[1]*b[1]).toString()]);
 const sub=(a,b)=>add(a,[-b[0],b[1]]),str=a=>a.map(String),Z=[0n,1n];
 const J=k=>JSON.parse(load(k).content);
 const floors=J("N_TOP8_DATA/ORIGINAL_TRAIN_FLOORS.json");
 const cold=J("N_TOP8_COLD_NORMAL/RESULT.json");
 const decision=J("N_TOP8_ACTUAL_NORMAL/TRAIN_DECISION_FROZEN.json");
 ck(floors.threshold_changes===false&&floors.floors.length===8,"original floors");
 ck(cold.fixed_menu_completed&&cold.publication_complete&&cold.all_three_complete_checkpoints_reloaded,"cold completion");
 for(const k of ["all24_complete_archives_byte_identical","all3_entire_endpoint_records_byte_identical","all3_entire_rational_assessments_byte_identical","all3_entire_video_invariance_reports_byte_identical","entire_original_training_decision_byte_identical"])ck(cold[k]===true,k);
 for(const label of ["lambda_1","lambda_1_2","lambda_1_4"]){
  const e=J("N_TOP8_DATA/endpoints/"+label+".json"),a=J("N_TOP8_DATA/assessments/"+label+"-train.json"),iv=J("N_TOP8_DATA/invariance/"+label+".json");
  const cr=cold.cold_comparisons.find(x=>x.label===label),dr=decision.candidates.find(x=>x.label===label);
  ck(e.quality.rows.length===96&&a.domain_failures.length===0&&a.incomplete_paths.length===0,"96/domain");
  ck(e.comparison.complete_candidate&&e.comparison.domain_valid_candidate,"complete/domain");
  let H=Z,S=Z,passes=0;const seen=new Set(),lawCount={};
  for(const q of e.quality.rows){
   const key=q.law+"/"+q.context+"/"+q.modality;ck(!seen.has(key),"duplicate quality");seen.add(key);lawCount[q.law]=(lawCount[q.law]||0)+1;
   const Q=R(q.quality),K=R(q.kappa),margin=sub(Q,K),deficit=cmp(margin,Z)<0n?[-margin[0],margin[1]]:Z;
   ck(eq(K,R(floors.floors[q.context][q.modality]))&&eq(R(q.target),K),"unaltered floor");
   ck(eq(margin,R(q.kappa_margin))&&eq(margin,R(q.target_margin))&&eq(deficit,R(q.deficit)),"margin/deficit");
   const ok=cmp(margin,Z)>=0n;ck(q.available===true&&ok===q.original_kappa_pass,"quality bool");
   const qr=a.laws[q.law].quality.find(z=>z.context===q.context&&z.modality===q.modality);
   ck(qr&&eq(Q,R(qr.expected))&&eq(K,R(qr.floor))&&eq(margin,R(qr.margin))&&ok===qr.passed,"entire assessment pair");
   ck(eq(sub(Q,R(q.q0)),R(q.baseline_nonregression_margin)),"diagnostic baseline");
   if(cmp(deficit,H)>0n)H=deficit;S=add(S,deficit);if(ok)passes++;report.checked_quality_rows++;
  }
  ck(Object.keys(lawCount).length===3&&Object.values(lawCount).every(x=>x===32),"three laws");
  ck(eq(H,R(e.quality.max_deficit))&&eq(S,R(e.quality.sum_deficit)),"H/S");
  ck(eq(H,R(dr.quality_residual[0]))&&eq(S,R(dr.quality_residual[1])),"decision H/S");
  ck(e.quality.all96_original_kappa_pass===(passes===96)&&cr.all_original_96_kappa_pass===(passes===96),"96 summary");
  const norm=R(e.edit.actual_L2_squared);ck(cmp(norm,[1n,64n])<=0n&&cmp(norm,Z)>=0n,"actual total radius");
  ck(eq(norm,R(cr.independent_actual_edit.actual_L2_squared)),"cold norm");
  ck(e.edit.protected_parameter_blocks_byte_identical&&cr.independent_actual_edit.protected_parameter_blocks_byte_identical,"protected");
  ck(e.edit.blocks.length===16&&e.edit.blocks.reduce((s,b)=>s+b.parameter_words,0)===827123,"whole parameters");
  ck(e.edit.blocks.reduce((s,b)=>s+b.changed_words,0)===e.edit.changed_parameter_words,"changed words");
  for(const b of e.edit.blocks.filter(x=>["adapter_w","adapter_b","head0_w","head0_b"].includes(x.name)))ck(b.changed_words===0&&b.squared_edit_units_2pow_minus298==="0","protected block");
  ck(iv.all_conditional_invariance_checks_pass&&Object.values(iv.actual_conditions).every(x=>x===true),"invariance");
  ck(e.structure.algorithm_cell_status==="UNCHANGED"&&e.structure.algorithm_partition_status==="UNCHANGED","structure");
  ck(dr.all_five_actions&&dr.all_actual_text_equalities&&dr.actual_F32_edit_L2_pass&&dr.actual_domain_and_complete,"original structural gates");
  for(const [n,k] of [["full_endpoint","endpoints/"+label+".json"],["full_assessment","assessments/"+label+"-train.json"],["full_video_invariance","invariance/"+label+".json"],["full_structure","structures/"+label+".json"]]){
   const p=load("N_TOP8_DATA/"+k);ck(p.normal_fullfetch&&p.bytes===cr[n].bytes&&p.sha256===cr[n].sha256,"cold original entire file pins");
  }
  ck(e.checkpoint.sha256===cr.checkpoint.sha256&&e.checkpoint.sha256===dr.checkpoint.sha256,"checkpoint same");
  ck(cr.all8_complete_archives.length===8&&cr.all8_complete_archives.every(x=>x.whole_bytes_equal),"eight archives");
  const legacy=e.comparison.legacy_entropic;ck(legacy.original_CE_gate_passed===(cmp(R(legacy.gain_lower),R(legacy.original_strict_unquantized_margin))>0n),"legacy original strict gate");
  report.candidates.push({label,passed:passes,total:96,H:str(H),S:str(S),actual_L2_squared:str(norm),checkpoint:e.checkpoint,layout:e.layout,original_training_gate_pass:dr.original_training_gate_pass,filter_pass:dr.fixed_exact_filter_pass,all_complete_cold_pairs:true});
 }
 ck(report.candidates[0].passed===96&&report.candidates[1].passed===95&&report.candidates[2].passed===93,"received observed menu");
 ck(decision.selected_common_feasible_label_pending_cold==="lambda_1"&&cold.common_feasible_label_after_cold_pending_ROOT==="lambda_1","selection");
 for(const [prefix,job,nonce] of [["N_TOP8_ACTUAL_NORMAL","1a29a185161-d253-5669","f55cd1697760c10ec517368e2a7647b1"],["N_TOP8_COLD_NORMAL","1a29a1de6ac-d253-56f8","1993282e9b12b4f2160695de9f643d5b"]]){
  const e=J(prefix+"/exit.json");ck(e.job_id===job&&e.launch_nonce===nonce&&e.exit_code===0&&!e.cancelled&&!e.timed_out&&e.output_complete&&e.output_durable,"original terminal");
 }
 report.accepted_common_feasible_label="lambda_1";report.accepted_for="training-only common starting checkpoint; no deployment or NDU-vs-mean superiority inference";
 return report;
}
