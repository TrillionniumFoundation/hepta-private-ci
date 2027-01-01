
const parse=r=>r.structuredContent??JSON.parse(r.content.filter(x=>x.type==="text").map(x=>x.text).join("\n"));
const clean=x=>{const y=JSON.parse(JSON.stringify(x));const walk=z=>{if(z&&typeof z==="object"){delete z.launch_nonce;for(const v of Object.values(z))walk(v);}};walk(y);return y;};
const git=async(txt)=>{const expected=identity(txt),c=parse(await tools.mcp__codex_apps__github_create_blob({repository_full_name:"TrillionniumFoundation/hepta-private-ci",content:txt,encoding:"utf-8"}));if(c.sha!==expected.git_blob)throw Error("GIT_CREATE");const b=parse(await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:"TrillionniumFoundation/hepta-private-ci",blob_sha:c.sha})).content;if(b!==txt)throw Error("GIT_FULL_READBACK");return expected;};
if(!load("runtime_bank425_build_final_gate")||load("runtime_bank425_science_submitted"))throw Error("SINGLE_DISPATCH_GUARD");
const invocation=load("runtime_bank425_science_invocation");
const original={schema:"hepta.bank425.ordinary6-original-single-dispatch.v1",invocation,run:load("runtime_bank425_run_identity"),metadata_result:load("runtime_bank425_build_result_identity"),source_acceptance:"d2a70e120cc321ae1989bdddef571f22e804b81c",transport_delta:"11169900045a14328affa04e877c01e338a631e6",narrow_peer:"100faf2af5d6b961d55d9dc5189fe898e9172c1d",prior_all_route_invocations:0,current_maximum:1,retry:false};
const intentText=JSON.stringify(original,null,2)+"\n";
const intentIdentity=await git(intentText);store("runtime_bank425_science_intent_identity",intentIdentity);
store("runtime_bank425_science_submitted",true);store("runtime_bank425_science_attempt_count",1);
let phase="start",job=null,status=null,read=null,archive=null,zipIdentity=null,collection=null,problem=null;
try{
 const started=await tools.mcp__codex_apps__h_process_start(invocation);store("runtime_bank425_science_start_raw",started);
 const p=parse(started);store("runtime_bank425_science_start",p);job=p.job;
 if(started.isError||!job?.id)throw Error("UNKNOWN_START_IDENTITY");
 notify({stage:"original_bank6_started",host:job.host,job_id:job.id,maximum_scientific_invocations:1});
 phase="observe_original";
 for(let n=0;n<8;n++){
  const raw=await tools.mcp__codex_apps__h_process_status({host:job.host,job_id:job.id});store("runtime_bank425_science_status_"+n+"_raw",raw);status=parse(raw);store("runtime_bank425_science_status",status);
  if(["succeeded","failed","cancelled","timed_out"].includes(status.state))break;
  if(raw.isError)throw Error("UNKNOWN_ORIGINAL_STATUS");
  await new Promise(r=>setTimeout(r,1000));
 }
 const rawRead=await tools.mcp__codex_apps__h_process_read({host:job.host,job_id:job.id,stdout_offset:0,stderr_offset:0,limit:16384});store("runtime_bank425_science_read_raw",rawRead);read=parse(rawRead);store("runtime_bank425_science_read",read);
 if(!status?.terminal_publication_confirmed||!status.output_complete||!status.output_durable||status.log_truncated?.stdout||status.log_truncated?.stderr||!read.stdout?.eof||!read.stderr?.eof)throw Error("AUTHORITATIVE_TERMINAL_OR_LOG_GAP");
 const scientific=JSON.parse(read.stdout.text);store("runtime_bank425_science_carrier",scientific);
 archive=scientific.archive;
 if(!scientific.supervision?.complete_tree_quiescent||!archive?.all_members_crc_and_sha256_verified)throw Error("NO_QUIESCENT_ARCHIVE");
 if(archive.archive_path!==invocation.cwd+"/host/ORDINARY_TEST_ORIGINALS.zip"||!Number.isInteger(archive.archive_bytes)||archive.archive_bytes<=0||archive.archive_bytes>33554432||archive.members>440||!Number.isInteger(archive.members)||!(/^[a-f0-9]{64}$/).test(archive.archive_sha256))throw Error("ARCHIVE_BINDING");
 notify({stage:"original_bank6_terminal",job_id:job.id,authoritative_state:status.state,exit_code:status.exit_code,test_passed:scientific.passed,archive_bytes:archive.archive_bytes,members:archive.members});
 phase="same_version_data_collection";
 const t0=Date.now(),parts=[],rawErrors=[];
 collection={schema:"hepta.bank425.bounded-readonly-collection.v1",clock_kind:"orchestrator_wall_clock",start_ms:t0,maximum_elapsed_ms:900000,maximum_binary_requests:512,requests:0,bytes_expected:archive.archive_bytes,complete:false,automatic_retries:0};
 store("runtime_bank425_collection",collection);
 const rawInfo=await tools.mcp__codex_apps__h_file_info({host:job.host,path:archive.archive_path});store("runtime_bank425_zip_info_raw",rawInfo);const info=parse(rawInfo);store("runtime_bank425_zip_info",info);
 if(info.size!==archive.archive_bytes||info.sha256!==archive.archive_sha256||!info.version)throw Error("ARCHIVE_FILE_IDENTITY");
 const count=Math.ceil(info.size/65536);if(count>512)throw Error("REQUEST_CAP");
 for(let start=0;start<count;start+=8){
  if(Date.now()-t0>=900000)throw Error("COLLECTION_DEADLINE");
  const indexes=Array.from({length:Math.min(8,count-start)},(_,i)=>start+i);
  collection.requests+=indexes.length;store("runtime_bank425_collection",collection);
  const results=await Promise.allSettled(indexes.map(i=>tools.mcp__codex_apps__h_binary_read({host:job.host,path:info.path,offset:i*65536,limit:65536,expected_version:info.version})));
  for(let k=0;k<indexes.length;k++){const i=indexes[k],r=results[k];store("runtime_bank425_zip_chunk_"+i+"_raw",r);if(r.status!=="fulfilled"){rawErrors.push(i);continue;}const c=parse(r.value);store("runtime_bank425_zip_chunk_"+i,c);if(r.value.isError){rawErrors.push(i);continue;}const b=decode(c.data_base64);if(c.version!==info.version||c.offset!==i*65536||c.next_offset!==c.offset+b.length||sha256(b)!==c.chunk_sha256){rawErrors.push(i);continue;}parts[i]={offset:c.offset,bytes:b.length,sha256:c.chunk_sha256,data_base64:c.data_base64};}
  collection.elapsed_ms=Date.now()-t0;collection.received_chunks=parts.filter(Boolean).length;store("runtime_bank425_collection",collection);
  notify({stage:"bank6_original_zip_collecting",received_chunks:collection.received_chunks,total_chunks:count,elapsed_seconds:collection.elapsed_ms/1000});
  if(rawErrors.length)throw Error("ORIGINAL_CHUNK_GAP");
 }
 if(Date.now()-t0>900000)throw Error("FINAL_COLLECTION_DEADLINE");
 const bytes=new Uint8Array(info.size);let offset=0;
 for(const p of parts){const b=decode(p.data_base64);if(p.offset!==offset)throw Error("CHUNK_ORDER");bytes.set(b,offset);offset+=b.length;}
 if(offset!==info.size||sha256(bytes)!==info.sha256)throw Error("COMPLETE_ZIP_SHA256");
 const packet={schema:"hepta.bank425.complete-original-zip-byte-carrier.v1",original_host:job.host,original_job_id:job.id,run_sha256:load("runtime_bank425_run_identity").sha256,archive_path:info.path,version:info.version,bytes:info.size,sha256:info.sha256,members:archive.members,request_count:collection.requests,chunks:parts};
 const packetText=JSON.stringify(packet,null,2)+"\n";store("runtime_bank425_zip_packet",packet);store("runtime_bank425_zip_packet_text",packetText);zipIdentity=await git(packetText);store("runtime_bank425_zip_packet_identity",zipIdentity);
 collection.elapsed_ms=Date.now()-t0;collection.complete=true;collection.final_sha256=info.sha256;collection.git_byte_carrier=zipIdentity;store("runtime_bank425_collection",collection);
}catch(error){problem={phase,type:error.name,reason_code:"PRESERVED_ORIGINAL_GAP_OR_FAILURE"};store("runtime_bank425_orchestration_error",{phase,message:String(error),stack:error.stack});}
const final={schema:"hepta.bank425.actual-original-terminal-carrier.v1",intent:intentIdentity,job_id:job?.id??null,authority:status?clean(status):null,stdout:read?.stdout?.text??null,stderr:read?.stderr?.text??null,scientific_carrier:load("runtime_bank425_science_carrier")??null,archive,collection,complete_zip_git:zipIdentity,problem,maximum_all_route_invocations:1,actual_submissions:1,science_retries:0,Library_status:"NOT_YET_SAVED",no_model_bank_owner_renderer:true};
const finalText=JSON.stringify(final,null,2)+"\n";store("runtime_bank425_final_carrier",final);store("runtime_bank425_final_carrier_text",finalText);const finalIdentity=await git(finalText);store("runtime_bank425_final_carrier_identity",finalIdentity);text({final_carrier:finalIdentity,authoritative:status?{state:status.state,exit_code:status.exit_code,durable:status.output_durable}:null,complete_zip_git:zipIdentity,problem,collection:collection?{requests:collection.requests,elapsed_ms:collection.elapsed_ms,complete:collection.complete}:null});
