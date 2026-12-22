function checkActualCe01(data, pinText, grammar) {
  const {config:cfg, request:req, result:r, manifest:m, status, logs, formatted, parser} = data;
  let checks=0; const rows=[]; const need=(v,name)=>{checks++;rows.push({name,pass:!!v});if(!v)throw Error(name);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const pinEq=(a,b)=>a.bytes===b.bytes&&a.git_blob===b.git_blob&&a.sha256===b.sha256;
  need(status.state==="succeeded"&&status.exit_code===0&&!status.cancelled&&!status.timed_out&&status.output_complete&&status.output_durable,"actual durable process completion");
  need(status.terminal_publication_confirmed&&!status.log_truncated.stdout&&!status.log_truncated.stderr,"complete terminal process logs");
  need(r.exit_code===0&&r.product_gate_complete&&m.product_gate_complete,"whole native result gate");
  need(r.old4_confirmed&&r.old6_semantic_confirmed&&r.after10_confirmed,"original CE gate families");
  need(r.new_model_calls===0&&r.package_installs===0&&!r.upstream_refs_changed,"actual CE-only execution");
  need(pinEq(pinText(req.stdin),r.input)&&req.stdin===data.rawInput,"original exact input bytes");
  need(req.memory_max_bytes===536870912&&req.cpu_quota_percent===100&&req.nice===15&&req.timeout_seconds===210,"original operator limits");
  need(r.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&r.source_delivery.git_blob==="3e7c2c5ed0d39bc7a9a0cc11cb37cff15a7cb2d4","original source/product identity");
  need(same(r.tools_before,r.tools_after)&&same(r.compile_tools_before,r.compile_tools_after),"all observed installed tool identities unchanged");
  need(same(r.source_before,r.after_tests)&&same(r.after_tests,r.after_fmt),"full control and after sources unchanged through tests and fmt");
  for(const arm of ["control","after"]) {
    const expected=cfg.expected_sources[arm], actual=r.source_before[arm];
    need(actual.length===23&&expected.length===23,"whole actual source closure "+arm);
    for(const p of expected) need(actual.some(a=>a.path===p.path&&pinEq(a,p)),"source closure identity "+arm+"/"+p.path);
  }
  need(m.files.length===179&&new Set(m.files.map(x=>x.path)).size===179,"complete unique original inventory");
  need(m.files.reduce((n,x)=>n+x.bytes,0)===m.output_total_bytes,"original total bytes");
  for(const f of m.files)need(!f.path.startsWith("/")&&!f.path.split("/").some(x=>x===".."||!x)&&/^[0-9a-f]{40}$/.test(f.git_blob)&&/^[0-9a-f]{64}$/.test(f.sha256)&&Number.isSafeInteger(f.bytes)&&f.bytes>=0,"relative complete file identity "+f.path);
  need(r.commands.length===41&&new Set(r.commands.map(c=>c.label)).size===41,"complete actual command sequence");
  for(const c of r.commands) {
    need(c.issue===null&&!c.timed_out&&!c.output_limit_exceeded,"no command timeout or capture failure "+c.label);
    for(const stream of ["stdout","stderr"]){
      const p=c[stream];need(Object.prototype.hasOwnProperty.call(logs,p.path),"whole original log received "+p.path);
      need(pinEq(pinText(logs[p.path]),p)&&m.files.some(f=>f.path===p.path&&pinEq(f,p)),"whole original log identity "+p.path);
    }
    const expectedRC=c.label==="python_old_negative"?1:/^rust_control_0[234]$/.test(c.label)?101:0;
    need(c.returncode===expectedRC,"actual expected exit "+c.label);
  }
  need(r.rust_tests.length===10,"ten actual Rust method invocations");
  let ordinary=0,negative=0,after=0;
  for(const t of r.rust_tests){
    const spec=cfg.rust_tests.find(x=>x.id===t.id&&x.suite===t.suite),c=r.commands.find(x=>x.label===t.label);
    need(!!spec&&!!c,"actual Rust test spec "+t.label);
    const fail=t.arm==="control"&&spec.negative;
    need(t.actual_exit_code===(fail?101:0)&&t.actual_exit_code===c.returncode,"Rust exit "+t.label);
    const expected=[fail?"FAILED":"ok",fail?"0":"1",fail?"1":"0","0","0",t.suite==="data"?"2":"1"];
    need(same(t.summary,expected),"one real selected test and no ignored tests "+t.label);
    const out=logs[c.stdout.path],err=logs[c.stderr.path];
    need(out.includes("running 1 test")&&out.includes(t.id),"complete real named Rust test "+t.label);
    const match=/test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out/.exec(out);
    need(!!match&&same(match.slice(1),expected),"raw Rust summary "+t.label);
    if(fail){need(t.sentinel_confirmed&&err.includes(spec.sentinel),"specific semantic counterexample "+t.label);negative++;}
    else if(t.arm==="control")ordinary++;else{need(t.arm==="after","known test arm");after++;}
  }
  need(ordinary===2&&negative===3&&after===5,"Rust 2 ordinary / 3 semantic failures / 5 fixed passes");
  for(const [name,tests,successes,failures,errors,rc] of [["python_old_positive",2,2,0,0,0],["python_old_negative",3,0,2,4,1],["python_after",5,5,0,0,0]]){
    const p=r[name],raw=JSON.parse(logs[name+".RESULT.json"]);
    need(same(raw,p),"complete independently read Python report "+name);
    need(p.testsRun===tests&&p.successes===successes&&p.failures===failures&&p.errors===errors&&p.worker_exit_code===rc&&p.wasSuccessful===(rc===0),"exact Python method outcomes "+name);
    need(p.skips===0&&p.expected_failures===0&&p.unexpected_successes===0,"zero skipped or expected-failure Python methods "+name);
    need(p.input_sha256===r.input.sha256,"Python original input binding "+name);
    need(p.events.filter(e=>e.event==="start").length===tests&&p.events.filter(e=>e.event==="stop").length===tests,"actual Python methods entered and exited "+name);
  }
  const failures=r.python_old_negative.events.filter(e=>e.event==="failure");
  need(failures.length===2&&failures.every(e=>e.exception_type==="AssertionError"&&e.exception_message.includes("CE01 ")),"two precise Python semantic assertions");
  const sub=r.python_old_negative.events.filter(e=>e.event==="subtest");
  need(sub.length===4&&sub.every(e=>e.exception_type==="ValueError"&&e.exception_message==="saved CE mismatch"),"four original saved-metric mismatch subcases");
  const f=JSON.parse(logs["ALLOCATOR_PARSER_FIXTURES.RESULT.json"]);
  need(same(f,r.allocator_parser_fixture_qualification),"complete actual Python parser fixture report");
  need(f.cases===35&&f.positive_passes===4&&f.negative_ValueError_rejections===31&&f.CE_methods_counted===0&&f.all_passed&&f.rows.every(x=>x.passed),"35 actual parser cases kept separate from CE methods");
  const labels=["tool_version_4","compile_control_data","compile_control_direct","compile_after_data","compile_after_direct"];
  need(same(r.compiler_allocator_confirmations.map(x=>x.label),labels),"all five actual compiler configuration admissions");
  const fixtures={source_pin:pinText(parser),literal_MALLOC_CONF:"abort_conf:true,confirm_conf:true,narenas:1,retain:false",case_count:5,positive_count:5,negative_count:0,cases:[]};
  for(const c of r.compiler_allocator_confirmations){
    need(c.complete_startup_blocks===1&&c.source_records===5&&c.option_records===4&&c.every_environment_source_exact&&c.every_later_source_explicitly_empty,"complete compiler configuration "+c.label);
    need(pinEq(pinText(logs[c.stderr.path]),c.stderr)&&c.raw_stderr_bytes===c.stderr.bytes,"whole compiler stderr "+c.label);
    fixtures.cases.push({name:c.label,input_kind:"ascii_text",raw_text:logs[c.stderr.path],input_pin:pinText(logs[c.stderr.path]),expected_pass:true,expected_blocks:1,expected_options:4});
  }
  const grammarResult=grammar(fixtures,parser,pinText);need(grammarResult.all_passed&&grammarResult.case_count===5,"independent JS grammar on actual compiler stderr");
  need(r.format_exit_code===0&&r.formatted_equal_tested&&r.formatted_sources.length===8&&formatted.length===8,"actual required formatter and eight complete source readbacks");
  for(const p of cfg.payloads){const a=formatted.find(x=>x.path==="formatted/"+p.path);need(!!a&&pinEq(a,p),"actual tested/formatted payload "+p.path);}
  need(same(r.changed_before_tests,[...cfg.payloads.map(x=>x.path)].sort()),"exact eight-file product scope");
  const fi=r.commands.findIndex(c=>c.label==="required_fmt");
  need(fi>=0&&r.commands[fi].returncode===0&&same(r.commands[fi].argv,["/home/qian-qi/.cargo/bin/just","fmt"])&&r.commands[fi].cwd===cfg.root+"/after/codex-rs","actual required formatter invocation");
  need(r.commands.slice(fi+1).every(c=>c.label.startsWith("git_")),"no tests run after formatting");
  return {schema:"hepta-CE01-root-native-acceptance-v1",checks,all_passed:true,rows,actual_old_positive_methods:4,actual_old_semantic_failure_methods:6,actual_after_methods:10,actual_parser_fixtures:35,independent_actual_allocator_grammar:grammarResult,actual_default_just_fmt:true,eight_formatted_payloads:formatted,complete_raw_root_logs:Object.keys(logs).length,qualified_scope:"The four CE implementations and four regression test files only; no model training, CE05, full project closure or general memory-fit proof.",compiled_binaries_scope:"Four compiled binaries are preserved by the original native manifest; ROOT has not copied their complete bytes."};
}
return checkActualCe01;
