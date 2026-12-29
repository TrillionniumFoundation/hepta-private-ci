// Explicit remote-file controller revision; the frozen HIA executor is not modified.
const SCIENCE_COMMIT="1cf2598d4d1d075938250a25dab40d488a8ad955";
const SCIENCE_MANIFEST="a9ac23e7dce5d24c13a47f3af2e981f0ab1a03f69009ddc263c32b1027c3dea6";
const EXECUTOR_SHA="8cac32d6c8a597e442841719a7d9eef04ec9ac23344cb3ec935ed4bd6817ecf8";
const STREAM_CAP=131072,PAGE_BYTES=4096;
// BEGIN_TRANSPORT_PURE_GUARDS
function requireThat(ok,message){if(!ok)throw new Error(message);}
function unpack(result){
 requireThat(result&&result.isError!==true,"operator error; original retained");
 if(result.structuredContent)return result.structuredContent;
 const blocks=(result.content||[]).filter(x=>x.type==="text");
 requireThat(blocks.length===1,"expected one operator JSON block");
 return JSON.parse(blocks[0].text);
}
function utf8Bytes(value){
 const encoded=encodeURIComponent(value),out=[];
 for(let i=0;i<encoded.length;i++){
  if(encoded[i]==="%"){out.push(parseInt(encoded.slice(i+1,i+3),16));i+=2;}
  else out.push(encoded.charCodeAt(i));
 }
 return out;
}
function decodeUtf8(bytes){return decodeURIComponent(bytes.map(x=>"%"+x.toString(16).padStart(2,"0")).join(""));}
function base64Bytes(value){
 const a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 requireThat(typeof value==="string"&&value.length%4===0&&/^[A-Za-z0-9+/]*={0,2}(?![\s\S])/.test(value),"invalid base64");
 let bits=0,buffer=0;const out=[];
 for(const c of value){if(c==="=")break;buffer=(buffer<<6)|a.indexOf(c);bits+=6;if(bits>=8){bits-=8;out.push((buffer>>bits)&255);}}
 return out;
}
function encodeBase64(value){
 const a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",v=utf8Bytes(value),out=[];
 for(let i=0;i<v.length;i+=3){const n=(v[i]<<16)|((v[i+1]??0)<<8)|(v[i+2]??0);
  out.push(a[(n>>>18)&63]+a[(n>>>12)&63]+(i+1<v.length?a[(n>>>6)&63]:"=")+(i+2<v.length?a[n&63]:"="));}
 return out.join("");
}
function hexBytes(value){
 requireThat(typeof value==="string"&&value.length%2===0&&/^[0-9a-fA-F]*(?![\s\S])/.test(value),"invalid process hex");
 const out=[];for(let i=0;i<value.length;i+=2)out.push(parseInt(value.slice(i,i+2),16));return out;
}
function shellQuote(value){return "'"+String(value).replaceAll("'","'\\''")+"'";}
function parseCanonicalCommand(command,scripts){
 const prefix="python3 -I -c ";
 requireThat(typeof command==="string"&&command.startsWith(prefix),"non-frozen executable/flags");
 const values=[];let at=prefix.length;
 while(at<command.length){
  requireThat(command[at++]==="'","non-canonical argument");
  let value="",closed=false;
  while(at<command.length){
   if(command[at]!=="'"){value+=command[at++];continue;}
   at++;
   if(command.slice(at,at+3)==="\\''"){value+="'";at+=3;continue;}
   closed=true;break;
  }
  requireThat(closed,"unterminated argument");values.push(value);
  if(at<command.length)requireThat(command[at++]===" "&&at<command.length,"non-canonical delimiter");
 }
 requireThat(prefix+values.map(shellQuote).join(" ")===command,"command round-trip mismatch");
 const found=Object.entries(scripts).filter(([,v])=>v===values[0]);
 requireThat(found.length===1,"unknown Python body");
 const phase=found[0][0];
 requireThat(values.length===(phase==="save"?4:2),"unexpected argument count");
 return {phase,args:["-I","-c",...values],values};
}
function checkedPage(page,offset,size){
 const bytes=hexBytes(page.bytes_hex);
 requireThat(page.offset===offset&&page.size===size&&page.next_offset===offset+bytes.length&&
  page.next_offset<=size&&page.eof===(page.next_offset===size),"stream cursor/size mismatch");
 requireThat(page.eof||bytes.length>0,"stream made no progress");return bytes;
}
function checkedTerminal(s,job){
 requireThat(s.job_id===job&&s.audit_recorded===true&&s.automatic_retry===false&&
  s.terminal_publication_protocol===1&&s.terminal_publication_confirmed===true&&
  s.output_complete===true&&s.output_durable===true&&Number.isInteger(s.exit_code),"incomplete terminal publication");
 if(s.exit_code===0)requireThat(s.state==="succeeded"&&s.timed_out===false&&s.cancelled===false,"exit-zero success state mismatch");
 for(const n of ["stdout","stderr"])requireThat(s.log_errors?.[n]===null&&s.log_synced?.[n]===true&&
  s.log_truncated?.[n]===false&&Number.isInteger(s.log_bytes?.[n]?.stored)&&
  s.log_bytes[n].seen===s.log_bytes[n].stored&&s.log_bytes[n].stored>=0&&s.log_bytes[n].stored<=STREAM_CAP,
  "truncated/incomplete/over-cap stream");
}
function extractPythonBodies(executor){
 const out={};
 for(const name of ["admission","bookkeeping","save"]){
  const begin="const "+name+" = String.raw"+String.fromCharCode(96);
  requireThat(executor.split(begin).length===2,"missing/duplicate frozen Python body");
  const body=executor.split(begin)[1],end=body.indexOf(String.fromCharCode(96)+";");
  requireThat(end>=0,"missing Python block terminator");out[name]=body.slice(0,end);
 }
 return out;
}
function absoluteTaskPath(path,root){
 return typeof path==="string"&&path.startsWith(root+"/")&&
  !path.slice(1).split("/").some(x=>x==="."||x===".."||x==="")&&!path.includes("\0");
}
function sameConfigExceptMode(left,right){
 const a=Object.keys(left||{}).filter(k=>k!=="mode").sort();
 const b=Object.keys(right||{}).filter(k=>k!=="mode").sort();
 return JSON.stringify(a)===JSON.stringify(b)&&a.every(k=>JSON.stringify(left[k])===JSON.stringify(right[k]));
}
function logicalGuard(holder,where,operation){
 try{return operation();}
 catch(error){
  if(holder.known_failure===null)holder.known_failure={
   classification:"known_logical_failure",where,error:String(error)};
  throw error;
 }
}
function originalIdentityChecker(executor){
 const begin="// BEGIN_PAIRED_IDENTITY_GUARD",end="// END_PAIRED_IDENTITY_GUARD";
 requireThat(executor.split(begin).length===2&&executor.split(end).length===2,"original identity guard cardinality");
 return new Function(executor.split(begin)[1].split(end)[0]+"\nreturn checkedRequestIdentity;")();
}
function checkedExecOutput(phase,result,config,root,identityChecker){
 requireThat(result.exit_code===0&&result.stderr==="","unsuccessful controller output");
 const value=JSON.parse(result.output);
 requireThat(value&&typeof value==="object"&&!Array.isArray(value),"controller output must be an object");
 if(phase==="admission"){
  requireThat(Object.keys(value).length===2&&Object.hasOwn(value,"request")&&Object.hasOwn(value,"expected_identity"),
   "admission output shape mismatch");
  identityChecker(config.stage,value.request,value.expected_identity);
 }else if(phase==="bookkeeping"){
  requireThat(Object.keys(value).length===2&&value.root===root+"/calls/"+config.stage&&
   Number.isInteger(value.index)&&value.index>=0&&value.index<100,"bookkeeping output identity mismatch");
 }else{
  requireThat(phase==="save"&&Object.keys(value).length===1&&value.saved===true,"save acknowledgement mismatch");
 }
 return value;
}
function successorPlan(prior,records){
 requireThat(prior&&typeof prior.hia_invoked==="boolean"&&["submit","observe"].includes(prior.config?.mode),"missing retained predecessor state");
 requireThat(prior.known_failure===null,"known logical/process failure: no successor");
 requireThat(prior.pending_io===null,"controller IO remains unresolved or unvalidated");
 const phases=["admission","bookkeeping","save"];
 for(const phase of phases){
  const r=records[phase];if(!r)continue;
  requireThat(r.state==="terminal_complete"&&r.result?.exit_code===0&&r.result?.stderr==="",
   "predecessor IO unresolved or failed; observe original job only");
  checkedTerminal(r.terminal,r.job_id);
  requireThat(prior.phase_validation?.[phase]==="accepted","completed IO has not passed logical validation");
 }
 requireThat(records.admission&&prior.admitted&&typeof prior.admitted==="object","no confirmed logically admitted original request");
 if(records.bookkeeping)requireThat(prior.bookkeeping&&typeof prior.bookkeeping==="object","no validated original bookkeeping identity");
 if(!records.bookkeeping){
  requireThat(!records.save&&!prior.hia_invoked,"noncontiguous predecessor phases");
  return prior.config.mode==="submit"?
   {operation:"continue_after_recovery",mode:"submit",kind:"restart_controller_before_intent"}:
   {operation:"continue_after_recovery",mode:"observe",kind:"restart_observation_before_bookkeeping"};
 }
 if(!prior.hia_invoked){
  requireThat(!records.save,"save exists before HIA attempt");
  return {operation:"continue_after_recovery",mode:"observe",kind:"observe_original_intent_before_hia"};
 }
 if(!records.save){
  requireThat(prior.hia_return===null&&prior.hia_exception===null,
   "known HIA response requires storage-only recovery; do not redispatch");
  return {operation:"continue_after_recovery",mode:"observe",kind:"observe_original_hia_unknown"};
 }
 const status=prior.hia_return?.structuredContent?.status;
 requireThat(status!=="completed"&&status!=="rejected","terminal original HIA response: no successor dispatch");
 return {operation:prior.module_returned===true?"run_mcp":"continue_after_recovery",
  mode:"observe",kind:prior.module_returned===true?"observe_pending_original_request":"observe_original_request_after_recovered_save"};
}
// END_TRANSPORT_PURE_GUARDS
const remote=load("hia_remote_host_adapter");
const config=load("hia_posterior_execution");
requireThat(remote?.authorized_first_execution===true&&config?.authorized_first_qualification===true,"missing execution authorization");
requireThat(config.published_commit===SCIENCE_COMMIT&&config.source_manifest_sha256===SCIENCE_MANIFEST,"wrong scientific publication");
requireThat(remote.publication?.publication_verified===true&&/^[0-9a-f]{40}$/.test(remote.publication.commit)&&
 /^[0-9a-f]{64}$/.test(remote.publication.source_manifest_sha256),"missing adapter publication");
requireThat(typeof remote.host==="string"&&/^[A-Za-z0-9_-]+$/.test(remote.host),"configured operator host required");
requireThat(typeof remote.root==="string"&&remote.root.startsWith("/")&&!remote.root.endsWith("/")&&
 !remote.root.slice(1).split("/").some(x=>x==="."||x===".."||x==="")&&!remote.root.includes("\0"),"invalid remote root");
requireThat(/^[a-z_]+$/.test(config.stage)&&/^[a-z0-9_-]{1,32}$/.test(remote.invocation),"invalid invocation identity");
requireThat(config.prepared_directory===remote.root+"/prepared"&&config.execution_directory===remote.root+"/calls"&&
 config.request_path===remote.root+"/requests/"+config.stage+".json","remote path contract mismatch");
requireThat(["run_mcp","recover_io","continue_after_recovery"].includes(remote.operation),"unknown adapter operation");
const gateRead=unpack(load("hia_remote_io_gate_read"));
requireThat(gateRead.offset===0&&gateRead.eof===true&&gateRead.chunk_sha256===remote.io_gate_sha256,"missing actual IO gate bytes");
const gate=JSON.parse(decodeUtf8(base64Bytes(gateRead.data_base64)));
requireThat(gate.status==="passed"&&gate.host===remote.host&&gate.root===remote.root&&
 gate.source_manifest_sha256===SCIENCE_MANIFEST&&gate.adapter_manifest_sha256===remote.publication.source_manifest_sha256&&
 typeof gate.original_job_id==="string","IO gate does not bind this host/root/source");
const original=unpack(load("hia_remote_original_executor_read"));
requireThat(original.offset===0&&original.eof===true&&original.size===8277&&original.chunk_sha256===EXECUTOR_SHA,"wrong frozen executor bytes");
const originalBytes=base64Bytes(original.data_base64);
requireThat(originalBytes.length===8277,"executor byte length mismatch");
const executor=decodeUtf8(originalBytes),scripts=extractPythonBodies(executor),identityChecker=originalIdentityChecker(executor);
const stageBase="hia_remote_io/"+remote.publication.source_manifest_sha256+"/"+SCIENCE_MANIFEST+"/"+config.stage;
const base=stageBase+"/"+remote.invocation;
const stageLedgerKey=stageBase+"/stage_ledger";
requireThat(remote.operation!=="recover_io"||(Number.isInteger(remote.recovery_observation)&&remote.recovery_observation>=0&&remote.recovery_observation<100),"invalid recovery observation");
const journalKey=base+"/journal/"+remote.operation+(remote.operation==="recover_io"?"/"+remote.recovery_observation:"");
requireThat(load(journalKey)===undefined,"invocation journal already exists; do not overwrite");
const journal={schema:"hepta-hia-remote-controller-invocation-v1",science_commit:SCIENCE_COMMIT,
 science_manifest_sha256:SCIENCE_MANIFEST,executor_sha256:EXECUTOR_SHA,adapter_publication:remote.publication,
 stage:config.stage,mode:config.mode,invocation:remote.invocation,operation:remote.operation,
 predecessor_invocation:remote.predecessor_invocation??null,started_utc:new Date().toISOString(),events:[]};
let thisCallHiaAttempted=false,invocationEstablished=false;
store(journalKey,journal);
function event(kind,args,result){
 const item={kind,args,result,observed_utc:new Date().toISOString()};journal.events.push(item);
 store(journalKey,journal);return item;
}
// BEGIN_SHARED_PROCESS_COLLECTOR
async function observedTool(name,args){
 event("request/"+name,args,null);
 let result;
 try{result=await tools[name](args);}catch(error){event("transport_exception/"+name,args,String(error));throw error;}
 event("response/"+name,args,result);return unpack(result);
}
async function collectOriginal(record){
 if(record.known_failure===undefined)record.known_failure=null;
 function checkedObservation(where,operation){
  try{return logicalGuard(record,where,operation);}
  finally{store(record.store_key,record);}
 }
 const job=record.job_id;requireThat(typeof job==="string"&&job.length>0,"unknown launch identity; no new key allowed");
 let state=await observedTool("mcp__codex_apps__h_process_status",{host:remote.host,job_id:job});
 for(let i=0;i<8&&state.terminal_publication_confirmed!==true;i++)
  state=await observedTool("mcp__codex_apps__h_process_wait",{host:remote.host,job_id:job,timeout_seconds:3});
 record.terminal=state;store(record.store_key,record);
 // Read the retained prefix even when terminal publication is invalid.
 const data={stdout:[],stderr:[]},offset={stdout:0,stderr:0};let complete=false;
 for(let i=0;i<64;i++){
  const page=await observedTool("mcp__codex_apps__h_process_read",{host:remote.host,job_id:job,
   stdout_offset:offset.stdout,stderr_offset:offset.stderr,limit:PAGE_BYTES});
  checkedObservation("process_read_identity",()=>requireThat(page.job_id===job,"wrong read job"));
  for(const name of ["stdout","stderr"]){
   const size=page[name]?.size;
   const bytes=checkedObservation("process_read_page/"+name,()=>{
    requireThat(Number.isInteger(size)&&size>=0,"missing stream size");
    const value=checkedPage(page[name],offset[name],size);
    requireThat(data[name].length+value.length<=STREAM_CAP,"controller stream cap; original job retained");
    return value;
   });
   data[name].push(...bytes);offset[name]=page[name].next_offset;
  }
  record.stream_prefix_hex=Object.fromEntries(Object.entries(data).map(([k,v])=>[k,v.map(x=>x.toString(16).padStart(2,"0")).join("")]));
  store(record.store_key,record);
  if(page.stdout.eof&&page.stderr.eof){complete=true;break;}
 }
 requireThat(complete,"incomplete stream pagination");
 requireThat(state.terminal_publication_confirmed===true&&state.output_complete===true&&
  state.output_durable===true&&Number.isInteger(state.exit_code),"terminal publication unresolved; observe original job");
 const result=checkedObservation("complete_process_output",()=>{
  checkedTerminal(state,job);
  for(const name of ["stdout","stderr"])requireThat(data[name].length===state.log_bytes[name].stored,"terminal log size mismatch");
  return {exit_code:state.exit_code,output:decodeUtf8(data.stdout),stderr:decodeUtf8(data.stderr),
   host_adapter:"hepta.hia.remote-files.v2",original_job_id:job,wall_time_seconds:null};
 });
 record.result=result;record.state="terminal_complete";store(record.store_key,record);return result;
}
// END_SHARED_PROCESS_COLLECTOR
async function remoteProcess(phase,args){
 const key=base+"/"+phase;
 requireThat(load(key)===undefined,"existing IO identity: recover original job first");
 const request={host:remote.host,executable:"/usr/bin/python3",args,cwd:remote.root,
  env:{PYTHONDONTWRITEBYTECODE:"1"},timeout_seconds:30,
  idempotency_key:"ndu-post16-remote2-"+remote.publication.source_manifest_sha256.slice(0,16)+"-"+config.stage+"-"+remote.invocation+"-"+phase};
 const record={store_key:key,state:"launch_intent",request,started_utc:new Date().toISOString(),job_id:null};
 store(key,record);
 try{
  const start=await observedTool("mcp__codex_apps__h_process_start",request);
  record.launch=start;record.job_id=start.job?.id||null;store(key,record);
  logicalOperation("launch_identity/"+phase,()=>requireThat(start.audit_recorded===true&&start.launch?.ok===true&&start.job?.launch_error===null&&
   start.job?.launch_state==="launched"&&start.job?.cwd===remote.root&&
   start.job?.host===remote.host&&start.job?.execution_mode==="operator"&&
   start.job?.idempotency_key===request.idempotency_key&&start.job?.executable===request.executable&&
   JSON.stringify(start.job?.args)===JSON.stringify(args),"launch identity mismatch"));
  return await collectControllerIo(record);
 }catch(error){
  record.state="unknown_or_failed";record.error=String(error);store(key,record);throw error;
 }
}
let state=null;
function persistState(){store(base+"/execution_state",state);}
function logicalOperation(where,operation){
 try{return logicalGuard(state,where,operation);}
 finally{persistState();}
}
async function collectControllerIo(record){
 try{return await collectOriginal(record);}
 catch(error){
  if(record.known_failure!==null&&record.known_failure!==undefined&&state.known_failure===null){
   state.known_failure={...record.known_failure,record_key:record.store_key};persistState();
  }
  throw error;
 }
}
function acceptCompletedIo(phase,result){
 state.pending_io=null;persistState();
 if(result.exit_code!==0){
  if(state.known_failure===null)state.known_failure={
   classification:"known_process_failure",where:phase,exit_code:result.exit_code};
  state.phase_validation[phase]="failed";persistState();return result;
 }
 return logicalOperation("controller_output/"+phase,()=>{
  const value=checkedExecOutput(phase,result,config,remote.root,identityChecker);
  if(phase==="admission")state.admitted=value;
  if(phase==="bookkeeping")state.bookkeeping=value;
  state.phase_validation[phase]="accepted";persistState();return result;
 });
}
function beginInvocation(){
 const ledger=load(stageLedgerKey);
 if(remote.operation==="recover_io"){
  requireThat(ledger?.active_invocation===remote.invocation,"recovery is not the active original invocation");
  state=load(base+"/execution_state");
  requireThat(state&&JSON.stringify(state.config)===JSON.stringify(config),"original recovery configuration mismatch");
  return;
 }
 requireThat(load(base+"/execution_state")===undefined,"existing invocation cannot be rerun");
 let continuation=null;
 if(ledger){
  requireThat(typeof remote.predecessor_invocation==="string"&&remote.predecessor_invocation===ledger.active_invocation,
   "new invocation needs the exact active predecessor");
  const previousBase=stageBase+"/"+ledger.active_invocation;
  const previous=load(previousBase+"/execution_state");
  requireThat(previous&&sameConfigExceptMode(previous.config,config),"predecessor scientific request changed");
  const records=Object.fromEntries(["admission","bookkeeping","save"].map(p=>[p,load(previousBase+"/"+p)]));
  continuation=successorPlan(previous,records);
  requireThat(remote.operation===continuation.operation&&config.mode===continuation.mode&&
   remote.continuation_kind===continuation.kind,"illegal successor of retained original identity");
  if(remote.operation==="continue_after_recovery")
   requireThat(remote.authorized_recovery_continuation===true,"resolved recovery needs explicit continuation authorization");
 }else{
  requireThat(remote.operation==="run_mcp"&&config.mode==="submit"&&
   remote.predecessor_invocation===undefined,"first invocation must submit once without a predecessor");
 }
 const history=ledger?.history?[...ledger.history]:[];
 requireThat(history.length<100,"stage invocation cap reached");
 history.push({invocation:remote.invocation,operation:remote.operation,
  predecessor:remote.predecessor_invocation??null,continuation,started_utc:journal.started_utc});
 store(stageLedgerKey,{schema:"hepta-hia-remote-stage-ledger-v1",active_invocation:remote.invocation,history});
 state={config,phase_index:0,admitted:null,bookkeeping:null,hia_invoked:false,
  hia_return:null,hia_exception:null,module_returned:false,local_exit_requested:false,
  known_failure:null,pending_io:null,phase_validation:{}};
 persistState();
 event("invocation_admission",{continuation},null);
}

async function adaptedExec(options){
 const parsed=logicalOperation("controller_input",()=>{
  const p=parseCanonicalCommand(options.cmd,scripts);
  const order=["admission","bookkeeping","save"],limits=[30000,2000,1000];
  requireThat(p.phase===order[state.phase_index]&&options.max_output_tokens===limits[state.phase_index]&&
   Object.keys(options).every(x=>["cmd","max_output_tokens"].includes(x)),"unexpected frozen exec phase/options");
  const v=p.values;
  if(p.phase==="admission"){
   requireThat(JSON.stringify(JSON.parse(v[1]))===JSON.stringify(config),"admission config changed");
  }else if(p.phase==="bookkeeping"){
   const c=JSON.parse(v[1]);
   requireThat(state.admitted&&Object.keys(c).length===Object.keys(config).length+2,"bookkeeping shape changed");
   for(const k of Object.keys(config))requireThat(JSON.stringify(c[k])===JSON.stringify(config[k]),"bookkeeping config changed");
   requireThat(c.request_identity_prefix===state.admitted.expected_identity.prefix&&
    typeof c.started_utc==="string"&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(c.started_utc),"bookkeeping identity/time changed");
  }else{
   requireThat(state.hia_invoked&&state.bookkeeping&&v[1]===state.bookkeeping.root&&
    v[2]===String(state.bookkeeping.index),"save location changed");
   const expected=state.hia_exception===null?state.hia_return:
    {transport_exception:state.hia_exception,effect_status:"unknown"};
   requireThat(v[3]===JSON.stringify(expected),"save response differs from actual HIA return");
  }
  requireThat(load(base+"/"+p.phase)===undefined,"existing IO identity: recover original job first");
  return p;
 });
 state.phase_index++;state.pending_io={phase:parsed.phase,record_key:base+"/"+parsed.phase};persistState();
 const result=await remoteProcess(parsed.phase,parsed.args);
 return acceptCompletedIo(parsed.phase,result);
}
// BEGIN_DEFERRED_EXIT_BOUNDARY
const EXIT_SENTINEL=Object.freeze({kind:"deferred_original_cell_exit"});
let deferredCellExit=false;
function localExit(){state.local_exit_requested=true;persistState();throw EXIT_SENTINEL;}
// END_DEFERRED_EXIT_BOUNDARY
const proxy=new Proxy(Object.create(null),{get(_target,name){
 if(name==="exec_command")return adaptedExec;
 logicalOperation("hia_tool_identity",()=>requireThat(typeof name==="string"&&state.admitted&&state.phase_index===2&&
  name===state.admitted.request.tool,"only the admitted frozen HIA tool may be forwarded"));
 return async function(argumentsValue){
  logicalOperation("hia_arguments_identity",()=>requireThat(!state.hia_invoked&&state.bookkeeping&&
   JSON.stringify(argumentsValue)===JSON.stringify(state.admitted.request.arguments),"HIA request changed or repeated"));
  state.hia_invoked=true;thisCallHiaAttempted=true;persistState();event("actual_hia_request/"+name,argumentsValue,null);
  try{
   const result=await tools[name](argumentsValue);
   state.hia_return=result;persistState();event("actual_hia_response/"+name,argumentsValue,result);return result;
  }catch(error){
   state.hia_exception=String(error);persistState();event("actual_hia_transport_exception/"+name,argumentsValue,String(error));throw error;
  }
 };
}});
try{
 beginInvocation();invocationEstablished=true;
 if(remote.operation==="recover_io"){
  requireThat(["admission","bookkeeping","save"].includes(remote.recover_phase),"unknown recovery phase");
  const record=load(base+"/"+remote.recover_phase);
  requireThat(record&&record.request.host===remote.host,"missing original IO request; do not reconstruct or change key");
  state.pending_io={phase:remote.recover_phase,record_key:record.store_key};persistState();
  const result=await collectControllerIo(record);
  if(state.known_failure===null)acceptCompletedIo(remote.recover_phase,result);
  else{state.pending_io=null;persistState();}
  state.recovery_observations=state.recovery_observations||[];
  state.recovery_observations.push({phase:remote.recover_phase,job_id:record.job_id,exit_code:result.exit_code,observed_utc:new Date().toISOString()});persistState();
  text({operation:"recover_io",original_job_id:record.job_id,exit_code:result.exit_code,
   result_store_key:record.store_key,hia_calls_from_recovery:0,next_stage_not_started:true});
 }else{
  const AsyncFunction=Object.getPrototypeOf(async function(){}).constructor;
  await new AsyncFunction("tools","load","store","text","exit",executor)(proxy,load,store,text,localExit);
  state.module_returned=true;persistState();
 }
}catch(error){
 if(error===EXIT_SENTINEL){deferredCellExit=true;journal.original_exit_deferred=true;store(journalKey,journal);}
 else{
  if(invocationEstablished&&state.known_failure===null&&state.pending_io===null){
   state.known_failure={classification:"known_executor_failure",where:"original_executor",error:String(error)};
   persistState();
  }
  journal.error=String(error);journal.failure_classification=state?.known_failure??{
   classification:state?.pending_io?"transport_unresolved":"invocation_admission_rejected"};
  store(journalKey,journal);throw error;
 }
}finally{
 journal.ended_utc=new Date().toISOString();
 journal.execution_state=state;
 journal.actual_hia_call_attempted=thisCallHiaAttempted;store(journalKey,journal);
 const raw=JSON.stringify(journal,null,2)+"\n";
 if(utf8Bytes(raw).length<=1048576){
  const path=remote.root+"/adapter/"+config.stage+"."+remote.invocation+(remote.operation==="recover_io"?".recovery"+remote.recovery_observation:"")+".json";
  const request={host:remote.host,path,expected_version:"absent",data_base64:encodeBase64(raw)};
  store(journalKey+"/publication_request",request);
  try{
   const result=await tools.mcp__codex_apps__h_binary_write(request);
   store(journalKey+"/publication_response",result);
   text({adapter_journal_publication:result.isError===true?"unconfirmed":"returned",
    journal_store_key:journalKey,scientific_retry:false});
  }catch(error){
   store(journalKey+"/publication_exception",String(error));
   text({adapter_journal_publication:"unknown",journal_store_key:journalKey,scientific_retry:false});
  }
 }else text({adapter_journal_publication:"size_guard_rejected",journal_store_key:journalKey,scientific_retry:false});
}

if(deferredCellExit)exit();
