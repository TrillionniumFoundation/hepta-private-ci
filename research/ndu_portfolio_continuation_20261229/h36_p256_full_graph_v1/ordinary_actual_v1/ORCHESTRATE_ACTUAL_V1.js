async function runOriginalOrdinaryOnce(name) {
  const repo="TrillionniumFoundation/hepta-private-ci";
  const prefix="runtime_four_"+name+"_";
  const work="/tmp/ndu-ordinary-four-orchestration-ca8ebade3ce1-v1";
  const run=load(prefix+"run_v1"),inv=load(prefix+"invocation_v1");
  const ledger=load("runtime_four_execution_ledger_v1");
  const entry=ledger.tasks.find(x=>x.name===name);
  if(!entry||entry.current_submissions!==0||entry.prior!==0||entry.maximum_all_routes!==1)throw Error("ONE_SUBMISSION_GATE");
  const quote=s=>String.fromCharCode(39)+s.split(String.fromCharCode(39)).join(String.fromCharCode(39,92,39,39))+String.fromCharCode(39);
  const asciiJSON=v=>JSON.stringify(v,null,2).replace(/[\u007f-\uffff]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"))+"\n";
  async function save(label,body,expected=null){
    const created=await tools.mcp__codex_apps__github_create_blob({repository_full_name:repo,encoding:"utf-8",content:body});
    store(prefix+label+"_create_v1",created);
    const sha=created.structuredContent?.sha;
    if(typeof sha!=="string"||(expected&&sha!==expected))throw Error("GIT_CREATE_IDENTITY:"+label);
    const received=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:repo,blob_sha:sha});
    store(prefix+label+"_readback_v1",received);
    if(received.structuredContent?.content!==body)throw Error("GIT_FULL_READBACK:"+label);
    return {git_blob:sha,bytes:body.length,full_text_equal:true};
  }
  function unbase64ASCII(s){
    if(s.length%4||!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s))throw Error("BASE64_DOMAIN");
    const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let out="";
    for(let i=0;i<s.length;i+=4){
      const a=alphabet.indexOf(s[i]),b=alphabet.indexOf(s[i+1]),c=s[i+2]==="="?0:alphabet.indexOf(s[i+2]),d=s[i+3]==="="?0:alphabet.indexOf(s[i+3]);
      const bytes=[(a<<2)|(b>>4)];
      if(s[i+2]!=="=")bytes.push(((b&15)<<4)|(c>>2));
      if(s[i+3]!=="=")bytes.push(((c&3)<<6)|d);
      for(const x of bytes){if(x>127)throw Error("EXPECTED_ASCII_CARRIER");out+=String.fromCharCode(x);}
    }
    return out;
  }
  const readCode=load("runtime_four_bounded_file_reader_v1");
  async function piece(label,path,offset,cap,take=65536){
    const args={cmd:[inv.argv[0],"-B","-I","-c",readCode,path,String(offset),String(cap),String(take)].map(quote).join(" "),workdir:"/",yield_time_ms:10000,max_output_tokens:80000};
    const r=await tools.exec_command(args);
    store(prefix+label+"_offset_"+offset+"_tool_v1",r);
    if(r.session_id||r.exit_code!==0)throw Error("DATA_READ_UNCONFIRMED:"+label);
    const v=JSON.parse(r.output);
    if(v.path!==path||v.offset!==offset||v.bytes>cap||v.chunk_bytes>take)throw Error("DATA_READ_BINDING:"+label);
    return v;
  }
  async function file(label,path,cap,ascii){
    const parts=[];let offset=0,first=null,body="";
    do{
      const v=await piece(label,path,offset,cap);
      if(first&&(v.bytes!==first.bytes||v.sha256!==first.sha256||v.git_blob!==first.git_blob))throw Error("DATA_CHANGED:"+label);
      if(!first)first=v;
      if(v.next_offset!==offset+v.chunk_bytes||(!v.chunk_bytes&&offset<v.bytes))throw Error("DATA_PROGRESS:"+label);
      parts.push(v);if(ascii)body+=unbase64ASCII(v.data_base64);
      offset=v.next_offset;
    }while(offset<first.bytes);
    if(ascii&&body.length!==first.bytes)throw Error("DATA_ASSEMBLY:"+label);
    store(prefix+label+"_parts_v1",parts);
    if(ascii)store(prefix+label+"_text_v1",body);
    const meta={path,bytes:first.bytes,sha256:first.sha256,git_blob:first.git_blob};
    const git=await save(label,ascii?body:asciiJSON({schema:"hepta.bounded-raw-file-chunks.v1",file:meta,parts}),ascii?first.git_blob:null);
    return {meta,git,...(ascii?{body}:{})};
  }
  entry.current_submissions=1;entry.state="DISPATCH_INTENT_RECORDED";
  store("runtime_four_execution_ledger_v1",ledger);
  const outPath=work+"/"+name+".outer.stdout.json",errPath=work+"/"+name+".outer.stderr.log";
  const launchArgs={cmd:"set -C\nexec "+inv.argv.map(quote).join(" ")+" > "+quote(outPath)+" 2> "+quote(errPath),workdir:inv.cwd,yield_time_ms:1000,max_output_tokens:3000};
  store(prefix+"actual_launch_args_v1",launchArgs);
  const intent=await save("dispatch_intent",asciiJSON({schema:"hepta.ordinary-unique-dispatch-intent.v1",name,request_id:run.request_id,invocation:inv,source_packet:run.original_source_packet_blob,run:load(prefix+"build_report_v1").tasks[0].run_identity,ledger,launch_args:launchArgs,source_and_scientific_argv_unchanged:true,archive_consumer:"Original frozen launcher already verifies ECHILD and every CRC/SHA. Immutable complete stdout is retained before Library; secondary decompression is deferred."}));
  notify({phase:"dispatch",task:name,request_id:run.request_id,intent_blob:intent.git_blob,maximum_all_route:1});
  const responses=[];
  let result=await tools.exec_command(launchArgs);responses.push(result);store(prefix+"actual_tool_responses_v1",responses);
  for(let n=0;result.session_id&&n<5;n++){
    result=await tools.write_stdin({session_id:result.session_id,chars:"",yield_time_ms:10000,max_output_tokens:3000});
    responses.push(result);store(prefix+"actual_tool_responses_v1",responses);
  }
  if(result.session_id||typeof result.exit_code!=="number"){
    entry.state="UNKNOWN_OR_NOT_TERMINAL";store("runtime_four_execution_ledger_v1",ledger);
    const unknown=await save("unknown_terminal",asciiJSON({name,intent,responses,ledger,no_retry:true}));
    return {task:name,status:"UNKNOWN",record:unknown,automatic_retries:0};
  }
  entry.state="TERMINAL_OBSERVED";entry.outer_exit_code=result.exit_code;store("runtime_four_execution_ledger_v1",ledger);
  const authority=await save("authoritative_tool_responses",asciiJSON({name,intent,responses,actual_exit_code:result.exit_code,scientific_invocations_submitted:1}));
  const stdout=await file("original_outer_stdout",outPath,4<<20,true);
  const stderr=await file("original_outer_stderr",errPath,512<<10,false);
  const carrier=JSON.parse(stdout.body);
  if(carrier.request_id!==run.request_id||carrier.authoritative_outer_exit_zero_required!==true)throw Error("CARRIER_REQUEST");
  const archive=carrier.archive;
  if(!archive||archive.archive_path!==run.host_root+"/ORDINARY_TEST_ORIGINALS.zip"
       ||!Number.isInteger(archive.archive_bytes)||archive.archive_bytes<=0||archive.archive_bytes>2097152
       ||typeof archive.data_base64!=="string"||archive.data_base64.length!==4*Math.ceil(archive.archive_bytes/3)
       ||!Number.isInteger(archive.members)||archive.members<1||archive.members>run.bounds.archive_originals+1
       ||archive.all_members_crc_and_sha256_verified!==true)throw Error("PRODUCER_ARCHIVE_BINDING");
  const sup=carrier.supervision;
  if(!sup||sup.complete_tree_quiescent!==true||sup.cleanup?.complete!==true)throw Error("NO_AUTHORITATIVE_ECHILD");
  const zipInfo=await piece("original_zip_info",archive.archive_path,0,2097152,0);
  if(zipInfo.bytes!==archive.archive_bytes||zipInfo.sha256!==archive.archive_sha256)throw Error("LOCAL_ZIP_IDENTITY");
  const manifest=await file("archive_manifest",run.host_root+"/ARCHIVE_MANIFEST.json",262144,true);
  const m=JSON.parse(manifest.body);
  if(!Array.isArray(m.originals)||m.originals.length+1!==archive.members
     ||new Set(m.originals.map(x=>x.path)).size!==m.originals.length
     ||m.originals.reduce((a,r)=>a+r.bytes,0)!==archive.original_bytes
     ||archive.original_bytes+manifest.meta.bytes>4194304)throw Error("INCLUSIVE_ARCHIVE_CAP");
  const expectedSource=new Map(run.source_files.map(r=>["source/"+r.path,r]));
  const gotSource=m.originals.filter(r=>r.path.startsWith("source/"));
  if(gotSource.length!==expectedSource.size)throw Error("ARCHIVE_SOURCE_COUNT");
  for(const r of gotSource){const e=expectedSource.get(r.path);if(!e||e.bytes!==r.bytes||e.sha256!==r.sha256)throw Error("ARCHIVE_SOURCE_PIN");}
  const overall=result.exit_code===0&&carrier.passed===true&&sup.passed===true&&sup.scientific_exit_code===0;
  const acceptance={robust9:"4c83b7303efce9c63612bd9cdebcb195ade400b2",bridge11:"e4e3f1ed98817be67109cdc7c4044a198fbab6d8",is12:"755f7ab129402f816ddf9ad4f30e41d5d1c7dcdd",pstar8:"b874e70f5b11942a1637f2a93607f96d18c05aa7",twopass9:"17a8d872a134bb0ac89ca6fe8144afde4dcc6200",h36seven:"78192fde5c0301a8d95d1ac22885c8edf8181c08",bundle8:"46c82d68c8f55246657bce2b82e73dc21341233a",h36graph8:"053d3a0bce5d4fdce8ca03aee997bb390f6a1394"}[name];
  const receipt={schema:"hepta.ordinary-complete-in-call-retention.v1",task:name,request_id:run.request_id,source_packet:run.original_source_packet_blob,concrete_metadata:load(prefix+"concrete_metadata_git_v1").structuredContent.sha,
    source_preparation_acceptance:acceptance,
    authoritative:authority,original_stdout:stdout.git,original_stdout_identity:stdout.meta,
    original_stderr:stderr.git,original_stderr_identity:stderr.meta,manifest:manifest.git,
    archive:{path:archive.archive_path,bytes:archive.archive_bytes,sha256:archive.archive_sha256,members:archive.members,original_bytes:archive.original_bytes,expanded_inclusive_bytes:archive.original_bytes+manifest.meta.bytes,producer_all_members_crc_and_sha256_verified:true,secondary_decoder_run:false},
    actual_exit_code:result.exit_code,ordinary_suite_passed:overall,supervision:sup,carrier_failure:carrier.failure,
    all_route_submissions:1,automatic_retries:0,source_planned_call_counts:run.source_planned_call_counts,
    counters_are_not_added_dynamic_instrumentation:true,library_state:"PENDING_IMMEDIATE_SAME_ORCHESTRATION_SAVE"};
  const receiptBody=asciiJSON(receipt);const receiptGit=await save("pre_library_retention_receipt",receiptBody);
  const receiptPath=work+"/"+name+".RETENTION_RECEIPT_V1.json";
  const patch="*** Begin Patch\n*** Add File: "+receiptPath+"\n"+receiptBody.slice(0,-1).split("\n").map(x=>"+"+x).join("\n")+"\n*** End Patch";
  const written=await tools.apply_patch(patch);store(prefix+"receipt_file_materialization_v1",written);
  const receiptInfo=await piece("receipt_file_identity",receiptPath,0,2<<20,0);
  if(receiptInfo.git_blob!==receiptGit.git_blob||receiptInfo.bytes!==receiptBody.length)throw Error("RECEIPT_FILE_IDENTITY");
  const uploadPaths=[archive.archive_path,receiptPath];
  const libraryRaw=await tools.mcp__codex_apps__library_create_library_file({files:uploadPaths,library_artifact_type:"other"});
  store(prefix+"library_raw_v1",libraryRaw);
  const candidates=[],seen=new Set();
  function walk(v){
    if(!v||typeof v!=="object")return;
    if(Array.isArray(v)){for(const x of v)walk(x);return;}
    const id=v.library_file_id??v.id;
    if(typeof id==="string"&&/^libfile[-_]/.test(id)&&!seen.has(id)){seen.add(id);candidates.push(v);}
    for(const [k,x] of Object.entries(v))if(k!=="content")walk(x);
  }
  walk(libraryRaw.structuredContent);
  if(!candidates.length)for(const item of libraryRaw.content??[])if(item.type==="text"){try{walk(JSON.parse(item.text));}catch{}}
  const safe=candidates.map(v=>({library_file_id:v.library_file_id??v.id,file_id:v.file_id??null,name:v.file_name??v.name??v.filename??null,
    size_bytes:v.size_bytes??v.file_size_bytes??v.bytes??null,version:v.version??v.version_id??v.current_version??v.version_number??null,xattrs:v.xattrs??null}));
  store(prefix+"library_safe_metadata_v1",safe);
  const final={...receipt,library_state:!libraryRaw.isError&&safe.length===2?"SAVED_TWO_ITEMS_LOCAL_XATTR_PENDING":"SAVE_RESULT_REQUIRES_METADATA_READ",library:safe,pre_library_receipt:receiptGit,library_upload_paths:uploadPaths,local_xattrs:"NOT_YET_APPLIED_OR_VERIFIED",
    all_tool_response_storage:"Full unified execution and read-only byte-read responses retained in functions store; original stdout and stderr bytes and authoritative outcome are immutable Git. Library response is projected to IDs/version/size/xattrs without private URLs.",
    new_scientific_replays:0,unused_reader_proposal_executions:0};
  const finalGit=await save("complete_delivery_carrier",asciiJSON(final));store(prefix+"delivery_carrier_v1",final);store(prefix+"delivery_carrier_git_v1",finalGit);
  entry.state=overall?"TESTS_PASSED_ORIGINALS_SAVED":"FAILED_ORIGINALS_RETAINED";entry.delivery=finalGit.git_blob;store("runtime_four_execution_ledger_v1",ledger);
  notify({phase:"retained",task:name,exit_code:result.exit_code,passed:overall,archive_bytes:archive.archive_bytes,members:archive.members,carrier:finalGit.git_blob,library_items:safe.length});
  return {task:name,passed:overall,exit_code:result.exit_code,original_stdout:stdout.git,archive:final.archive,carrier:finalGit,library:safe,status:entry.state,local_xattrs:final.local_xattrs};
}
