const q=s=>"'"+s.replace(/'/g,"'\\''")+"'";
const helpers=new Function(load("runtime_text_identity_helper_v1")+"return {textIdentity,sha256Bytes};")();
const codec=new Function(load("runtime_utf8_base64_helpers_v1")+"return {base64,unbase64};")();
const task=load("runtime_ordinary_dag_tv104_concrete_preparation_v1").tasks.find(t=>t.tag===tag);
if(!task)throw Error("BOUND_TASK");
const key="runtime_ordinary_dag_tv104_"+tag;
const run=JSON.parse(task.run_text);
if(helpers.textIdentity(task.run_text).sha256!==task.run_identity.sha256||run.maximum_all_route_test_invocations!==1||run.prior_test_invocations!==0)throw Error("BOUND_SINGLE_EXECUTION");
if(load(key+"_dispatch_v1"))throw Error("NO_REPLAY");
const py=task.invocation.argv[0],prep="/tmp/ndu-ordinary-dag-tv104-preparation-ca8ebade3ce1-v1";
const stdoutPath=prep+"/"+tag+".outer.stdout.log",stderrPath=prep+"/"+tag+".outer.stderr.log";
const args={cmd:"umask 077\nset -C\nexec "+task.invocation.argv.map(q).join(" ")+" > "+q(stdoutPath)+" 2> "+q(stderrPath),shell:"bash",login:false,workdir:task.invocation.cwd,yield_time_ms:1000,max_output_tokens:2000};
store(key+"_dispatch_v1",{run_identity:task.run_identity,argv:task.invocation.argv,tool_arguments:args,maximum_invocations:1,library_uploads:0});
let result=await tools.exec_command(args),observations=[result];
store(key+"_execution_observations_v1",observations);
for(let i=0;result.session_id&&i<3;i++){
 result=await tools.write_stdin({session_id:result.session_id,chars:"",yield_time_ms:20000,max_output_tokens:2000});
 observations.push(result);store(key+"_execution_observations_v1",observations);
}
if(result.exit_code===undefined){text({tag,status:"UNKNOWN",observations});return;}
async function readLocal(path,cap){
 const code="import os,stat,hashlib,json\np="+JSON.stringify(path)+"\nf=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)\ntry:\n s=os.fstat(f)\n if not stat.S_ISREG(s.st_mode) or not 0<=s.st_size<="+cap+": raise ValueError('BOUNDED_REGULAR_FILE')\n h=hashlib.sha256();n=0\n while True:\n  b=os.read(f,65536)\n  if not b: break\n  n+=len(b)\n  if n>"+cap+": raise ValueError('READ_CAP')\n  h.update(b)\n if n!=s.st_size: raise ValueError('READ_SIZE')\n print(json.dumps({'bytes':n,'sha256':h.hexdigest()}),flush=True)\nfinally: os.close(f)\n";
 const header=await tools.exec_command({cmd:q(py)+" -B -I -c "+q(code),shell:"bash",login:false,workdir:"/",yield_time_ms:10000,max_output_tokens:1000});
 if(header.exit_code!==0)throw Error("READ_HEADER "+path+" "+header.output);
 const pin=JSON.parse(header.output),offsets=[];for(let n=0;n<pin.bytes;n+=32768)offsets.push(n);
 const results=await Promise.allSettled(offsets.map(offset=>{
  const c="import os,base64,json,stat\nf=os.open("+JSON.stringify(path)+",os.O_RDONLY|os.O_NOFOLLOW)\ntry:\n s=os.fstat(f)\n if not stat.S_ISREG(s.st_mode) or s.st_size!="+pin.bytes+": raise ValueError('SIZE_CHANGED')\n d=os.pread(f,"+Math.min(32768,pin.bytes-offset)+","+offset+")\n if len(d)!="+Math.min(32768,pin.bytes-offset)+": raise ValueError('SHORT_READ')\n print(base64.b64encode(d).decode('ascii'),flush=True)\nfinally: os.close(f)\n";
  return tools.exec_command({cmd:q(py)+" -B -I -c "+q(c),shell:"bash",login:false,workdir:"/",yield_time_ms:10000,max_output_tokens:26000});
 }));
 const bytes=[];
 for(const r of results){
  if(r.status!=="fulfilled"||r.value.exit_code!==0)throw Error("BOUNDED_PART_READ");
  for(const x of codec.unbase64(r.value.output.trim()))bytes.push(x);
 }
 if(bytes.length!==pin.bytes||helpers.sha256Bytes(bytes)!==pin.sha256)throw Error("TRANSFER_EXACT");
 const textValue=decodeURIComponent(bytes.map(b=>"%"+b.toString(16).padStart(2,"0")).join(""));
 return {path,...pin,text:textValue,header_tool:header,part_tools:results.map(r=>r.value)};
}
const [out,err]=await Promise.all([readLocal(stdoutPath,4<<20),readLocal(stderrPath,4<<20)]);
store(key+"_outer_original_stdout_v1",out);store(key+"_outer_original_stderr_v1",err);
const repo="TrillionniumFoundation/hepta-private-ci";
async function freeze(textValue){
 const expected=helpers.textIdentity(textValue);
 const c=await tools.mcp__codex_apps__github_create_blob({repository_full_name:repo,encoding:"utf-8",content:textValue});
 if(c.structuredContent?.sha!==expected.git_blob)throw Error("BLOB_CREATE");
 const r=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:repo,blob_sha:expected.git_blob});
 if(r.structuredContent?.content!==textValue)throw Error("BLOB_EXACT_READBACK");
 return expected;
}
const rawIdentity=await freeze(out.text),stderrIdentity=await freeze(err.text);
store(key+"_outer_original_git_v1",{stdout:rawIdentity,stderr:stderrIdentity});
const carrier=JSON.parse(out.text);
store(key+"_carrier_v1",carrier);
const a=carrier.archive;
if(carrier.request_id!==run.request_id||!a||a.archive_path!==run.host_root+"/ORDINARY_TEST_ORIGINALS.zip"||a.archive_bytes>(2<<20)||!a.all_members_crc_and_sha256_verified)throw Error("ARCHIVE_BINDING");
const binary=codec.unbase64(a.data_base64);
if(binary.length!==a.archive_bytes||helpers.sha256Bytes(Array.from(binary))!==a.archive_sha256)throw Error("FULL_ARCHIVE_BYTES");
store(key+"_archive_exact_v1",{bytes:a.archive_bytes,sha256:a.archive_sha256,members:a.members,original_bytes:a.original_bytes,carrier_blob:rawIdentity.git_blob,raw_bytes_preserved:true});
const saved=await tools.mcp__codex_apps__library_create_library_file({file:a.archive_path,library_artifact_type:"other"});
store(key+"_library_result_v1",saved);
const base={schema:"hepta.original-ordinary-execution-delivery.v1",tag,request_id:run.request_id,run_identity:task.run_identity,execution_observations:observations,outer_stdout:rawIdentity,outer_stderr:stderrIdentity,archive:{path:a.archive_path,bytes:a.archive_bytes,sha256:a.archive_sha256,members:a.members,original_bytes:a.original_bytes},scientific_passed:result.exit_code===0&&carrier.passed===true&&carrier.supervision?.passed===true&&carrier.supervision?.complete_tree_quiescent===true,library_response_received:true,library_response_is_error:saved.isError===true,library_identity_verification_pending:true,no_retry:true};
store(key+"_delivery_stage_v1",base);
const stage=await freeze(JSON.stringify(base,null,2)+"\n");store(key+"_delivery_stage_blob_v1",stage.git_blob);
text({tag,authoritative_exit_code:result.exit_code,scientific_passed:base.scientific_passed,carrier_blob:rawIdentity.git_blob,archive:base.archive,library_response_keys:Object.keys(saved),library_ids:[...new Set((JSON.stringify(saved).match(/libfile_[A-Za-z0-9_-]+/g)||[]))],delivery_stage_blob:stage.git_blob});