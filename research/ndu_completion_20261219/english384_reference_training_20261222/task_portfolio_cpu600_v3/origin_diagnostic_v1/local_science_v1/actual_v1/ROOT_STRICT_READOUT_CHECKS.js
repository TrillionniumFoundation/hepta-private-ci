"use strict";
function verifyRootTaskExtra(h,e) {
  const checks=[],work={retained_dot_multiplies:0,retained_RNE:0,score_rows:0};
  const ck=(name,ok)=>{checks.push({name,passed:!!ok});if(!ok)throw Error(name);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const parse=s=>h.losslessJSON(s), pin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(s)});
  const rows=[];
  try {
    const request=parse(e.prepare_request),start=parse(e.prepare_start),
      wait=parse(e.prepare_wait),read=parse(e.prepare_read),p=parse(read.stdout.text);
    ck("prepare_frozen_request",same(request,e.frozen_request));
    ck("prepare_new_job",!start.reused&&start.job.id===e.prepare_identity.job_id
      &&start.job.request_digest===e.prepare_identity.request_digest);
    ck("prepare_arguments",same(start.job.args,request.args)&&start.job.executable===request.executable);
    ck("prepare_host_cwd_env",start.job.host===request.host&&start.job.cwd===request.cwd
      &&same(start.job.env_keys,Object.keys(request.env)));
    ck("prepare_key",start.job.idempotency_key===request.idempotency_key);
    ck("prepare_H0",wait.job_id===start.job.id&&wait.exit_code===0&&wait.state==="succeeded"
      &&wait.output_complete&&wait.output_durable&&wait.terminal_publication_confirmed
      &&!wait.cancelled&&!wait.timed_out&&!wait.automatic_retry);
    ck("prepare_read_id",read.job_id===start.job.id);
    for(const name of ["stdout","stderr"]){
      const s=read[name],b=h.unhex(s.bytes_hex);
      ck("prepare_"+name+"_raw",s.offset===0&&s.eof&&s.next_offset===s.size
        &&b.length===s.size&&h.unutf8(b)===s.text&&s.text===e.prepare_streams[name]);
      ck("prepare_"+name+"_durable",wait.log_bytes[name].seen===s.size
        &&wait.log_bytes[name].stored===s.size&&wait.log_synced[name]
        &&!wait.log_truncated[name]&&wait.log_errors[name]===null);
    }
    ck("prepare_schema_complete",p.schema==="hepta.task-local-qualification.preparation-result.v1"
      &&p.complete&&p.first_error===null&&p.close_errors.length===0&&p.created_root);
    ck("prepare_root",p.root===e.root);
    ck("prepare_two_passes",p.files.length===2);
    for(let i=0;i<2;i++){
      const f=p.files[i]["local_qualification.py"];
      ck("prepare_pass_"+i+"_pin",f.bytes===e.driver_pin.bytes&&f.sha256===e.driver_pin.sha256);
      ck("prepare_pass_"+i+"_metadata",f.metadata.length===9&&f.metadata[6]===f.bytes
        &&same(f.metadata,p.files[0]["local_qualification.py"].metadata));
    }
    const w=p.writes["local_qualification.py"];
    ck("prepare_write_complete",w.complete&&w.written_bytes===e.driver_pin.bytes
      &&same(w.intended,[e.driver_pin.bytes,e.driver_pin.sha256]));
    ck("prepare_one_syntax",p.syntax.attempts===1&&p.syntax.returns===1&&p.module_definition_exec===0);
    ck("prepare_no_science",p.scientific_calls===0&&p.Router_calls===0&&p.cloud_calls===0);
    ck("prepare_io",p.work.opens===8&&p.work.closes===8&&p.work.open_attempts===8
      &&p.work.close_attempts===8&&p.work.read_returned_bytes===2*e.driver_pin.bytes
      &&p.work.written_bytes===e.driver_pin.bytes&&p.work.fsync_attempts===3);
    ck("prepare_stdin",same(pin(request.stdin),e.input_pin)&&p.work.stdin_bytes===e.input_pin.bytes);
    const packets=parse(e.logical["TASK_PACKET_RETURNS.json"]),Q=16777216n;
    const left=parse(e.logical["TASK_HEAD_left.json"]),right=parse(e.logical["TASK_HEAD_right.json"]);
    const weights=left.value_q24;
    ck("shared_head_weights",weights.length===384&&same(weights,left.local_q24)
      &&same(weights,right.value_q24)&&same(weights,right.local_q24));
    ck("zero_attention_bias",left.query_q24.every(x=>x===0)&&left.key_q24.every(x=>x===0)
      &&right.query_q24.every(x=>x===0)&&right.key_q24.every(x=>x===0)
      &&left.bias_q24===0&&right.bias_q24===0);
    ck("original_parameter_bounds",weights.every(x=>Number.isSafeInteger(x)&&Math.abs(x)<=2097152)
      &&weights.reduce((v,x)=>v+BigInt(x)*BigInt(x),0n)<=2097120n**2n
      &&weights.reduce((v,x)=>v+BigInt(Math.abs(x)),0n)<=3n*Q);
    const errors=[[0,0],[0,0]],bayes=[0,0],masses=[0,0];
    let zeros=0,minFull=null;
    ck("exact96rows",packets.rows.length===96);
    for(let k=0;k<packets.rows.length;k++){
      const r=packets.rows[k],x=r.feature_q24;
      ck("row_"+k+"_shape",x.length===384&&x.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=Number(Q)));
      let total=0n;
      for(let j=0;j<384;j++){total+=BigInt(weights[j])*BigInt(x[j]);work.retained_dot_multiplies++;}
      const sign=total<0n?-1n:1n,mag=total<0n?-total:total;
      let quotient=mag/Q;const remainder=mag%Q;
      if(2n*remainder>Q||(2n*remainder===Q&&quotient%2n===1n))quotient++;
      const exact=sign*quotient;work.retained_RNE++;work.score_rows++;
      ck("row_"+k+"_score",exact===BigInt(r.score_q24)&&exact>=-8n*Q&&exact<=8n*Q);
      ck("row_"+k+"_strict_output",r.output_bit===(r.score_q24>0?1:0));
      if(r.score_q24===0)zeros++;
      for(let side=0;side<2;side++)
        errors[side][r.level]+=r.output_bit?r.offline_mass_by_side[side]-r.offline_ones_by_side[side]:r.offline_ones_by_side[side];
      bayes[r.level]+=Math.min(r.offline_ones,r.offline_zeros);
      masses[r.level]+=r.offline_mass;
      if(r.level===1){
        ck("row_"+k+"_full_pure",Math.min(r.offline_ones,r.offline_zeros)===0);
        const label=r.offline_ones>0?1:0,margin=(2*label-1)*r.score_q24;
        ck("row_"+k+"_full_positive_margin",margin>0);
        minFull=minFull===null?margin:Math.min(minFull,margin);
      }
      rows.push({index:k,level:r.level,score_q24:r.score_q24,exact_recomputed:String(exact),
        output_bit:r.output_bit,bayes_error_mass:Math.min(r.offline_ones,r.offline_zeros)});
    }
    ck("strict_errors",same(errors,[[32,0],[28,0]])&&same(errors,packets.error_mass_by_side_then_level));
    ck("no_zero_scores_in_original",zeros===0);
    ck("minimum_full_margin",minFull===15994);
    ck("Bayes_floor",same(bayes,[32,0])&&same(masses,[128,128]));
    const old=packets.old_saved_error_mass_by_side_then_level;
    ck("old_prefix_attains_Bayes",old[0][0]===16&&old[1][0]===16&&old[0][0]+old[1][0]===bayes[0]);
    const values=parse(e.logical["VALUE_COMPARISON.json"]);
    const neg=x=>BigInt(x[0])<0n,pos=x=>BigInt(x[0])>0n;
    for(const program of ["fixed_empty_emit","fixed_L_emit","fixed_R_emit"])
      ck("negative_gain_retained_"+program,neg(values.fixed_programs[program].enclosed_NDU_gain[1]));
    ck("positive_fixed_LR_gain",pos(values.fixed_programs.fixed_LR_emit.enclosed_NDU_gain[0]));
    ck("retained_only_work",work.retained_dot_multiplies===36864&&work.retained_RNE===96&&work.score_rows===96);
    return {complete:true,checks,work,rows,zero_scores:zeros,strict_threshold:">0",
      errors,unrestricted_Bayes_mass:bayes,old_prefix_excess:0,new_prefix_excess:28,
      model_calls:0,Reader_calls:0,flow_calls:0,H_calls:0,fit_calls:0};
  }catch(error){return {complete:false,error:String(error.message||error),checks,work,rows};}
}
return {verifyRootTaskExtra};
