function verifyGuardian(inputs, integrity) {
  const checks = [];
  const need = (ok, label) => { if (!ok) throw Error("FAILED: "+label); checks.push(label); };
  const stable = x => Array.isArray(x) ? "["+x.map(stable).join(",")+"]" :
    x && typeof x === "object" ? "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}" : JSON.stringify(x);
  function exactJSON(s) {
    let out="", i=0;
    while(i<s.length) {
      if(s[i]==='"') { let j=i+1; for(;j<s.length;j++){if(s[j]==="\\"){j++;continue;}if(s[j]==='"'){j++;break;}} out+=s.slice(i,j);i=j;continue; }
      const m=s.slice(i).match(/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/);
      if(m){const n=m[0];out+=/^-?\d+$/.test(n)&&(BigInt(n)>9007199254740991n||BigInt(n)<-9007199254740991n)?JSON.stringify("exact-integer:"+n):n;i+=n.length;}else{out+=s[i++];}
    }
    return JSON.parse(out);
  }
  for(const [key,p] of Object.entries(inputs)){
    const a=integrity.pinText(p.content);
    for(const k of ["bytes","sha256","git_blob"])need(a[k]===p[k],key+" exact "+k);
  }
  const cfg=exactJSON(inputs.INPUT.content), out=exactJSON(inputs.WRAPPER_STDOUT.content), req=exactJSON(inputs.H_PROCESS.content);
  const CASE="suite::network_approval::guardian_receives_exact_trigger_for_single_network_request";
  const before=req.args[4], after=inputs.SOURCE_AFTER.content;
  need(integrity.pinText(before).sha256==="e42a0748c821b267fa11b1803e758254186fe4be39462bf7a642a0e878dd1337","exact originally executed embedded source");
  need(integrity.pinText(before).bytes===11585,"original source byte count");
  const old=String.raw`r"skipping test|skipped test|test .*ignored"`;
  const fixed=String.raw`r"skipping test|skipped test|^\s*test\s+\S+\s+\.\.\.\s+ignored\b"`;
  need(before.split(old).length===2,"one legacy pattern");
  need(after===before.replace(old,fixed),"one-line patch complete forward identity");
  need(after.split(fixed).length===2&&after.replace(fixed,old)===before,"complete reverse source identity");
  need(req.stdin===inputs.INPUT.content,"H stdin exact INPUT");
  need(req.args[5]===inputs.INPUT.sha256&&out.input_sha256===inputs.INPUT.sha256,"native/launch/input binding");
  need(req.host==="rog"&&req.executable==="/usr/bin/python3","original H host/executable");
  need(stable(req.args.slice(0,4))===stable(["-I","-B","-u","-c"]),"original isolated Python arguments");
  need(req.idempotency_key==="ndu-f60-guardian-direct-short-tmp-v2","historical request identity");
  need(req.cpu_quota_percent===400&&req.memory_max_bytes===17179869184&&req.nice===15&&req.timeout_seconds===180,"unchanged H resource envelope");
  need(cfg.pins.length===31&&new Set(cfg.pins.map(p=>p.path)).size===31,"31 unique input pins");
  const total=cfg.pins.reduce((n,p)=>n+p.bytes,0);
  need(total===3545389840,"pinned byte total per phase");
  for(const phase of ["before","after","failure_postimages"]){
    const list=out[phase]; need(list.length===31&&new Set(list.map(p=>p.path)).size===31,phase+" 31 unique whole-file reads");
    const map=new Map(list.map(p=>[p.path,p]));
    for(const p of cfg.pins){
      const a=map.get(p.path);need(!!a,phase+" path "+p.path);
      for(const k of ["bytes","sha256"])need(a[k]===p[k],phase+" "+k+" "+p.path);
      need(a.git_blob===(p.git_blob||null),phase+" Git identity or explicitly absent "+p.path);
    }
  }
  need(stable(out.before)===stable(out.after),"all before/after metadata exactly equal including lossless ns integers");
  need(stable(out.before)===stable(out.failure_postimages),"all failure postimages exactly equal including lossless ns integers");
  need(out.pins_unchanged===true&&out.failure_pins_unchanged===true,"native pin flags true");
  need(stable(out.invocation.argv)===stable([cfg.test_binary,"--exact",CASE,"--nocapture"]),"exact native child command");
  need(out.invocation.cwd===cfg.cwd,"exact native cwd");
  need(stable(out.invocation.environment)===stable(cfg.environment),"exact recorded explicit environment");
  need(stable(req.env)===stable(cfg.environment),"exact H explicit environment");
  need(out.invocation.no_build===true&&out.invocation.launcher==="direct_libtest","direct original binary, no build");
  need(cfg.case===CASE,"exact selected case");
  need(cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-f60-guardian-short-tmp-v2"&&cfg.short_tmp==="/home/qian-qi/n7","actual fresh v2 paths");
  for(const k of ["TMPDIR","TMP","TEMP"])need(cfg.environment[k]===cfg.short_tmp,"frozen "+k);
  for(const k of ["RAW_STDOUT","RAW_STDERR"]){
    const name=k==="RAW_STDOUT"?"stdout":"stderr", p=inputs[k], a=out[name];
    need(a.bytes===p.bytes&&a.sha256===p.sha256&&a.complete_read===true,name+" original full stream pin");
    need(a.path===cfg.root+"/guardian."+name,name+" exact retained path");
  }
  need(inputs.RAW_STDOUT.bytes===211&&inputs.RAW_STDERR.bytes===0,"211 B and empty actual streams");
  need(out.exit_code===0,"original native CHILD exit 0");
  need(out.status==="failed"&&out.one_case_accepted===false,"original wrapper failed result preserved");
  need(out.error==="RuntimeError('direct exact case actually executed and passed, complete fixed inputs')","actual failure came from acceptance gate");
  need(out.traceback.includes('and not skips and outcome["pins_unchanged"]'),"actual traceback identifies acceptance predicate");
  for(const k of ["full_core_gate_complete","all_23_root_cause_confirmed","remote_body_coverage","strict_TMP_only_causal_experiment","automatic_retry","shared_tmp_cleanup","manual_Rust_PID_kills","nextest_invoked"])need(out[k]===false,"do not upgrade "+k);
  need(out.production_source_writes===0&&out.compilation_commands===0,"zero product writes/compiles recorded");
  need(out.H_final_telemetry_required===true,"final H telemetry remains separately required");
  const pick=(s,name)=>{
    const line=s.split("\n").find(l=>l.trimStart().startsWith(name+" = "));
    const match=line&&line.match(/re\.(?:search|findall)\(r"([^"]+)"/);
    need(!!match,"extract actual "+name+" regex");
    const pattern=match[1].replace(/^\(\?m\)/,"");
    return new RegExp(pattern,name==="skips"?"i":"gm");
  };
  const patterns={skips:pick(after,"skips"),body_rows:pick(after,"body_rows"),runs:pick(after,"runs"),results:pick(after,"results")};
  const legacy=pick(before,"skips");
  const groups=(s,re)=>[...s.matchAll(new RegExp(re.source,re.flags))].map(m=>m.slice(1));
  function evaluate(text, exit=0, pins=true) {
    const skips=text.split("\n").filter(line=>patterns.skips.test(line));
    const body=groups(text,patterns.body_rows), runs=groups(text,patterns.runs).map(x=>x[0]), results=groups(text,patterns.results);
    return {accepted:exit===0&&stable(body)===stable([[CASE,"ok"]])&&stable(runs)===stable(["1"])&&results.length===1&&stable(results[0].slice(0,5))===stable(["ok","1","0","0","0"])&&!skips.length&&pins,
      acceptance:{exit_zero:exit===0,body_rows:body,run_counts:runs,libtest_results:results,skip_markers:skips}};
  }
  const raw=inputs.RAW_STDOUT.content, joined=raw+"\n"+inputs.RAW_STDERR.content;
  const hits=joined.split("\n").filter(line=>legacy.test(line));
  need(stable(hits)===stable(out.acceptance.skip_markers)&&hits.length===1,"legacy summary false positive exactly reproduced");
  need(hits[0]==="test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1425 filtered out; finished in 0.43s","counterexample is zero-ignored summary");
  const corrected=evaluate(joined);
  need(corrected.accepted===true,"actual original streams pass corrected acceptance");
  need(stable({...corrected.acceptance,skip_markers:hits})===stable(out.acceptance),"only skip classification differs from original acceptance");
  const tests=[];
  function regression(name,text,exit,pins,want) { const r=evaluate(text,exit,pins);need(r.accepted===want,"offline regression "+name);tests.push({name,accepted:r.accepted,expected:want,pass:true}); }
  regression("exact saved success",joined,0,true,true);
  regression("explicit remote early return",raw+"Skipping test because it requires a remote test environment.\n",0,true,false);
  regression("explicit sandbox early return",raw+"CODEX_SANDBOX is set to 'seatbelt', skipping test.\n",0,true,false);
  regression("ignored libtest case",raw+"test "+CASE+" ... ignored\n",0,true,false);
  regression("ignored libtest case with reason",raw+"test "+CASE+" ... ignored, needs an external service\n",0,true,false);
  regression("positive ignored summary",raw.replace("0 ignored","1 ignored"),0,true,false);
  regression("wrong case",raw.replace(CASE,"suite::wrong_case"),0,true,false);
  regression("running zero tests",raw.replace("running 1 test","running 0 tests"),0,true,false);
  regression("child nonzero exit",raw,1,true,false);
  regression("changed immutable pins",raw,0,false,false);
  regression("duplicate case row",raw+"test "+CASE+" ... ok\n",0,true,false);
  regression("duplicate summary",raw+hits[0]+"\n",0,true,false);
  regression("non-status quoted ignored diagnostic",raw+"test diagnostics: ignored is quoted text, not a status row.\n",0,true,true);
  regression("actual failed case row",raw.replace(" ... ok"," ... FAILED"),0,true,false);
  regression("nonzero failed summary",raw.replace("0 failed","1 failed"),0,true,false);
  regression("zero passed summary",raw.replace("1 passed","0 passed"),0,true,false);
  need((inputs.REGRESSION.content.match(/^    def test_/gm)||[]).length===10,"Python candidate contains 10 unittest methods; not claimed executed");
  need(inputs.REGRESSION.content.includes(inputs.SOURCE_AFTER.sha256)&&inputs.REGRESSION.content.includes(inputs.RAW_STDOUT.sha256),"Python candidate pins actual repaired source and raw fixture");
  const tb=out.tmp_before, ta=out.tmp_after;
  for(const k of ["path","mode","device","inode","bytes","worst_case_socket_bytes"])need(tb[k]===ta[k],"temp identity stable "+k);
  need(tb.path===cfg.short_tmp&&tb.mode==="0o700"&&tb.bytes===16&&tb.worst_case_socket_bytes===106,"owned short physical directory recorded");
  need(tb.available_bytes>=16*2**30&&tb.available_inodes>=200000,"native capacity admission recorded");
  const resource=out.resources_at_result;
  need(resource.cgroup.endsWith("hepta-runtime-job-1a29b23102f-d253-6ab8.service"),"actual original H cgroup binding");
  need(resource.limits["cpu.max"]==="400000 100000"&&resource.limits["memory.max"]==="17179869184","recorded actual cgroup limits");
  need(resource.wall_seconds===7.122356056934223&&resource.wall_seconds<180,"native result-time wall observation");
  need(resource.self_cpu_seconds===5.098035&&resource.waited_child_cpu_seconds===0.3859,"native CPU observations");
  need(resource.cgroup_observed["memory.peak"]==="1340030976","native result-time memory peak observation");
  need(resource.cgroup_observed["cpu.stat"].startsWith("usage_usec 5568550\n"),"native result-time cgroup CPU observation");
  return {schema:"hepta.f60.guardian-offline-acceptance-reanalysis.v1",status:"checks_passed",checks:checks.length,check_labels:checks,
    runtime:"functions pure JavaScript, source-extracted regexes translated for the ASCII LF fixtures; not Python execution",
    native_original:{job:"1a29b23102f-d253-6ab8",outer_exit_code:1,outer_exit_evidence:"ROOT final job report; separate H terminal receipt not independently received",child_exit_code:out.exit_code,
      wrapper_status:out.status,wrapper_one_case_accepted:out.one_case_accepted,outputs_preserved:true},
    corrected_offline_acceptance:corrected,regressions:tests,
    pinned_files_per_phase:31,pinned_bytes_per_phase:total,actual_recorded_full_hash_phases:3,
    recorded_host_files_independently_downloaded_in_this_review:false,ns_identity_compared_losslessly:true,
    result_time_resources:resource,final_H_telemetry_separate:true,
    original_failed_fullcore_not_reclassified:true,all_23_closed:false,strict_TMP_causal_proof:false,remote_coverage:false,
    Python_regression_executed:false,product_or_scientific_test_reruns:0,H_calls:0,ref_updates:0};
}
