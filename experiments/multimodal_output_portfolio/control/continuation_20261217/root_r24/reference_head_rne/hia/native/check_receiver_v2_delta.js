function(I){
"use strict";
return function(t){
let checks=0;function need(x,m){checks++;if(!x)throw Error("HIA receiver normalization delta: "+m);}
function stable(x){if(Array.isArray(x))return"["+x.map(stable).join(",")+"]";if(x&&typeof x==="object")return"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";return JSON.stringify(x);}
function same(a,b,m){need(stable(a)===stable(b),m);}
const fixed={before:"f5c570977b7983337a21e4e92d4e4068c22e1e46",after:"4dbad9e6eb57fb7b701f8fd7f4719c60e8652217",delta:"510a86d0cb68dd919417202e6760d453b02becd6",map:"5f85bdcdc4cac38bed732a312d9d77cad10b74a8",program:"278790d0bf40a447228959418b972b19ac0d6aee",opcodes:"16dd0f0eb9c7d69cc0bbccc64ec28d4d85f58cf5",schema:"3454d218e6d7a6bf0e2c3819f0ff750a4e53f16b",root_failure:"a5adbf417feceeeb3dd27854cbb206aebcb6c17c",failure:"7f8f55628e6df60b997026ef9821132b17395c35",result:"061a4acb4f1bc46b508ff21840c506c951472837"};
for(const [key,hash]of Object.entries(fixed))need(I.pinText(t[key]).git_blob===hash,"whole pinned "+key);
const d=JSON.parse(t.delta),r=d.replacements;
for(const [key,text]of[["beforeA",t.before],["beforeB",t.before],["afterA",t.after],["afterB",t.after]])need(text.split(r[key]).length===2,"one exact replacement anchor "+key);
need(t.before.replace(r.beforeA,r.afterA).replace(r.beforeB,r.afterB)===t.after,"complete forward delta only");
need(t.after.replace(r.afterA,r.beforeA).replace(r.afterB,r.beforeB)===t.before,"complete inverse delta only");
need(t.program.includes("return payload_sha256(self.structured_bytes if self.structured_bytes is not None\n                              else self.canonical_bytes).hex()"),"actual original input property");
need(t.program.includes('"structured_elaboration_rechecked": checked.structured_bytes is not None')&&t.program.includes('"primitive_core_rechecked": True'),"actual original normalization semantics");
need(t.opcodes.includes('SCALARS = frozenset(WIDTHS) | {"bool", "unit"}')&&t.opcodes.includes('for s in ("i", "u") for n in (8, 16, 32, 64)')&&t.opcodes.includes('"isize": 64, "usize": 64'),"actual complete scalar type set");
need(t.schema.includes('PROFILE_V6 = "closed-ssa-integer-byte-resources-range-fill-64-v6"')&&t.schema.includes("return PRIMITIVE_PROFILES[schema]"),"actual profile lookup");
const map=JSON.parse(t.map),input=JSON.parse(t.input),v=JSON.parse(t.verification),w=JSON.parse(t.worker),c=JSON.parse(t.compile),core=JSON.parse(t.canonical),submitted=input.files[0],canonical=I.pinText(t.canonical);
function artifact(key,path){const p=map.files[path];need(p.encoding==="utf-8","actual text "+path);same(I.pinText(t[key]),p.original_pin,"actual full raw "+path);}
artifact("verification","run/VERIFICATION.json");artifact("canonical","run/VERIFIED_CORE.json");artifact("worker","run/BUILD_CALL_RESULT.json");artifact("compile","run/COMPILE.json");
same(I.pinText(t.input),map.fields.input,"whole original native INPUT");
same(core,JSON.parse(submitted.content),"all actual canonical JSON fields equal submitted document");
same(w.submitted_core,{bytes:submitted.bytes,sha256:submitted.sha256,git_blob:submitted.git_blob},"separate full raw submitted binding retained");
need(submitted.sha256!==canonical.sha256&&submitted.bytes===303949&&canonical.bytes===95852,"actual distinct lexical and canonical objects");
need(v.input_sha256===canonical.sha256&&v.program_sha256===canonical.sha256,"original official verifier canonical identities");
need(w.image.input_sha256===canonical.sha256&&w.image.core_sha256===canonical.sha256&&c.input_sha256===canonical.sha256&&c.core_sha256===canonical.sha256,"actual image and compile same canonical identities");
need(v.input_sha256!==submitted.sha256&&w.image.input_sha256!==submitted.sha256,"both former raw-input comparisons demonstrably false");
const scalar=new Set(["i8","i16","i32","i64","u8","u16","u32","u64","isize","usize","bool","unit"]);
const entries=core.functions.filter(f=>f.params.every(p=>typeof p.type==="string"&&scalar.has(p.type))&&f.returns.every(x=>typeof x==="string"&&scalar.has(x))).map(f=>f.name).sort();
same(v.normalization,{input_sha256:canonical.sha256,core_sha256:canonical.sha256,input_schema:"hepta.hia.program.v6",input_profile:"closed-ssa-integer-byte-resources-range-fill-64-v6",core_schema:"hepta.hia.program.v6",core_profile:"closed-ssa-integer-byte-resources-range-fill-64-v6",structured_elaboration_rechecked:false,primitive_core_rechecked:true,source_ast_required:false,public_scalar_entrypoints:entries},"complete actual primitive normalization object");
need(entries.length===10,"actual ten ordinary scalar entries distinct from two explicit byte exports");
const old=JSON.parse(t.root_failure),independent=JSON.parse(t.failure),result=JSON.parse(t.result);
need(old.failed_gate===independent.failed_gate&&old.failed_gate==="HIA actual receipt: official verification raw/canonical identities","same real old receiver failure retained");
need(independent.actual_native_execution_repeated===false&&independent.qualification_accepted===false,"negative replay never repeats native or accepts old receiver");
need(result.native_execution_accepted===true&&result.checks===17464&&result.job===map.job_id&&result.actual_methods===5&&result.manifest_entries===410,"actual complete new receiver acceptance");
need(result.full_library_received===true&&result.full_archive_received===false&&result.installed_MCP_owner_qualified===false&&result.old_mkl_uniform_bridge_closed===false&&result.no_post_format_native_call===true,"original qualification boundaries retained");
return{schema:"hepta.hia.reference-head.receiver-v2-delta-check.v1",checks,inputs:Object.fromEntries(Object.keys(t).sort().map(k=>[k,I.pinText(t[k])])),only_two_replacements:true,normalization_strengthened:true,actual_raw_submitted:submitted.git_blob,actual_canonical:canonical,old_real_failure_preserved:true,actual_full_receiver_checks:result.checks,actual_native_execution_repeated:false,limits_or_actual_files_modified:false};
};}
