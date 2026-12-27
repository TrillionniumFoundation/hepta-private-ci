function(e){
 const c=eval("("+load("rootCodec85")+")")(),canonical=eval("("+load("root188_canonical")+")");
 const same=(a,b)=>canonical(a)===canonical(b),pin=t=>({bytes:c.enc(t).length,sha256:c.sha(c.enc(t))});
 const ckCounts={},failures=[];function ck(name,ok){ckCounts[name]=(ckCounts[name]||0)+1;if(!ok)failures.push(name);}
 const o=e.originals,p={};for(const[n,v]of Object.entries(o))p[n]=c.parse(v.utf8);
 const st=e.status,j=e.job,s=c.parse(e.stdout),mf=p["OUTPUT_MANIFEST.json"],a=p["ADAPTER_RESULT.json"],r=p["RESULT.json"],ss=p["SCIENCE_STATE.json"],summary=p["SUMMARY.json"],rt=p["RUNTIME_OBSERVATIONS.json"];
 ck("original_H0",st.job_id===j.id&&j.host==="rog"&&st.state==="succeeded"&&st.exit_code===0);
 ck("complete_durable_terminal",st.output_complete&&st.output_durable&&st.terminal_publication_confirmed&&!st.timed_out&&!st.cancelled&&!st.automatic_retry);
 ck("original_complete_logs",st.log_bytes.stdout.seen===st.log_bytes.stdout.stored&&st.log_bytes.stdout.stored===pin(e.stdout).bytes&&same(e.stdoutPin,pin(e.stdout))&&st.log_bytes.stderr.seen===0&&st.log_bytes.stderr.stored===0&&["stdout","stderr"].every(n=>st.log_synced[n]&&st.log_errors[n]===null&&!st.log_truncated[n]));
 ck("terminal_success",s.schema==="hepta.fit64.single-cross-parameter-terminal-summary.v1"&&s.passed===true&&s.cross_parameter_acceptance===true&&s.first_error===null&&s.late_output_error===null&&s.cleanup_errors.length===0&&s.complete_outputs===32);
 ck("one_actual_core",s.core_attempts===1&&s.core_returns===1&&s.core_complete===true&&s.typed_export_attempts===8&&s.typed_export_returns===8&&s.complete_export_groups===8&&s.readout_complete===true&&s.matching_keys===88);
 for(const k of ["CALTEST_read","new_fits","new_flow","new_model_calls","new_oracle","new_rollouts","new_teacher","old_P_estimator_steps"])ck("zero_extra_science",s[k]===0);
 ck("late_IO_closed_and_bounded",s.io_after_all_output_readbacks.opens===328&&s.io_after_all_output_readbacks.closes===328&&s.io_after_all_output_readbacks.fsync_calls===65&&s.io_after_all_output_readbacks.read_requested_bytes<=512*1024**2&&s.io_after_all_output_readbacks.write_bytes<=32*1024**2&&s.elapsed_seconds<120);
 ck("32_original_files",Object.keys(o).length===32&&Object.keys(mf.members).length===31&&mf.incomplete_names.length===0&&mf.unobserved_names.length===0&&Object.keys(o).every(n=>n==="OUTPUT_MANIFEST.json"||n in mf.members));
 for(const[n,v]of Object.entries(o)){ck("full_original_bytes_SHA",same(pin(v.utf8),{bytes:v.bytes,sha256:v.sha256}));if(n!=="OUTPUT_MANIFEST.json")ck("manifest_exact_full_output",same(pin(v.utf8),mf.members[n]));}
 ck("exact_write_sum",Object.values(o).reduce((z,v)=>z+v.bytes,0)===s.io_after_all_output_readbacks.write_bytes);
 ck("result_success",r.passed===true&&r.cross_parameter_acceptance===true&&r.first_error===null&&r.late_output_error===null&&r.errors.length===0&&r.cleanup_errors.length===0&&r.runtime_changed===false);
 for(const[before,after,count]of [["source_before","source_after",18],["saved_inputs_before","saved_inputs_after",2],["original_evidence_before","original_evidence_after",2],["parent_sidecars_before","parent_sidecars_after",3]]){
  ck("whole_before_after_"+before,Object.keys(r[before]).length===count&&same(r[before],r[after]));
 }
 ck("actual_authority_unchanged",same(r.authority_before,r.authority_after)&&same(r.authority_before.pin,e.authorityPin)&&r.source_publication===e.sourcePublication);
 for(const[n,v]of Object.entries(e.payloads))if(n.startsWith("source/"))ck("source_matches_frozen_full_bytes",same(r.source_before[n.slice(7)]?.pin,pin(v.content)));
 const input=c.parse(e.payloads["source/INPUTS.json"].content);
 for(const[n,v]of Object.entries(input.saved))ck("original_input_pin",same(r.saved_inputs_before[n]?.pin,v.pin));
 for(const[n,v]of Object.entries(input.policy_evidence))ck("original_evidence_pin",same(r.original_evidence_before[n]?.pin,v));
 for(const[n,v]of Object.entries(e.authority.accepted_policy.files))ck("original_parent_sidecar_pin",same(r.parent_sidecars_before[n]?.pin,v));
 const runtimeFields=["executable","version","byteorder","nice","isolated","no_site","dont_write_bytecode","path","modules","existing_cached","mapped_files","files","file_bytes"];
 ck("complete_current_runtime",rt.same===true&&rt.before.complete===true&&rt.after.complete===true&&rt.prior_MiniLM_catalog_admitted===false&&same(p["RUNTIME_BEFORE.json"],rt.before));
 for(const k of runtimeFields)ck("runtime_same_"+k,same(rt.before[k],rt.after[k]));
 ck("output_state_links",same(r.science_state,{name:"SCIENCE_STATE.json",...mf.members["SCIENCE_STATE.json"]})&&same(r.runtime_observations,{name:"RUNTIME_OBSERVATIONS.json",...mf.members["RUNTIME_OBSERVATIONS.json"]})&&same(ss.adapter_record,{name:"ADAPTER_RESULT.json",...mf.members["ADAPTER_RESULT.json"]})&&ss.partial_adapter===null);
 ck("science_result_links",r.science.attempts===1&&r.science.returns===1&&r.science.complete&&same(r.science.summary,summary)&&same(ss.summary,summary)&&same(r.science.input_join,ss.input_join));
 ck("core_completed",a.complete===true&&a.first_error===null&&a.write_intent===null&&a.extended_parameter_checks_passed===true&&a.stage==="readout_complete");
 ck("original_quantizer_once",a.quantizer_attempts===1&&a.quantizer_returns===1&&a.certificate_attempts===1&&a.certificate_returns===1);
 ck("all_eight_export_groups",a.export_attempts===8&&a.export_returns===8&&a.complete_export_groups===8&&a.export_rows.length===8&&Object.keys(a.artifacts).length===24);
 const cand=e.candidate,W=cand.weights_q24,B=cand.bias_q24,Q=16777216n;
 const f64=x=>{const bytes=new Uint8Array(8);new DataView(bytes.buffer).setFloat64(0,x,true);return Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");};
 ck("dyadic_master_words",same(a.parameter_admission.exact_master_f64_le,W.map(row=>row.map(v=>f64(v/Number(Q)))))&&same(a.parameter_admission.bias_master_f64_le,B.map(v=>f64(v/Number(Q))))&&same(a.parameter_admission.F64_conversion_error,["0","1"]));
 const identities=c.parse(e.payloads["source/HEAD_IDENTITIES.json"].content),roles=["emit","left","right","abstain"];
 const provenance={dataset_manifest_sha256:input.original_common_clock_manifest.sha256,training_source_sha256:e.sourceFreeze.sha256,training_result_sha256:e.candidatePin.sha256,objective_sha256:pin(e.payloads["source/PARAMETER_CONTRACT.json"].content).sha256,normalization_sha256:pin(e.payloads["source/PARAMETER_CONTRACT.json"].content).sha256,numeric_epoch_sha256:mf.members["RUNTIME_BEFORE.json"].sha256};
 for(let ac=0;ac<4;ac++){
  const squares=[0,1].map(side=>W.slice(side*384,(side+1)*384).reduce((v,row)=>v+BigInt(row[ac])**2n,0n)),l1=W.slice(768).reduce((v,row)=>v+BigInt(Math.abs(row[ac])),0n);
  ck("independent_original_C",squares.every(v=>v<=2097120n**2n)&&l1<=8388480n&&BigInt(Math.abs(B[ac]))<=2097120n);
  const declared=a.parameter_admission.all_integer_C_checks[ac];
  ck("actual_C_record",declared.action===ac&&same(declared.side_squared_codes,squares.map(Number))&&declared.control_l1_codes===Number(l1)&&declared.bias_abs_code===Math.abs(B[ac]));
  ck("all_control_codes_exact",same(a.critic_q24.control[ac],{weights_q24:W.slice(768).map(row=>row[ac]),bias_q24:B[ac]}));
  ck("zero_coefficient_error",same(a.quantization_certificate.actions[ac].coefficient_l1_error,["0","1"]));
  for(let side=0;side<2;side++){
   const base="CRITIC_"+roles[ac]+"_"+["left","right"][side],m=p[base+"_MASTER.json"],h=p[base+"_HEAD.json"],v=p[base+"_EXPORT.json"],weights=W.slice(side*384,(side+1)*384).map(row=>row[ac]),role="critic-"+roles[ac]+"-"+["left","right"][side];
   ck("actual_master_exact_parameters",m.schema==="hepta.english384.linear-master.v1"&&m.role===role&&same(m.weights_f64_le,weights.map(z=>f64(z/Number(Q))))&&m.bias_f64_le==="0000000000000000"&&same(m.provenance,provenance));
   ck("actual_typed_head_exact_parameters",h.schema==="hepta.sequence-reader.head.v1"&&h.modality==="text"&&h.attention==="causal"&&same(h.query_q24,Array(384).fill(0))&&same(h.key_q24,Array(384).fill(0))&&same(h.value_q24,weights)&&same(h.local_q24,weights)&&h.bias_q24===0&&Object.keys(identities).every(k=>h[k]===identities[k]));
   ck("actual_export_receipt",v.schema==="hepta.english384.head-export.v1"&&v.role===role&&same(v.master,mf.members[base+"_MASTER.json"])&&same(v.head,mf.members[base+"_HEAD.json"])&&same(v.provenance,provenance)&&same(v.identity,identities)&&v.dimension===384&&v.weight_errors.length===384&&v.weight_errors.every(x=>x.numerator==="0")&&v.bias_error.numerator==="0");
   ck("parsed_typed_value_sent_to_reader",same(a.critic_q24.heads_q24[ac][side],h.value_q24));
   for(const part of ["MASTER","HEAD","EXPORT"]){const n=base+"_"+part+".json";ck("export_artifact_receipt_link",same(a.artifacts[n],{name:n,...mf.members[n]})&&same(ss.outputs[n],a.artifacts[n]));}
  }
 }
 ck("original_clip_and_scale",same(a.critic_q24.normalized_value_clip_q24,[-1048576,1048576])&&a.critic_q24.utility_scale===64);

 const branch=e.branch,graph=e.graph,registry=branch.oracle_result.policy_key_registry;
 const expected=new Map(),gidToId=new Map(),ordered=[],fixture=new Map(e.fixture.rows.map(row=>[row.key_id,row]));
 const canKey=n=>canonical({schema:"hepta.fit64.queried-native-slot-table.v1",query_input_q24:n.query_input_q24,legal:n.legal}).slice(0,-1);
 for(const[gid,n]of Object.entries(branch.oracle_result.selected_policy.nodes)){
  if(n.kind!=="choice")continue;
  const gn=graph.nodes[gid],raw=canKey(gn),binding=registry.find(z=>z.canonical_public_key===raw),sha=pin(raw).sha256;
  ck("original_full_key_registry_join",!!binding&&(!expected.has(sha)||expected.get(sha).raw===raw));
  if(!binding)continue;
  const fr=fixture.get(binding.key_id);
  ck("full_frozen_fixture_join",!!fr&&same(fr.query_input_q24,gn.query_input_q24)&&same(fr.legal,gn.legal)&&fr.desired_slot===Number(n.selected_action)&&fr.audit_original_choice_gid===gid);
  expected.set(sha,{gid,node:gn,target:Number(n.selected_action),raw,id:binding.key_id});gidToId.set(gid,binding.key_id);
 }
 const seen=new Set(),actionCounts={0:0,1:0,2:0,3:0};let minMargin=null,scoreClips=0,maxCrossNumerator=0n,maxMixed=0n;
 const round=(v,d)=>{const sign=v<0n?-1n:1n,abs=v<0n?-v:v;let q=abs/d,rest=abs%d;if(2n*rest>d||(2n*rest===d&&q%2n))q++;return sign*q;};
 const abs=v=>v<0n?-v:v,clip=(v,b)=>v< -b?-b:v>b?b:v;
 const independentlyRecomputed=[];
 for(const row of a.readout.rows){
  const x=expected.get(row.canonical_key_sha256);ck("one_original_reachable_key",!!x&&!seen.has(row.canonical_key_sha256));if(!x)continue;seen.add(row.canonical_key_sha256);
  ck("actual_row_identity",row.audit_key_id===x.id&&row.desired_slot===x.target&&row.complete&&row.head_projections_returned&&row.control_returned&&row.cross_reader_returned&&row.index===independentlyRecomputed.length);
  const input=x.node.query_input_q24,projections=[],base=[],mixed=[],scores=[];
  for(let ac=0;ac<4;ac++){
   const sides=[0,1].map(side=>{let dot=0n;for(let k=0;k<384;k++)dot+=BigInt(W[side*384+k][ac])*BigInt(input[side*384+k]);return clip(round(dot,Q),8n*Q);});
   let control=BigInt(B[ac])*Q;for(let k=768;k<800;k++)control+=BigInt(W[k][ac])*BigInt(input[k]);
   projections.push(sides.map(Number));base.push(sides[0]+sides[1]+round(control,Q));
  }
  const left=BigInt(projections[1][0]),right=BigInt(projections[1][1]),product=(left+8192n)*(right+8192n),num=7n*product,J=-round(num,131072n);
  maxCrossNumerator=abs(num)>maxCrossNumerator?abs(num):maxCrossNumerator;
  for(let ac=0;ac<4;ac++){const z=base[ac]+(ac===1?J:ac===2?-J:0n),clipped=clip(z,Q/16n);mixed.push(Number(z));scores.push(Number(clipped*16384n));if(z!==clipped)scoreClips++;if(abs(z)>maxMixed)maxMixed=abs(z);}
  const cross=row.cross;
  ck("independent_cross_trace",cross.complete&&cross.correction_returned&&cross.returned_score_words===4&&BigInt(cross.left_q24)===left&&BigInt(cross.right_q24)===right&&BigInt(cross.product_q48)===product&&BigInt(cross.scaled_numerator)===num&&BigInt(cross.correction_q24)===J);
  ck("independent_base_mixed_clip_trace",same(cross.actions,mixed.map((v,ac)=>({action:ac,base_q24:Number(base[ac]),mixed_q24:v,clipped_q24:Number(clip(BigInt(v),Q/16n))}))));
  const legal=x.node.legal,max=Math.max(...scores.filter((_,ac)=>legal[ac])),ties=scores.flatMap((v,ac)=>legal[ac]&&v===max?[ac]:[]),selected=ties.length===1?ties[0]:3;
  ck("independent_actual_integer_arithmetic",same(row.projections_q24,projections)&&same(row.scores_q32,scores)&&same(row.ties,ties));
  ck("same_original_selected_slot",selected===x.target&&row.selected===selected&&row.matches===true);
  ck("unique_maximum",ties.length===1);
  const margin=mixed[selected]-Math.max(...mixed.filter((_,ac)=>legal[ac]&&ac!==selected));minMargin=minMargin===null?margin:Math.min(minMargin,margin);
  actionCounts[selected]++;ordered.push(x.raw);
  independentlyRecomputed.push({key_id:x.id,gid:x.gid,canonical_key_sha256:row.canonical_key_sha256,projections_q24:projections,base_q24:base.map(Number),interaction_q24:Number(J),mixed_q24:mixed,scores_q32:scores,legal,ties,selected,desired_slot:x.target,margin_q24:margin});
 }
 ck("all88_complete_keys",a.readout.complete&&a.readout.all_selected_slots_match&&a.readout.matching_keys===88&&a.readout.mismatch_keys.length===0&&seen.size===88&&expected.size===88&&fixture.size===88);
 ck("minimum_margin3890",minMargin===3890&&scoreClips===0);
 ck("actual_work_ledger",same(a.readout.work,{attention_pairs:704,control_multiplies:11264,control_returns:352,critic_value_clips:0,cross_calls:88,cross_products:88,cross_projection_reads:176,cross_rne_calls:88,cross_scale_multiplies:88,cross_score_adjustments:176,cross_shift_adds:176,head_attempts:704,head_returns:704,projection_multiplies:1081344})&&a.readout.score_words===352&&a.cross_attempts===88&&a.cross_returns===88&&s.single_cross_attempts===88&&s.single_cross_returns===88);
 ck("same_full_key_order",pin(canonical(ordered).slice(0,-1)).sha256===ss.input_join.full_key_order_sha256);
 const join=ss.input_join,prior=e.branchReview;
 ck("same_selected_original_closure",join.complete&&join.primary_keys===88&&join.structural_choice_nodes===240&&join.selected_original_nodes===420&&join.terminal_world_mass===64&&Object.values(join.active_choice_gids).flat().length===88&&Object.entries(join.active_choice_gids).every(([id,gids])=>gids.every(gid=>gidToId.get(gid)===Number(id))));
 ck("full_EP11_witness_value_risk_join",same(join.prior_value_enclosure,prior.constrained_EP11_enclosure)&&same(join.prior_gain_vs_free_cheap_EP11,prior.gain_vs_free_cheap_EP11)&&same(join.root_risk_mass,[10,11])&&prior.accepted===true&&Object.values(prior.selected_reachable_counts).reduce((x,y)=>x+y,0)===485);
 ck("frozen_source_binding",same(a.source_binding.candidate,e.candidatePin)&&same(a.source_binding.source_freeze,e.sourceFreeze)&&same(a.source_binding.old_policy,input.saved["ADAPTER_RESULT.json"].pin)&&same(a.source_binding.graph,input.saved["COMMON_CLOCK_GRAPH.json"].pin)&&same(a.source_binding.old_public_fixture,pin(e.payloads["source/ROOT_OLD_POLICY_VALIDATION_INPUTS.json"].content)));
 ck("fixed_cross_constants",same(a.single_cross_constants,{response_scale:256,shift_q24:8192,signed_numerator:-7,inner_numerator:7,denominator:131072,correction_abs_bound:962190118400,mixed_abs_bound:962469039616,mixed_guard_basis:"full head clip plus unshrunk control bound5Q/8"}));
 const headAbs=8n*Q,shiftAbs=headAbs+8192n,numeratorAbs=7n*shiftAbs*shiftAbs,correctionAbs=(numeratorAbs+131071n)/131072n,mixedAbs=2n*headAbs+5n*Q/8n+correctionAbs;
 ck("whole_head_domain_wide_bound",numeratorAbs===126116183198924800n&&numeratorAbs<2n**57n&&correctionAbs===962190118400n&&mixedAbs===962469039616n&&mixedAbs<2n**48n&&maxCrossNumerator<=numeratorAbs&&maxMixed<=mixedAbs);
 ck("fixed_class_and_scope_preserved",a.original_additive_reader_class===false&&s.original_additive_reader_class===false&&r.old_additive_obstruction_preserved===true&&r.original_negative_quality_preserved===true&&a.old_affine_certificate_is_not_a_general_cross_error_bound===true&&a.new_reader_fee_admission===false&&s.same_fee_clock_requires_extended_service_admission===true);
 ck("no_unrequested_scope_upgrade",s.Rust_or_Cell_execution===false&&s.production_adopted===false&&s.raw_query_score_identity_claimed===false&&s.critic_value_calibration_claimed===false);
 const accepted=failures.length===0;
 return{schema:"hepta.root.single-cross-k256-actual-review.v1",accepted,check_count:Object.values(ckCounts).reduce((x,y)=>x+y,0),checks:ckCounts,failures,H:{host:j.host,job_id:j.id,request_digest:j.request_digest,exit_code:st.exit_code,complete:st.output_complete,durable:st.output_durable,terminal_confirmed:st.terminal_publication_confirmed},source_publication:e.sourcePublication,source_freeze:e.sourceFreeze,output_count:32,output_bytes:Object.values(o).reduce((x,v)=>x+v.bytes,0),actual_reader_inputs:88,actual_typed_exports:8,action_counts:actionCounts,minimum_margin_q24:minMargin,actual_work:a.readout.work,actual_elapsed_seconds:s.elapsed_seconds,actual_new_fits:0,actual_new_oracle:0,actual_new_encoder:0,actual_extended_parameter_model_realized:accepted,conditional_saved_graph_value:accepted?prior.constrained_EP11_enclosure:null,conditional_saved_graph_risk_mass:accepted?[10,11]:null,conditional_gain_vs_free_cheap_EP11:accepted?prior.gain_vs_free_cheap_EP11:null,nominal_fee_and_clock_admitted:false,live_Rust_or_Cell_executed:false,production_adopted:false,rows:independentlyRecomputed,scope:"Original fixed K256 source; eight typed exports and all 88 selected public-key calls exactly checked. The cross combiner extends the original additive reader. Saved graph path/value transfer is conditional on unchanged registered service, cost, clock and information. Original additive obstruction and original negative results remain. This fixed export/readout elapsed time does not measure training or end-to-end inference speed."};
}
