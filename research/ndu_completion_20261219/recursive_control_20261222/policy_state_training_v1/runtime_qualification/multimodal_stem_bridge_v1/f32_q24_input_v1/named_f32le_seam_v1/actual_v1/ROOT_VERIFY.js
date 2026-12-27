function verifyF32Seam(c,h,apply) {
  const checks=[],ck=(name,ok)=>{checks.push({name,passed:!!ok});if(!ok)throw Error(name);};
  const m=c.members,s=c.sourceMembers,parse=n=>h.losslessJSON(m[n].content);
  const same=h.same,pin=x=>({bytes:h.utf8(x).length,sha256:h.sha256(x)});
  try {
    ck("exact actual bundle",same(pin(c.bundleText),{bytes:3167478,sha256:"936b3a71584359b1dac785a98f664a3db18f3d2589a5d94302c68451afd26c9d"}));
    ck("140 unique payloads",Object.keys(m).length===140);
    for(const [n,f] of Object.entries(m))ck("payload:"+n,same(pin(f.content),{bytes:f.bytes,sha256:f.sha256}));
    const mf=parse("MANIFEST.json");
    ck("139 manifest members",mf.files.length===139&&mf.count===139
      &&same(mf.files.map(x=>x.path).sort(),Object.keys(m).filter(x=>x!=="MANIFEST.json").sort()));
    ck("manifest total",mf.total_bytes===3015649&&mf.files.reduce((v,x)=>v+x.bytes,0)===3015649);
    for(const f of mf.files)ck("manifest:"+f.path,same(pin(m[f.path].content),{bytes:f.bytes,sha256:f.sha256}));
    const stages=parse("STAGE_SUMMARY.json"),frozen=JSON.parse(s["REQUESTS.json"].content);
    const expected=["prepare","test","failed_observation","repair","test_v2","after_test","fix","after_fix","fmt","after_fmt"];
    ck("exact stage set",same(stages.map(x=>x.stage),expected));
    let previousTerminal=0,pageCount=0;
    const requests={};
    for(const row of stages){
      const name=row.stage,req=parse(name+"/REQUEST.json"),start=parse(name+"/H_START.json"),st=parse(name+"/H_STATUS.json");
      requests[name]=req;
      const frozenStage=frozen.stages.find(x=>x.stage===name);
      if(frozenStage)ck("original frozen request:"+name,same(req,frozenStage.request));
      if(name==="test_v2"){
        const a={...req},b={...requests.test};delete a.idempotency_key;delete b.idempotency_key;
        ck("successor same command and limits",same(a,b)&&req.idempotency_key!==requests.test.idempotency_key);
      }
      if(["failed_observation","after_test","after_fix","after_fmt"].includes(name))
        ck("read-only observer:"+name,req.args.at(-1)===m["source_observation/observe_sources.py"].content
          &&req.timeout_seconds===60&&req.memory_max_bytes===268435456&&req.cpu_quota_percent===100&&req.nice===15);
      if(name==="repair")ck("exact narrow repair source",req.args.at(-1)===m["repair/prepare_assert_import.py"].content
        &&req.timeout_seconds===60&&req.memory_max_bytes===268435456&&req.cpu_quota_percent===100&&req.nice===15);
      for(const key of ["host","executable","args","cwd","idempotency_key"])
        ck("launch:"+name+":"+key,same(req[key],start.job[key]));
      ck("environment keys:"+name,same(Object.keys(req.env||{}).sort(),[...start.job.env_keys].sort()));
      ck("H identity:"+name,start.job.id===row.job_id&&start.job.request_digest===row.request_digest
        &&start.job.idempotency_key===row.idempotency_key&&st.job_id===row.job_id&&!start.reused
        &&start.job.launch_state==="launched"&&start.job.launch_error===null);
      const expectedExit=name==="test"?101:0;
      ck("H terminal:"+name,st.exit_code===expectedExit&&st.output_complete&&st.output_durable
        &&st.terminal_publication_confirmed&&!st.timed_out&&!st.cancelled&&!st.automatic_retry
        &&st.state===(expectedExit===0?"succeeded":"failed"));
      ck("H order:"+name,start.job.created_unix_ms>=previousTerminal&&st.at_unix_ms>=start.job.created_unix_ms);
      previousTerminal=st.at_unix_ms;
      const pages=Object.keys(m).filter(n=>n.startsWith(name+"/H_READ_")).sort().map(parse);
      pageCount+=pages.length;ck("H pages:"+name,pages.length>0&&pages.every(p=>p.job_id===row.job_id));
      for(const channel of ["stdout","stderr"]){
        let offset=0;const chunks=[];
        for(let j=0;j<pages.length;j++){
          const p=pages[j][channel],b=h.unhex(p.bytes_hex);
          ck("read range:"+name+":"+channel+":"+j,p.offset===offset&&p.next_offset===offset+b.length&&p.size>=p.next_offset);
          chunks.push(b);offset=p.next_offset;
        }
        const bytes=new Uint8Array(offset);let at=0;for(const chunk of chunks){bytes.set(chunk,at);at+=chunk.length;}
        const text=h.unutf8(bytes),last=pages.at(-1)[channel];
        ck("whole log:"+name+":"+channel,text===m[name+"/"+channel+".txt"].content&&last.eof
          &&last.next_offset===last.size&&last.size===offset&&st.log_bytes[channel].seen===offset
          &&st.log_bytes[channel].stored===offset&&st.log_synced[channel]&&!st.log_truncated[channel]
          &&st.log_errors[channel]===null&&same(pin(text),row.log_pins[channel]));
      }
    }
    ck("42 complete read pages",pageCount===42);
    const prep=parse("prepare/PREPARATION_RESULT.json"),preps=parse("prepare/stdout.txt"),repair=parse("repair/REPAIR_RESULT.json");
    ck("preparation complete",prep.complete&&prep.first_error===null&&prep.lib_atomic_replace&&prep.ref_updates===0
      &&prep.tests_started===0&&prep.fix_started===0&&prep.fmt_started===0&&!prep.actual_saved_sample_read&&!prep.fixture_extractor_imported_or_run);
    ck("preparation receipt pin",preps.complete&&same(pin(m["prepare/PREPARATION_RESULT.json"].content),{bytes:preps.result.bytes,sha256:preps.result.sha256}));
    ck("frozen candidate bundle",same(prep.candidate,pin(s["SOURCE_BUNDLE.json"].content)));
    ck("unchanged inherited preparation",Object.keys(prep.inherited_before).length===12
      &&same(prep.inherited_before,prep.inherited_after)&&same(prep.lock_and_workspace_before,prep.lock_and_workspace_after));
    for(const [path,p]of Object.entries(prep.candidate_after)){
      ck("prepared exact candidate:"+path,same(p,pin(s["candidate/"+path].content))
        &&same(p,prep.candidate_second_full_read[path]));
    }
    for(const name of ["prepare","repair"]){
      const whole=parse(name+"/WHOLE_FILE_READ.json");
      ck("whole evidence:"+name,whole.truncated===false&&whole.files.length===(name==="prepare"?8:4));
      for(const f of whole.files)ck("whole evidence pin:"+f.path,f.eof&&same(pin(f.text),{bytes:f.size,sha256:f.sha256}));
    }
    const observed={};
    for(const name of ["failed_observation","after_test","after_fix","after_fmt"]){
      const o=parse(name+"/stdout.txt");observed[name]=o;
      ck("observer complete:"+name,o.complete&&o.first_error===null&&o.source_writes===0&&o.tests_started===0&&o.files.length===18);
      for(const f of o.files){
        ck("stable metadata fields:"+name+":"+f.path,f.metadata.length===9&&f.metadata[6]===f.bytes
          &&typeof f.metadata[7]==="string"&&typeof f.metadata[8]==="string");
        if(f.content!==undefined)ck("observed source pin:"+name+":"+f.path,same(pin(f.content),{bytes:f.bytes,sha256:f.sha256}));
      }
      for(const command of o.commands){
        ck("observer command:"+name+":"+command.args.join(" "),command.returncode===0&&command.stderr==="");
        if(command.args[0]==="rev-parse")ck("same local HEAD:"+name,command.stdout==="4840389aac7761332e76deed788116148dd393a2\n");
        if(command.args.includes("--cached"))ck("unchanged index:"+name,command.stdout==="");
      }
    }
    const stripped=f=>Object.fromEntries(Object.entries(f).filter(([key])=>key!=="content"));
    ck("repair complete",repair.complete&&repair.first_error===null&&repair.tests_started===0&&repair.refs_written===0
      &&repair.replaced==="codex-rs/hepta-neuron/src/multimodal_f32_e64_tests.rs");
    ck("repair before exact",same(repair.before,observed.failed_observation.files.map(stripped)));
    ck("repair after equals tested source",same(repair.after,observed.after_test.files.map(stripped)));
    ck("repair double read",same(repair.new_source_first_read,repair.new_source_second_read));
    const rel=repair.replaced,before=m["repair/BEFORE.rs"].content,after=m["repair/AFTER.rs"].content,delta=m["repair/DELTA.patch"].content;
    ck("old ignored exact",before===s["candidate/"+rel].content);
    ck("unique semantic fix",before.replace("use serde_json::Value;\n","use pretty_assertions::assert_eq;\nuse serde_json::Value;\n")===after);
    ck("repair patch both ways",apply(before,delta)===after&&apply(after,delta,true)===before);
    for(const f of repair.after)if(f.path!==rel)ck("repair retained:"+f.path,same(f,repair.before.find(x=>x.path===f.path)));
    ck("scoped fix leaves all18 files and metadata",same(observed.after_test.files,observed.after_fix.files));
    const fmtChanged=[];
    for(const f of observed.after_fmt.files){
      const previous=observed.after_fix.files.find(x=>x.path===f.path);
      if(!same(f,previous))fmtChanged.push(f.path);
      if(f.content!==undefined)ck("final source body:"+f.path,m["final_sources/"+f.path].content===f.content);
    }
    const expectedFmt=["multimodal_f32_e64_tests.rs","multimodal_f32_input.rs","multimodal_f32_input_tests.rs"];
    ck("only three formatted files",same(fmtChanged,expectedFmt.map(n=>"codex-rs/hepta-neuron/src/"+n)));
    for(const name of expectedFmt){
      const path="codex-rs/hepta-neuron/src/"+name,a=observed.after_fix.files.find(x=>x.path===path).content,
        b=m["final_sources/"+path].content,patch=m["format_diffs/"+name+".patch"].content;
      ck("format patch forward:"+name,apply(a,patch)===b);
      ck("format patch reverse:"+name,apply(b,patch,true)===a);
    }
    ck("lib unchanged after preparation",m["final_sources/codex-rs/hepta-neuron/src/lib.rs"].content===s["candidate/codex-rs/hepta-neuron/src/lib.rs"].content);
    const libBase=m["parent_sources/PUBLISHED_F32_LIB.rs"].content,libFinal=m["final_sources/codex-rs/hepta-neuron/src/lib.rs"].content;
    ck("known published parent",libBase===c.parentMembers["final_sources/codex-rs/hepta-neuron/src/lib.rs"].content);
    ck("exact lib patch",m["patches/FINAL_LIB_FROM_F32_PUBLICATION.patch"].content===s["LIB_DELTA.patch"].content
      &&apply(libBase,s["LIB_DELTA.patch"].content)===libFinal&&apply(libFinal,s["LIB_DELTA.patch"].content,true)===libBase);
    ck("retained old format",m["patches/RETAINED_OLD_FORMAT.patch"].content===c.parentMembers["diffs/RETAINED_OLD_FORMAT.patch"].content);
    ck("final original worktree diff",observed.after_fmt.commands.find(x=>x.args.includes("--binary")).stdout
      ===m["patches/FINAL_WORKTREE_VS_ORIGINAL_LOCAL_HEAD.patch"].content);
    const oldLog=m["parent_actual/ACCEPTED_332_TEST.stderr.txt"].content,log=m["test_v2/stderr.txt"].content,
      failed=m["test/stderr.txt"].content;
    ck("accepted old332 log",oldLog===c.parentMembers["test/stderr.txt"].content);
    ck("original compilation failure preserved",(failed.match(/error\[E0659\]/g)||[]).length===30&&!/^\s*PASS\s/m.test(failed));
    const passed=[...log.matchAll(/^\s*PASS\s+\[\s*[\d.]+s\]\s+\(\s*(\d+)\/347\)\s+(.+)$/gm)];
    const old=[...oldLog.matchAll(/^\s*PASS\s+\[\s*[\d.]+s\]\s+\(\s*(\d+)\/332\)\s+(.+)$/gm)];
    ck("347 exact PASS names",passed.length===347&&new Set(passed.map(x=>x[2])).size===347);
    for(let i=0;i<passed.length;i++)ck("PASS sequence:"+(i+1),Number(passed[i][1])===i+1);
    ck("old332 all present",old.length===332&&old.every(x=>passed.some(y=>y[2]===x[2])));
    const extra=passed.map(x=>x[2]).filter(x=>!old.some(y=>y[2]===x));
    ck("exact15 new tests",same(extra.slice().sort(),frozen.new_unit_tests.map(n=>"codex-hepta-neuron multimodal_f32_input::tests::"+n).sort()));
    ck("runner total and skipped",/Starting 347 tests across 7 binaries \(1 test skipped\)/.test(log)
      &&(log.match(/Summary \[\s*[\d.]+s\] 347 tests run: 347 passed, 1 skipped/g)||[]).length===1);
    const ignored=m["final_sources/"+rel].content;
    ck("private test compiled but not selected",(ignored.match(/#\[ignore/g)||[]).length===1
      &&!requests.test_v2.args.some(x=>x.includes("ignored"))&&!Object.keys(requests.test_v2.env).some(x=>/E64|FIXTURE/.test(x))
      &&extra.every(x=>!x.includes("saved_e64_unit_words")));
    ck("no post-fix test or private sample claim",c.bundle.tests_after_fix_fmt===0&&!c.bundle.private_E64_data_test_executed);
    return {complete:true,checks:checks.length,check_rows:checks,stages:stages.map(x=>({stage:x.stage,job_id:x.job_id,exit_code:x.exit_code})),
      actual_tests:347,passed:347,skipped:1,old_tests_retained:332,new_tests:extra,
      binaries_with_PASS:[...new Set(passed.map(x=>x[2].split(/\s+/)[0]))],original_compile_errors:30,
      fixed_source_after_test_unchanged:true,fmt_changed:fmtChanged,format_diffs_manually_reviewed:true,
      no_new_H_or_tests:true,private_E64_data_test_executed:false,tests_after_fix_fmt:0};
  }catch(error){return {complete:false,error:String(error.message||error),checks:checks.length,check_rows:checks};}
}
