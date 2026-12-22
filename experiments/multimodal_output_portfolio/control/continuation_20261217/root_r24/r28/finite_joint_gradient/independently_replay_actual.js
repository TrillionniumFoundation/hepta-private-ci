function independentlyReplayActualFiniteJoint(input) {
"use strict";
let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error("independent actual native: "+m);};
const I=new Function(input.integrity)();
need(I.pinText(input.integrity).git_blob==="ecfc9c63df9f85c23432d86c4249f37f9a4b88d6","fixed integrity source");
need(I.pinText(input.map).git_blob==="26c8f8482645a505dbd1eec599caaa95196c24ae","whole original replay map");
const m=JSON.parse(input.map),texts={};
for(const[k,p]of Object.entries(m.inputs)){need(JSON.stringify(I.pinText(input[k]))===JSON.stringify(p),"whole original "+k);texts[k]=input[k];}
for(const k of ["receiver","files","expected"])need(JSON.stringify(I.pinText(input[k]))===JSON.stringify(m[k]),"whole supplied "+k);
texts.files=JSON.parse(input.files);
const R=eval("("+input.receiver+")")(I),verified=R.verify(texts),raw=JSON.stringify(verified,null,2)+"\n";
need(raw===input.expected,"complete113585B acceptance exactly identical");
const cfg=JSON.parse(input.input),report=JSON.parse(input.result),status=JSON.parse(input.status),request=JSON.parse(input.request);
need(verified.job_id==="1a29fa8971f-d253-d030"&&status.job_id===verified.job_id,"single original native job");
need(verified.complete_manifest_files===122&&verified.actual_file_count===72&&verified.known_input_reconstruction_count===50,"exact full original provenance counts");
need(verified.complete_logical_bytes===1651087&&Object.keys(texts.files).length===121,"complete logical byte accounting");
need(verified.actual_commands===22&&verified.unique_methods===5&&verified.method_invocations===10,"exact method/command scope");
const keys=verified.full_graphs.map(g=>[g.remaining,g.arm]);
need(JSON.stringify(keys)===JSON.stringify([[1,"mean"],[1,"implicit_cubic_q8over9"],[2,"mean"],[2,"implicit_cubic_q8over9"]]),"full Cartesian graph schedule");
const graphSummaries=[];let identicalTensorPairs=0,coordinatesAcrossGraphs=0;
for(const g of verified.full_graphs){
 need(g.model_fixture.layout.parameters===827123&&g.parameter_comparisons.length===17,"full model and input coordinates");
 need(g.model_fixture.embedding.bytes===12288,"3072 float32 input coordinates");
 need(JSON.stringify(g.external_root_weight)==="[1,8]","external factor exactly once");
 let modelBytes=0,totalCoordinates=0;
 for(const p of g.parameter_comparisons){
  const n=p.shape.reduce((a,b)=>a*b,1);
  need(p.automatic_full_words.bytes===4*n&&p.manual_full_words.bytes===4*n,"full tensor dimensions and native words");
  need(JSON.stringify(p.automatic_full_words)===JSON.stringify(p.manual_full_words),"identical recorded native automatic/manual tensor identity");
  need(p.max_absolute_error===0,"zero native maximum absolute difference");
  need(p.max_actual_magnitude>0,"nonzero each actual tensor");
  identicalTensorPairs++;totalCoordinates+=n;if(p.name!=="embedding_input")modelBytes+=4*n;
 }
 need(modelBytes===3308492&&totalCoordinates===830195,"exact complete coordinate count");
 coordinatesAcrossGraphs+=totalCoordinates;
 need(Object.keys(g.group_magnitudes).length===9&&Object.values(g.group_magnitudes).every(v=>v>0),"all nine model/input groups receive credit");
 graphSummaries.push({remaining:g.remaining,arm:g.arm,objective:g.objective,coordinates:totalCoordinates,tensor_pairs:17,max_absolute_difference:0,all_recorded_native_full_word_identities_equal:true});
}
const fd=verified.finite_differences.records;
need(fd.length===4&&verified.finite_differences.parameter_bytes_restored===true,"all original differences and restoration");
for(const r of fd){
 need(r.fixed_tolerance===0.00002&&r.absolute_error<=r.fixed_tolerance,"original frozen finite difference tolerance");
 need(r.absolute_error===Math.abs(r.centered_difference-r.analytic),"actual reported difference recomputes");
 need(Math.abs(r.analytic)>0.0001,"nontrivial shared STOP derivative");
}
need(Math.max(...fd.map(r=>r.absolute_error))===1.3007383792285054e-7,"full maximum fixed-difference error");
const negative=report.python_old_negative;
need(negative.events.filter(e=>e.event==="failure").length===3,"three observed semantic failures");
for(const e of negative.events.filter(e=>e.event==="failure"))need(e.exception_type==="AssertionError"&&e.exception_message==="TOTAL_PROBABILITY_GRAPH_DETACHED","same prespecified intentional detach failure");
for(const k of ["foundation_encoder_forward_calls","foundation_encoder_parameter_vjps","optimizer_calls"])need(verified[k]===0,"fixed zero scope "+k);
need(verified.full_parameter_gradient_words_compared_and_hashed_natively===true&&verified.full_parameter_gradient_words_received===false,"native word comparison versus received byte boundary");
need(verified.scientific_quality_or_baseline_advantage_claimed===false&&verified.TRAIN_or_EVAL_cohort===false,"not a scientific comparison/cohort");
need(verified.actual_just_fmt_exit_zero===true&&verified.selected_formatter_paths.length===0&&verified.excluded_changed_paths.length===2&&verified.post_format_tests===0,"actual formatter selection and ordering");
const test=cfg.payloads.find(p=>p.path.endsWith("/test_finite_joint_gradient.py")).content;
need(test.includes("def independent_weight_cotangents(")&&test.includes("manual = torch.autograd.grad(weights, selected, grad_outputs=cotangents, allow_unused=False)"),"independent NDU cotangents composed with same Torch model VJP");
need(test.includes("automatic = torch.autograd.grad(value / 8, selected, retain_graph=True, allow_unused=False)"),"full automatic recursive objective uses single factor");
return{schema:"hepta.finite-joint-gradient.actual-independent-replay.v1",passed:true,independent_semantic_checks:checks,full_receiver_checks:verified.checks,
receiver_count_scope:"Byte/structure/representation checks; not scientific observations, distinct training samples, or additional native tests.",
original_job:verified.job_id,full_expected_pin:I.pinText(raw),files:verified.complete_manifest_files,actual_files:72,exact_input_reconstructions:50,logical_bytes:verified.complete_logical_bytes,
graph_summaries:graphSummaries,identical_recorded_native_tensor_pairs:identicalTensorPairs,coordinates_per_graph:830195,coordinates_across_four_checks:coordinatesAcrossGraphs,
max_finite_difference_error:Math.max(...fd.map(r=>r.absolute_error)),fixed_finite_difference_tolerance:0.00002,
derivative_independence_scope:"Independent conditional second-moment/cubic cotangents and reverse DAG, composed with the same actual Torch model VJP. It is not an independently implemented low-level model AD engine.",
memory_observations:{H_requested_memory_max_bytes:request.memory_max_bytes,after_reported_ru_maxrss_bytes:report.python_after.peak_process_rss_bytes,reported_RSS_at_most_requested_cap:false,shared_page_or_enforcement_cause_assessed:false},
foundation_encoder_calls:0,foundation_encoder_parameter_vjps:0,optimizer_calls:0,quality_advantage_claimed:false,full_gradient_bytes_received:false,
H_calls_by_reviewer:0,native_or_Python_calls_by_reviewer:0,ref_changes_by_reviewer:0};
}
