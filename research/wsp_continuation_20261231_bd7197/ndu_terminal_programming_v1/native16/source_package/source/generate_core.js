// Root-only generation entry. This constructs Core; it never invokes HIA/SDK/VM/native.
// Caller must supply the separately reviewed 20s / 256MiB generation envelope.
"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto"),vm=require("node:vm");
const start=process.hrtime.bigint();
function need(ok,msg){if(!ok)throw new Error(msg);}
function due(){need(Number(process.hrtime.bigint()-start)/1e9<10,"GENERATION_WORK_BOUND");}
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
function sig(s){return [s.dev,s.ino,s.mode,s.size,s.mtimeNs,s.ctimeNs,s.nlink].map(String).join(":");}
function openBound(p,bytes,hashExpected){
 need(path.isAbsolute(p)&&path.normalize(p)===p,"ABSOLUTE_CANONICAL_INPUT");
 need(fs.realpathSync(path.dirname(p))===path.dirname(p),"INPUT_PARENT_ALIAS");
 const before=fs.lstatSync(p,{bigint:true});need(before.isFile(),"REGULAR_INPUT");
 const fd=fs.openSync(p,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
 const held=fs.fstatSync(fd,{bigint:true});need(sig(before)===sig(held),"INPUT_NAME_FD");
 need(held.size===BigInt(bytes),"INPUT_BYTES");
 const out=Buffer.alloc(bytes);let offset=0;
 while(offset<bytes){const n=fs.readSync(fd,out,offset,Math.min(65536,bytes-offset),offset);
  need(n>0,"SHORT_INPUT");offset+=n;due();}
 need(sha(out)===hashExpected,"INPUT_SHA");
 const check=()=>{
  need(sig(fs.fstatSync(fd,{bigint:true}))===sig(held)&&
       sig(fs.lstatSync(p,{bigint:true}))===sig(held),"INPUT_AFTER_IDENTITY");
  const hash=crypto.createHash("sha256"),chunk=Buffer.alloc(65536);let at=0;
  while(at<bytes){const n=fs.readSync(fd,chunk,0,Math.min(chunk.length,bytes-at),at);
   need(n>0,"SHORT_AFTER_INPUT");hash.update(chunk.subarray(0,n));at+=n;due();}
  need(hash.digest("hex")===hashExpected,"INPUT_AFTER_SHA");
  need(sig(fs.fstatSync(fd,{bigint:true}))===sig(held)&&
       sig(fs.lstatSync(p,{bigint:true}))===sig(held),"INPUT_FINAL_IDENTITY");
 };
 check();return{fd,raw:out,check,close:()=>fs.closeSync(fd)};
}
function writeNew(root,name,raw){
 need(Buffer.isBuffer(raw),"WRITE_BUFFER");
 const p=path.join(root,name),fd=fs.openSync(p,fs.constants.O_WRONLY|fs.constants.O_CREAT|
  fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
 try{let at=0;while(at<raw.length){const n=fs.writeSync(fd,raw,at,Math.min(65536,raw.length-at),null);
  need(n>0,"SHORT_WRITE");at+=n;due();}fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
 need(fs.readFileSync(p).equals(raw),"WRITE_READBACK");
 return{path:name,bytes:raw.length,sha256:sha(raw)};
}
function json(x){return Buffer.from(JSON.stringify(x,null,2)+"\n","utf8");}
need(process.argv.length===4,"ARGS_BASE_CORE_AND_FRESH_OUTPUT_ROOT");
const basePath=path.resolve(process.argv[2]),root=path.resolve(process.argv[3]);
need(process.argv[2]===basePath&&process.argv[3]===root,"ARGUMENT_ALIAS");
need(fs.realpathSync(path.dirname(root))===path.dirname(root),"OUTPUT_PARENT_ALIAS");
const authorPath=path.join(__dirname,"author_ndu_compare.js");
let base=null,author=null,dirfd=null;
try{
 base=openBound(basePath,449248,"671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8");
 author=openBound(authorPath,8701,"5e411e64bb58a98ff43f7a82c3cf5e2c9b815705235254a9a07eca8d96ad6849");
 const input=JSON.parse(base.raw.toString("utf8"));
 const canonicalBefore=sha(Buffer.from(JSON.stringify(input),"utf8"));
 fs.mkdirSync(root,{mode:0o700});
 dirfd=fs.openSync(root,fs.constants.O_RDONLY|fs.constants.O_DIRECTORY|fs.constants.O_NOFOLLOW);
 writeNew(root,"GENERATION_INTENT.json",json({schema:"hepta.ndu-terminal-gap.generation-intent.v1",
  base_core_sha256:sha(base.raw),author_sha256:sha(author.raw),author_calls_planned:1,
  HIA_compiles:0,VM_calls:0,native_calls:0,source_only_generation:true}));
 const context=vm.createContext({base:input,module:{exports:{}},
  require:name=>{need(name==="node:crypto","AUTHOR_REQUIRE_ALLOWLIST");return crypto;}});
 // The code and canonical old helpers were SHA-bound before execution.
 vm.runInContext(author.raw.toString("utf8"),context,{timeout:1000,filename:authorPath});
 due();
 const result=vm.runInContext("module.exports.makeProgram(base)",context,{timeout:5000});
 need(sha(Buffer.from(JSON.stringify(input),"utf8"))===canonicalBefore,"BASE_OBJECT_UNCHANGED");
 need(result.schema==="hepta.hia.program.v9"&&result.module==="ndu_terminal_gap_q64_v1"
  &&result.functions.length===10,"NEW_CORE_SHAPE");
 need(JSON.stringify(result.functions.slice(0,9))===JSON.stringify(input.functions.slice(0,9)),
      "NINE_ORIGINAL_HELPERS_IDENTICAL");
 need(Object.keys(result).sort().join(",")==="functions,module,schema","NO_EXPORTS");
 const entry=result.functions[9];
 need(entry.name==="ndu_terminal_gap_q64_v1"&&entry.blocks.length===27,"ENTRY_SHAPE");
 need(entry.params.map(x=>x.type).join(",")==="readbuf,mutbuf"
      &&entry.returns.join(",")==="u32","ENTRY_ABI");

 // Fixed Core tick convention: one tick per invocation, op and terminator.
 // These helper maxima include their nested calls and fixed 38/76 loops.
 const caps={zero_words:5127,set2432:392,copy2432:464,get32:16,put32:23,
             add2432:811,sub2432:811,cmp2432:502,mul2432_u64:5489};
 const blocks=new Map(entry.blocks.map(b=>[b.id,b]));
 need(blocks.size===entry.blocks.length,"UNIQUE_BLOCKS");
 const memo=new Map(),active=new Set();
 function blockCost(id){
  if(memo.has(id))return memo.get(id);
  need(blocks.has(id)&&!active.has(id),"ENTRY_MUST_BE_ACYCLIC");
  active.add(id);const b=blocks.get(id);let cost=b.ops.length+1;
  for(const op of b.ops)if(op.op==="call"){
   need(Object.hasOwn(caps,op.attrs.function),"FIXED_DIRECT_HELPER_CALL");
   cost+=caps[op.attrs.function];
  }
  const t=b.term;let tail=0;
  if(t.op==="jump")tail=blockCost(t.target);
  else if(t.op==="branch")tail=Math.max(blockCost(t.then.target),blockCost(t.else.target));
  else need(t.op==="ret","ENTRY_TERMINATOR");
  active.delete(id);memo.set(id,cost+tail);return cost+tail;
 }
 const tickCap=1+blockCost(entry.entry);
 need(tickCap<1000000,"STATIC_TICK_MODEL_BOUND");
 const core=json(result);need(core.length<=1048576,"CORE_BYTE_BOUND");
 base.check();author.check();due();
 const desc=writeNew(root,"ndu_terminal_gap.core.json",core);
 const report={schema:"hepta.ndu-terminal-gap.generation-result.v1",
  source_only_generation:true,author_invocations:1,new_Core_functions:10,
  nine_original_helper_objects_identical:true,public_exports_absent:true,
  entry_blocks:entry.blocks.length,entry_tick_model_upper:tickCap,
  tick_model_scope:"Source-derived under the stated invocation/op/terminator convention; requires binding to the actual VM implementation before execution.",
  input_bytes:120,output_bytes:4096,valid_domain_integer_magnitude_strictly_below_2_power:1028,
  Core:desc,author_sha256:sha(author.raw),base_core_sha256:sha(base.raw),
  HIA_compiles:0,VM_calls:0,native_calls:0,full_financial_kernel_bound:false,
  elapsed_before_report_seconds:Number(process.hrtime.bigint()-start)/1e9};
 writeNew(root,"GENERATION_RESULT.json",json(report));
 fs.fsyncSync(dirfd);base.check();author.check();due();
 process.stdout.write(JSON.stringify(report)+"\n");
} finally {
 if(dirfd!==null)fs.closeSync(dirfd);
 if(author!==null)author.close();
 if(base!==null)base.close();
}
