/* Separate once-only source-generation phase. No SDK/VM/native/fixture call.
   Root must bind actual Node bytes and external cgroup/process limits first. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import vm from "node:vm";
import os from "node:os";
const started=process.hrtime.bigint(),deadline=started+10000000000n;
const ROOT="/home/qian-qi/HeptaRuntimeTasks/wsp-original379-u2432-bd719729-v1";
const AUTHOR_SHA="74068740177f8d3b0b6e0c491441cc0118316ca3a9d1f007bea21ee3a4537c75";
const OLD_SHA="bf363eb7326bf4539264d692232a25ea76f539b378c01e14a0cf4adbf0850b49";
const need=(x,m)=>{if(!x)throw Error(m);};
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
const wire=v=>Buffer.from(JSON.stringify(v,null,2)+"\n");
const due=()=>need(process.hrtime.bigint()<deadline,"GENERATION_ABSOLUTE_10S_BOUND");
const identity=s=>[s.dev,s.ino,s.size,s.mtimeNs.toString(),s.ctimeNs.toString()].join(":");
function canonical(p){need(typeof p==="string"&&path.isAbsolute(p)&&path.normalize(p)===p,"CANONICAL_PATH");
  need(fs.realpathSync(p)===p,"NO_INPUT_SYMLINK");return p;}
function read(d,max=8388608){due();canonical(d.path);need(Number.isSafeInteger(d.bytes)&&d.bytes>=0&&d.bytes<=max,"INPUT_CAP");
  const fd=fs.openSync(d.path,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
  try{const a=fs.fstatSync(fd,{bigint:true});need(a.isFile()&&Number(a.size)===d.bytes,"EXACT_INPUT_EXTENT");
    const b=fs.readFileSync(fd);const z=fs.fstatSync(fd,{bigint:true});
    need(identity(a)===identity(z)&&b.length===d.bytes&&sha(b)===d.sha256,"ORIGINAL_SOURCE_BYTES");return b;
  }finally{fs.closeSync(fd);}}
function write(p,b){due();need(Buffer.isBuffer(b)&&b.length<=1048576,"GENERATION_OUTPUT_CAP");
  need(path.dirname(p)===out&&path.basename(p)!=="","OUTPUT_ONLY");
  const fd=fs.openSync(p,fs.constants.O_WRONLY|fs.constants.O_CREAT|fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
  try{fs.writeFileSync(fd,b);fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
  const dd=fs.openSync(out,fs.constants.O_RDONLY|fs.constants.O_DIRECTORY);
  try{fs.fsyncSync(dd);}finally{fs.closeSync(dd);}
  return{path:p,bytes:b.length,sha256:sha(b)};}
let out=ROOT+"/generated_once",attempts=0,completed=0;
let config,sourceFreeze,files=[],error=null,outCreated=false;
try{
  need(process.argv.length===5,"ARGV_CONFIG_PATH_BYTES_SHA");
  const configPath=process.argv[2],configBytes=Number(process.argv[3]),configSHA=process.argv[4];
  config=JSON.parse(read({path:configPath,bytes:configBytes,sha256:configSHA}).toString("utf8"));
  need(config.schema==="hepta.original379.raw-ieee-u2432.generation-admission.v1"&&config.source_root===ROOT&&
       config.generation_admitted===true&&config.scientific_execution_admitted===false&&
       config.expected_author_calls===1,"ROOT_SOURCE_GENERATION_ONLY_ADMISSION");
  need(!process.env.NODE_OPTIONS&&!process.env.NODE_PATH,"NO_NODE_INJECTION_OPTIONS");
  need(process.platform==="linux"&&process.arch==="x64"&&process.version===config.node.version,"BOUND_NODE_PLATFORM");
  need(process.execPath===config.node.path&&fs.realpathSync(process.execPath)===config.node.path,"EXACT_NODE_EXECUTABLE");
  read(config.node,134217728);
  need(process.execArgv.length===1&&process.execArgv[0]==="--max-old-space-size=128","NODE_HEAP_CAP");
  const cg=fs.readFileSync("/proc/self/cgroup","utf8").split("\n").filter(x=>x.startsWith("0::"));
  need(cg.length===1,"ONE_CGROUP");const cp="/sys/fs/cgroup/"+cg[0].slice(3).replace(/^\/+/,"");
  const cpu=fs.readFileSync(cp+"/cpu.max","utf8").trim().split(/\s+/);
  const mem=fs.readFileSync(cp+"/memory.max","utf8").trim();
  need(cpu.length===2&&cpu[0]!=="max"&&BigInt(cpu[0])>0n&&BigInt(cpu[0])<=BigInt(cpu[1]),"AT_MOST_ONE_CPU");
  need(mem!=="max"&&BigInt(mem)>0n&&BigInt(mem)<=268435456n&&os.getPriority()>=15,"ACTUAL_256MIB_AND_NICE");
  need(config.source_freeze.path===ROOT+"/SOURCE_FREEZE.json","EXACT_SOURCE_FREEZE_PATH");
  need(config.source_review?.path===ROOT+"/INDEPENDENT_SOURCE_REVIEW.json","EXACT_SOURCE_REVIEW_PATH");
  const sourceReview=JSON.parse(read(config.source_review).toString("utf8"));
  need(sourceReview.schema==="hepta.original379.raw-ieee-u2432.independent-source-review.v1"&&sourceReview.review_pass===true&&
       sourceReview.source_freeze_sha256===config.source_freeze.sha256,"INDEPENDENT_AUTHOR_FIXTURE_OWNER_REVIEW");
  const freezeRaw=read(config.source_freeze);
  sourceFreeze=JSON.parse(freezeRaw.toString("utf8"));
  need(sourceFreeze.schema==="hepta.original379.raw-ieee-u2432.source-freeze.v1"&&
       sourceFreeze.scientific_execution_admitted===false&&sourceFreeze.files.length<=160,"SOURCE_FREEZE");
  const unique=new Set();
  for(const row of sourceFreeze.files){
    need(typeof row.path==="string"&&!path.isAbsolute(row.path)&&!row.path.split("/").includes("..")&&
         !row.path.includes("\\")&&path.posix.normalize(row.path)===row.path&&!unique.has(row.path),"STRICT_RELATIVE_SOURCE");
    unique.add(row.path);const d={...row,path:ROOT+"/"+row.path};read(d);files.push(d);
  }
  const authorDesc=files.find(d=>d.path===ROOT+"/source/author_guard379.js");
  const oldDesc=files.find(d=>d.path===ROOT+"/upstream/original_ndu.core.json");
  need(authorDesc?.bytes===23453&&authorDesc.sha256===AUTHOR_SHA&&oldDesc?.bytes===292299&&oldDesc.sha256===OLD_SHA,"FIXED_AUTHOR_AND_OLD_CORE");
  need(files.some(d=>d.path===fs.realpathSync(process.argv[1])),"THIS_GENERATOR_IN_FREEZE");
  need(!fs.existsSync(out),"CREATE_ONLY_GENERATION_NAMESPACE");fs.mkdirSync(out,{mode:0o700});outCreated=true;
  write(out+"/GENERATION_INTENT.json",wire({schema:"hepta.original379.raw-ieee-u2432.generation-intent.v1",
    source_freeze:config.source_freeze,source_review:config.source_review,
    admission:{path:configPath,bytes:configBytes,sha256:configSHA},node:config.node,author:authorDesc,old_core:oldDesc,
    actual_cgroup:{path:cp,cpu_max:cpu,memory_max:mem,nice:os.getPriority()},
    expected_author_calls:1,SDK_calls:0,VM_calls:0,native_calls:0,automatic_retry:false}));
  const oldText=read(oldDesc).toString("utf8"),authorText=read(authorDesc).toString("utf8");
  const old=JSON.parse(oldText);
  function integerMetadataOnly(value){
    if(typeof value==="number")need(Number.isSafeInteger(value),"LOSSLESS_INTEGER_CORE_JSON");
    else if(value&&typeof value==="object")for(const v of Object.values(value))integerMetadataOnly(v);
  }
  integerMetadataOnly(old.functions.slice(0,9));
  const context=vm.createContext(Object.assign(Object.create(null),{INPUT_CORE_TEXT:oldText}),
    {codeGeneration:{strings:false,wasm:false}});
  const script=new vm.Script(authorText+"\nmakeGuard379Program(JSON.parse(INPUT_CORE_TEXT));",
    {filename:authorDesc.path,displayErrors:true});
  due();attempts=1;
  const generated=script.runInContext(context,{timeout:Math.max(1,Math.min(8000,Number((deadline-process.hrtime.bigint())/1000000n)))});
  completed=1;
  need(generated.schema==="hepta.hia.program.v9"&&generated.module==="protected_original379_u2432_v1"&&
       generated.functions.length===20&&!Object.hasOwn(generated,"exports"),"DERIVED_STRUCTURE_ONLY");
  const expectedHelpers=JSON.parse(JSON.stringify(old.functions.slice(0,9)));
  const renames={set_u64:"set2432",copy512:"copy2432",add512:"add2432",
    sub512:"sub2432",cmp512:"cmp2432",mul_u64:"mul2432_u64"};
  const edits={set_u64:["entry","v4",8,38],copy512:["loop","v9",8,38],
    add512:["loop","v11",8,38],sub512:["loop","v11",8,38],
    cmp512:["entry","v4",8,38],mul_u64:["loop","v16",16,76]};
  for(const helper of expectedHelpers){
    const e=edits[helper.name];
    if(e){const block=helper.blocks.find(b=>b.id===e[0]);
      const op=block?.ops.find(o=>o.out.length===1&&o.out[0].name===e[1]);
      need(op?.op==="const"&&op.out[0].type==="usize"&&op.attrs.value===e[2],
        "ORIGINAL_WIDE_HELPER_CONST");op.attrs.value=e[3];}
    helper.name=renames[helper.name]||helper.name;
    for(const b of helper.blocks)for(const op of b.ops)
      if(op.op==="call"&&renames[op.attrs.function])op.attrs.function=renames[op.attrs.function];
  }
  need(JSON.stringify(generated.functions.slice(0,9))===JSON.stringify(expectedHelpers),
       "EXACT_NINE_HELPER_DERIVATION");
  for(const i of [0,3,4])need(JSON.stringify(generated.functions[i])===JSON.stringify(old.functions[i]),
       "THREE_ORIGINAL_HELPER_OBJECTS_IDENTICAL");
  integerMetadataOnly(generated);
  const coreBytes=wire(generated);
  need(coreBytes.length>0&&coreBytes.length<=1048576,"NEW_CORE_OUTPUT_CAP");
  const core=write(out+"/guard379.core.json",coreBytes);read(core,1048576);
  for(const d of files)read(d);read(config.source_freeze);read(config.node,134217728);due();
  write(out+"/GENERATION_RESULT.json",wire({schema:"hepta.original379.raw-ieee-u2432.generation-result.v1",
    status:"generated_once",source_freeze_sha256:config.source_freeze.sha256,
    source_review:config.source_review,admission:{path:configPath,bytes:configBytes,sha256:configSHA},
    node:config.node,author_sha256:AUTHOR_SHA,
    old_core_sha256:OLD_SHA,core,author_attempts:attempts,author_completed:completed,
    function_count:20,old_helpers_unchanged_indices:[0,3,4],wide_helpers_six_exact_derivation:true,public_exports_absent:true,
    SDK_calls:0,VM_calls:0,native_calls:0,fixture_reference_calls:0,
    target_Core_verifier_calls:0,target_compiler_calls:0,source_postcheck:true,
    elapsed_prefix_before_result_fsync_seconds:Number(process.hrtime.bigint()-started)/1e9,
    actual_external_exit_required:true}));
  due();console.log(JSON.stringify({status:"generated_once",core,author_calls:1}));
}catch(exc){
  error={type:exc?.name||"Error",message:String(exc?.message||exc)};
  if(outCreated&&process.hrtime.bigint()<deadline){
    try{write(out+"/GENERATION_FAILURE.json",wire({error,author_attempts:attempts,author_completed:completed,
      SDK_calls:0,VM_calls:0,native_calls:0,no_retry:true,external_exit_required:true}));}catch{}
  }
  console.error(JSON.stringify(error));process.exitCode=1;
}
