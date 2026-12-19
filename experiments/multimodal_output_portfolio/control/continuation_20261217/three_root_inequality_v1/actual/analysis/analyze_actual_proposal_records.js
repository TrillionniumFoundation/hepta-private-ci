function analyzeThreeViewRecords(input, H) {
  const index=JSON.parse(input.index), manifest=JSON.parse(input.manifest), verification=JSON.parse(input.verification);
  const checks=[], rows=[], views=[];
  const need=(ok,scope)=>{checks.push({scope,passed:!!ok}); if(!ok)throw new Error(scope);};
  const f64=hex=>{const buffer=new ArrayBuffer(8),v=new DataView(buffer); for(let i=0;i<8;i++)v.setUint8(i,parseInt(hex.slice(2*i,2*i+2),16)); return v.getFloat64(0,false);};
  const bytes=hex=>Array.from(hex.match(/../g)||[],s=>parseInt(s,16));
  const margin=n=>({integer_units_2pow_minus149:n,approximate:Number(BigInt(n))/2**149});
  need(index.files.length===32,"32 selected original records");
  need(Object.keys(input.files).length===32,"exact 32 retrieved paths");
  for(const item of index.files) {
    const raw=input.files[item.path], id=H.identity(raw);
    need(id.bytes===item.bytes && id.sha256===item.sha256 && id.git_blob===item.git_blob,item.path+": exact index identity");
    need(JSON.stringify(manifest.files[item.path])===JSON.stringify({bytes:item.bytes,sha256:item.sha256}),item.path+": exact source manifest identity");
  }
  for(const path of Object.keys(input.files).filter(x=>x.endsWith("/proposal.json")).sort()) {
    const proposal=JSON.parse(input.files[path]),r=proposal.root_text_repair;
    const arm=path.split("/")[1], round=Number(path.split("/")[2].slice(6));
    const decisionPath=path.replace("/proposal.json","/decision.json"),decision=JSON.parse(input.files[decisionPath]);
    const authoritative=verification.rounds.find(x=>x.arm===arm&&x.round===round);
    need(JSON.stringify(decision)===JSON.stringify(authoritative),path+": decision equals complete verification round");
    need(proposal.old_checkpoint_sha256===decision.old_checkpoint_sha256 && proposal.candidate_checkpoint_sha256===decision.proposed_checkpoint_sha256,path+": checkpoint links");
    need(r.applied===false && r.rejection==="actual F32 legal margin or decoded target mismatch",path+": reported exact rejection");
    need(r.solver_stop==="completed_fixed_sweeps" && r.sweeps_completed===64,path+": completed fixed 64 sweeps");
    need(r.all_parameters_in_box===true && r.radius_passed_exact_f32===true && r.ball_rescales===0,path+": box radius and rescale facts");
    need(r.before.length===24 && r.after.length===24 && r.views.length===24 && r.roots.length===8,path+": fixed view/packet counts");
    need(r.root_head_calls===48 && r.root_byte_decodes===48 && r.root_initial_calls===16,path+": actual recorded probe counters");
    need(r.before.every((v,i)=>v[0]===i) && r.after.every((v,i)=>v[0]===i),path+": view ordering");
    need(r.views.every((v,i)=>v[0]===Math.floor(i/3)&&v[1]===[0,-1,1][i%3]),path+": packet x innovation ordering");
    const beforeEqual=[],afterEqual=[],gammaPassed=[],allBefore=[],allAfter=[];
    for(let i=0;i<24;i++) {
      const b=r.before[i],a=r.after[i],view=r.views[i],target=r.roots[view[0]];
      for(const [label,v] of [["before",b],["after",a]]) {
        need(H.sha256(bytes(v[2]))===v[3],path+":"+label+":"+i+": payload bytes/SHA");
        need(v[5]===(v[3]===target[2] && v[2].length===2*target[3]),path+":"+label+":"+i+": target equality/identity");
      }
      if(b[5])beforeEqual.push(i);
      if(a[5])afterEqual.push(i);
      if(BigInt(a[4])>=(1n<<141n))gammaPassed.push(i);
      allBefore.push(margin(b[4]));allAfter.push(margin(a[4]));
      views.push({arm,round,view_index:i,packet_index:view[0],video_id:target[0],innovation:view[1],target_sha256:target[2],target_bytes:target[3],private_feature_f32_sha256:view[2],before:{head_f32_sha256:b[1],payload_hex:b[2],payload_sha256:b[3],minimum_margin:margin(b[4]),target_equal:b[5]},after:{head_f32_sha256:a[1],payload_hex:a[2],payload_sha256:a[3],minimum_margin:margin(a[4]),target_equal:a[5]}});
    }
    const slotRows=r.solver_slots.map(s=>({position:s[0],active_views:s[1],groups_visited:s[2],halfspace_updates:s[3],maximum_projected_deficit_f64_bits:s[4],maximum_projected_deficit_approximate:f64(s[4])}));
    need(slotRows.length===25 && slotRows.every((x,i)=>x.position===i && x.groups_visited===64*x.active_views),path+": slot count/64 sweeps");
    need(slotRows.reduce((a,x)=>a+x.groups_visited,0)===r.groups_visited && slotRows.reduce((a,x)=>a+x.halfspace_updates,0)===r.halfspace_updates,path+": slot totals");
    need(BigInt(r.edit_squared_integer_units_2pow_minus298)<=BigInt(r.radius_squared_integer_bound),path+": exact recorded edit radius comparison");
    rows.push({arm,round,proposal_identity:H.identity(input.files[path]),decision_identity:H.identity(input.files[decisionPath]),rejection:r.rejection,solver_stop:r.solver_stop,applied:r.applied,box:r.all_parameters_in_box,radius:r.radius_passed_exact_f32,ball_rescales:r.ball_rescales,before_target_equal:beforeEqual,after_target_equal:afterEqual,after_gamma_pass:gammaPassed,after_unique_payload_hex:[...new Set(r.after.map(v=>v[2]))],before_minimum_approximate:Math.min(...allBefore.map(x=>x.approximate)),before_maximum_approximate:Math.max(...allBefore.map(x=>x.approximate)),after_minimum_approximate:Math.min(...allAfter.map(x=>x.approximate)),after_maximum_approximate:Math.max(...allAfter.map(x=>x.approximate)),edit_squared_integer_units_2pow_minus298:r.edit_squared_integer_units_2pow_minus298,radius_squared_integer_bound:r.radius_squared_integer_bound,generation_edit_norm_f64_bits:r.generation_edit_norm_f64_bits,generation_edit_norm_approximate:f64(r.generation_edit_norm_f64_bits),solver_cpu_seconds_approximate:f64(r.solver_cpu_seconds_f64_bits),solver_wall_seconds_approximate:f64(r.solver_wall_seconds_f64_bits),soft_text_parameter_sha256:r.soft_text_parameter_sha256,trial_text_parameter_sha256:r.trial_text_parameter_sha256,groups_visited:r.groups_visited,constraints_scanned:r.constraints_scanned,halfspace_updates:r.halfspace_updates,slots:slotRows,ce_passed:decision.gate.strictly_accepted,content_passed:decision.content_gate.content_gate_passed,committed:decision.committed,proposed_checkpoint_sha256:decision.proposed_checkpoint_sha256,retained_checkpoint_sha256:decision.retained_checkpoint_sha256});
  }
  need(rows.length===16 && views.length===384,"16 proposals / 384 before-after view pairs");
  need(rows.every(x=>JSON.stringify(x.after_target_equal)==="[21,22,23]"&&JSON.stringify(x.after_gamma_pass)==="[21,22,23]"),"all successful target/margin views are the final packet's three views");
  need(rows.every(x=>x.after_unique_payload_hex.length===1&&x.after_unique_payload_hex[0]==="6f70656e20667269646765"),"all 384 discarded-trial decodes equal open fridge");
  need(rows.every(x=>x.before_target_equal.length===0),"zero before-probe target matches");
  return {schema:"hepta.three-root-actual-proposal-analysis.v2",original_index:H.identity(input.index),source_manifest:H.identity(input.manifest),verification:H.identity(input.verification),counts:{original_records:32,proposals:16,before_views:384,after_views:384,before_matches:0,after_matches:48,after_mismatches:336},rows,views,checks,
  limits:{candidate_executed:false,model_imported:false,new_scoring:false,per_position_final_margins_saved:false,full_features_or_logits_saved_in_original_proposals:false,trial_parameters_saved_in_original_checkpoints:false,maximum_projected_deficit_is_historical_visited_maximum_not_final_residual:true,f32_rounding_cause_established:false,infeasibility_established:false}};
}
