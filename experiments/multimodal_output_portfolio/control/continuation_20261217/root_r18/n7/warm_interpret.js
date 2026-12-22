function interpretJointBiasWarm(resultText,manifestText,currentZeroResultText,expectedInputSha256){
const checks=[],need=(v,m)=>{if(!v)throw Error(m);checks.push(m);};
const C=JSON.parse(resultText),M=JSON.parse(manifestText),S=JSON.parse(currentZeroResultText);
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b)[a,b]=[b,a%b];return a;};
const q=(a,b=1n)=>{if(b<0n){a=-a;b=-b;}need(b>0n,"positive denominator");const d=gcd(a,b);return[a/d,b/d];};
const f=p=>{need(Array.isArray(p)&&p.length===2&&p.every(x=>typeof x==="string"&&/^-?\d+$/.test(x)),"rational pair");return q(BigInt(p[0]),BigInt(p[1]));};
const mul=(a,b)=>q(a[0]*b[0],a[1]*b[1]),pair=a=>a.map(x=>x.toString());
const cmp=(a,b)=>{const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0;};
const div=(a,b)=>{need(b[0]>0n,"positive divisor");return q(a[0]*b[1],a[1]*b[0]);};
const approx=a=>{const x=Number(a[0])/Number(a[1]);return Number.isFinite(x)?x:null;};
need(C.schema==="video-bias-joint-event-execution.v1.result","N7 schema");
need(/^[0-9a-f]{64}$/.test(expectedInputSha256)&&C.input_sha256===expectedInputSha256,"ROOT-frozen input");
const scope="Full supplied JSON and exact arithmetic only. H success and binary reception require separate ROOT evidence.";
if(C.status!=="complete"||C.exit_code!==0||C.error!==null)return{scope,functional_complete:false,scientific_accepted:false,error:C.error,result:C.result||null,checks:checks.length};
need(M.functional_complete===true&&M.original_exit_code===0,"complete publication");
const R=C.result;need(R&&R.new_LP===0&&R.new_VJP===0&&R.heldout_contexts===0&&R.automatic_adoption===false,"scope");
if(!R.warm_scientific_accepted)return{scope,functional_complete:true,scientific_accepted:false,reason:R.reason,selected_rows:R.selected_rows??null,probe_guard:R.probe_guard??null,comparison:R.comparison??null,larger_gain_goal:R.larger_gain_goal,checks:checks.length};
need(R.status==="warm_accepted_pending_cold"&&!R.cold_pass_claimed,"cold still required");
need(R.common_seed_sha256==="e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"&&R.original_theta0_sha256==="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8","same thetaF/theta0");
need(Number.isInteger(R.selected_rows)&&R.selected_rows>=16&&R.selected_rows<=1024,"finite bias count");
const A=R.actual.summary,E=A.candidate.edit;
need(A.scientific_eligible&&A.all_original_96_pass&&A.counts_membership_eligible&&A.domain_and_complete&&A.exact_text_and_actions&&A.all_laws_profiles_available&&A.cell_status==="UNCHANGED"&&A.partition_status==="UNCHANGED","actual original eligibility");
need(E.changed_words===R.selected_rows&&E.changed_slots.length===R.selected_rows&&E.selected_pixel_indices.length===R.selected_rows&&E.outside_selected_bias_words_byte_exact&&E.all_head_weights_byte_exact&&E.adapter_flow_policy_text_unchanged&&E.policy_frozen_to_common_seed&&E.protected_original_bytes,"only-bias edit");
need(new Set(E.selected_pixel_indices).size===R.selected_rows&&E.selected_pixel_indices.every((p,i)=>Number.isInteger(p)&&p>=0&&p<12288&&(i===0||p>E.selected_pixel_indices[i-1])&&E.changed_slots[i]===814835+p),"exact bias layout");
need(cmp(f(E.actual_original_L2_squared),q(1n,64n))<=0&&cmp(f(E.actual_joint_step_L2_squared),q(441n,65536n))<=0&&E.original_radius_pass,"exact radii");
const zeros=S.result.candidates.map(x=>x.summary).filter(x=>x.label==="resource_lambda_1");
need(S.status==="complete"&&S.exit_code===0&&zeros.length===1,"actual current zero");
const Z=zeros[0];need(Z.scientific_eligible&&Z.all_original_96_pass&&Z.candidate.checkpoint.sha256===R.common_seed_sha256,"same feasible seed reference");
const key=r=>r.law+"/"+r.context+"/"+r.mode,old=new Map(Z.actual_original_quality_rows.map(r=>[key(r),r]));
need(old.size===96&&A.actual_original_quality_rows.length===96,"all96 rows");
const seen=new Set();let nonvideo_equal=0,video_strict=0,video_equal=0;
for(const r of A.actual_original_quality_rows){
const k=key(r),b=old.get(k);need(b&&!seen.has(k)&&r.available&&r.passed,"unique original quality row");seen.add(k);
need(cmp(f(r.kappa),f(b.kappa))===0&&cmp(f(r.quality),f(r.kappa))>=0,"original coordinate threshold");
const d=cmp(f(r.quality),f(b.quality));need(d>=0,"actual quality nondecrease");
if(r.mode!==3){need(d===0,"nonvideo exact");nonvideo_equal++;}else if(d>0)video_strict++;else video_equal++;
}
const P=R.probe_guard,T=R.full_tree_guard;
need(P.passed&&P.early_payload_calls===24&&P.terminal_calls===128&&P.selected_rows===R.selected_rows&&P.all128_terminal_rows_present&&P.all_unselected_coordinates_exact&&P.all_selected_coordinate_errors_nonincrease&&P.whole_head_F32_row_separability_assumed===false&&P.failures.length===0,"joint actual probe");
need(P.all_terminal_integer_SSE.length===128&&P.frozen_event_realizations.length===R.selected_rows&&P.frozen_event_realizations.every(x=>x.passed&&x.actual_SSE_drop>=x.frozen_minimum&&x.frozen_minimum>=3),"all actual frozen events");
for(const x of P.all_terminal_integer_SSE)need(Number.isSafeInteger(x.SSE_before)&&Number.isSafeInteger(x.SSE_after)&&x.SSE_after<=x.SSE_before&&x.unselected_changed_count===0&&x.selected_worse_count===0,"whole terminal integer SSE");
need(T.passed&&T.all584_leaf_Q32_checked&&T.all_early_public_payloads_and_policy_nodes_exact&&T.complete_conditional_laws_and_public_partition_fixed,"full state/law/partition/Q32");
const leaves=new Set();let weighted=0n;
for(const x of T.strict_positive_probability_Q32_leaves){
const k=x.context+"/"+x.leaf;need(!leaves.has(k)&&Number.isInteger(x.context)&&x.context>=0&&x.context<8&&Number.isInteger(x.leaf)&&x.leaf>=0&&x.leaf<73&&Number.isSafeInteger(x.count)&&x.count>0&&Number.isSafeInteger(x.original_q32)&&Number.isSafeInteger(x.candidate_q32)&&x.candidate_q32>x.original_q32,"unique positive-mass Q32 gain");leaves.add(k);
weighted+=BigInt(x.count)*(BigInt(x.candidate_q32)-BigInt(x.original_q32));
}
need(leaves.size>0,"positive Q32 gain");
const mean=q(weighted,8192n*(1n<<32n)),cm=R.comparison.mean.difference_interval,cn=R.comparison.implicit_cubic_q8over9.difference_interval;
need(cmp(f(cm[0]),mean)===0&&cmp(f(cm[1]),mean)===0,"exact mean from weighted Q32");
need(cmp(f(cn[0]),q(0n))>0&&cmp(f(cn[0]),f(cn[1]))<=0,"strict actual NDU interval");
const lower=mul(q(1024n,5625n),mean);
need(cmp(f(cn[1]),lower)>=0,"consistent rigorous fixed-law lower bound");
need(R.comparison.resource.exactly_unchanged&&JSON.stringify(R.comparison.resource.expected_fees_before)===JSON.stringify(R.comparison.resource.expected_fees_after),"exact expected fees");
const G=R.larger_gain_goal,reference=G.reference_N6_difference_interval,target=mul(q(16n),f(reference[1]));
need(G.available&&G.multiplier===16&&G.separate_from_original96_scientific_feasibility&&cmp(f(G.required_actual_NDU_difference_lower),target)===0&&cmp(f(G.observed_actual_NDU_difference_lower),f(cn[0]))===0,"separate16x goal");
const met=cmp(f(cn[0]),target)>=0;need(G.met===met&&G.interval_condition===met&&G.original_scientific_feasible===true,"exact larger-gain result");
return{scope,functional_complete:true,scientific_accepted:true,cold_pass:false,selected_biases:R.selected_rows,original96_pass:true,nonvideo_equal,video_strict,video_equal,actual_Q32_strict_leaves:leaves.size,exact_weighted_Q32_gain:weighted.toString(),exact_mean_difference:pair(mean),mean_difference_approx:approx(mean),NDU_difference_interval:cn,NDU_difference_lower_approx:approx(f(cn[0])),rigorous_fixed_law_NDU_lower_from_actual_mean:pair(lower),NDU_gain_multiple_vs_N6_interval:[pair(div(f(cn[0]),f(reference[1]))),pair(div(f(cn[1]),f(reference[0])))],larger_gain_target_met:met,expected_fees_unchanged:true,original_radius_squared:E.actual_original_L2_squared,checks:checks.length,actual_native_terminal_inferred:false,whole_binaries_received_inferred:false,global_optimum_claimed:false};
}
