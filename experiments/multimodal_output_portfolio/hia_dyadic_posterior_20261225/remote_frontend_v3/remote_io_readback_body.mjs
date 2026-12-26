let gateResult=null;
// Executed only after the published adapter's actual guard and collector definitions.
async function fullBinary(path){
 const r=await observedTool("mcp__codex_apps__h_binary_read",{host:remote.host,path,offset:0,limit:65536});
 const bytes=base64Bytes(r.data_base64);
 requireThat(r.path===path&&r.offset===0&&r.eof===true&&r.next_offset===r.size&&
  bytes.length===r.size&&r.size<=65536&&/^[0-9a-f]{64}$/.test(r.chunk_sha256),"incomplete binary original");
 return {metadata:r,bytes,text:decodeUtf8(bytes),hex:bytes.map(x=>x.toString(16).padStart(2,"0")).join("")};
}
async function publish(name,value){
 const raw=JSON.stringify(value,null,2)+"\n";
 requireThat(utf8Bytes(raw).length<=1048576,"IO receipt exceeds binary-write cap");
 const requestValue={host:remote.host,path:c.root+"/io_gate/"+name,
  expected_version:"absent",data_base64:encodeBase64(raw)};
 store(rootKey+"/publish/"+name+"/request",requestValue);
 event("receipt_write_request/"+name,requestValue,null);
 let response;
 try{response=await tools.mcp__codex_apps__h_binary_write(requestValue);}
 catch(error){store(rootKey+"/publish/"+name+"/exception",String(error));event("receipt_write_exception/"+name,requestValue,String(error));throw error;}
 store(rootKey+"/publish/"+name+"/response",response);event("receipt_write_response/"+name,requestValue,response);
 requireThat(response?.isError!==true,"IO receipt write refused; original response retained");
 return response;
}
try{
 const collected=await collectOriginal(record);
 requireThat(collected.exit_code===0,"IO probe failed; original terminal and streams retained");
 const stdout=await fullBinary(c.root+"/io_gate/stdout.expected.bin");
 const stderr=await fullBinary(c.root+"/io_gate/stderr.expected.bin");
 const manifest=await fullBinary(c.root+"/io_gate/OUTPUT_MANIFEST.json");
 const environment=await fullBinary(c.root+"/io_gate/ENVIRONMENT.json");
 const env=JSON.parse(environment.text);
 requireThat(typeof env.executable==="string"&&env.executable.startsWith("/")&&
  !env.executable.slice(1).split("/").some(x=>x==="."||x===".."||x==="")&&!env.executable.includes("\0"),
  "invalid observed executable path");
 const pythonInfo=await observedTool("mcp__codex_apps__h_file_info",{host:remote.host,path:env.executable});
 requireThat(pythonInfo.path===env.executable&&pythonInfo.sha256===env.executable_sha256&&
  Number.isSafeInteger(pythonInfo.size)&&pythonInfo.size>0,"independent executable file identity differs");
 const bindings={host:c.host,root:c.root,science_commit:"53ff686b7077bcffc27117cebc9b6c1ba5902630",
  source_manifest_sha256:"4deb41e9de606383216cbf1cb4747663b16d2986e11df728529dd14828af77d3",
  adapter_manifest_sha256:c.adapter_manifest_sha256,adapter_commit:c.adapter_commit,
  expected_adapter_members:c.adapter_members,expected_key:request.idempotency_key,
  expected_args:request.args,expected_executable:request.executable,expected_cwd:request.cwd,
  expected_source_members:44,expected_python:{executable:env.executable,
   executable_sha256:pythonInfo.sha256,python_version:env.python_version,platform:env.platform}};
 const gate=validateIoGateData({bindings,start,terminal:record.terminal,
  actual:{stdout_hex:record.stream_prefix_hex.stdout,stderr_hex:record.stream_prefix_hex.stderr},
  expected:{stdout:{bytes_hex:stdout.hex,sha256:stdout.metadata.chunk_sha256,size:stdout.metadata.size},
   stderr:{bytes_hex:stderr.hex,sha256:stderr.metadata.chunk_sha256,size:stderr.metadata.size}},
  output_manifest:JSON.parse(manifest.text),environment:env});
 gateResult={...gate,precheck:{cases:56,source_sha256:c.adapter_source_sha256},
  source_count_includes_manifest:false,observed_environment_sha256:environment.metadata.chunk_sha256,
  fixture_manifest_sha256:manifest.metadata.chunk_sha256,
  runtime_version_scope:"reported by the actual immutable IO probe; resolved executable independently checked by normal file_info",
  scientific_prepare_oracle_hia_native_vm_solver_calls:0,readback_observation:c.readback_observation,ended_utc:new Date().toISOString()};
 store(rootKey+"/verified_gate",gateResult);
 store(rootKey+"/result",gateResult);
 await publish("TRANSPORT_PRECHECK.original.json",precheck);
 await publish("RESULT.json",gateResult);
 text({status:"passed",io_only:true,original_job_id:record.job_id,
  result_store_key:rootKey+"/result",scientific_calls:0});
}catch(error){
 const last=journal.events[journal.events.length-1];
 const unknown=record.known_failure==null&&(last?.kind?.startsWith("transport_exception/")||last?.kind?.startsWith("receipt_write_exception/")||
  (record.terminal&&record.terminal.terminal_publication_confirmed!==true));
 gateResult={status:unknown?"unknown":"failed",error:String(error),adapter_manifest_sha256:c.adapter_manifest_sha256,
  original_job_id:record.job_id,scientific_calls:0,automatic_retry:false};
 store(rootKey+"/result",gateResult);throw error;
}finally{
 journal.ended_utc=new Date().toISOString();store(rootKey+"/journal",journal);
 try{await publish("READBACK."+String(c.readback_observation).padStart(3,"0")+".original.json",journal);}
 catch(error){store(rootKey+"/journal_publication_exception",String(error));}
}
