// Execute only once after the exact frozen release gate's complete durable terminal.
function dec(v){return v.structuredContent||JSON.parse(v.content.find(x=>x.type==="text").text);}
function canonical(x){if(x===null||typeof x!=="object")return JSON.stringify(x);if(Array.isArray(x))return "["+x.map(canonical).join(",")+"]";return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}";}
const st=dec(load("target_gate_status")),logs=dec(load("target_gate_logs")),start=dec(load("target_gate_start"));
const id=load("target_gate_id"),request=load("target_gate_request"),sha=load("target_operator_source_sha");
const resultPin=load("target_gate_result"),full=dec(load("target_gate_full_read"));
if(st.job_id!==id||logs.job_id!==id||start.job.id!==id||!start.launch.ok||
 st.state!=="succeeded"||st.exit_code!==0||!st.output_complete||!st.output_durable||
 !st.terminal_publication_confirmed||st.automatic_retry||st.cancelled||st.timed_out)
 throw Error("No exact actual gate terminal success");
for(const key of ["host","executable","cwd","args","idempotency_key"])
 if(canonical(start.job[key])!==canonical(request[key]))throw Error("Actual gate request/start mismatch");
const prefix="/home/qian-qi/work/ndu-n7-target-operator-93254713-v1";
if(request.host!=="rog"||request.executable!=="/usr/bin/python3.14"||
 request.idempotency_key!=="ndu-new7-before-target-release-gate-93254713-v1"||
 canonical(request.args)!==canonical(["-I","-B",prefix+"/source/target_operator.py","--mode","gate","--source-sha",sha]))
 throw Error("Exact frozen gate executable/source");
for(const key of ["stdout","stderr"]){
 const v=logs[key];const hex=Array.from(v.text).map(c=>{const n=c.charCodeAt(0);if(n>127)throw Error("Gate terminal text outside ASCII contract");return n.toString(16).padStart(2,"0");}).join("");
 if(v.offset!==0||v.next_offset!==v.size||!v.eof||v.bytes_hex!==hex||v.size!==v.text.length||
  st.log_bytes[key].seen!==v.size||st.log_bytes[key].stored!==v.size||
  st.log_errors[key]!==null||!st.log_synced[key]||st.log_truncated[key])
  throw Error("Complete authoritative gate streams");
}
const printed=JSON.parse(logs.stdout.text);
if(logs.stderr.size!==0||printed.passed!==true||printed.mode!=="gate"||printed.error!==null||
 printed.finalization_errors.length||canonical(printed.result)!==canonical(resultPin)||
 resultPin.path!==prefix+"/first_gate_v1/RESULT.json"||full.files.length!==1)
 throw Error("The actual normal must return exactly this gate pin");
const f=full.files[0];
if(!f.eof||f.path!==resultPin.path||f.size!==resultPin.bytes||f.sha256!==resultPin.sha256)
 throw Error("Complete original gate result readback");
const gate=JSON.parse(f.text),requests=load("target_read_requests");
if(gate.schema!=="ndu.n7.operator-release-gate.v1"||gate.passed!==true||
 gate.operator_source_manifest_sha256!==sha||gate.private_target_reads!==0||
 gate.requests.length!==35||canonical(gate.requests)!==canonical(requests))
 throw Error("All35 requests must exactly match the frozen actual gate");
if(load("target_source_attempted_marker")!==undefined||load("target_source_progress")!==undefined||
 (load("target_source_returns")||[]).length)throw Error("No reacquisition after any attempt or unknown interruption");
const progress=requests.map(e=>({...e,gate_result:resultPin,status:"PLANNED"}));
store("target_source_attempted_marker",{gate_result:resultPin,gate_job_id:id,attempted_or_unknown:true,created_unix_ms:Date.now()});
store("target_source_progress",progress);
for(const band of [requests.slice(0,7),requests.slice(7)]){
 await Promise.allSettled(band.map(async e=>{
  const pos=e.id-1;progress[pos]={...e,gate_result:resultPin,status:"STARTED_OR_UNKNOWN",started_unix_ms:Date.now()};
  store("target_source_progress",progress);
  try{
   const tool_return_original=await tools.mcp__codex_apps__h_binary_read(e.request);
   store("target_source_return_original_"+e.id,tool_return_original);
   progress[pos]={...progress[pos],finished_unix_ms:Date.now(),
    status:tool_return_original.isError?"FAILED":"RETURNED",tool_return_original};
  }catch(error){progress[pos]={...progress[pos],finished_unix_ms:Date.now(),status:"UNKNOWN",error:{name:error.name,message:error.message}};}
  store("target_source_progress",progress);
 }));
 const attempted=progress.filter(x=>x.status!=="PLANNED");store("target_source_returns",attempted);
 if(attempted.some(x=>x.status!=="RETURNED")){text({passed:false,attempts:attempted.length,statuses:attempted.map(x=>({id:x.id,status:x.status}))});exit();}
}
text({passed:true,actual_source_returns:progress.length,private_bytes_not_printed:true});
