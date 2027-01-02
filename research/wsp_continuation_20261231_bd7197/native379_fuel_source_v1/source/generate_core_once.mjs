/* Fuel optimization generation: source-only revision. No SDK/VM/native/fixture call.
   One deterministic IR transform; old Core and outcomes retained. Root owns dispatch. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import vm from "node:vm";
import os from "node:os";
const started=process.hrtime.bigint(),deadline=started+10000000000n;
const startCPU=process.cpuUsage();
const ROOT="/home/qian-qi/HeptaRuntimeTasks/wsp-original379-fuel-bd719729-v1";
const KEY="wsp-bd719729-original379-fuel-generate-v1";
const AUTHOR_SHA="c1b121bdc074b03185f15119ee0660d898270b068af72c22db950dc9280289c1";
const SHAPE_SHA="1698b36d89260a8b7bde4ed745720df0cbdcfd0159d9616487e98e70ca85092d";
const OLD_SHA="671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8";
const ORIGINAL_CORE={bytes:449248,sha256:"671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8"};
const NODE={path:"/usr/bin/node",bytes:124827920,
  sha256:"fde6a4bf8d0562f7751d1a2d6cb9b417c4cfe107bbcb0aa3e9a24e125e348f48",version:"v22.23.3"};
const need=(x,m)=>{if(!x)throw Error(m);};
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
const wire=v=>Buffer.from(JSON.stringify(v,null,2)+"\n");
const due=()=>need(process.hrtime.bigint()<deadline,"GENERATION_ABSOLUTE_10S_BOUND");
const identity=s=>[s.dev,s.ino,s.size,s.mtimeNs.toString(),s.ctimeNs.toString()].join(":");
let traceLines=0,traceBytes=0,activePhase=null;
let nodeFD=null,nodeIdentity=null,nodeDescriptor=null,nodeHashPasses=0,nodeHashBytes=0;
const counters={read_calls:0,source_read_bytes:0,write_attempts:0,write_completed:0,
  file_fsync_attempts:0,file_fsync_returned:0,dir_fsync_attempts:0,dir_fsync_returned:0};
function trace(event,phase,detail={}){
  need(typeof phase==="string"&&phase.length<=64,"TRACE_PHASE_BOUND");
  const cpu=process.cpuUsage(startCPU);
  const line=Buffer.from(JSON.stringify({schema:"hepta.original379.fuel-generation-phase.v1",
    sequence:traceLines,event,phase,elapsed_ns:(process.hrtime.bigint()-started).toString(),
    user_cpu_us:cpu.user,system_cpu_us:cpu.system,transform_attempts:attempts,
    transform_returned:completed,...detail})+"\n");
  need(line.length<=1536&&traceLines<128&&traceBytes+line.length<=65536,"TRACE_OUTPUT_BOUND");
  traceLines++;traceBytes+=line.length;
  let off=0;while(off<line.length){const n=fs.writeSync(1,line,off,line.length-off);need(n>0,"TRACE_SHORT_WRITE");off+=n;}
}
function phase(name,fn){
  const previous=activePhase;activePhase=name;trace("begin",name);
  try{const answer=fn();trace("returned",name);activePhase=previous;return answer;}
  catch(e){trace("failed",name,{error_type:String(e?.name||"Error").slice(0,80),
    error_message:String(e?.message||e).slice(0,256)});throw e;}
}
function canonical(p){need(typeof p==="string"&&path.isAbsolute(p)&&path.normalize(p)===p,"CANONICAL_PATH");
  need(fs.realpathSync(p)===p,"NO_INPUT_SYMLINK");return p;}
function read(d,max=8388608){
  due();canonical(d.path);need(Number.isSafeInteger(d.bytes)&&d.bytes>=0&&d.bytes<=max,"INPUT_CAP");
  need(typeof d.sha256==="string"&&/^[0-9a-f]{64}$/.test(d.sha256),"INPUT_DIGEST");
  counters.read_calls++;
  const fd=fs.openSync(d.path,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
  try{const a=fs.fstatSync(fd,{bigint:true}),namedBefore=fs.lstatSync(d.path,{bigint:true});
    need(a.isFile()&&namedBefore.isFile()&&identity(a)===identity(namedBefore)&&Number(a.size)===d.bytes,"EXACT_INPUT_EXTENT");
    const b=fs.readFileSync(fd);counters.source_read_bytes+=b.length;
    const z=fs.fstatSync(fd,{bigint:true}),namedAfter=fs.lstatSync(d.path,{bigint:true});
    need(identity(a)===identity(z)&&identity(a)===identity(namedAfter)&&namedAfter.isFile()&&
      fs.realpathSync(d.path)===d.path&&b.length===d.bytes&&sha(b)===d.sha256,"ORIGINAL_SOURCE_BYTES");return b;
  }finally{fs.closeSync(fd);}
}
function openNode(d){
  due();canonical(d.path);
  need(d.path===NODE.path&&d.bytes===NODE.bytes&&d.sha256===NODE.sha256&&d.version===NODE.version,"FIXED_NODE_DESCRIPTOR");
  need(nodeFD===null,"NODE_FD_ONCE");
  nodeFD=fs.openSync(d.path,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
  nodeDescriptor=d;
  const a=fs.fstatSync(nodeFD,{bigint:true}),named=fs.lstatSync(d.path,{bigint:true});
  need(a.isFile()&&named.isFile()&&Number(a.size)===d.bytes&&identity(a)===identity(named),"NODE_OPEN_IDENTITY");
  nodeIdentity=identity(a);
}
function hashNode(label){
  due();need(nodeFD!==null&&nodeIdentity!==null&&nodeDescriptor!==null,"NODE_FD_HELD");
  const d=nodeDescriptor,a=fs.fstatSync(nodeFD,{bigint:true}),namedBefore=fs.lstatSync(d.path,{bigint:true});
  need(a.isFile()&&namedBefore.isFile()&&identity(a)===nodeIdentity&&
    identity(namedBefore)===nodeIdentity&&fs.realpathSync(d.path)===d.path,"NODE_BEFORE_IDENTITY");
  const block=Buffer.alloc(65536),h=crypto.createHash("sha256");let total=0,chunks=0;
  while(total<d.bytes){
    due();const n=fs.readSync(nodeFD,block,0,Math.min(block.length,d.bytes-total),total);
    need(n>0,"NODE_EARLY_EOF");h.update(block.subarray(0,n));total+=n;chunks++;nodeHashBytes+=n;
  }
  need(fs.readSync(nodeFD,block,0,1,total)===0,"NODE_TRAILING_BYTES");
  const z=fs.fstatSync(nodeFD,{bigint:true}),namedAfter=fs.lstatSync(d.path,{bigint:true});
  const digest=h.digest("hex");
  need(z.isFile()&&namedAfter.isFile()&&identity(z)===nodeIdentity&&identity(namedAfter)===nodeIdentity&&
    fs.realpathSync(d.path)===d.path&&total===d.bytes&&digest===d.sha256,"NODE_AFTER_IDENTITY_AND_FULL_SHA");
  nodeHashPasses++;
  return{phase:label,bytes:total,sha256:digest,chunks,buffer_bytes:65536,
    fd_name_identity:nodeIdentity,held_same_fd:true};
}
function write(p,b){
  due();need(Buffer.isBuffer(b)&&b.length<=1048576,"GENERATION_OUTPUT_CAP");
  need(path.dirname(p)===out&&path.basename(p)!=="","OUTPUT_ONLY");
  const name=path.basename(p);counters.write_attempts++;
  return phase("write_"+name,()=>{
    const fd=fs.openSync(p,fs.constants.O_WRONLY|fs.constants.O_CREAT|fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
    try{
      phase("file_write_"+name,()=>{let off=0;while(off<b.length){
        const n=fs.writeSync(fd,b,off,b.length-off);need(n>0,"OUTPUT_SHORT_WRITE");off+=n;}});
      phase("file_fsync_"+name,()=>{counters.file_fsync_attempts++;fs.fsyncSync(fd);counters.file_fsync_returned++;});
    }finally{fs.closeSync(fd);}
    const dd=fs.openSync(out,fs.constants.O_RDONLY|fs.constants.O_DIRECTORY);
    try{phase("directory_fsync_"+name,()=>{counters.dir_fsync_attempts++;fs.fsyncSync(dd);counters.dir_fsync_returned++;});}
    finally{fs.closeSync(dd);}
    counters.write_completed++;return{path:p,bytes:b.length,sha256:sha(b)};
  });
}
let out=ROOT+"/generated_once",attempts=0,completed=0,shapeAttempts=0,shapeCompleted=0;
const observed={transform_entered:0,transform_returned:0,shape_entered:0,shape_returned:0};
let config,sourceFreeze,files=[],error=null,outCreated=false,nodeBefore=null,nodeAfter=null;
try{
  trace("begin","generation_process");
  need(process.argv.length===5,"ARGV_CONFIG_PATH_BYTES_SHA");
  const configPath=process.argv[2],configBytes=Number(process.argv[3]),configSHA=process.argv[4];
  config=phase("admission_read",()=>JSON.parse(read({path:configPath,bytes:configBytes,sha256:configSHA}).toString("utf8")));
  need(config.schema==="hepta.original379.fuel-generation-admission.v1"&&config.revision===1&&
       config.execution_identity===KEY&&config.source_root===ROOT&&
       config.generation_admitted===true&&config.scientific_execution_admitted===false&&
       config.expected_transform_calls===1&&config.expected_original_author_calls===0&&config.expected_static_shape_calls===1&&config.automatic_retry===false,"ROOT_SOURCE_GENERATION_ONLY_ADMISSION");
  need(!process.env.NODE_OPTIONS&&!process.env.NODE_PATH,"NO_NODE_INJECTION_OPTIONS");
  need(process.platform==="linux"&&process.arch==="x64"&&process.version===config.node.version,"BOUND_NODE_PLATFORM");
  need(process.execPath===config.node.path&&fs.realpathSync(process.execPath)===config.node.path,"EXACT_NODE_EXECUTABLE");
  phase("node_open_held_fd",()=>openNode(config.node));
  nodeBefore=phase("node_full_hash_before",()=>hashNode("before"));
  need(process.execArgv.length===1&&process.execArgv[0]==="--max-old-space-size=128","NODE_HEAP_CAP");
  const resource=phase("cgroup_read",()=>{
    const cg=fs.readFileSync("/proc/self/cgroup","utf8").split("\n").filter(x=>x.startsWith("0::"));
    need(cg.length===1,"ONE_CGROUP");const cp="/sys/fs/cgroup/"+cg[0].slice(3).replace(/^\/+/,"");
    const cpu=fs.readFileSync(cp+"/cpu.max","utf8").trim().split(/\s+/);
    const mem=fs.readFileSync(cp+"/memory.max","utf8").trim();
    need(cpu.length===2&&cpu[0]!=="max"&&BigInt(cpu[0])>0n&&BigInt(cpu[0])<=BigInt(cpu[1]),"AT_MOST_ONE_CPU");
    need(mem!=="max"&&BigInt(mem)>0n&&BigInt(mem)<=268435456n&&os.getPriority()>=15,"ACTUAL_256MIB_AND_NICE");
    return{path:cp,cpu_max:cpu,memory_max:mem,nice:os.getPriority()};
  });
  need(config.source_freeze.path===ROOT+"/SOURCE_FREEZE.json","EXACT_SOURCE_FREEZE_PATH");
  need(config.source_review?.path===ROOT+"/INDEPENDENT_OPTIMIZATION_SOURCE_REVIEW.json","EXACT_SOURCE_REVIEW_PATH");
  const sourceReview=phase("review_read",()=>JSON.parse(read(config.source_review).toString("utf8")));
  need(sourceReview.schema==="hepta.original379.fuel-optimization-source-review.v1"&&
       sourceReview.review_pass===true&&sourceReview.source_freeze_sha256===config.source_freeze.sha256,
       "INDEPENDENT_AUTHOR_FIXTURE_OWNER_REVIEW");
  sourceFreeze=phase("source_freeze_read",()=>JSON.parse(read(config.source_freeze).toString("utf8")));
  need(sourceFreeze.schema==="hepta.original379.fuel-optimization-source-freeze.v1"&&sourceFreeze.revision===1&&
       sourceFreeze.source_package_id==="wsp-original379-fuel-bd719729-v1"&&
       sourceFreeze.scientific_execution_admitted===false&&sourceFreeze.files.length<=160,"SOURCE_FREEZE");
  phase("all_source_hash_before",()=>{
    const unique=new Set();
    for(const row of sourceFreeze.files){
      need(typeof row.path==="string"&&!path.isAbsolute(row.path)&&!row.path.split("/").includes("..")&&
           !row.path.includes("\\")&&path.posix.normalize(row.path)===row.path&&!unique.has(row.path),"STRICT_RELATIVE_SOURCE");
      unique.add(row.path);const d={...row,path:ROOT+"/"+row.path};read(d);files.push(d);
    }
  });
  const authorDesc=files.find(d=>d.path===ROOT+"/source/optimize_guard379_fuel.js");
  const oldDesc=files.find(d=>d.path===ROOT+"/upstream/original379.core.json");
  const shapeDesc=files.find(d=>d.path===ROOT+"/source/check_guard379_fuel_shape.js");
  need(authorDesc?.bytes===19223&&authorDesc.sha256===AUTHOR_SHA&&oldDesc?.bytes===449248&&oldDesc.sha256===OLD_SHA&&shapeDesc?.bytes===12838&&shapeDesc.sha256===SHAPE_SHA,"FIXED_OPTIMIZER_SHAPE_AND_ORIGINAL_CORE");
  need(files.some(d=>d.path===fs.realpathSync(process.argv[1])),"THIS_GENERATOR_IN_FREEZE");
  need(!fs.existsSync(out),"CREATE_ONLY_GENERATION_NAMESPACE");
  phase("create_output_directory",()=>{fs.mkdirSync(out,{mode:0o700});outCreated=true;});
  write(out+"/GENERATION_INTENT.json",wire({schema:"hepta.original379.fuel-generation-intent.v1",
    revision:1,execution_identity:KEY,source_freeze:config.source_freeze,source_review:config.source_review,
    admission:{path:configPath,bytes:configBytes,sha256:configSHA},node:config.node,node_before:nodeBefore,
    optimizer:authorDesc,shape_checker:shapeDesc,old_core:oldDesc,bound_original_core:ORIGINAL_CORE,actual_cgroup:resource,
    expected_transform_calls:1,expected_original_author_calls:0,expected_shape_metadata_calls:1,SDK_calls:0,VM_calls:0,native_calls:0,automatic_retry:false,
    trace_contract:{stream:"stdout",maximum_lines:128,maximum_bytes:65536,clock:"process.hrtime.bigint",
      cpu:"process.cpuUsage; since generation_process",synchronous_stdio:true,external_durable_custody_required:true},
    old_v1_status:"old_generation_history_preserved; original_Core_blocked_by_static_fuel; no_old_evaluate_replay"}));
  const source=phase("optimizer_shape_old_core_read",()=>({
    oldText:read(oldDesc).toString("utf8"),authorText:read(authorDesc).toString("utf8"),
    shapeText:read(shapeDesc).toString("utf8")}));
  const {oldText,authorText,shapeText}=source;
  const old=phase("old_core_json_decode",()=>JSON.parse(oldText));
  function integerMetadataOnly(value){
    if(typeof value==="number")need(Number.isSafeInteger(value),"LOSSLESS_INTEGER_CORE_JSON");
    else if(value&&typeof value==="object")for(const v of Object.values(value))integerMetadataOnly(v);
  }
  integerMetadataOnly(old);
  const context=vm.createContext(Object.assign(Object.create(null),{INPUT_CORE_TEXT:oldText,OBSERVED:observed}),
    {codeGeneration:{strings:false,wasm:false}});
  const body=authorText+"\n"+shapeText+"\nOBSERVED.transform_entered=1;"+
    "\nconst OLD=JSON.parse(INPUT_CORE_TEXT);const GENERATED=optimizeGuard379FuelProgram(OLD);"+
    "\nOBSERVED.transform_returned=1;OBSERVED.shape_entered=1;"+
    "\nconst SHAPE=checkGuard379FuelShape(OLD,GENERATED);OBSERVED.shape_returned=1;"+
    "\n({generated:GENERATED,shape:SHAPE});";
  const script=phase("optimizer_script_construct",()=>new vm.Script(body,
    {filename:authorDesc.path,displayErrors:true}));
  const pair=phase("transform_and_shape_once",()=>{
    due();attempts=1;trace("intent","transform_script_once");
    try{return script.runInContext(context,{timeout:Math.max(1,Math.min(8000,Number((deadline-process.hrtime.bigint())/1000000n)))});}
    finally{completed=observed.transform_returned;shapeAttempts=observed.shape_entered;shapeCompleted=observed.shape_returned;}
  });
  const generated=pair.generated,shape=pair.shape;
  phase("structure_cost_and_17_objects",()=>{
    need(observed.transform_entered===1&&completed===1&&shapeAttempts===1&&shapeCompleted===1,"ONE_TRANSFORM_ONE_SHAPE_METADATA");
    need(generated.schema==="hepta.hia.program.v9"&&generated.module==="protected_original379_u2432_fuel_v2"&&
      generated.functions.length===24&&!Object.hasOwn(generated,"exports"),"OPTIMIZED_STRUCTURE");
    need(shape.structure_pass===true&&shape.original_functions_unchanged===17&&
      shape.replaced_functions===3&&shape.added_functions===4&&shape.checked_loops.length===5&&
      shape.source_bound_upper===9218350&&shape.cap_composed_whole_entry_upper===8396239&&shape.declared_single_case_fuel_upper===9250000&&
      shape.official_single_case_fuel===10000000&&shape.SDK_qualification_admitted===false&&
      shape.semantic_review_still_required===true,"STATIC_COST_SHAPE_ONLY_NOT_SDK");
    integerMetadataOnly(generated);integerMetadataOnly(shape);
  });
  const coreBytes=phase("core_serialize",()=>wire(generated));
  need(coreBytes.length>0&&coreBytes.length<=1048576&&sha(coreBytes)!==ORIGINAL_CORE.sha256,"NEW_BOUNDED_CORE_NOT_OLD_BYTES");
  const core=write(out+"/guard379.core.json",coreBytes);
  phase("core_readback",()=>read(core,1048576));
  const staticShape=write(out+"/STATIC_FUEL_SHAPE.json",wire(shape));
  phase("static_shape_readback",()=>read(staticShape,65536));
  phase("all_source_hash_after",()=>{for(const d of files)read(d);read(config.source_freeze);});
  nodeAfter=phase("node_full_hash_after",()=>hashNode("after"));
  due();
  phase("node_close_held_fd",()=>{fs.closeSync(nodeFD);nodeFD=null;});
  write(out+"/GENERATION_RESULT.json",wire({schema:"hepta.original379.fuel-generation-result.v1",
    revision:1,status:"generated_once",execution_identity:KEY,source_freeze_sha256:config.source_freeze.sha256,
    source_review:config.source_review,admission:{path:configPath,bytes:configBytes,sha256:configSHA},
    node:config.node,node_before:nodeBefore,node_after:nodeAfter,node_hash_passes:nodeHashPasses,
    node_hash_bytes:nodeHashBytes,node_hash_buffer_bytes:65536,optimizer_sha256:AUTHOR_SHA,shape_checker_sha256:SHAPE_SHA,
    old_core_sha256:OLD_SHA,core,original_core_preserved:true,new_core_distinct:true,
    transform_attempts:attempts,transform_entered:observed.transform_entered,transform_completed:completed,
    shape_metadata_attempts:shapeAttempts,shape_metadata_completed:shapeCompleted,static_shape:staticShape,
    original_author_calls:0,function_count:24,original_functions_unchanged:17,replaced_functions:3,added_functions:4,
    public_exports_absent:true,derived_Core_independent_review_required:true,SDK_qualification_admitted:false,
    SDK_calls:0,VM_calls:0,native_calls:0,fixture_reference_calls:0,
    target_Core_verifier_calls:0,target_compiler_calls:0,source_postcheck:true,
    counters_prefix_before_result_write:{...counters},trace_lines_prefix:traceLines,trace_bytes_prefix:traceBytes,
    elapsed_prefix_before_result_fsync_seconds:Number(process.hrtime.bigint()-started)/1e9,
    cpu_prefix_before_result_fsync_microseconds:process.cpuUsage(startCPU),
    old_v1_status:"retained_original_Core_and_all_generation_history; old_fuel_blocker_not_upgraded",actual_external_exit_required:true}));
  due();
  trace("returned","generation_process",{status:"generated_once",core,
    counters_after_result_write:{...counters},node_hash_passes:nodeHashPasses,node_hash_bytes:nodeHashBytes});
}catch(exc){
  error={type:String(exc?.name||"Error").slice(0,80),message:String(exc?.message||exc).slice(0,256)};
  if(outCreated&&process.hrtime.bigint()<deadline){
    try{write(out+"/GENERATION_FAILURE.json",wire({error,revision:1,execution_identity:KEY,phase:activePhase,
      transform_attempts:attempts,transform_entered:observed.transform_entered,transform_completed:completed,
      shape_metadata_attempts:shapeAttempts,shape_metadata_completed:shapeCompleted,node_hash_passes:nodeHashPasses,node_hash_bytes:nodeHashBytes,
      counters_prefix:{...counters},SDK_calls:0,VM_calls:0,native_calls:0,no_retry:true,external_exit_required:true}));}catch{}
  }
  const line=Buffer.from(JSON.stringify({status:"generation_failed",...error,phase:activePhase,
    transform_attempts:attempts,transform_returned:completed})+"\n");
  try{need(line.length<=2048,"STDERR_BOUND");let off=0;while(off<line.length){
    const n=fs.writeSync(2,line,off,line.length-off);if(n<=0)break;off+=n;}}catch{}
  process.exitCode=1;
}finally{
  if(nodeFD!==null){try{fs.closeSync(nodeFD);}catch{process.exitCode=1;}nodeFD=null;}
}
