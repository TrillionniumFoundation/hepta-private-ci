// Pure transport qualification only; no remote process, oracle or HIA invocation.
const c=load("hia_remote_transport_precheck");
if(c?.authorized_first_precheck!==true)throw Error("missing first-precheck authorization");
const key="hia_remote_transport_precheck/"+c.adapter_manifest_sha256;
if(load(key)!==undefined)throw Error("first precheck already has a record");
function readObject(r){
 if(!r||r.isError===true)throw Error("missing original binary read");
 if(r.structuredContent)return r.structuredContent;
 const t=(r.content||[]).filter(x=>x.type==="text");
 if(t.length!==1)throw Error("not one original JSON block");
 return JSON.parse(t[0].text);
}
function decoded(r,sha,size){
 const a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 if(r.offset!==0||r.eof!==true||r.chunk_sha256!==sha||r.size!==size)throw Error("source binary identity");
 const value=r.data_base64;
 if(typeof value!=="string"||value.length%4||!/^[A-Za-z0-9+/]*={0,2}(?![\s\S])/.test(value))throw Error("source base64");
 let bits=0,buffer=0;const bytes=[];
 for(const x of value){if(x==="=")break;buffer=(buffer<<6)|a.indexOf(x);bits+=6;if(bits>=8){bits-=8;bytes.push((buffer>>bits)&255);}}
 if(bytes.length!==size)throw Error("source byte length");
 return decodeURIComponent(bytes.map(x=>"%"+x.toString(16).padStart(2,"0")).join(""));
}
const manifestRead=readObject(load("hia_remote_adapter_manifest_read"));
const manifest=JSON.parse(decoded(manifestRead,c.adapter_manifest_sha256,manifestRead.size));
const members=(manifest.files||[]).filter(x=>x.path==="remote_host_adapter.mjs");
if(members.length!==1||members[0].sha256!==c.adapter_source_sha256||members[0].bytes!==c.adapter_source_bytes)throw Error("precheck adapter differs from manifest");
const source=decoded(readObject(load("hia_remote_adapter_source_read")),c.adapter_source_sha256,c.adapter_source_bytes);
const executor=decoded(readObject(load("hia_remote_original_executor_read")),
 "8cac32d6c8a597e442841719a7d9eef04ec9ac23344cb3ec935ed4bd6817ecf8",8277);
function block(text,begin,end){
 if(text.split(begin).length!==2||text.split(end).length!==2)throw Error("guard marker cardinality");
 return text.split(begin)[1].split(end)[0];
}
const guards=block(source,"// BEGIN_TRANSPORT_PURE_GUARDS","// END_TRANSPORT_PURE_GUARDS");
const g=new Function("const STREAM_CAP=131072,PAGE_BYTES=4096;\n"+guards+
 "\nreturn {parseCanonicalCommand,extractPythonBodies,shellQuote,checkedPage,checkedTerminal,decodeUtf8,successorPlan,sameConfigExceptMode,logicalGuard,originalIdentityChecker,checkedExecOutput};")();
const report={schema:"hepta-hia-remote-transport-pure-precheck-v1",status:"running",
 adapter_manifest_sha256:c.adapter_manifest_sha256,adapter_source_sha256:c.adapter_source_sha256,
 source_manifest_sha256:"4deb41e9de606383216cbf1cb4747663b16d2986e11df728529dd14828af77d3",
 started_utc:new Date().toISOString(),synthetic_transport_fixtures:true,remote_calls:0,scientific_calls:0,cases:[]};
store(key,report);
function check(name,expectedAccept,operation){
 let actual=null,error=null;
 try{actual=operation();}catch(e){error=String(e);}
 const row={name,expected_accept:expectedAccept,accepted:error===null,actual,error};
 report.cases.push(row);store(key,report);
 if((error===null)!==expectedAccept)throw Error("transport precheck mismatch: "+name);
}
const scripts=g.extractPythonBodies(executor);
const command=(phase,args)=>"python3 -I -c "+[scripts[phase],...args].map(g.shellQuote).join(" ");
try{
 for(const phase of ["admission","bookkeeping","save"]){
  const args=phase==="save"?["fixture_root","0",JSON.stringify({fixture:"O'Reilly\n€"})]:
   [JSON.stringify({fixture:"O'Reilly\n€"})];
  check("canonical_"+phase,true,()=>{
   const result=g.parseCanonicalCommand(command(phase,args),scripts);
   if(result.phase!==phase||JSON.stringify(result.values.slice(1))!==JSON.stringify(args))throw Error("round trip");
   return {phase:result.phase,argv_words:result.args.length};
  });
 }
 const good=command("admission",[JSON.stringify({fixture:true})]);
 const invalidCommands=[
  ["wrong_executable",good.replace("python3 ","python ")],
  ["missing_isolation",good.replace("-I -c ","-c ")],
  ["unknown_python_body","python3 -I -c "+[scripts.admission+"# changed", "{}"].map(g.shellQuote).join(" ")],
  ["extra_argument",command("admission",["{}","extra"])],
  ["trailing_shell",good+"; true"],
  ["noncanonical_delimiter",good.replace(" -I -c "," -I -c  ")]
 ];
 for(const [name,value] of invalidCommands)check(name,false,()=>g.parseCanonicalCommand(value,scripts));
 const p0={bytes_hex:"e2",offset:0,next_offset:1,size:3,eof:false};
 const p1={bytes_hex:"82ac",offset:1,next_offset:3,size:3,eof:true};
 check("split_utf8_first_page",true,()=>g.checkedPage(p0,0,3));
 check("split_utf8_complete",true,()=>{
  const value=g.decodeUtf8([...g.checkedPage(p0,0,3),...g.checkedPage(p1,1,3)]);
  if(value!=="€")throw Error("UTF-8 split lost bytes");return value;
 });
 for(const [name,page,offset] of [
  ["wrong_cursor",{...p0,offset:1},0],["premature_eof",{...p0,eof:true},0],
  ["no_progress",{bytes_hex:"",offset:0,next_offset:0,size:3,eof:false},0],
  ["invalid_hex",{...p0,bytes_hex:"zz"},0]
 ])check(name,false,()=>g.checkedPage(page,offset,3));
 const terminal={job_id:"fixture-job",audit_recorded:true,automatic_retry:false,terminal_publication_protocol:1,
  terminal_publication_confirmed:true,output_complete:true,
  output_durable:true,exit_code:0,state:"succeeded",timed_out:false,cancelled:false,
  log_errors:{stdout:null,stderr:null},log_synced:{stdout:true,stderr:true},
  log_truncated:{stdout:false,stderr:false},
  log_bytes:{stdout:{seen:0,stored:0},stderr:{seen:0,stored:0}}};
 const copy=value=>JSON.parse(JSON.stringify(value));
 check("complete_success_terminal",true,()=>{g.checkedTerminal(terminal,"fixture-job");return true;});
 const negativeTerminals=[
  ["wrong_terminal_job",x=>x.job_id="other"],
  ["not_terminal",x=>x.terminal_publication_confirmed=false],
  ["not_durable",x=>x.output_durable=false],
  ["exit_zero_failed_state",x=>x.state="failed"],
  ["exit_zero_timeout",x=>x.timed_out=true],
  ["exit_zero_cancelled",x=>x.cancelled=true],
  ["truncated_stderr",x=>x.log_truncated.stderr=true],
  ["log_seen_stored_disagree",x=>x.log_bytes.stdout.seen=1]
 ];
 for(const [name,mutate] of negativeTerminals)check(name,false,()=>{const t=copy(terminal);mutate(t);g.checkedTerminal(t,"fixture-job");return true;});
 const io=()=>({state:"terminal_complete",job_id:"fixture-job",terminal:copy(terminal),
  result:{exit_code:0,stderr:"",output:"fixture"}});
 const identityChecker=g.originalIdentityChecker(executor);
 const expected={prefix:"ndu-hia-posterior16-29c21622-20261225-v4",
  catalog_sha256:"61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
  tool:"mcp__codex_apps__h_hia_artifact",request_key:"ndu-hia-posterior16-29c21622-20261225-v4/source"};
 const admitted={request:{tool:expected.tool,arguments:{request_key:expected.request_key,catalog_sha256:expected.catalog_sha256}},
  expected_identity:expected};
 const fixtureRoot="/fixture";
 const bookkeeping={root:fixtureRoot+"/calls/source",index:0};
 const prior={config:{mode:"submit",stage:"source"},hia_invoked:false,hia_return:null,hia_exception:null,module_returned:false,
  admitted,bookkeeping,known_failure:null,pending_io:null,phase_validation:{admission:"accepted",bookkeeping:"accepted",save:"accepted"}};
 const done={admission:io(),bookkeeping:io(),save:io()};
 const successCases=[
  ["restart_before_intent",prior,{admission:io()},"restart_controller_before_intent"],
  ["restart_existing_observation",{...prior,config:{...prior.config,mode:"observe"}},{admission:io()},"restart_observation_before_bookkeeping"],
  ["observe_existing_intent",prior,{admission:io(),bookkeeping:io()},"observe_original_intent_before_hia"],
  ["observe_unknown_hia",{...prior,hia_invoked:true},{admission:io(),bookkeeping:io()},"observe_original_hia_unknown"],
  ["observe_saved_pending",{...prior,hia_invoked:true,hia_return:{structuredContent:{status:"accepted"}},module_returned:true},done,"observe_pending_original_request"],
  ["observe_recovered_save",{...prior,hia_invoked:true,hia_return:{structuredContent:{status:"accepted"}}},done,"observe_original_request_after_recovered_save"]
 ];
 for(const [name,p,records,expected] of successCases)check(name,true,()=>{
  const answer=g.successorPlan(p,records);if(answer.kind!==expected)throw Error("wrong successor");return answer;
 });
 const failed=io();failed.result.exit_code=1;failed.terminal.exit_code=1;failed.terminal.state="failed";
 const unknown=io();unknown.state="unknown_or_failed";
 const rejectionCases=[
  ["unresolved_io",prior,{admission:unknown}],
  ["failed_io",prior,{admission:failed}],
  ["missing_admission",prior,{}],
  ["hia_without_bookkeeping",{...prior,hia_invoked:true},{admission:io()}],
  ["known_response_without_save",{...prior,hia_invoked:true,hia_return:{structuredContent:{status:"accepted"}}},{admission:io(),bookkeeping:io()}],
  ["completed_stage_no_successor",{...prior,hia_invoked:true,hia_return:{structuredContent:{status:"completed"}}},done],
  ["rejected_stage_no_successor",{...prior,hia_invoked:true,hia_return:{structuredContent:{status:"rejected"}}},done]
 ];
 for(const [name,p,records] of rejectionCases)check(name,false,()=>g.successorPlan(p,records));
 check("same_request_observe_mode",true,()=>{
  if(!g.sameConfigExceptMode({mode:"submit",request_sha256:"fixture"},{mode:"observe",request_sha256:"fixture"}))throw Error("same request rejected");return true;
 });
 check("changed_request_rejected",false,()=>{
  if(!g.sameConfigExceptMode({mode:"submit",request_sha256:"old"},{mode:"observe",request_sha256:"new"}))throw Error("changed request");return true;
 });
 check("deferred_exit_runs_finally",true,()=>{
  const code=block(source,"// BEGIN_DEFERRED_EXIT_BOUNDARY","// END_DEFERRED_EXIT_BOUNDARY");
  let persisted=0;const state={local_exit_requested:false};
  const test=new Function("state","persistState",code+
   "\nlet caught=false,finalized=false;try{localExit();}catch(e){if(e!==EXIT_SENTINEL)throw e;caught=true;}finally{finalized=true;}return {caught,finalized};");
  const result=test(state,()=>{persisted++;});
  if(!result.caught||!result.finalized||!state.local_exit_requested||persisted!==1)throw Error("exit boundary failed");return result;
 });
 const output=value=>({exit_code:0,stderr:"",output:typeof value==="string"?value:JSON.stringify(value)});
 for(const [name,phase,value] of [
  ["admission_original_identity_guard","admission",admitted],
  ["bookkeeping_original_root_index","bookkeeping",bookkeeping],
  ["save_original_acknowledgement","save",{saved:true}]
 ])check(name,true,()=>g.checkedExecOutput(phase,output(value),prior.config,fixtureRoot,identityChecker));
 function rejectedOutput(name,phase,value){
  check(name,true,()=>{
   const s=copy(prior),r=output(value);let validationError=null,successorError=null;
   try{g.logicalGuard(s,"controller_output/"+phase,()=>g.checkedExecOutput(phase,r,s.config,fixtureRoot,identityChecker));}
   catch(error){validationError=String(error);}
   if(validationError===null||s.known_failure?.classification!=="known_logical_failure")throw Error("missing permanent logical failure");
   const records={admission:io(),bookkeeping:io(),save:io()};records[phase].result=r;
   try{g.successorPlan(s,records);}catch(error){successorError=String(error);}
   if(!successorError?.includes("known logical/process failure"))throw Error("logical failure authorized successor");
   return {original_output:r,known_failure:s.known_failure,successor_rejected:true,successor_error:successorError};
  });
 }
 rejectedOutput("malformed_admission_json_terminal","admission","bad json");
 const wrongTool=copy(admitted);wrongTool.request.tool="mcp__codex_apps__h_hia_evaluate";
 rejectedOutput("wrong_admission_tool_terminal","admission",wrongTool);
 rejectedOutput("malformed_bookkeeping_json_terminal","bookkeeping","{");
 rejectedOutput("wrong_bookkeeping_root_terminal","bookkeeping",{...bookkeeping,root:"/other/calls/source"});
 rejectedOutput("fractional_bookkeeping_index_terminal","bookkeeping",{...bookkeeping,index:0.5});
 rejectedOutput("false_save_acknowledgement_terminal","save",{saved:false});
 check("permanent_failure_rejects_complete_zero_exit",false,()=>g.successorPlan(
  {...prior,known_failure:{classification:"known_logical_failure",where:"source_identity",error:"fixture"}},done));
 for(const phase of ["admission","bookkeeping","save"])check("unvalidated_"+phase+"_has_no_successor",false,()=>{
  const s=copy(prior);delete s.phase_validation[phase];return g.successorPlan(s,done);
 });
 check("unknown_transport_is_not_known_logical_failure",true,()=>{
  const s=copy(prior);s.pending_io={phase:"admission",record_key:"fixture"};let rejected=false;
  try{g.successorPlan(s,{admission:unknown});}catch(error){rejected=String(error).includes("IO remains unresolved");}
  if(!rejected||s.known_failure!==null)throw Error("unknown transport misclassified");
  return {successor_rejected:true,known_failure:s.known_failure,pending_io:s.pending_io};
 });
 check("resolved_original_transport_requires_validated_output",true,()=>{
  const s=copy(prior);s.phase_validation={};s.admitted=null;s.pending_io={phase:"admission",record_key:"fixture"};
  const value=g.logicalGuard(s,"controller_output/admission",()=>g.checkedExecOutput("admission",output(admitted),s.config,fixtureRoot,identityChecker));
  s.admitted=value;s.pending_io=null;s.phase_validation.admission="accepted";
  const result=g.successorPlan(s,{admission:io()});
  if(result.kind!=="restart_controller_before_intent"||s.known_failure!==null)throw Error("validated original recovery rejected");
  return result;
 });
 check("first_logical_failure_is_immutable",true,()=>{
  const s=copy(prior);
  for(const label of ["first","second"]){try{g.logicalGuard(s,label,()=>{throw Error(label);});}catch(_){}}
  if(s.known_failure?.where!=="first"||s.known_failure.error!=="Error: first")throw Error("first failure overwritten");
  return s.known_failure;
 });
 if(report.cases.length!==56)throw Error("fixed transport precheck count changed");
 report.status="passed";
}catch(error){report.status="failed";report.error=String(error);throw error;}
finally{report.ended_utc=new Date().toISOString();store(key,report);text({status:report.status,cases:report.cases.length,result_store_key:key,scientific_calls:0,remote_calls:0});}
