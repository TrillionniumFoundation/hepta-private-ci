const h=Function(load("r199_helpers"))(),b=load("ndu_decoder_gate_v5_actual"),m=load("ndu_decoder_gate_v5_actual_members"),src=load("ndu_decoder_gate_v5_source_members");
const checks=[];const check=(name,passed)=>checks.push({name,passed:!!passed});const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);const pin=(s,p)=>h.utf8(s).length===p.bytes&&h.sha256(s)===p.sha256;
check("actual full outer pin",pin(load("ndu_decoder_gate_v5_actual_text"),load("ndu_decoder_gate_v5_actual_pin")));
for(const f of b.files)check("member pin "+f.name,pin(f.content,f));
const binding=h.losslessJSON(m["SOURCE_BINDING.json"]);
check("source outer binding",pin(load("ndu_decoder_gate_v5_source_text"),binding.source_bundle));
const phases=["prepare","test","fix","fmt"],times={},ids=new Set();
for(const phase of phases){
 const p="H/"+phase+"/",request=h.losslessJSON(m[p+"REQUEST.json"]),start=h.unwrap(h.losslessJSON(m[p+"START_ORIGINAL.json"])),terminal=h.losslessJSON(m[p+"STATUS.json"]),obs=h.losslessJSON(m[p+"OBSERVATIONS.json"]);
 ids.add(start.job.id);times[phase]={start:start.job.created_unix_ms,end:terminal.at_unix_ms};
 check(phase+" exact frozen request",m[p+"REQUEST.json"]===src[phase.toUpperCase()+"_REQUEST.json"]);
 check(phase+" request identity",start.job.id===terminal.job_id&&start.job.host===request.host&&start.job.cwd===request.cwd&&start.job.executable===request.executable&&same(start.job.args,request.args)&&start.job.idempotency_key===request.idempotency_key);
 check(phase+" environment keys",same([...start.job.env_keys].sort(),Object.keys(request.env).sort()));
 check(phase+" durable H0",terminal.exit_code===0&&terminal.state==="succeeded"&&terminal.output_complete&&terminal.output_durable&&terminal.terminal_publication_confirmed&&!terminal.timed_out&&!terminal.cancelled);
 check(phase+" terminal observed",same(h.unwrap(obs.at(-1)[0].value),terminal));
 for(const stream of ["stdout","stderr"]){let off=0,bytes=[],last;
  for(const [i,pair]of obs.entries()){check(phase+" observation "+i+" responses",pair.length===2&&pair.every(x=>x.status==="fulfilled"));const item=h.unwrap(pair[1].value),v=item[stream],chunk=h.unhex(v.bytes_hex);check(phase+" "+stream+" slice "+i,item.job_id===terminal.job_id&&v.offset===off&&v.next_offset===off+chunk.length);off=v.next_offset;bytes.push(...chunk);last=v;}
  check(phase+" "+stream+" full exact bytes",last.eof&&h.unutf8(bytes)===m[p+stream+".txt"]&&off===h.utf8(m[p+stream+".txt"]).length);
  check(phase+" "+stream+" durable size",terminal.log_bytes[stream].seen===off&&terminal.log_bytes[stream].stored===off&&terminal.log_synced[stream]&&!terminal.log_truncated[stream]&&terminal.log_errors[stream]===null);
 }
 const read=h.unwrap(h.losslessJSON(m[p+"FILES_TOOL_ORIGINAL.json"]));check(phase+" source read not truncated",!read.truncated);
 for(const f of read.files){const suffix=f.path.split("/ndu-mp1-decoder-join-282018-v5/")[1];check(phase+" full retained file "+suffix,!!suffix&&f.eof&&f.size===h.utf8(f.text).length&&f.sha256===h.sha256(f.text)&&m[({"PREPARE_INPUT.json":"source/PREPARE_INPUT.json","SOURCE_FREEZE.json":"source/SOURCE_FREEZE.json","source_v1/prepare.py":"source/prepare.py","source_v1/stage.py":"source/stage.py"})[suffix]??("run/"+suffix)]===f.text);}
}
check("four unique actual stage jobs",ids.size===4);
for(let i=1;i<phases.length;i++)check("stage order "+phases[i-1]+" "+phases[i],times[phases[i-1]].end<times[phases[i]].start);
check("fmt same-key reconciliation",m["H/fmt/START_ORIGINAL.json"]===m["H/fmt/EXACT_KEY_RECONCILE_ORIGINAL.json"]&&m["H/fmt/START_ATTEMPT0_TIMEOUT_ORIGINAL.json"].includes("timed out"));
const prep=h.losslessJSON(m["run/PREPARE_RESULT.json"]),input=h.losslessJSON(src["PREPARE_INPUT.json"]);
check("prepare complete no new checkout or model",prep.complete&&prep.models===0&&prep.commands.length===0&&prep.candidate_files_applied===0&&prep.checkout_reused_without_clone);
check("prepare original seven artifacts unchanged",same(prep.source_before,prep.source_after)&&Object.keys(prep.source_before).length===7);
check("prepare 17 original parents",Object.keys(prep.parent_pins).length===17&&input.parent_files.every(x=>prep.parent_pins[x.path].pin.git_blob===(input.candidate_files.find(f=>f.path===x.path)?.pin.git_blob??x.git_blob)));
const pre={},final={};for(const f of input.candidate_files){pre[f.path]=f.content;check("source admitted "+f.path,pin(f.content,f.pin)&&pin(f.content,prep.candidate_sources[f.path].pin)&&prep.candidate_sources[f.path].pin.git_blob===f.pin.git_blob);final[f.path]=m["final/"+f.path];check("final file bounded "+f.path,typeof final[f.path]==="string"&&final[f.path].split("\n").length-1<500);}
const runs={},befores={};
for(const phase of ["test","fix","fmt"]){const r=h.losslessJSON(m["run/"+phase+"_run_v1/RESULT.json"]),beforeText=m["run/"+phase+"_run_v1/BEFORE.json"],before=h.losslessJSON(beforeText);runs[phase]=r;befores[phase]=before.before;
 check(phase+" before file full pin",pin(beforeText,r.before_file)&&r.before===null);
 check(phase+" successful result",r.complete&&r.returncode===0&&r.phase===phase&&r.models===0&&!r.first_error);
 check(phase+" normal gate command",same(r.argv,["/home/qian-qi/.cargo/bin/just","--justfile",binding.checkout+"/justfile",...(phase==="fmt"?["fmt"]:[phase,"-p","codex-hepta-ndu","--locked","--offline","-j","1"])]));
 check(phase+" fixed Git head",before.before.head===binding.base_commit&&r.after.head===binding.base_commit);
 for(const [path,v]of Object.entries(prep.parent_pins))check(phase+" unchanged parent "+path,same(before.before.parent_pins[path],v.pin)&&same(r.after.parent_pins[path],v.pin));
 for(const [path,v]of Object.entries(r.after.candidate_sources))check(phase+" captured source pin "+path,pin(v.content,v.pin)&&v.content===(phase==="fmt"?final[path]:pre[path]));
}
check("test leaves complete observation unchanged",same(befores.test,runs.test.after));
check("fix starts at test source",same(befores.fix,runs.test.after));
check("fix does not change any source",same(befores.fix,runs.fix.after));
check("fmt starts at fix source",same(befores.fmt,runs.fix.after));
const cleanPatch=s=>s.split("\n").filter(x=>!x.startsWith("diff --git ")&&!x.startsWith("index ")&&!x.startsWith("new file mode ")).join("\n");
const apply=Function(load("ndu_review_apply_patch_source")+";return applyPatch;")(),f=apply(cleanPatch(m["FMT_EXACT.patch"]),pre,false),r=apply(cleanPatch(m["FMT_EXACT.patch"]),final,true);
check("fmt 41 hunks four changes and unchanged-bin header",f.hunks===41&&f.files===5&&r.hunks===41&&r.files===5&&Object.keys(final).filter(path=>final[path]!==pre[path]).length===4);
for(const path of Object.keys(final))check("fmt exact both directions "+path,f.result[path]===final[path]&&r.result[path]===pre[path]);
const bin="codex-rs/hepta-ndu/src/bin/ndu-modality-portfolio.rs",bf=apply(cleanPatch(m["MP1_BIN_REGISTRATION.patch"]),{[bin]:m["PARENT_MP1_BIN.rs"]},false),br=apply(cleanPatch(m["MP1_BIN_REGISTRATION.patch"]),{[bin]:final[bin]},true);
check("bin exact two-line registration",bf.hunks===1&&bf.files===1&&bf.result[bin]===final[bin]&&br.result[bin]===m["PARENT_MP1_BIN.rs"]&&final[bin]===m["PARENT_MP1_BIN.rs"].replace("\n\n","\n\n#[path = \"../decoder_completion_join_v1.rs\"]\nmod decoder_completion_join_v1;\n"));
const log=m["H/test/stderr.txt"],passes=log.split("\n").filter(x=>/^\s*PASS\s/.test(x)),expect=h.losslessJSON(src["TEST_EXPECTATIONS.json"]),records=h.losslessJSON(m["TEST_RECORDS.json"]);
check("189 actual passes and zero skip",passes.length===189&&log.includes("189 tests run: 189 passed, 0 skipped")&&same(passes,records.records));
check("unique actual test records",new Set(passes.map(x=>x.replace(/^.*?\)\s+/,""))).size===189);
for(const name of expect.new_tests)check("new test passed "+name,passes.filter(x=>x.endsWith("::"+name)).length===1);
for(const x of expect.old_mp1_tests)check("original MP1 test passed "+x.name,passes.filter(y=>y.endsWith("::"+x.name)).length===1);
check("complete expectation inventory",expect.new_tests.length===30&&expect.old_mp1_tests.length===6);
const report={schema:"hepta.decoder-completion.root-retained-verification.v1",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),results:checks,actual_native_tests:189,actual_new_tests:30,original_MP1_tests:6,new_native_executions:0,old_experiment_reexecutions:0,base:binding.base_commit,integration_target:load("rust_f32_code_head"),scope:"Exact retained stage requests, durable original logs, source identities, staged format delta and named normal package tests. Protocol fixtures only; no natural model execution."};store("ndu_decoder_v5_root_review",report);return report;
