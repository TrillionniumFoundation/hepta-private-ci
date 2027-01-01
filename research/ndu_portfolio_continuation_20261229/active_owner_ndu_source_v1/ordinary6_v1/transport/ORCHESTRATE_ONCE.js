const ROOT_GATE="d9c6128541c3045295f65dc33a4dcd6e18298a68";
const REPO="TrillionniumFoundation/hepta-private-ci",P="active455_execution_",D="/tmp/ndu-active455-preparation-ca8ebade3ce1-v1";
const H=new Function(load("content_identity_helper_recovered_v1"))(),RUN=load("active455_RUN"),INV=load("active455_actual_invocation");
const q=s=>"'"+String(s).replace(/'/g,"'\\''")+"'";
const parse=r=>r.structuredContent??JSON.parse((r.content||[]).filter(x=>x.type==="text").map(x=>x.text).join("\n"));
const decode=s=>{if(s.length%4||!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s))throw Error("BASE64_DOMAIN");const abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",len=s.length/4*3-(s.endsWith("==")?2:s.endsWith("=")?1:0),b=new Uint8Array(len);let n=0;for(let i=0;i<s.length;i+=4){const v=(abc.indexOf(s[i])<<18)|(abc.indexOf(s[i+1])<<12)|((s[i+2]==="="?0:abc.indexOf(s[i+2]))<<6)|(s[i+3]==="="?0:abc.indexOf(s[i+3]));if(n<len)b[n++]=(v>>16)&255;if(n<len)b[n++]=(v>>8)&255;if(n<len)b[n++]=v&255;}return b;};
const utf8=b=>{let s="";for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));return [...b].every(x=>x<128)?s:decodeURIComponent(Array.from(b,x=>"%"+x.toString(16).padStart(2,"0")).join(""));};
async function git(t,label){const id=H.identity(t),c=await tools.mcp__codex_apps__github_create_blob({repository_full_name:REPO,content:t,encoding:"utf-8"});store(P+"git_create_"+label,c);if(parse(c).sha!==id.git_blob)throw Error("GIT_CREATE_"+label);const r=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:REPO,blob_sha:id.git_blob});store(P+"git_read_"+label,r);if(parse(r).content!==t)throw Error("GIT_READ_"+label);return id;}
const calls=[];let collection={start_ms:null,maximum_ms:900000,maximum_chunk_reads:512,chunk_reads:0,file_info_reads:0,complete:false};
function tick(){if(collection.start_ms!==null&&Date.now()-collection.start_ms>900000)throw Error("COLLECTION_DEADLINE");}
async function record(promise,label){const r=await promise;calls.push({label,result:r});store(P+"calls",calls);return r;}
async function command(args,label,max=100000){tick();let r=await record(tools.exec_command({cmd:args.map(q).join(" "),workdir:"/",yield_time_ms:1000,max_output_tokens:max}),label);let output=r.output||"";const session=r.session_id;while(!Number.isInteger(r.exit_code)&&session){tick();r=await record(tools.write_stdin({session_id:session,chars:"",yield_time_ms:1000,max_output_tokens:max}),label+"_poll");output+=r.output||"";}if(r.exit_code!==0)throw Error("DATA_COMMAND_"+label);return {...r,output};}
async function capture(path,cap,label){
 tick();collection.file_info_reads++;store(P+"collection",collection);
 const ir=await command([RUN.object.python_identity.path,"-I","-S",D+"/READ_FILE_BYTES_V1.py",path,"info",String(cap)],label+"_info",2000);
 const info=JSON.parse(ir.output),count=Math.ceil(info.bytes/65536);if(info.path!==path||info.bytes>cap||collection.chunk_reads+count>512)throw Error("CAPTURE_DOMAIN");
 const parts=new Array(count),pins=new Array(count);
 for(let start=0;start<count;start+=4){
  tick();const indexes=Array.from({length:Math.min(4,count-start)},(_,i)=>start+i);
  collection.chunk_reads+=indexes.length;store(P+"collection",collection);
  const results=await Promise.allSettled(indexes.map(async i=>{
   const r=await command([RUN.object.python_identity.path,"-I","-S",D+"/READ_FILE_BYTES_V1.py",path,"chunk",String(cap),JSON.stringify(info.version),String(i*65536),"65536"],label+"_chunk_"+i);
   const c=JSON.parse(r.output),b=decode(c.data_base64);
   if(c.offset!==i*65536||c.bytes!==b.length||JSON.stringify(c.version)!==JSON.stringify(info.version)||c.total_bytes!==info.bytes||H.sha256(b)!==c.sha256)throw Error("CHUNK_IDENTITY");
   return {i,c};
  }));
  for(const r of results){if(r.status!=="fulfilled")throw r.reason;parts[r.value.i]=r.value.c;pins[r.value.i]={index:r.value.i,...await git(JSON.stringify(r.value.c)+"\n",label+"_chunk_"+r.value.i)};}
  notify({stage:"active455_original_bytes",artifact:label,retained_chunks:parts.filter(Boolean).length,total_chunks:count,elapsed_ms:Date.now()-collection.start_ms});
 }
 const bytes=new Uint8Array(info.bytes);let offset=0;
 for(const row of parts){const b=decode(row.data_base64);if(row.offset!==offset)throw Error("CHUNK_ORDER");bytes.set(b,offset);offset+=b.length;}
 if(offset!==info.bytes||H.sha256(bytes)!==info.sha256)throw Error("COMPLETE_FILE_SHA");
 const obj={schema:"hepta.active455.complete-file-byte-carrier.v1",label,info,chunks:pins,RUN:RUN.identity,root_gate:ROOT_GATE};
 const carrier=await git(JSON.stringify(obj,null,2)+"\n",label+"_carrier");
 store(P+"capture_"+label,{info,carrier,chunks:pins,bytes});return {info,carrier,bytes};
}


async function writeFiles(rows,label){
 tick();const script="import os,json,hashlib,stat\nrows=json.loads("+JSON.stringify(JSON.stringify(rows))+")\nfor row in rows:\n data=row['text'].encode('utf-8'); fd=None; first=None\n try:\n  fd=os.open(row['path'],os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)\n  rest=memoryview(data)\n  while rest:\n   n=os.write(fd,rest)\n   if n<=0:raise OSError('SHORT_WRITE')\n   rest=rest[n:]\n  os.fsync(fd)\n except BaseException as e:first=(e,e.__traceback__)\n finally:\n  if fd is not None:\n   try:os.close(fd)\n   except BaseException as e:\n    if first is None:first=(e,e.__traceback__)\n if first:raise first[0].with_traceback(first[1])\n print(json.dumps({'path':row['path'],'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}),flush=True)\n";
 const cmd=q(RUN.object.python_identity.path)+" -I -S - <<'ACTIVE455_DATA_WRITE'\n"+script+"\nACTIVE455_DATA_WRITE";
 let r=await record(tools.exec_command({cmd,workdir:"/",yield_time_ms:1000,max_output_tokens:4000}),label);
 const sid=r.session_id;while(!Number.isInteger(r.exit_code)&&sid){tick();r=await record(tools.write_stdin({session_id:sid,chars:"",yield_time_ms:1000,max_output_tokens:4000}),label+"_poll");}
 if(r.exit_code!==0)throw Error("EXCLUSIVE_WRITE_"+label);
 return r;
}
if(load("active455_science_submitted"))throw Error("SCIENCE_ALREADY_SUBMITTED");
if(H.identity(load("active455_final_root_gate_text")).git_blob!==ROOT_GATE||
RUN.identity.git_blob!=="dd8afa89e7887c87a227c665aae9195cbc4e60e0"||
H.identity(RUN.text).sha256!==RUN.identity.sha256||
H.identity(load("active455_INVOCATION_frozen").text).git_blob!=="3a1f88fcb411d8cbc37b4af00b357a0c812e018f"||
load("active455_BUILD_authoritative").exit_code!==0)throw Error("FROZEN_BINDING");
const orch=load("active455_orchestration_frozen");if(!orch||orch.identity.git_blob!==load("active455_orchestration_execution_blob"))throw Error("ORCHESTRATION_BINDING");
const intent={schema:"hepta.active455.once-intent.v1",root_gate:ROOT_GATE,RUN:RUN.identity,invocation:load("active455_INVOCATION_frozen").identity,orchestration:orch.identity,maximum_all_routes:1,prior_science:0,automatic_retries:0,created_ms:Date.now()};
const intentText=JSON.stringify(intent,null,2)+"\n";
const intentPin=await git(intentText,"intent");store(P+"intent",{text:intentText,identity:intentPin});
await writeFiles([{path:D+"/EXECUTION_INTENT_V1.json",text:intentText}],"intent_write");
let authority=null,stdoutFile=null,stderrFile=null,stdoutText=null,stderrText=null,stdoutPin=null,stderrPin=null,trustedArchive=null,zipFile=null,readback=null,readbackPin=null,primary=null;
const scienceStart=Date.now();store("active455_science_submitted",{intent:intentPin,submitted_ms:scienceStart,attempt:1,all_route_maximum:1});
try{
 const cmd="set -C\numask 077\n"+INV.argv.map(q).join(" ")+" > "+q(D+"/SCIENCE_STDOUT.json")+" 2> "+q(D+"/SCIENCE_STDERR.log");
 let r=await record(tools.exec_command({cmd,workdir:INV.cwd,yield_time_ms:1000,max_output_tokens:4000}),"science_submit");
 const session=r.session_id;store(P+"science_first",r);
 while(!Number.isInteger(r.exit_code)&&session){r=await record(tools.write_stdin({session_id:session,chars:"",yield_time_ms:1000,max_output_tokens:4000}),"science_observe_same_session");}
 if(!Number.isInteger(r.exit_code))throw Error("AUTHORITATIVE_EXIT_UNKNOWN");
 authority=r;store(P+"authority",r);collection.start_ms=Date.now();store(P+"collection",collection);
 notify({stage:"active455_terminal",exit_code:r.exit_code,elapsed_ms:Date.now()-scienceStart,science_attempts:1});
 stdoutFile=await capture(D+"/SCIENCE_STDOUT.json",4194304,"stdout");
 stderrFile=await capture(D+"/SCIENCE_STDERR.log",524288,"stderr");
 stdoutText=utf8(stdoutFile.bytes);stderrText=utf8(stderrFile.bytes);
 stdoutPin=await git(stdoutText,"original_stdout");stderrPin=await git(stderrText,"original_stderr");
 const parsed=JSON.parse(stdoutText),a=parsed.archive;
 if(parsed.request_id!==RUN.object.request_id||!a||a.archive_path!==RUN.object.host_root+"/ORDINARY_TEST_ORIGINALS.zip"||
 !Number.isInteger(a.archive_bytes)||a.archive_bytes<=0||a.archive_bytes>33554432||
 !Number.isInteger(a.members)||a.members<1||a.members>470||!/^[0-9a-f]{64}$/.test(a.archive_sha256)||
 parsed.supervision?.complete_tree_quiescent!==true||parsed.supervision?.cleanup?.complete!==true)throw Error("ARCHIVE_OR_ECHILD_CONTRACT");
 trustedArchive=a;store(P+"trusted_archive",a);
 zipFile=await capture(a.archive_path,33554432,"original_zip");
 if(zipFile.info.bytes!==a.archive_bytes||zipFile.info.sha256!==a.archive_sha256)throw Error("COMPLETE_ZIP_IDENTITY");
 const rr=await command([RUN.object.python_identity.path,"-I","-S",D+"/READ_ORDINARY_ARCHIVE_V1.py",RUN.object.actual_root+"/RUN_ORIGINAL.json",D+"/SCIENCE_STDOUT.json",D+"/SCIENCE_STDERR.log",D+"/READBACK_V1.json",String(authority.exit_code),"470"],"archive_readback",250000);
 readback=JSON.parse(rr.output);readbackPin=await git(rr.output,"archive_readback");store(P+"readback",{object:readback,text:rr.output,identity:readbackPin});
 if(readback.retention_verified!==true||readback.RUN.sha256!==RUN.identity.sha256)throw Error("READBACK_GATE");
}catch(error){primary={type:error?.name||"Error",message:String(error?.message||error),stack:String(error?.stack||"")};store(P+"first_error",primary);}


const terminal={schema:"hepta.active455.original-terminal-retention.v1",request_id:RUN.object.request_id,root_gate:ROOT_GATE,RUN:RUN.identity,invocation:load("active455_INVOCATION_frozen").identity,orchestration:orch.identity,intent:intentPin,scientific_attempts:1,automatic_retries:0,authoritative_terminal:authority,scientific_tool_responses:calls.filter(x=>x.label.startsWith("science_")),original_stdout:stdoutText,original_stderr:stderrText,original_stdout_identity:stdoutPin,original_stderr_identity:stderrPin,stdout_byte_carrier:stdoutFile?.carrier??null,stderr_byte_carrier:stderrFile?.carrier??null,original_zip:zipFile?{info:zipFile.info,carrier:zipFile.carrier}:null,archive_claim:trustedArchive,readback_identity:readbackPin,first_error:primary,cloud_route_observation_blob:"45af5922536d3c866af9ef20eea4d284ba70c53f",scientific_pass:!!(authority?.exit_code===0&&readback?.overall_passed===true),Library_status:"NOT_YET_SAVED",collection:{...collection,observed_ms:Date.now()},completed_science_is_never_retried_for_transfer:true};
const terminalText=JSON.stringify(terminal,null,2)+"\n";
const terminalPin=await git(terminalText,"terminal_carrier");store(P+"terminal_carrier",{text:terminalText,identity:terminalPin,object:terminal});
let libraryRows=[],libraryError=null,xattrResult=null,privateIdentity=null;
try{
 tick();
 const privateKeys=["active455_cloud_start_private","active455_cloud_status_private","active455_cloud_read_private"];
 if(privateKeys.some(k=>load(k)===undefined))throw Error("CLOUD_PRIVATE_ORIGINAL_MISSING");
 const privateText=JSON.stringify({schema:"hepta.active455.cloud-private-originals.v1",invocation:load("active455_cloud_invocation").identity,records:privateKeys.map(key=>({key,result:load(key)})),no_new_cloud_calls:true},null,2)+"\n";
 privateIdentity=H.identity(privateText);if(privateIdentity.bytes>4194304)throw Error("PRIVATE_ENVELOPE_CAP");
 await writeFiles([{path:D+"/ACTIVE455_TERMINAL_CARRIER_V1.json",text:terminalText},{path:D+"/ACTIVE455_CLOUD_PRIVATE_ENVELOPES_V1.json",text:privateText}],"retention_files");
 const paths=[D+"/ACTIVE455_TERMINAL_CARRIER_V1.json",D+"/ACTIVE455_CLOUD_PRIVATE_ENVELOPES_V1.json"];
 const expected=[H.identity(terminalText).bytes,privateIdentity.bytes];
 if(zipFile){paths.unshift(trustedArchive.archive_path);expected.unshift(zipFile.info.bytes);}
 tick();store(P+"library_intent",{paths,expected_bytes:expected,submitted_ms:Date.now(),maximum_attempts:1});
 const saved=await tools.mcp__codex_apps__library_create_library_file({files:paths,library_artifact_type:"other"});
 store(P+"library_original_response",saved);
 const parsed=parse(saved),rows=parsed.results??[parsed];
 libraryRows=rows.map((row,i)=>({original_path:paths[i],status:row.status,library_file_id:row.library_file_id??row.file_id,file_name:row.file_name,path:row.path,current_version_number:row.current_version_number,file_size_bytes:row.file_size_bytes,xattrs:row.xattrs??[]}));
 store(P+"library_rows",libraryRows);
 if(rows.length!==paths.length||libraryRows.some((r,i)=>r.status!=="succeeded"||!r.library_file_id||r.file_size_bytes!==expected[i]||!Number.isInteger(r.current_version_number)))throw Error("LIBRARY_SAVED_IDENTITY_GATE");
 tick();
 const py="import os,json,errno\nrows=json.loads("+JSON.stringify(JSON.stringify(libraryRows))+")\nfor row in rows:\n attrs={x['name']:x['value'] for x in row['xattrs']}\n attrs['user.library-file-id']=row['library_file_id']\n for name,value in attrs.items():\n  encoded=str(value).encode('utf-8')\n  try:old=os.getxattr(row['original_path'],name,follow_symlinks=False)\n  except OSError as error:\n   if error.errno not in (errno.ENODATA,getattr(errno,'ENOATTR',errno.ENODATA)):raise\n   old=None\n  if old is not None and old!=encoded:raise ValueError('EXISTING_DIFFERENT_LIBRARY_IDENTITY')\n  if old is None:os.setxattr(row['original_path'],name,encoded,follow_symlinks=False)\n  if os.getxattr(row['original_path'],name,follow_symlinks=False)!=encoded:raise ValueError('XATTR_READBACK')\n print(json.dumps({'path':row['original_path'],'library_file_id':row['library_file_id'],'version':row['current_version_number'],'xattrs_verified':True}),flush=True)\n";
 const cmd=q(RUN.object.python_identity.path)+" -I -S - <<'ACTIVE455_LIBRARY_IDENTITY'\n"+py+"\nACTIVE455_LIBRARY_IDENTITY";
 let r=await record(tools.exec_command({cmd,workdir:"/",yield_time_ms:1000,max_output_tokens:4000}),"library_local_identity");
 const sid=r.session_id;while(!Number.isInteger(r.exit_code)&&sid){tick();r=await record(tools.write_stdin({session_id:sid,chars:"",yield_time_ms:1000,max_output_tokens:4000}),"library_local_identity_poll");}
 xattrResult=r;if(r.exit_code!==0)throw Error("LIBRARY_LOCAL_XATTR_GAP");tick();collection.complete=!!zipFile;
}catch(error){libraryError={type:error?.name||"Error",message:String(error?.message||error),stack:String(error?.stack||"")};store(P+"library_error",libraryError);}
collection.finished_ms=Date.now();collection.elapsed_ms=collection.start_ms===null?null:collection.finished_ms-collection.start_ms;store(P+"collection",collection);
const receipt={schema:"hepta.active455.delivery-receipt.v1",request_id:RUN.object.request_id,root_gate:ROOT_GATE,RUN:RUN.identity,invocation:load("active455_INVOCATION_frozen").identity,orchestration:orch.identity,intent:intentPin,terminal_carrier:terminalPin,scientific_pass:terminal.scientific_pass,scientific_attempts:1,original_zip:terminal.original_zip,readback:readbackPin,Library:libraryRows,private_envelope_identity:privateIdentity,library_local_identity:xattrResult,first_collection_error:primary,library_error:libraryError,collection,delivery_status:collection.complete&&!libraryError?"COMPLETE_GIT_AND_LIBRARY":"TRANSFER_GAP",original_terminal_pending_fields_preserved:true};
const receiptText=JSON.stringify(receipt,null,2)+"\n",receiptPin=await git(receiptText,"delivery_receipt");
store(P+"delivery",{text:receiptText,identity:receiptPin,object:receipt});
text({stage:"active455_finished",scientific_pass:terminal.scientific_pass,exit_code:authority?.exit_code??null,terminal_carrier:terminalPin,readback:readbackPin,delivery_receipt:receiptPin,delivery_status:receipt.delivery_status,collection,Library:libraryRows.map(({library_file_id,file_name,current_version_number,file_size_bytes,status})=>({library_file_id,file_name,current_version_number,file_size_bytes,status})),first_error:primary,library_error:libraryError});
