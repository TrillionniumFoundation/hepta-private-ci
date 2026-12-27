function verifyF32Crate(c,h) {
  const checks=[],ck=(name,ok)=>{checks.push({name,ok:!!ok});if(!ok)throw Error(name);};
  const m=c.members,parse=n=>h.losslessJSON(m[n].content),same=h.same;
  const pin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(s)});
  ck("complete original bundle",h.utf8(c.bundleText).length===1104532&&h.sha256(c.bundleText)==="28d469573783dceb53703a9b597a42c6856981d10378a4c2042d7af4845f34a0");
  ck("73 exact payloads",Object.keys(m).length===73);
  for(const [name,x] of Object.entries(m))ck("payload:"+name,same(pin(x.content),{bytes:x.bytes,sha256:x.sha256}));
  const manifest=parse("MANIFEST.json");
  ck("manifest complete inventory",manifest.files.length===72&&same(manifest.files.map(x=>x.filename).sort(),Object.keys(m).filter(n=>n!=="MANIFEST.json").sort()));
  for(const x of manifest.files)ck("manifest:"+x.filename,same(pin(m[x.filename].content),{bytes:x.bytes,sha256:x.sha256}));
  const ss=parse("STAGE_SUMMARY.json"),fixed=JSON.parse(c.reviewMembers["REQUESTS.json"].content).stages;
  ck("all exact stages",same(ss.runs.map(x=>x.stage),["prepare","test","fix","after_fix","fmt","after_fmt"]));
  let priorTerminal=0;
  for(const stage of ss.runs){
    const prefix=stage.stage+"/",req=parse(prefix+"REQUEST.json"),start=parse(prefix+"H_START.json"),st=parse(prefix+"H_STATUS.json");
    const f=fixed.find(x=>x.stage===stage.stage);
    if(f)ck("reviewed exact request:"+stage.stage,same(req,f.request));
    else ck("read-only source observer:"+stage.stage,req.args.at(-1)===m["source_observation/observe_sources.py"].content&&req.timeout_seconds===60&&req.memory_max_bytes===268435456&&req.cpu_quota_percent===100&&req.nice===15);
    for(const k of ["host","executable","args","cwd","idempotency_key"])ck("actual launch "+stage.stage+":"+k,same(req[k],start.job[k]));
    ck("stage identity:"+stage.stage,start.job.id===stage.job_id&&start.job.request_digest===stage.request_digest&&start.job.idempotency_key===stage.key&&st.job_id===stage.job_id&&start.reused===false&&start.launch.ok===true);
    ck("durable successful H:"+stage.stage,st.exit_code===0&&st.output_complete&&st.output_durable&&st.terminal_publication_confirmed&&!st.timed_out&&!st.cancelled&&!st.automatic_retry&&st.state==="succeeded");
    ck("actual stage order:"+stage.stage,start.job.created_unix_ms>=priorTerminal&&st.at_unix_ms>=start.job.created_unix_ms);
    priorTerminal=st.at_unix_ms;
    const pages=Object.keys(m).filter(n=>n.startsWith(prefix+"H_READ_")).sort().map(parse);
    ck("actual original read pages:"+stage.stage,pages.length>0&&pages.every(x=>x.job_id===stage.job_id));
    for(const stream of ["stdout","stderr"]){
      let offset=0;const parts=[];
      for(let j=0;j<pages.length;j++){const p=pages[j][stream],bytes=h.unhex(p.bytes_hex);
        ck("contiguous read "+stage.stage+":"+stream+":"+j,p.offset===offset&&p.next_offset===offset+bytes.length&&p.size>=p.next_offset);
        offset=p.next_offset;parts.push(bytes);
      }
      const bytes=new Uint8Array(offset);let at=0;for(const part of parts){bytes.set(part,at);at+=part.length;}
      const joined=h.unutf8(bytes);
      ck("full original stream:"+stage.stage+":"+stream,joined===m[prefix+stream+".txt"].content&&pages.at(-1)[stream].eof===true&&offset===pages.at(-1)[stream].size&&st.log_bytes[stream].seen===offset&&st.log_bytes[stream].stored===offset&&st.log_synced[stream]===true&&!st.log_truncated[stream]&&st.log_errors[stream]===null&&same(pin(joined),stage[stream]));
    }
  }
  const prep=parse("prepare/PREPARATION_RESULT.json"),ps=parse("prepare/stdout.txt");
  ck("complete exact preparation",prep.complete&&prep.first_error===null&&prep.tests_started===0&&prep.fix_started===0&&prep.fmt_started===0&&prep.ref_updates===0&&prep.lib_atomic_replace===true&&prep.head==="4840389aac7761332e76deed788116148dd393a2"&&ps.complete===true);
  ck("preparation receipt stdout pin",same(pin(m["prepare/PREPARATION_RESULT.json"].content),{bytes:ps.result.bytes,sha256:ps.result.sha256}));
  ck("unchanged inherited preparation inputs",same(prep.inherited_before,prep.inherited_after)&&same(prep.lock_and_workspace_before,prep.lock_and_workspace_after)&&Object.keys(prep.inherited_before).length===8);
  const before=parse("source_observation/SOURCE_BEFORE_TEST.json"),after=parse("source_observation/SOURCE_AFTER_TEST.json");
  ck("whole source reads",before.truncated===false&&after.truncated===false&&before.files.length===12&&after.files.length===11);
  const beforeMap=Object.fromEntries(before.files.map(x=>[x.path,x])),base="/home/qian-qi/.cache/ndu-c1-bridge-rust-282018-v2/bridge/";
  for(const f of after.files){
    ck("unchanged whole tested source:"+f.path,f.eof===true&&same(f,beforeMap[f.path])&&same(pin(f.text),{bytes:f.size,sha256:f.sha256}));
  }
  for(const kind of ["LOCK","WORKSPACE"])ck("unchanged "+kind+" pin/version",same(parse("source_observation/"+kind+"_BEFORE_TEST.json"),parse("source_observation/"+kind+"_AFTER_TEST.json")));
  const af=parse("after_fix/SOURCE_OBSERVATION.json"),am=parse("after_fmt/SOURCE_OBSERVATION.json");
  ck("same 13 files after fix and fmt",af.complete&&am.complete&&af.first_error===null&&am.first_error===null&&af.source_writes===0&&am.source_writes===0&&af.tests_started===0&&am.tests_started===0&&af.files.length===13&&same(af.files,am.files)&&same(af.commands,am.commands));
  for(const f of af.files){
    const b=beforeMap[base+f.path]||parse("source_observation/"+(f.path.endsWith("Cargo.lock")?"LOCK":"WORKSPACE")+"_BEFORE_TEST.json");
    ck("same tested final pin:"+f.path,f.bytes===b.size&&f.sha256===b.sha256&&f.metadata.length===9&&typeof f.metadata[7]==="string"&&typeof f.metadata[8]==="string");
    if(f.content!==undefined)ck("retained actual final source:"+f.path,same(pin(f.content),{bytes:f.bytes,sha256:f.sha256})&&m["final_sources/"+f.path].content===f.content);
  }
  for(const f of c.candidate.files)ck("exact original candidate after all stages:"+f.path,m["final_sources/"+f.path].content===f.content&&same(prep.candidate_after[f.path],{bytes:f.bytes,sha256:f.sha256}));
  const oldDiff=c.parentPost.targets.find(x=>x.name==="bridge").commands.find(x=>x.args[0]==="diff"&&x.args.includes("--binary")).stdout;
  ck("old formatting remains distinct",m["diffs/RETAINED_OLD_FORMAT.patch"].content===oldDiff);
  ck("exact reviewed new lib patch",m["diffs/NEW_LIB_DELTA.patch"].content===c.reviewMembers["LIB_DELTA.patch"].content);
  const expectedStatus=" M codex-rs/hepta-neuron/src/lib.rs\n M codex-rs/hepta-neuron/src/multimodal_shared_encoder_tests.rs\n?? codex-rs/hepta-neuron/src/f32_q24_input.rs\n?? codex-rs/hepta-neuron/src/f32_q24_input_tests.rs\n";
  for(const command of am.commands){ck("successful read-only source command:"+command.args.join(" "),command.returncode===0&&command.stderr==="");
    if(command.args[0]==="status")ck("exact retained dirty paths",command.stdout===expectedStatus);
    if(command.args[0]==="rev-parse")ck("original unchanged HEAD",command.stdout==="4840389aac7761332e76deed788116148dd393a2\n");
    if(command.args.includes("--cached"))ck("no staged modifications",command.stdout==="");
    if(command.args.includes("--binary"))ck("full final original diff",command.stdout===m["diffs/FINAL_WORKTREE_VS_ORIGINAL_CHECKOUT.patch"].content);
  }
  const log=m["test/stderr.txt"].content;
  const matches=[...log.matchAll(/^\s*PASS\s+\[\s*[\d.]+s\]\s+\(\s*(\d+)\/332\)\s+(.+)$/gm)];
  ck("332 full PASS records",matches.length===332&&new Set(matches.map(x=>x[2])).size===332);
  for(let i=0;i<matches.length;i++)ck("exact PASS index:"+(i+1),Number(matches[i][1])===i+1);
  const binaries=[...new Set(matches.map(x=>x[2].split(/\s+/)[0]))];
  ck("runner reports seven binaries and six emit PASS names",binaries.length===6&&(log.match(/Starting 332 tests across 7 binaries/g)||[]).length===1);
  ck("one complete nextest summary",(log.match(/Summary \[\s*[\d.]+s\] 332 tests run: 332 passed, 0 skipped/g)||[]).length===1);
  const names=["exact_targets_signed_zero_and_normal_shift_boundaries","signed_half_ticks_choose_the_even_integer","adjacent_words_on_each_side_of_half_ticks_are_not_ties","signed_subnormals_and_small_normals_round_to_zero","finite_values_beyond_eight_are_rejected_before_conversion","infinities_and_nan_payloads_use_the_nonfinite_error"];
  for(const name of names)ck("new named test:"+name,matches.filter(x=>x[2]==="codex-hepta-neuron f32_q24_input::tests::"+name).length===1);
  ck("no test rerun or source rewrite",ss.tests_after_fix_or_fmt===0&&same(ss.fix_source_changes,[])&&same(ss.fmt_source_changes,[])&&ss.source_ref_updates===0&&ss.runs.filter(x=>x.stage==="test").length===1);
  return {schema:"hepta.f32-q24-full-neuron-root-acceptance.v1",complete:true,checks:checks.length,check_rows:checks,actual_tests:332,passed:332,skipped:0,runner_reported_binaries:7,binaries_with_PASS_records:binaries,new_tests:names,runs:ss.runs,source_files:3,tested_sources_unchanged:true,fix_changed_source:false,fmt_changed_source:false,tests_after_fix_or_fmt:0,reference_head:"5b454df88fe96c1f7d47d3f05983ee71260512dc",actual_local_head:prep.head,no_new_H_or_test_call:true};
}
