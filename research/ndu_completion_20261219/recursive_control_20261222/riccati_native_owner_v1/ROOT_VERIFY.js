const h=Function(load("r199_helpers"))();
const b=load("ndu_riccati_complete_actual"), c=h.losslessJSON(b.final_capture.original_utf8);
const checks=[];function check(name,ok){checks.push({name,passed:!!ok});}
const pin=(text,p)=>h.utf8(text).length===p.bytes&&h.sha256(text)===p.sha256;
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
check("outer immutable pin",pin(load("ndu_riccati_complete_actual_text"),load("ndu_riccati_complete_actual_pin")||{bytes:2607936,sha256:"8138966fad47ed8ecc759aa8dae943ae0de59f8617a7b8dca5b14a47089eb787"}));
check("capture full text pin",pin(b.final_capture.original_utf8,b.final_capture.pin));
check("capture complete and nonmutating",c.complete&&c.first_error===null&&c.source_writes===0&&c.tests===0&&c.compiler===0);
check("baseline",b.base==="80c6fd8e5464e23587d62ad3c16ba2122ab88f7f"&&c.head===b.base);
const fi=h.unwrap(b.source_capture_transport.file_info);let off=0,parts=[];
for(const [i,x] of b.source_capture_transport.chunks.entries()){
 const z=h.unwrap(x.result.value),raw=h.unb64(z.data_base64);
 check("capture chunk "+i+" version",z.version===fi.version&&x.request.expected_version===fi.version&&z.path===fi.path);
 check("capture chunk "+i+" offset/hash",x.request.offset===off&&z.offset===off&&z.next_offset===off+raw.length&&h.sha256(raw)===z.chunk_sha256);
 off=z.next_offset;parts.push(...raw);
 check("capture chunk "+i+" EOF",z.eof===(i===b.source_capture_transport.chunks.length-1));
}
check("capture chunks exact original",off===fi.size&&h.unutf8(parts)===b.final_capture.original_utf8&&h.sha256(parts)===fi.sha256);
const names=new Set(),ids=new Set(),stages={};
for(const o of b.operations){
 names.add(o.name);ids.add(o.job_id);
 const s=h.unwrap(o.start_response),t=h.unwrap(o.terminal_response),r=o.request;
 stages[o.name]={start:s.job.created_unix_ms,end:t.at_unix_ms,exit:t.exit_code};
 check(o.name+" identity",s.job.id===o.job_id&&t.job_id===o.job_id&&s.job.request_digest===o.request_digest&&String(s.job.request_fingerprint)===o.fingerprint_decimal);
 check(o.name+" request binding",s.job.host===r.host&&s.job.executable===r.executable&&s.job.cwd===r.cwd&&same(s.job.args,r.args)&&s.job.idempotency_key===r.idempotency_key);
 check(o.name+" environment key binding",same([...s.job.env_keys].sort(),Object.keys(r.env||{}).sort()));
 check(o.name+" terminal durable",t.exit_code===o.exit_code&&t.output_complete&&t.output_durable&&t.terminal_publication_confirmed&&!t.cancelled);
 check(o.name+" failure retained",o.name==="bazel"?t.timed_out&&t.exit_code===124:o.name==="pre_test_guard"?!t.timed_out&&t.exit_code===1:!t.timed_out&&t.exit_code===0);
 for(const stream of ["stdout","stderr"]){
  let p=0,bytes=[],eof=false;
  for(const [j,rr] of o.read_responses.entries()){
   const z=h.unwrap(rr),v=z[stream],chunk=h.unhex(v.bytes_hex);
   check(o.name+" "+stream+" page "+j,z.job_id===o.job_id&&v.offset===p&&v.next_offset===p+chunk.length);
   p=v.next_offset;bytes.push(...chunk);eof=v.eof;
  }
  const saved=o.streams[stream],actual=h.unutf8(bytes);
  check(o.name+" "+stream+" complete bytes",eof&&p===saved.bytes&&actual===saved.original_utf8&&pin(actual,saved));
  check(o.name+" "+stream+" durable count",t.log_bytes[stream].seen===p&&t.log_bytes[stream].stored===p&&t.log_synced[stream]&&!t.log_truncated[stream]&&t.log_errors[stream]===null);
 }
}
check("15 distinct operations",names.size===15&&ids.size===15);
for(const [first,next] of [["test_layout","bazel"],["bazel","cache_prefill"],["cache_prefill","bazel_v2"],["bazel_v2","pre_test_guard"],["pre_test_guard","pre_test_guard_v2"],["pre_test_guard_v2","test"],["test","fix"],["fix","fmt"],["fmt","capture"]])check(first+" then "+next,stages[first].end<stages[next].start);
const test=b.operations.find(o=>o.name==="test"),log=test.streams.stderr.original_utf8;
const passes=log.split("\n").filter(l=>/^\s*PASS\s/.test(l));
check("actual 211/211 zero skip",passes.length===211&&log.includes("211 tests run: 211 passed, 0 skipped"));
check("17 new actual tests",passes.filter(l=>l.includes("riccati")).length===17);
check("test command",same(test.request.args,["test","-p","codex-hepta-ndu"]));
check("fix command",same(b.operations.find(o=>o.name==="fix").request.args,["fix","-p","codex-hepta-ndu"]));
check("fmt command",same(b.operations.find(o=>o.name==="fmt").request.args,["fmt"]));
check("no post fix test operation",b.operations.filter(o=>/\/just$/.test(o.request.executable)&&o.request.args[0]==="test").length===1&&b.no_tests_after_fix_fmt===true);
for(const s of b.pre_gate_sources)check("pre gate pin "+s.path,pin(s.content,s));
for(const s of b.final_sources){
 check("final source pin "+s.path,pin(s.content,s));
 const z=c.files.find(x=>x.path===s.path),m=b.file_manifest.find(x=>x.path===s.path);
 check("capture and manifest "+s.path,!!z&&z.content===s.content&&z.sha256===s.sha256&&z.bytes===s.bytes&&!!m&&m.sha256===s.sha256&&m.bytes===s.bytes);
 if(!s.base.absent)check("baseline source pin "+s.path,pin(s.base.content,s.base));
 check("source line cap "+s.path,s.content.split("\n").length-1<500);
}
check("exact source extent",b.final_sources.length===8&&c.files.length===8&&b.file_manifest.length===8&&b.final_sources.reduce((n,x)=>n+x.bytes,0)===92339);
for(const x of c.extras)check("extra original pin "+x.name,pin(x.content,x));
check("Bazel lock unchanged",c.bazel_lock.same_bytes===true||same(c.bazel_lock.final,c.bazel_lock.base));
check("dependency diff empty",b.final_dependency_diff_utf8===""&&b.dependency_refresh_rule==="only_if_Cargo.toml_or_Cargo.lock_changes");
function applyPatch(patch,sourceMap,reverse){
 const lines=patch.endsWith("\n")?patch.slice(0,-1).split("\n"):patch.split("\n");
 let i=0,hunks=0,files=0;const result={...sourceMap};
 while(i<lines.length){
  if(!lines[i].startsWith("--- "))throw Error("patch header "+i);
  const old=lines[i++].slice(4),next=lines[i++].slice(4);
  const path=(old==="/dev/null"?next:old).replace(/^[ab]\//,"");
  const input=sourceMap[path]||"",src=input===""?[]:input.slice(0,-1).split("\n");
  let pos=0,out=[];files++;
  while(i<lines.length&&!lines[i].startsWith("--- ")){
   const m=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(lines[i++]);if(!m)throw Error("hunk");
   const os=Number(m[1]),oc=m[2]===undefined?1:Number(m[2]),ns=Number(m[3]),nc=m[4]===undefined?1:Number(m[4]);
   const start=reverse?(nc===0?ns:ns-1):(oc===0?os:os-1),expectedBefore=reverse?nc:oc,expectedAfter=reverse?oc:nc;
   if(start<pos)throw Error("overlap");out.push(...src.slice(pos,start));pos=start;let used=0,added=0;
   while(i<lines.length&&!lines[i].startsWith("@@ ")&&!lines[i].startsWith("--- ")){
    const line=lines[i++];let op=line[0],value=line.slice(1);if(reverse)op=op==="+"?"-":op==="-"?"+":op;
    if(op===" "||op==="-"){if(src[pos]!==value)throw Error("hunk content "+path+" "+pos);pos++;used++;}
    if(op===" "||op==="+"){out.push(value);added++;}
    if(![" ","+","-"].includes(op))throw Error("unsupported patch row");
   }
   if(used!==expectedBefore||added!==expectedAfter)throw Error("hunk length");hunks++;
  }
  out.push(...src.slice(pos));result[path]=out.length?out.join("\n")+"\n":"";
 }
 return {result,hunks,files};
}
const before=Object.fromEntries(b.pre_gate_sources.map(s=>[s.path,s.content]));
const final=Object.fromEntries(b.final_sources.map(s=>[s.path,s.content]));
const base=Object.fromEntries(b.final_sources.map(s=>[s.path,s.base.absent?"":s.base.content]));
for(const [name,patch,from,to,expectedHunks,expectedFiles] of [["fix/fmt",b.fix_fmt_delta,before,final,45,6],["baseline",b.final_source_delta,base,final,10,8]]){
 const f=applyPatch(patch,from,false),r=applyPatch(patch,to,true);
 check(name+" hunk/file counts",f.hunks===expectedHunks&&f.files===expectedFiles&&r.hunks===expectedHunks&&r.files===expectedFiles);
 for(const path of Object.keys(to))check(name+" exact both directions "+path,f.result[path]===to[path]&&r.result[path]===from[path]);
}
const report={schema:"hepta.riccati.root-retained-verification.v1",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,original_H_operations:15,original_native_tests:211,new_native_runs:0,no_candidate_reexecution:true,scope:"Exact original retained streams, source capture, baseline and fix/fmt reconstruction. Not new native execution or model efficacy."};
store("ndu_riccati_complete_root_review",report);
return report;
