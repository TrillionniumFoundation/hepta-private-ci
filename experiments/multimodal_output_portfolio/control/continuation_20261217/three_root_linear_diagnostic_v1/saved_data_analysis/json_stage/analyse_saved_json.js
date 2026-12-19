(function analyseLinearJson(input) {
"use strict";
const {R,G,T,P,A,prior,identities,budget,preparedInput,sourceIdentity,hashBytes}=input;
const checks=[]; const need=(ok,id,detail=null)=>{if(!ok)throw Error(id);checks.push({id,passed:true,detail});};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const canonical=x=>JSON.stringify(x,(_,v)=>v&&typeof v==="object"&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
let scalarWords=0;const u64=h=>{if(typeof h!=="string"||!(/^[0-9a-f]{16}$/).test(h))throw Error("scalar hex");const w=BigInt("0x"+h),e=Number((w>>52n)&2047n),m=w&((1n<<52n)-1n);if(e===2047)throw Error("nonfinite scalar");scalarWords++;const v=e===0?m:((1n<<52n)+m)<<BigInt(e-1);return(w>>63n)?-v:v;};
const point=h=>{const b=new ArrayBuffer(8),d=new DataView(b);d.setBigUint64(0,BigInt("0x"+h),false);return d.getFloat64(0,false);};
const abs=x=>x<0n?-x:x, gamma64=1n<<1066n, gammaGen64=1n<<1067n, gamma32=1n<<141n;
const names=budget.output_files.map(x=>x.name).filter(x=>x!=="RESULT.json");
need(R.complete===true&&R.reconstructed_trial_matches_original_commitments===true,"result_reports_complete_match");
need(R.reconstruction_calls===1&&R.training_steps===0&&R.encoder_forwards===0&&R.tree_evaluations===0,"fixed_no_training_scope");
need(same(Object.keys(R.completed_files).sort(),names.sort()),"all32_names");
let byteSum=0;
for(const f of budget.output_files){if(f.name==="RESULT.json")continue;const r=R.completed_files[f.name];need(Number.isInteger(r.bytes)&&r.bytes>=0&&r.bytes<=f.cap&&(!f.exact||r.bytes===f.cap),"file_size_"+f.name,r.bytes);need(/^[0-9a-f]{64}$/.test(r.sha256),"file_sha_shape_"+f.name);need(R.actual_retained_prefix_sizes[f.name]===r.bytes,"prefix_size_"+f.name);byteSum+=r.bytes;}
need(byteSum===R.actual_retained_bytes_before_result,"prefix_sum",byteSum);
need(byteSum+identities.result.bytes<=budget.output_total_cap,"result_inclusive_cap",byteSum+identities.result.bytes);
for(const [k,name] of [["geometry","geometry.json"],["reconstruction","reconstruction.json"],["probes","actual_probes.json"],["precision","precision.json"]]){const pin=identities[k];need(R.completed_files[name].bytes===pin.bytes&&R.completed_files[name].sha256===pin.sha256,"received_identity_"+k,pin);}
need(R.completed_files["diagnostic_source.original.py"].sha256===sourceIdentity.sha256,"diagnostic_source_pin");
need(R.completed_files["input.original.json"].sha256===preparedInput.sha256,"stdin_pin");
need(Object.keys(R.input_observations).length===30&&Object.values(R.input_observations).reduce((s,x)=>s+x.identity.bytes,0)===15119783,"input_total30");
need(R.all_original_inputs_postchecked===true&&R.input_postcheck_bytes===15119783,"input_postcheck");
need(canonical(R.reconstruction_observations)===canonical(T),"reconstruction_result_body");
for(const key of ["ball_checks","ball_rescales","box_projection_calls","constraints_scanned","generation_edit_norm_f64_bits","groups_visited","halfspace_updates","solver_slots","solver_stop","sweeps_completed"])need(canonical(T[key])===canonical(prior.root_text_repair[key]),"historical_reconstruction_"+key);
need(same(A.soft,prior.root_text_repair.before)&&same(A.reconstructed_trial,prior.root_text_repair.after),"full_historical_probe_rows");
need(R.reconstructed_combined_text_sha256===prior.root_text_repair.trial_text_parameter_sha256,"historical_trial_hash");
need(R.actual_reconstructed_f32_edit_squared_units_2pow_minus298===prior.root_text_repair.edit_squared_integer_units_2pow_minus298,"historical_exact_norm");
need(BigInt(R.actual_reconstructed_f32_edit_squared_units_2pow_minus298)<=(64n<<298n),"radius_reported_integer");
need(P.rows.length===369&&P.columns.length===11&&P.f32_margin_threshold_integer_units===String(gamma32),"precision_shape");
const expectedColumns=["position","view","target","generated_f64_rival","generated_gap_f64_bits","cast_parameters_f64_rival","cast_gap_f64_bits","actual_f32_rival","actual_gap_integer_units_2pow_minus149","max_parameter_cast_effect_f64_bits","max_f64_dot_to_actual_f32_effect_f64_bits"];
need(same(P.columns,expectedColumns),"precision_columns");

const stats=()=>({negative:0,zero:0,positive:0,acceptance_pass:0,generation_pass:0,min:null,max:null});
const global={generated:stats(),cast:stats(),actual:stats()},slots=Array.from({length:25},(_,position)=>({position,groups:0,generated:stats(),cast:stats(),actual:stats(),rival_changes_gen_cast:0,rival_changes_cast_actual:0})),views=Array.from({length:24},(_,view)=>({view,generated:stats(),cast:stats(),actual:stats()}));
const push=(s,u,pointValue,coordinate)=>{s[u<0n?"negative":u>0n?"positive":"zero"]++;if(u>=gamma64)s.acceptance_pass++;if(u>=gammaGen64)s.generation_pass++;const v={units_2pow_minus1074:String(u),display_point:pointValue,...coordinate};if(!s.min||u<BigInt(s.min.units_2pow_minus1074))s.min=v;if(!s.max||u>BigInt(s.max.units_2pow_minus1074))s.max=v;};
const targets=Array.from({length:24},()=>[]),seen=new Set(),signs={},acceptancePatterns={};
let allNegative=0,genCastRivalChanges=0,castActualRivalChanges=0,maxCast=null,maxKernel=null,maxGapCast=null,maxGapKernel=null;
let previous=[-1,-1];const exactMax=(old,u,row,rawPoint)=>!old||u>BigInt(old.units_2pow_minus1074)?{units_2pow_minus1074:String(u),display_point:rawPoint,position:row[0],view:row[1],target:row[2]}:old;
for(const row of P.rows){need(Array.isArray(row)&&row.length===11,"precision_row_width");const [p,v,t,gr,gh,cr,ch,ar,astr,ec,ek]=row;
need(Number.isInteger(p)&&p>=0&&p<25&&Number.isInteger(v)&&v>=0&&v<24,"row_coordinate");
need(p>previous[0]||(p===previous[0]&&v>previous[1]),"row_fixed_order");previous=[p,v];
const legal=a=>Number.isInteger(a)&&((a>=0&&a<=127)||(a>=194&&a<=244)||(p>0&&a===256));
need(legal(t)&&legal(gr)&&legal(cr)&&legal(ar)&&t!==gr&&t!==cr&&t!==ar,"legal_saved_rivals");
need(typeof astr==="string"&&/^(0|-?[1-9][0-9]*)$/.test(astr),"actual_margin_integer");
const g=u64(gh),c=u64(ch),a=BigInt(astr)<<925n,castEffect=u64(ec),kernelEffect=u64(ek);
need(castEffect>=0n&&kernelEffect>=0n,"nonnegative_effect_points");
const values={generated:[g,point(gh),gr],cast:[c,point(ch),cr],actual:[a,Number(BigInt(astr))*2**-149,ar]};
for(const [label,[u,num,rival]] of Object.entries(values)){const coordinate={position:p,view:v,target:t,rival};push(global[label],u,num,coordinate);push(slots[p][label],u,num,coordinate);push(views[v][label],u,num,coordinate);}
slots[p].groups++;targets[v][p]=t;const key=p+":"+v;need(!seen.has(key),"unique_group");seen.add(key);
const pattern=[g,c,a].map(x=>x<0n?"negative":x===0n?"zero":"positive").join("/");
signs[pattern]=(signs[pattern]||0)+1;const acc=[g,c,a].map(x=>x>=gamma64?"pass":"fail").join("/");acceptancePatterns[acc]=(acceptancePatterns[acc]||0)+1;
if(g<0n&&c<0n&&a<0n)allNegative++;if(gr!==cr){genCastRivalChanges++;slots[p].rival_changes_gen_cast++}if(cr!==ar){castActualRivalChanges++;slots[p].rival_changes_cast_actual++}
maxCast=exactMax(maxCast,castEffect,row,point(ec));maxKernel=exactMax(maxKernel,kernelEffect,row,point(ek));
maxGapCast=exactMax(maxGapCast,abs(c-g),row,Math.abs(point(ch)-point(gh)));maxGapKernel=exactMax(maxGapKernel,abs(a-c),row,Math.abs(Number(BigInt(astr))*2**-149-point(ch)));
}
need(seen.size===369&&slots.reduce((s,x)=>s+x.groups,0)===369,"all369_groups");
const packetTargets=[];
for(let v=0;v<24;v++){const row=targets[v];need(row.length>1&&row.at(-1)===256&&Array.from(row.slice(0,-1)).every(x=>Number.isInteger(x)&&x>=0&&x<128),"complete_ascii_target_"+v);
const bytes=row.slice(0,-1),packet=Math.floor(v/3);need(hashBytes(bytes)===prior.root_text_repair.roots[packet][2],"target_sha_"+v);
if(v%3===0)packetTargets.push({packet,video_id:prior.root_text_repair.roots[packet][0],bytes:bytes.length,text:bytes.map(x=>String.fromCharCode(x)).join(""),hex:bytes.map(x=>x.toString(16).padStart(2,"0")).join("")});
else need(same(row,targets[v-v%3]),"target_shared_views_"+v);
need(BigInt(A.reconstructed_trial[v][4])<<925n===BigInt(views[v].actual.min.units_2pow_minus1074),"actual_probe_margin_min_"+v);
}

const decodeSummary={};for(const label of ["initial","soft","reconstructed_trial"]){const rows=A[label];need(rows.length===24,"probe24_"+label);for(let v=0;v<24;v++){need(rows[v].length===6&&rows[v][0]===v&&/^[0-9a-f]{64}$/.test(rows[v][1]),"probe_shape_"+label+"_"+v);const hex=rows[v][2];need(/^(?:[0-9a-f]{2})*$/.test(hex),"payload_hex");const bytes=hex.match(/../g)?.map(x=>parseInt(x,16))||[];need(hashBytes(bytes)===rows[v][3],"payload_sha_"+label+"_"+v);need(rows[v][5]===(hex===packetTargets[Math.floor(v/3)].hex),"probe_match_"+label+"_"+v);}
decodeSummary[label]={target_equal:rows.filter(x=>x[5]).length,unique_payload_hex:[...new Set(rows.map(x=>x[2]))],all_gamma_passed_views:views.filter((q,v)=>label==="reconstructed_trial"?BigInt(q.actual.min.units_2pow_minus1074)>=gamma64:BigInt(rows[v][4])>=gamma32).map((q)=>q.view)};}
for(const label of ["generated_prefix_decodes","cast_parameters_prefix_decodes"]){const rows=P[label];need(rows.length===24,"prefix24_"+label);for(let v=0;v<24;v++){need(rows[v].view===v&&typeof rows[v].eos_within_exported_25_slots==="boolean","prefix_shape_"+v);need(rows[v].target_equal===(rows[v].eos_within_exported_25_slots&&rows[v].payload_or_unfinished_prefix_hex===packetTargets[Math.floor(v/3)].hex),"prefix_match_"+label+"_"+v);}decodeSummary[label]={target_equal:rows.filter(x=>x.target_equal).length,eos_observed:rows.filter(x=>x.eos_within_exported_25_slots).length,unique_payload_hex:[...new Set(rows.map(x=>x.payload_or_unfinished_prefix_hex))]};}
const spectra={};for(const label of ["initial","soft"]){need(G[label].length===26,"svd26_"+label);spectra[label]=G[label].map((row,k)=>{need(row.position===k-1,"svd_order_"+label+"_"+k);const active=k===0?Array.from({length:24},(_,i)=>i):targets.flatMap((x,v)=>k-1<x.length?[v]:[]);need(same(row.active_views,active)&&same(row.shape,[active.length,17]),"svd_shape_"+label+"_"+k);
const ss=row.singular_values_f64_bits.map(u64),th=u64(row.threshold_f64_bits);need(ss.length===Math.min(active.length,17)&&ss.every(x=>x>=0n)&&ss.every((x,i)=>i===0||ss[i-1]>=x),"svd_values_"+label+"_"+k);need(row.numerical_rank===ss.filter(x=>x>th).length,"svd_numerical_rank_"+label+"_"+k);
return{position:row.position,shape:row.shape,numerical_rank:row.numerical_rank,condition_display:row.condition_f64_bits===null?null:point(row.condition_f64_bits),condition_bits:row.condition_f64_bits,largest_singular_display:point(row.singular_values_f64_bits[0]),smallest_singular_display:point(row.singular_values_f64_bits.at(-1)),threshold_bits:row.threshold_f64_bits};});}
need(G.rank_is_numerical_not_exact===true&&G.inequality_infeasibility_inferred_from_row_rank===false,"geometry_scope");
need(P.f64_gap_is_a_point_diagnostic_not_rigorous_real_enclosure===true,"precision_point_scope");
const output={schema:"hepta.three-root-linear-diagnostic.actual-json-analysis.v1",source_package:"39aba789249c26e47653709344cf09df62c2314b",received_json_only:Object.values(identities),received_binary_arrays:false,normal_H_terminal_raw_received_here:false,root_reported_job:"1a28e159559-774e-86d3",declared_artifact_bytes:byteSum+identities.result.bytes,received_json_bytes:Object.values(identities).reduce((s,x)=>s+x.bytes,0),reconstruction_matches_historical_fields:true,
scope:{candidate_execution:false,AST:false,H_calls:0,model_calls:0,projection_rerun:false,SVD_rerun:false,exact_parameter_dot_recomputed:false,source_parameter_arithmetic:new String("not yet recomputed; binary arrays pending").toString(),reported_F64_points_are_exact_real_dot_proof:false,all33_original_bytes_received:false},
checks_count:checks.length,checks,finite_scalar_words_checked:scalarWords,targets:packetTargets,stage_totals:global,sign_patterns:signs,acceptance_patterns:acceptancePatterns,all_three_negative_groups:allNegative,rival_changes:{generated_to_cast:genCastRivalChanges,cast_to_actual:castActualRivalChanges},max_reported_parameter_cast_effect:maxCast,max_reported_kernel_effect:maxKernel,max_reported_gap_change_generated_to_cast:maxGapCast,max_reported_gap_change_cast_to_actual:maxGapKernel,decode_summary:decodeSummary,by_slot:slots,by_view:views,spectra,
historical_solver:{sweeps:T.sweeps_completed,updates:T.halfspace_updates,groups:T.groups_visited,competitors:T.constraints_scanned,box_calls:T.box_projection_calls,box_active_clips_unknown:true,ball_rescales:T.ball_rescales,reported_edit_norm_point:point(T.generation_edit_norm_f64_bits),reconstruction_cpu_point:point(T.solver_cpu_seconds_f64_bits),reconstruction_wall_point:point(T.solver_wall_seconds_f64_bits)},
pending:["full raw feature and parameter bytes","exact real dot and point arithmetic decomposition","bias and normal-coupling geometry","necessary original-space radius bounds","normal H terminal raw identity and full33 reception"]};
return output;
})