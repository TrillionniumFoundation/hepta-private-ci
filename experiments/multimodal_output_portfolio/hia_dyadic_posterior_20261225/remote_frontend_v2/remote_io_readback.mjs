// Read only the one actual I/O qualification job; this module starts no process/HIA.
const c=load("hia_remote_io_readback");
if(c?.authorized_first_readback!==true)throw Error("missing IO readback authorization");
const gateBase="hia_remote_io_gate/"+c.adapter_manifest_sha256;
if(!Number.isInteger(c.readback_observation)||c.readback_observation<0||c.readback_observation>=100)throw Error("invalid readback observation");
const rootKey=gateBase+"/readback/"+c.readback_observation;
if(load(rootKey+"/result")!==undefined||load(rootKey+"/journal")!==undefined)throw Error("original readback observation already exists");
function originalJson(r){
 if(!r||r.isError===true)throw Error("missing original tool result");
 if(r.structuredContent)return r.structuredContent;
 const t=(r.content||[]).filter(x=>x.type==="text");
 if(t.length!==1)throw Error("expected original JSON block");return JSON.parse(t[0].text);
}
function sourceText(r,sha,size){
 const x=originalJson(r),a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 if(x.offset!==0||x.eof!==true||x.chunk_sha256!==sha||x.size!==size)throw Error("read source identity");
 let bits=0,buffer=0;const bytes=[],v=x.data_base64;
 if(typeof v!=="string"||v.length%4||!/^[A-Za-z0-9+/]*={0,2}(?![\s\S])/.test(v))throw Error("source base64");
 for(const t of v){if(t==="=")break;buffer=(buffer<<6)|a.indexOf(t);bits+=6;if(bits>=8){bits-=8;bytes.push((buffer>>bits)&255);}}
 if(bytes.length!==size)throw Error("source size");
 return decodeURIComponent(bytes.map(v=>"%"+v.toString(16).padStart(2,"0")).join(""));
}
function block(text,begin,end){
 if(text.split(begin).length!==2||text.split(end).length!==2)throw Error("source marker cardinality");
 return text.split(begin)[1].split(end)[0];
}
const manifestOriginal=load("hia_remote_adapter_manifest_read");
const manifestText=sourceText(manifestOriginal,c.adapter_manifest_sha256,originalJson(manifestOriginal).size);
const sourceManifest=JSON.parse(manifestText);
function matchedMember(path,sha,size){
 const rows=(sourceManifest.files||[]).filter(x=>x.path===path);
 if(rows.length!==1||rows[0].sha256!==sha||rows[0].bytes!==size)throw Error("adapter member differs from published manifest");
}
matchedMember("remote_host_adapter.mjs",c.adapter_source_sha256,c.adapter_source_bytes);
matchedMember("io_gate_data_validator.mjs",c.validator_source_sha256,c.validator_source_bytes);
matchedMember("remote_io_readback_body.mjs",c.readback_body_sha256,c.readback_body_bytes);
if(c.adapter_members!==sourceManifest.files.length)throw Error("adapter source count differs");
const source=sourceText(load("hia_remote_adapter_source_read"),c.adapter_source_sha256,c.adapter_source_bytes);
const validator=sourceText(load("hia_remote_io_validator_source_read"),c.validator_source_sha256,c.validator_source_bytes);
const guards=block(source,"// BEGIN_TRANSPORT_PURE_GUARDS","// END_TRANSPORT_PURE_GUARDS");
const collector=block(source,"// BEGIN_SHARED_PROCESS_COLLECTOR","// END_SHARED_PROCESS_COLLECTOR");
const runBody=sourceText(load("hia_remote_io_readback_body_source_read"),c.readback_body_sha256,c.readback_body_bytes);
const precheck=load("hia_remote_transport_precheck/"+c.adapter_manifest_sha256);
if(precheck?.status!=="passed"||precheck.cases.length!==56||
 precheck.adapter_source_sha256!==c.adapter_source_sha256)throw Error("actual paired transport precheck required");
const started=load("hia_remote_io_probe_start_response");
const request=load("hia_remote_io_probe_start_request");
const start=originalJson(started);
const expectedArgs=["-B",c.probe_path,"--root",c.root,"--source",c.science_source,"--publication",c.science_publication,"--adapter-source",c.adapter_source,"--adapter-publication",c.adapter_publication_path];
if(request?.host!==c.host||request.executable!=="/usr/bin/python3"||
 JSON.stringify(request.args)!==JSON.stringify(expectedArgs)||request.cwd!==c.expected_cwd||
 request.env?.PYTHONDONTWRITEBYTECODE!=="1"||request.timeout_seconds!==30||
 request.idempotency_key!=="ndu-post16-io-"+c.adapter_manifest_sha256)
 throw Error("actual probe request differs from frozen command");
if(start.job?.idempotency_key!==request.idempotency_key||start.job?.host!==c.host||
 start.job?.execution_mode!=="operator"||start.job?.executable!==request.executable||
 JSON.stringify(start.job?.args)!==JSON.stringify(request.args))throw Error("actual probe launch identity mismatch");
const priorLedger=load(gateBase+"/ledger");
if(c.readback_observation===0){
 if(priorLedger!==undefined)throw Error("IO readback ledger already exists");
}else{
 if(c.authorized_recovery_observation!==true||priorLedger?.observation!==c.readback_observation-1||
  priorLedger.job_id!==start.job.id||priorLedger.original_request_json!==JSON.stringify(request)||
  priorLedger.original_start_json!==JSON.stringify(started))throw Error("not the original IO job recovery");
 const priorKey=gateBase+"/readback/"+priorLedger.observation;
 if(load(priorKey+"/result")?.status!=="unknown"||load(priorKey+"/verified_gate")!==undefined)
  throw Error("only unresolved readback may be observed; qualified gate needs storage-only recovery");
}
store(gateBase+"/ledger",{observation:c.readback_observation,job_id:start.job.id,
 original_request_json:JSON.stringify(request),original_start_json:JSON.stringify(started)});
const journal={schema:"hepta-hia-remote-io-readback-original-v1",adapter_manifest_sha256:c.adapter_manifest_sha256,
 readback_observation:c.readback_observation,started_utc:new Date().toISOString(),start_original:started,start_request:request,events:[]};
store(rootKey+"/journal",journal);
function event(kind,args,result){
 journal.events.push({kind,args,result,observed_utc:new Date().toISOString()});
 store(rootKey+"/journal",journal);
}
const record={store_key:rootKey+"/collector",job_id:start.job.id,request,launch:start};
store(record.store_key,record);
const remote={host:c.host};
const AsyncFunction=Object.getPrototypeOf(async function(){}).constructor;
const body="const STREAM_CAP=131072,PAGE_BYTES=4096;\n"+guards+"\n"+collector+"\n"+validator+"\n"+runBody;
await new AsyncFunction("tools","store","load","text","remote","event","record","c","rootKey","journal","start","request","precheck",body)(
 tools,store,load,text,remote,event,record,c,rootKey,journal,start,request,precheck);
