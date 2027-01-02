"use strict";
function staticBuild(authorRaw,baseRaw,sha256utf8) {
 function need(ok,msg){if(!ok)throw Error(msg);}
 need(sha256utf8(authorRaw)==="5e411e64bb58a98ff43f7a82c3cf5e2c9b815705235254a9a07eca8d96ad6849","AUTHOR_SHA");
 need(sha256utf8(baseRaw)==="671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8","BASE_SHA");
 const base=JSON.parse(baseRaw),baseCanonical=JSON.stringify(base);
 // The only substituted host facility is the SHA256 byte-identity function.
 // The exact author's arithmetic/Core construction is not replaced.
 const crypto={createHash(algo){
  need(algo==="sha256","HASH_ALGORITHM");
  let text="";
  return {update(value,encoding){need(typeof value==="string"&&encoding==="utf8","HASH_INPUT");
   text+=value;return this;},digest(encoding){need(encoding==="hex","HASH_FORMAT");return sha256utf8(text);}};
 }};
 const localModule={exports:{}};
 const defineAuthor=new Function("require","module",authorRaw);
 defineAuthor(name=>{need(name==="node:crypto","REQUIRE_ALLOWLIST");return crypto;},localModule);
 const result=localModule.exports.makeProgram(base);
 need(JSON.stringify(base)===baseCanonical,"BASE_UNCHANGED");
 need(result.schema==="hepta.hia.program.v9"&&result.module==="ndu_terminal_gap_q64_v1","CORE_SCHEMA");
 need(Object.keys(result).sort().join(",")==="functions,module,schema","NO_EXPORTS");
 need(result.functions.length===10,"FUNCTION_COUNT");
 need(JSON.stringify(result.functions.slice(0,9))===JSON.stringify(base.functions.slice(0,9)),"HELPER_IDENTITY");
 const f=result.functions[9];
 need(f.name==="ndu_terminal_gap_q64_v1"&&f.blocks.length===27,"ENTRY_SHAPE");
 need(f.params.map(x=>x.type).join(",")==="readbuf,mutbuf"&&f.returns.join(",")==="u32","ENTRY_ABI");
 const caps={zero_words:5127,set2432:392,copy2432:464,get32:16,put32:23,
             add2432:811,sub2432:811,cmp2432:502,mul2432_u64:5489};
 const bm=new Map(f.blocks.map(b=>[b.id,b])),memo=new Map(),active=new Set();
 need(bm.size===f.blocks.length,"UNIQUE_BLOCKS");
 let staticOps=0,directCalls=0;
 for(const b of f.blocks){staticOps+=b.ops.length;directCalls+=b.ops.filter(x=>x.op==="call").length;}
 function cap(id){
  if(memo.has(id))return memo.get(id);
  need(bm.has(id)&&!active.has(id),"ACYCLIC_KNOWN_TARGET");
  active.add(id);const b=bm.get(id);let n=b.ops.length+1;
  for(const op of b.ops)if(op.op==="call"){need(Object.hasOwn(caps,op.attrs.function),"KNOWN_HELPER");
   n+=caps[op.attrs.function];}
  const t=b.term;
  if(t.op==="jump")n+=cap(t.target);
  else if(t.op==="branch")n+=Math.max(cap(t.then.target),cap(t.else.target));
  else need(t.op==="ret","TERMINATOR");
  active.delete(id);memo.set(id,n);return n;
 }
 const tickCap=1+cap(f.entry);need(tickCap<1000000,"STATIC_TICK_CAP");
 const raw=JSON.stringify(result,null,2)+"\n";
 need(raw.length<=1048576,"CORE_BYTE_CAP");
 return {raw,shape:{functions:10,original_helpers:9,entry_blocks:27,entry_static_ops:staticOps,
   entry_static_direct_calls:directCalls,entry_tick_model_upper:tickCap,
   public_exports_absent:true,old_helper_objects_identical:true},
  counts:{author_definition_evaluations:1,author_constructor_calls:1,HIA_compile:0,HIA_VM:0,native:0},
  build_scope:"V8 source construction with the bound SHA256 host adapter; not Node driver execution or HIA interpretation."};
}
return staticBuild;
