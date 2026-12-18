async function runThetaArchiveBatch(batch, attempt) {
  const cfg = load("theta_byte_transport_runtime_config");
  const sha = eval("(" + load("theta_sha256_ascii_source") + ")");
  if (sha(load("theta_sha256_ascii_source")) !== "392f5d460a6c6a559699fad08f891f1f668a53f2b67975fd02d4f34cd30a828b") throw new Error("checksum source identity");
  const shell = s => "'" + s.replaceAll("'", "'\\''") + "'";
  const ascii = s => s.replace(/[\u007f-\uffff]/g, c => "\\u" + c.charCodeAt(0).toString(16).padStart(4,"0"));
  const token = "batch_" + String(batch.index).padStart(4,"0") + "_attempt_" + String(attempt).padStart(4,"0");
  const key = "theta_batch_" + token;
  const metaCode = `import os,pathlib,json,hashlib,stat,sys
p=pathlib.Path(sys.argv[1]);raw=sys.argv[2].encode("ascii");expected=sys.argv[3];cfg=json.loads(sys.argv[4]);v=json.loads(raw)
root=pathlib.Path(cfg["scheduler_root"])
assert p.is_relative_to(root) and hashlib.sha256(raw).hexdigest()==expected
if v.get("stage")=="network_request_frozen":
 a=pathlib.Path(cfg["admission"]["path"]).read_bytes();assert hashlib.sha256(a).hexdigest()==cfg["admission"]["sha256"];f=json.loads(a);assert f["batches"][v["batch"]["index"]]==v["batch"]
 assert not (pathlib.Path(cfg["gate_root"])/"HALT_NEW_DATA_REQUESTS.json").exists()
 for i in v["batch"]["chunk_indices"]:assert not (pathlib.Path(cfg["transfer_root"])/"endpoints/accepted"/("%09d.json"%(i*65536))).exists(),"complete chunks must not be read again"
 for s in cfg["source_pins"]:assert hashlib.sha256(pathlib.Path(s["path"]).read_bytes()).hexdigest()==s["sha256"]
sv=os.statvfs(root.parent);assert sv.f_bavail*sv.f_frsize>=67108864+len(raw)
p.parent.mkdir(parents=True,exist_ok=True)
try:
 fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
except FileExistsError:
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(fd);assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==len(raw);assert os.read(fd,len(raw)+1)==raw;os.close(fd)
else:
 try:
  s=os.fstat(fd);assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
  done=0
  while done<len(raw):
   n=os.write(fd,raw[done:]);assert n>0;done+=n
  os.fsync(fd)
 finally:os.close(fd)
print(json.dumps({"path":str(p),"bytes":len(raw),"sha256":expected}))
`;
  async function put(relative, value) {
    const raw = ascii(JSON.stringify(value)) + "\n";
    if (raw.length > 60000) throw new Error("small metadata cap");
    const args = [cfg.python,"-I","-S","-c",metaCode,cfg.scheduler_root+"/"+relative,raw,sha(raw),JSON.stringify(cfg)];
    const result = await tools.exec_command({cmd:args.map(shell).join(" "),workdir:"/tmp",yield_time_ms:1000,max_output_tokens:1000});
    if (result.exit_code !== 0 || result.session_id) throw new Error("metadata persistence failure: "+JSON.stringify(result));
    return JSON.parse(result.output);
  }
  const state = {schema:"hepta.theta-sidecar-batch-controller.actual.v1",token,batch_index:batch.index,attempt,batch_id:batch.batch_id,stage:"pre_request",new_model:0,new_Actor:0,new_optimizer:0,new_DP:0};
  store(key+"_state",state);
  try {
    const frozenRequest = {stage:"network_request_frozen",batch,attempt,admission:cfg.admission,execution_envelope:cfg.execution_envelope,original_archive_sha256:cfg.archive_sha256,source_version:cfg.source_version,requested_utc:new Date().toISOString(),max_concurrent_distinct_batches:2};
    store(key+"_frozen_network_request",frozenRequest);
    await put("network_requests/"+token+".json",frozenRequest);
    store(key+"_request",batch.request);
    state.stage="network_in_flight";store(key+"_state",{...state});
    let response, transportException=null;
    try { response=await tools.mcp__codex_apps__h_read_multiple_files(batch.request); }
    catch(error) { transportException=String(error); response={local_tool_exception_without_returned_payload:transportException}; }
    store(key+"_original_response",response);
    state.response_observed_utc=new Date().toISOString();state.stage="network_returned";store(key+"_state",{...state});
    const responseJson=JSON.stringify(response);
    const envelope={request:batch.request,response_json:responseJson,attempt,batch_id:batch.batch_id};
    const envelopeAscii=ascii(JSON.stringify(envelope))+"\n";
    const envelopeSha=sha(envelopeAscii);
    const name=token+".json";
    const envelopePath=cfg.rpc_payload_root+"/"+name;
    store(key+"_envelope_ascii",envelopeAscii);
    const pin={schema:"hepta.theta-original-rpc-envelope.pin.v1",name,path:envelopePath,bytes:envelopeAscii.length,sha256:envelopeSha,admission_sha256:cfg.admission.sha256,batch_index:batch.index,attempt,response_observed_utc:state.response_observed_utc,transport_exception:transportException,serialization:"ASCII outer JSON, preserving original response_json string value"};
    await put("original_envelope_pins/"+token+".json",pin);
    const segments=[];
    for(let offset=0;offset<envelopeAscii.length;offset+=60000) {
      const segment=envelopeAscii.slice(offset,offset+60000);
      const args=[cfg.python,"-I","-S",cfg.persist_helper,name,String(offset),String(envelopeAscii.length),segment];
      const returned=await tools.exec_command({cmd:args.map(shell).join(" "),workdir:"/tmp",yield_time_ms:1000,max_output_tokens:1000});
      segments.push(returned);store(key+"_persistence_segments",segments);
      if(returned.exit_code!==0 || returned.session_id) throw new Error("original RPC envelope persistence failed");
      const receipt=JSON.parse(returned.output);
      if(receipt.offset!==offset || receipt.segment_bytes!==segment.length || receipt.segment_sha256!==sha(segment) || receipt.expected_bytes!==envelopeAscii.length) throw new Error("segment identity");
      if(offset+segment.length===envelopeAscii.length && (!receipt.complete || receipt.sha256!==envelopeSha)) throw new Error("original independent full SHA mismatch");
    }
    state.stage="original_envelope_durable";state.envelope=pin;store(key+"_state",{...state});
    let parsed=null;
    try {
      if(response && !response.isError && Array.isArray(response.content) && response.content.length===1 && response.content[0].type==="text") parsed=JSON.parse(response.content[0].text);
    } catch(error) {}
    const isData = !transportException && parsed && Array.isArray(parsed.files) && parsed.truncated===false;
    if(!isData) {
      state.stage="transport_failed_without_receiver";state.transport_failure=true;state.receiver_invocations=0;state.actual_tool_exception=transportException;
      await put("results/"+token+".json",state);store(key+"_state",{...state});
      return {batch_index:batch.index,attempt,transport_failure:true,receiver_invocations:0,envelope:pin,terminal:true};
    }
    const argv=cfg.argv_prefix.concat([cfg.controller,"check","--protocol",cfg.protocol.path,"--protocol-sha256",cfg.protocol.sha256,"--gate-sha256",cfg.controller_sha256,"--admission",cfg.admission.path,"--admission-sha256",cfg.admission.sha256,"--batch-index",String(batch.index),"--envelope",envelopePath,"--envelope-sha256",envelopeSha,"--run-receiver","--receiver-python",cfg.python,"--receiver-python-sha256",cfg.python_sha256]);
    const stdout=cfg.scheduler_root+"/controller_logs/"+token+".stdout.raw",stderr=cfg.scheduler_root+"/controller_logs/"+token+".stderr.raw";
    const command="set -C\nexec "+argv.map(shell).join(" ")+" > "+shell(stdout)+" 2> "+shell(stderr);
    const controllerRequest={stage:"controller_request_frozen",argv,command,stdout,stderr,batch_index:batch.index,attempt,envelope:pin,execution_envelope:cfg.execution_envelope,admission:cfg.admission};
    await put("controller_requests/"+token+".json",controllerRequest);
    state.stage="controller_in_flight";store(key+"_state",{...state});
    let execution=await tools.exec_command({cmd:command,workdir:"/tmp",yield_time_ms:1000,max_output_tokens:1000});
    const executions=[execution];store(key+"_original_controller_execs",executions);
    while(execution.session_id && execution.exit_code===undefined) {
      execution=await tools.write_stdin({session_id:execution.session_id,chars:"",yield_time_ms:1000,max_output_tokens:1000});
      executions.push(execution);store(key+"_original_controller_execs",executions);
    }
    await put("exec_tool_receipts/"+token+".json",{schema:"hepta.theta-controller.original-local-exec-observations.v1",observations:executions,stdout,stderr,command_request:cfg.scheduler_root+"/controller_requests/"+token+".json"});
    const resultPath=cfg.gate_root+"/delivery_results/"+batch.batch_id+"-attempt-"+String(attempt).padStart(4,"0")+".json";
    const inspectCode=`import pathlib,json,hashlib,sys
out=pathlib.Path(sys.argv[1]).read_bytes();err=pathlib.Path(sys.argv[2]).read_bytes();p=pathlib.Path(sys.argv[3]);v={"stdout":{"bytes":len(out),"sha256":hashlib.sha256(out).hexdigest()},"stderr":{"bytes":len(err),"sha256":hashlib.sha256(err).hexdigest()},"delivery_result_exists":p.exists()}
if p.exists():
 b=p.read_bytes();a=json.loads(b);v["delivery_result"]={"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()};v["passed"]=a.get("passed");v["lifecycle_resolved"]=a.get("lifecycle_resolved");v["receiver_invocation_bounds"]=a.get("receiver_invocation_bounds");v["returncode"]=a.get("returncode");v["status"]=a.get("status");v["postcheck_error"]=a.get("postcheck_error")
else:v["stderr_text"]=err.decode("utf-8","replace")
print(json.dumps(v))
`;
    const inspected=await tools.exec_command({cmd:[cfg.python,"-I","-S","-c",inspectCode,stdout,stderr,resultPath].map(shell).join(" "),workdir:"/tmp",yield_time_ms:1000,max_output_tokens:2500});
    store(key+"_inspection_original",inspected);
    if(inspected.exit_code!==0 || inspected.session_id) throw new Error("controller final inspection unknown");
    const facts=JSON.parse(inspected.output);
    state.stage="controller_terminal";state.controller_exec_exit_code=execution.exit_code;state.controller_facts=facts;
    state.passed=execution.exit_code===0 && facts.passed===true && facts.lifecycle_resolved===true && JSON.stringify(facts.receiver_invocation_bounds)==="[1,1]" && facts.returncode===0;
    await put("results/"+token+".json",state);store(key+"_state",{...state});
    if(!state.passed) return {batch_index:batch.index,attempt,receiver_or_gate_failure:true,terminal:true,facts};
    return {batch_index:batch.index,attempt,passed:true,receiver_invocations:1,completed_chunk_indices:batch.chunk_indices,original_envelope_sha256:envelopeSha,delivery_result:facts.delivery_result,terminal:true};
  } catch(error) {
    state.last_stage_before_failure=state.stage;
    state.stage="orchestration_failed_or_unknown";state.error=String(error);state.halt_new_requests=true;store(key+"_state",{...state});
    try {await put("failures/"+token+".json",state);} catch(secondary){store(key+"_failure_persistence_error",String(secondary));}
    return {batch_index:batch.index,attempt,unknown_or_local_failure:true,error:String(error),halt_new_requests:true};
  }
}
