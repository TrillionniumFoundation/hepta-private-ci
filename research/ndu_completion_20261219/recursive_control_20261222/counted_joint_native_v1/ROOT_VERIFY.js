const h=Function(load("r199_helpers"))(),b=load("ndu_counted_joint_complete_actual"),c=h.losslessJSON(b.final_capture.original_utf8),parent=load("ndu_riccati_complete_actual");
const checks=[];const check=(name,passed)=>checks.push({name,passed:!!passed});const pin=(s,p)=>h.utf8(s).length===p.bytes&&h.sha256(s)===p.sha256;const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
check("outer original pin",pin(load("ndu_counted_joint_complete_actual_text"),load("ndu_counted_joint_complete_actual_pin")));
check("capture original pin",pin(b.final_capture.original_utf8,b.final_capture.pin));
check("frozen source input",pin(b.source_input.original_utf8,b.source_input.pin)&&b.source_input.original_utf8===load("ndu_counted_joint_gate_source_members")["SOURCE_INPUT.json"]);
check("actual baseline and qualified parent",c.head===b.base&&b.base==="80c6fd8e5464e23587d62ad3c16ba2122ab88f7f"&&b.root_parent_publication.commit==="47eb21856141407325ff2097c3b71cb140cfe87e");
check("nonmutating complete capture",c.complete&&c.first_error===null&&c.source_writes===0&&c.tests===0&&c.compiler===0);
const fi=h.unwrap(b.final_capture.file_info_response);let offset=0,bytes=[];
for(const [i,rr] of b.final_capture.chunks.entries()){const x=h.unwrap(rr),raw=h.unb64(x.data_base64);check("capture chunk "+i,x.offset===offset&&x.next_offset===offset+raw.length&&x.version===fi.version&&x.path===fi.path&&h.sha256(raw)===x.chunk_sha256);offset=x.next_offset;bytes.push(...raw);check("capture chunk EOF "+i,x.eof===(i===b.final_capture.chunks.length-1));}
check("capture complete bytes",bytes.length===555173&&offset===fi.size&&h.sha256(bytes)===fi.sha256&&h.unutf8(bytes)===b.final_capture.original_utf8);
const stages={};
for(const o of b.operations){const start=h.unwrap(o.start_response),t=h.unwrap(o.terminal_response),r=o.request;stages[o.name]={start:start.job.created_unix_ms,end:t.at_unix_ms};
 check(o.name+" identity",start.job.id===o.job_id&&t.job_id===o.job_id&&start.job.request_digest===o.request_digest&&String(start.job.request_fingerprint)===o.fingerprint_decimal);
 check(o.name+" request",start.job.host===r.host&&start.job.executable===r.executable&&start.job.cwd===r.cwd&&same(start.job.args,r.args)&&start.job.idempotency_key===r.idempotency_key);
 check(o.name+" environment keys",same([...start.job.env_keys].sort(),Object.keys(r.env).sort()));
 check(o.name+" durable H0",t.exit_code===0&&o.exit_code===0&&!t.timed_out&&!t.cancelled&&t.output_complete&&t.output_durable&&t.terminal_publication_confirmed);
 for(const stream of ["stdout","stderr"]){let off=0,parts=[],eof=false;
  for(const [j,rr] of o.read_responses.entries()){const z=h.unwrap(rr),v=z[stream],a=h.unhex(v.bytes_hex);check(o.name+" "+stream+" page "+j,z.job_id===o.job_id&&v.offset===off&&v.next_offset===off+a.length);off=v.next_offset;parts.push(...a);eof=v.eof;}
  const saved=o.streams[stream],text=h.unutf8(parts);check(o.name+" "+stream+" complete",eof&&off===saved.bytes&&text===saved.original_utf8&&pin(text,saved));
  check(o.name+" "+stream+" durable counts",t.log_bytes[stream].seen===off&&t.log_bytes[stream].stored===off&&t.log_synced[stream]&&!t.log_truncated[stream]&&t.log_errors[stream]===null);
 }
}
check("five original operations",b.operations.length===5&&new Set(b.operations.map(o=>o.job_id)).size===5);
for(const [a,z] of [["prepare","test"],["test","fix"],["fix","fmt"],["fmt","capture"]])check(a+" before "+z,stages[a].end<stages[z].start);
const log=b.operations.find(o=>o.name==="test").streams.stderr.original_utf8,passes=log.split("\n").filter(l=>/^\s*PASS\s/.test(l));
check("227 exact named passes",passes.length===227&&log.includes("227 tests run: 227 passed, 0 skipped"));
check("eight counted cases",passes.filter(l=>l.includes("riccati_common_clock::counted_law::tests::")).length===8);
check("eight joint cases",passes.filter(l=>l.includes("riccati_common_clock::joint_model::tests::")).length===8);
check("scoped locked test",same(b.operations.find(o=>o.name==="test").request.args,["test","--locked","-p","codex-hepta-ndu"]));
check("no tests after fix fmt",b.no_tests_after_fix_fmt&&b.operations.filter(o=>o.request.args[0]==="test").length===1);
const input=JSON.parse(b.source_input.original_utf8),before={},final={},base={},prior={};
for(const x of b.pre_gate_sources){before[x.path]=x.content;check("pretest source pin "+x.path,pin(x.content,x)&&x.content===input.candidates.find(z=>z.path===x.path).after.content);}
for(const x of b.final_sources){final[x.path]=x.content;base[x.path]=x.base.absent?"":x.base.content;prior[x.path]=parent.final_sources.find(p=>p.path===x.path)?.content||"";
 check("final source "+x.path,pin(x.content,x)&&x.content===c.files.find(z=>z.path===x.path).content);
 check("final line bound "+x.path,x.content.split("\n").length-1<500);
 if(!x.base.absent)check("Git baseline pin "+x.path,pin(x.base.content,x.base));
 if(prior[x.path]&&x.path!=="codex-rs/hepta-ndu/src/lib.rs"&&x.path!=="codex-rs/hepta-ndu/src/riccati_common_clock.rs")check("unchanged qualified parent "+x.path,x.content===prior[x.path]);
}
check("source count and full bytes",b.final_sources.length===12&&c.files.length===12&&b.final_sources.reduce((n,x)=>n+x.bytes,0)===137471);
for(const x of c.extras)check("extra full pin "+x.name,pin(x.content,x));
check("Bazel and dependency unchanged",c.bazel_lock.same_bytes&&same(c.bazel_lock.final,c.bazel_lock.base)&&b.final_dependency_diff_utf8===""&&b.dependency_refresh_rule==="only_if_Cargo.toml_or_Cargo.lock_changes");
const code=load("ndu_riccati_complete_root_verify_source"),a=code.indexOf("function applyPatch("),z=code.indexOf("\nconst before=",a),apply=Function(code.slice(a,z)+";return applyPatch;")();
for(const [path,from,hunks,files] of [["FIX_FMT_DELTA.patch",before,38,6],["FINAL_SOURCE_DELTA.patch",base,14,12],["QUALIFIED_PARENT_TO_FINAL.patch",prior,7,6]]){
 const p=b.patches.find(x=>x.path===path);check("patch pin "+path,pin(p.content,p));const f=apply(p.content,from,false),r=apply(p.content,final,true);
 check("patch extent "+path,f.hunks===hunks&&r.hunks===hunks&&f.files===files&&r.files===files);
 for(const path2 of Object.keys(final))check("patch exact both directions "+path+" "+path2,f.result[path2]===final[path2]&&r.result[path2]===from[path2]);
}
const result={schema:"hepta.counted-joint.root-retained-verification.v1",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,native_operations:5,original_native_tests:227,new_native_executions:0,old_scientific_reexecutions:0,scope:"Exact retained originals, complete streams, source transport, three forward/reverse deltas and qualified-parent correspondence."};store("ndu_counted_joint_complete_root_review",result);return result;
