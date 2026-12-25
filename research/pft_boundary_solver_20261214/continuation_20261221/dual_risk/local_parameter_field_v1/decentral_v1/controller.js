async function runDualRound(tools, config, state) {
  "use strict";
  const start = Date.now();
  const calls = [], privateCalls = [];
  const utf8Bytes = s => unescape(encodeURIComponent(s)).length;
  const parseTool = r => {
    if (r.isError) throw new Error(r.content?.find(c => c.type === "text")?.text || "tool error");
    const t = r.content?.find(c => c.type === "text")?.text;
    if (typeof t !== "string") throw new Error("missing typed tool result");
    return JSON.parse(t);
  };
  async function call(name, args, owner, phase) {
    const began = Date.now();
    let raw, error;
    try {
      raw = await tools[name](args);
      if (name === "mcp__codex_apps__h_text_editor") {
        if (raw.isError) throw new Error("receipt publication failed; original tool error retained privately");
        return {written:true};
      }
      return parseTool(raw);
    }
    catch (e) { error = String(e); throw e; }
    finally {
      calls.push({tool:name, owner, phase, wall_ms:Date.now()-began,
        request_payload_bytes:utf8Bytes(JSON.stringify(args)),
        response_payload_bytes:raw ? utf8Bytes(JSON.stringify(raw)) : null,
        failed:Boolean(error)});
      privateCalls.push({tool:name,owner,phase,result:raw ?? null,error:error ?? null});
    }
  }
  function toHex(x) {
    if (!Number.isFinite(x)) throw new Error("nonfinite wire number");
    if (Object.is(x,-0)) return "-0x0.0p+0";
    if (x===0) return "0x0.0p+0";
    const sign=x<0?"-":""; x=Math.abs(x);
    let e=Math.floor(Math.log2(x)), m=x/2**e;
    if(m<1){e-=1;m*=2;} if(m>=2){e+=1;m/=2;}
    const fraction=Math.round((m-1)*4503599627370496).toString(16).padStart(13,"0");
    return sign+"0x1."+fraction+"p"+(e>=0?"+":"")+e;
  }
  function fromHex(s) {
    const m=/^(-?)0x([0-9a-f]+)(?:\.([0-9a-f]+))?p([+-]?\d+)$/.exec(s);
    if(!m) throw new Error("invalid binary64 hex");
    const value=(parseInt(m[2],16)+parseInt(m[3]||"0",16)/16**((m[3]||"").length))*2**Number(m[4]);
    return m[1] ? -value:value;
  }
  const round=state.round;
  if(!Number.isInteger(round)||round<0||round>8) throw new Error("round outside freeze");
  if(state.failed) throw new Error("failed experiment cannot resume with a new computation");
  if(Date.now()-state.started_unix_ms>1800000) throw new Error("controller budget exhausted");
  const low=fromHex(state.low_hex), high=fromHex(state.high_hex);
  const lambda=round===8?[high]:Array.from({length:65},(_,j)=>low+(high-low)*(j/64));
  if(round!==8){lambda[0]=low;lambda[64]=high;}
  if(lambda.some((v,i)=>!Number.isFinite(v)||(i>0&&lambda[i-1]>=v)))
    throw new Error("multiplier grid is not finite and strict");
  const lambdaHex=lambda.map(toHex);
  const requests=[0,1].map(owner=>({
    mode:"owner",owner,round,worker_source_sha256:config.worker_sha256,
    protocol_sha256:config.protocol_sha256,inputs_sha256:config.inputs_sha256,
    cells:config.inputs.cells.filter(c=>c.id%2===owner),lambda_hex:lambdaHex
  }));
  const rawRequests=requests.map(r=>JSON.stringify(r)+"\n");
  const jobs=[null,null], outputs=[null,null], rawOutputs=["",""], errors=[null,null], terminals=[null,null];
  const hosts=["rog","ai395"];
  const launched=await Promise.allSettled(hosts.map(async(host,owner)=>{
    const args={host,executable:"/usr/bin/python3",
      args:["-I","-B","-c",config.worker_source,"--output-relative",
        "HeptaRuntimeTasks/pft-localfield-decentral-95e8-v1/owner_"+owner+"/round_"+String(round).padStart(2,"0")],
      stdin:rawRequests[owner],env:{PYTHONDONTWRITEBYTECODE:"1"},
      cpu_quota_percent:50,memory_max_bytes:134217728,nice:15,timeout_seconds:30,
      idempotency_key:"pft-localfield-dual-95e8-v1-owner"+owner+"-round"+String(round).padStart(2,"0")};
    const value=await call("mcp__codex_apps__h_process_start",args,owner,"start");
    if(!value.job?.id) throw new Error("no durable original job identity");
    jobs[owner]=value.job.id;
  }));
  launched.forEach((r,i)=>{if(r.status==="rejected")errors[i]=String(r.reason);});
  await Promise.allSettled(hosts.map(async(host,owner)=>{
    if(!jobs[owner]) return;
    try {
      let status=null;
      for(let wait=0;wait<3;wait++){
        status=await call("mcp__codex_apps__h_process_wait",
          {host,job_id:jobs[owner],timeout_seconds:30},owner,"wait");
        if(["succeeded","failed","cancelled","timed_out","launch_failed"].includes(status.state)) break;
      }
      terminals[owner]=status;
      if(!status||!["succeeded","failed","cancelled","timed_out","launch_failed"].includes(status.state))
        throw new Error("original process terminal state remains unconfirmed");
      let out="",err="",oo=0,eo=0,complete=false;
      for(let page=0;page<4;page++){
        const value=await call("mcp__codex_apps__h_process_read",
          {host,job_id:jobs[owner],stdout_offset:oo,stderr_offset:eo,limit:16384},owner,"read");
        out+=value.stdout.text||"";err+=value.stderr.text||"";
        oo=value.stdout.next_offset;eo=value.stderr.next_offset;
        if(value.stdout.eof&&value.stderr.eof){complete=true;break;}
      }
      rawOutputs[owner]=out;
      if(err) privateCalls.push({owner,phase:"worker_stderr",text:err});
      if(!complete) throw new Error("bounded original log collection incomplete");
      if(status.state!=="succeeded"||status.exit_code!==0)
        throw new Error("worker did not terminate successfully");
      const value=JSON.parse(out);
      outputs[owner]=value;
      if(!value.completed||value.owner!==owner||value.round!==round||
          value.worker_source_sha256!==config.worker_sha256||
          value.protocol_sha256!==config.protocol_sha256||value.inputs_sha256!==config.inputs_sha256)
        throw new Error("worker result identity differs");
      if(JSON.stringify(value.cell_ids)!==JSON.stringify(requests[owner].cells.map(c=>c.id))||
          value.rows.length!==lambda.length||
          value.rows.some((row,j)=>row[0]!==lambdaHex[j]))
        throw new Error("worker cell/grid identity differs");
    } catch(e){errors[owner]=String(e);}
  }));
  let next={...state,failed:errors.some(Boolean),round:round+1}, selection=null, totals=null;
  if(!next.failed){
    try {
      const loss=outputs[0].rows.map((r,j)=>fromHex(r[1])+fromHex(outputs[1].rows[j][1]));
      if(loss.some(v=>!Number.isFinite(v))) throw new Error("nonfinite reduction");
      totals=loss.map(toHex);
      if(round<8){
        const alpha=fromHex(config.inputs.alpha_hex);
        if(!(loss[0]>alpha&&loss[64]<=alpha)) throw new Error("frozen bracket admission failed");
        if(loss.some((v,j)=>j>0&&loss[j-1]+1e-12<v)) throw new Error("loss monotonicity failed");
        selection=loss.findIndex(v=>v<=alpha);
        if(selection<=0) throw new Error("no preceding infeasible grid point");
        next.low_hex=lambdaHex[selection-1];next.high_hex=lambdaHex[selection];
      } else { next.completed=true; }
    } catch(e){next.failed=true;next.failure=String(e);}
  }
  const publicRecord={schema:"pft.local-field.dual-round.v1",round,
    completed:!next.failed,protocol_sha256:config.protocol_sha256,
    inputs_sha256:config.inputs_sha256,worker_sha256:config.worker_sha256,
    raw_requests:rawRequests,raw_outputs:rawOutputs,
    public_terminal_states:terminals.map(t=>t?{state:t.state,exit_code:t.exit_code,
        timed_out:t.timed_out,output_complete:t.output_complete}:null),
    errors:errors.map(e=>e ? {failure_retained_in_private_receipt:true} : null),
    reduction_failure:next.failure ?? null,selection,global_loss_hex:totals,
    bracket_before_hex:[state.low_hex,state.high_hex],
    bracket_after_hex:[next.low_hex,next.high_hex],
    scalar_request_bytes:rawRequests.reduce((s,v)=>s+utf8Bytes(v),0),
    scalar_response_bytes:rawOutputs.reduce((s,v)=>s+utf8Bytes(v),0),
    repeated_source_argument_bytes:2*utf8Bytes(config.worker_source),
    tool_calls:calls.slice(),controller_round_wall_ms:Date.now()-start,
    experiment_elapsed_ms_before_receipt_write:Date.now()-state.started_unix_ms,
    accounting_scope:"H tool serialization sizes and observed orchestration wall; not encrypted transport bytes or pure network RTT. Final receipt publication is measured separately in returned state.",
    model_calls:0,third_panel_reads:0,actual_candidate_changes:0};
  const publicPath=config.public_directory+"/round_"+String(round).padStart(2,"0")+".json";
  const privatePath=config.private_directory+"/round_"+String(round).padStart(2,"0")+".json";
  try {
    await call("mcp__codex_apps__h_text_editor",{command:"create",path:"ssh://rog"+privatePath,
      content:JSON.stringify({jobs,privateCalls,state_before:state,state_after:next},null,2)+"\n"},null,"private_receipt");
    await call("mcp__codex_apps__h_text_editor",{command:"create",path:"ssh://rog"+publicPath,
      content:JSON.stringify(publicRecord,null,2)+"\n"},null,"public_receipt");
    next.receipts_persisted=true;
  } catch(e){next.failed=true;next.receipts_persisted=false;next.retention_failure=String(e);}
  next.round_accounting=calls;
  next.round_wall_including_receipt_ms=Date.now()-start;
  return {state:next,public_record:publicRecord,private_record:{jobs,privateCalls}};
}
