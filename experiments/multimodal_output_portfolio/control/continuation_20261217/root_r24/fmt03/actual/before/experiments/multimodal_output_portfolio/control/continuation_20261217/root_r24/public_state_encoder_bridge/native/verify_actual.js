function makePublicStateCreditNativeReceiver(I) {
  "use strict";
  let checks=0;
  const need=(v,m)=>{checks++;if(!v)throw Error("bridge actual receipt: "+m);};
  const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?
    Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
  const same=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
  const eq=(a,b,m)=>need(same(a,b),m),pin=s=>I.pinText(s);
  const small=p=>({bytes:p.bytes,sha256:p.sha256,git_blob:p.git_blob});
  const lineJSON=s=>{const lines=s.trimEnd().split("\n");need(lines.length===1,"one actual publication line");return JSON.parse(lines[0]);};
  const finite=(n,lo,hi,m)=>need(typeof n==="number"&&Number.isFinite(n)&&n>=lo&&n<=hi,m);
  const relative=p=>typeof p==="string"&&p.length>0&&!p.startsWith("/")&&!p.includes("\\")&&
    p.split("/").every(x=>x&&x!=="."&&x!=="..");
  function setup(inputText,requestText) {
    need(pin(inputText).git_blob==="2aeba5842beb4c87db8381c94b5d7fb70a7662ac","exact frozen native INPUT");
    need(pin(requestText).git_blob==="847d7d93942c9ae77a7b23694a42e4b6c9f3325d","exact frozen native REQUEST");
    const cfg=JSON.parse(inputText),request=JSON.parse(requestText);
    need(request.stdin===inputText,"original whole stdin");
    const known={};
    const put=(path,text,provenance)=>{need(relative(path)&&typeof text==="string"&&!known[path],
      "unique complete known input copy "+path);known[path]={text,pin:pin(text),provenance};};
    put("INPUT.json",inputText,"original_pinned_input");
    put("CARRIER.py",request.args[3],"original_pinned_request_carrier");
    put("WORKER.py",cfg.worker.content,"original_pinned_input_worker");
    put("NEGATIVE_CONTROL_DELTA.json",cfg.negative_control_delta.content,"original_pinned_control_delta");
    for(const row of [...cfg.baseline_sources,...cfg.support,...cfg.payloads]) {
      put("original/"+row.path,row.content,"original_pinned_input_copy");
      put("after/"+row.path,row.content,"same_original_input_if_actual_manifest_pin_matches");
    }
    put("original/synthetic_negative_control.py",cfg.negative_control.content,"original_pinned_synthetic_control");
    const sources=Object.fromEntries([...cfg.baseline_sources,...cfg.payloads].map(r=>[r.path,r.content]));
    for(const row of cfg.expected_sources.control)
      put("control/"+row.path,row.path===cfg.negative_control.path?cfg.negative_control.content:sources[row.path],
          "original_pinned_control_arm_copy");
    for(const row of cfg.expected_sources.after) {
      put("formatted/"+row.path,sources[row.path],"same_tested_input_only_if_actual_manifest_pin_matches");
      put("diffs/"+row.path+".diff","","known_empty_diff_only_if_actual_manifest_pin_matches");
    }
    const labels=Array.from({length:6},(_,i)=>"tool_version_"+i)
      .concat(["git_006","git_007","git_008","git_009","git_010","git_011","git_012","git_013",
        "python_old_positive","python_old_negative","python_after","git_017","git_018",
        "required_fmt","git_020","git_021"]);
    const successPaths=[...Object.keys(known),"RESULT.json",
      ...["old_positive","old_negative","after"].map(s=>"python_"+s+".RESULT.json"),
      ...labels.flatMap(s=>[s+".stdout",s+".stderr"])].sort();
    need(Object.keys(known).length===35&&labels.length===22&&successPaths.length===83&&
      new Set(successPaths).size===83,"complete independent success inventory");
    return {cfg,request,known,labels,successPaths};
  }
  function inspectManifest(raw) {
    const m=JSON.parse(raw);
    need(m.schema==="hepta.public-state-credit.native-manifest.v1"&&Array.isArray(m.files)&&m.files.length<=256,
         "known bounded manifest");
    const paths=new Set();let total=0;
    for(const row of m.files) {
      need(relative(row.path)&&!paths.has(row.path),"distinct ordinary manifest path");
      paths.add(row.path);
      need(Number.isSafeInteger(row.bytes)&&row.bytes>=0&&row.bytes<=16*1024*1024&&
        /^[0-9a-f]{64}$/.test(row.sha256)&&/^[0-9a-f]{40}$/.test(row.git_blob),"complete bounded manifest pin");
      total+=row.bytes;
    }
    need(total===m.output_total_bytes&&total<=32*1024*1024&&paths.has("RESULT.json"),
         "whole manifest total and actual result");
    return m;
  }
  function plan(inputText,requestText,manifestText) {
    checks=0;
    const s=setup(inputText,requestText),m=inspectManifest(manifestText);
    const reconstructable=[],required_actual=[];
    for(const row of m.files) {
      const k=s.known[row.path];
      if(k&&same(k.pin,small(row)))reconstructable.push({path:row.path,...small(row),basis:k.provenance});
      else required_actual.push(row);
    }
    return {schema:"hepta.public-state-credit.native-reception-plan.v1",checks,
      input:pin(inputText),request:pin(requestText),manifest:pin(manifestText),
      execution_complete_claim:m.execution_gate_complete===true,
      observed_files:m.files.length,reconstructable,required_actual,
      success_inventory_matches:same(m.files.map(r=>r.path),s.successPaths),
      actual_terminal_still_required:true,native_accepted:false,
      failure_handling:"Retain this entire actual manifest and every observed file even when execution_gate_complete is false. The success verifier must reject a partial/failed terminal. Do not fabricate logs or replay H.",
      known_copy_scope:"Reconstruction is allowed only for a whole pinned input copy/empty diff whose actual manifest identity matches. Reports and command logs always remain actual files."};
  }
  function knownCopies(inputText,requestText,manifestText) {
    checks=0;
    const s=setup(inputText,requestText),m=inspectManifest(manifestText),out={};
    for(const row of m.files){const k=s.known[row.path];if(k&&same(k.pin,small(row)))
      out[row.path]={text:k.text,provenance:"known_input_reconstruction"};}
    return out;
  }

  function verify(b) {
    checks=0;
    const s=setup(b.inputText,b.requestText),{cfg,request,known,labels,successPaths}=s;
    const m=inspectManifest(b.manifestText),r=JSON.parse(b.resultText);
    const launch=JSON.parse(b.launchText),status=JSON.parse(b.statusText),output=JSON.parse(b.outputText);
    need(launch.audit_recorded===true&&launch.reused===false&&launch.local_record_pending===false&&
      launch.launch.ok===true&&launch.job.launch_state==="launched"&&launch.job.launch_error===null,
      "whole original nonreused actual launch");
    need(typeof launch.job.id==="string"&&launch.job.id.length>0,"actual job identity");
    eq([launch.job.host,launch.job.executable,launch.job.cwd,launch.job.idempotency_key],
       [request.host,request.executable,request.cwd,request.idempotency_key],"exact launched target and key");
    eq(launch.job.args,request.args,"whole actual carrier argv");
    eq([...launch.job.env_keys].sort(),Object.keys(request.env).sort(),"actual requested environment key set");
    need(status.job_id===launch.job.id&&output.job_id===launch.job.id,"one original job across receipts");
    need(status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&
      status.cancelled===false&&status.automatic_retry===false&&status.audit_recorded===true&&
      status.output_complete===true&&status.output_durable===true&&
      status.terminal_publication_confirmed===true,"actual complete successful terminal");
    need(output.audit_recorded===true,"actual output audit receipt");
    for(const stream of ["stdout","stderr"]) {
      const v=output[stream],bytes=I.utf8(v.text);
      need(v.offset===0&&v.eof===true&&v.size===bytes.length&&v.next_offset===bytes.length,
           "whole H stream "+stream);
      const hex=Array.from(bytes,n=>n.toString(16).padStart(2,"0")).join("");
      need(v.bytes_hex===hex,"whole observed H text/hex "+stream);
      eq(status.log_bytes[stream],{seen:bytes.length,stored:bytes.length},"H durable byte counters "+stream);
      need(status.log_errors[stream]===null&&status.log_synced[stream]===true&&
        status.log_truncated[stream]===false,"untruncated synced H stream "+stream);
    }
    need(output.stderr.text==="","successful parent stderr empty");
    const publication=lineJSON(output.stdout.text);
    eq(publication,{root:cfg.root,result:{path:"RESULT.json",...pin(b.resultText)},
      manifest:{path:"MANIFEST.json",...pin(b.manifestText)},execution_gate_complete:true,exit_code:0},
      "entire actual final publication");
    need(r.schema==="hepta.public-state-credit.native-result.v1"&&r.execution_gate_complete===true&&
      r.exit_code===0&&r.ROOT_acceptance_pending===true&&!Object.hasOwn(r,"error"),
      "complete native result still waits outer acceptance");
    eq(r.input,pin(b.inputText),"whole actual native input");
    need(r.source_delivery===cfg.source_delivery&&r.synthetic_control2_positive===true&&
      r.synthetic_control3_semantic_negative===true&&r.after5_confirmed===true&&
      r.formatted_equal_tested===true&&r.historical_product_counterexample===false,
      "all intended native gates and nonhistorical scope");
    need(m.execution_gate_complete===true&&m.prepublication_only===true&&
      m.terminal_exit_zero_and_complete_H_receipt_still_required===true,
      "actual complete bounded manifest status");
    eq(m.files.map(v=>v.path),successPaths,"exact83-file success inventory");
    eq(Object.keys(b.files).sort(),successPaths,"every complete logical actual file supplied");
    const provenance={actual_H_whole_file:0,known_input_reconstruction:0},entryPins=[];
    for(const row of m.files) {
      const received=b.files[row.path];
      need(received&&typeof received.text==="string"&&Object.hasOwn(provenance,received.provenance),
           "whole UTF8 original or declared reconstruction "+row.path);
      eq(pin(received.text),small(row),"complete file identity "+row.path);
      need(received.provenance==="actual_H_whole_file"||
        (known[row.path]&&received.text===known[row.path].text),"reconstruction only exact known bytes "+row.path);
      provenance[received.provenance]++;
      entryPins.push({path:row.path,...pin(received.text),provenance:received.provenance});
    }
    need(b.files["RESULT.json"].provenance==="actual_H_whole_file"&&
      b.files["RESULT.json"].text===b.resultText,"whole actual separately received RESULT");
    for(const path of ["CARRIER.py","WORKER.py","INPUT.json","NEGATIVE_CONTROL_DELTA.json"])
      need(b.files[path].text===known[path].text,"entire source/input retained "+path);
    const text=path=>b.files[path].text,byPath=Object.fromEntries(m.files.map(row=>[row.path,row]));
    eq(r.tools_before,cfg.fixed_tools,"actual fixed parent/format tool identities");
    eq(r.tools_after,r.tools_before,"actual tools unchanged");
    const py=r.torch_python_before;
    eq([py.requested,py.resolved,py.bytes,py.sha256,py.mode,py.uid,py.gid],
      [cfg.torch_python.path,cfg.torch_python.path,cfg.torch_python.bytes,cfg.torch_python.sha256,
        cfg.torch_python.mode,cfg.torch_python.uid,cfg.torch_python.gid],"actual existing Torch interpreter");
    need(/^[0-9a-f]{40}$/.test(py.git_blob),"actual whole interpreter Git pin shape");
    eq(r.torch_python_after,py,"actual Torch interpreter unchanged");
    eq(r.runtime_files_after,r.runtime_files_before,"all12 on-disk selected runtime files unchanged");
    need(r.runtime_files_before.length===12,"complete selected runtime file count");
    for(let i=0;i<12;i++) {
      const a=r.runtime_files_before[i],e=cfg.runtime_files[i];
      eq({path:a.path,bytes:a.bytes,sha256:a.sha256},e,"whole observed selected runtime file "+i);
      need(/^[0-9a-f]{40}$/.test(a.git_blob),"native streamed runtime Git identity "+i);
    }
    for(const arm of ["control","after"]) {
      const expected=cfg.expected_sources[arm];
      eq(r.source_before[arm],expected,"whole source before "+arm);
      eq(r.after_tests[arm],expected,"whole source after tests "+arm);
      eq(r.after_fmt[arm],expected,"whole source after formatter "+arm);
    }
    const changed=cfg.payloads.map(row=>row.path).sort();
    eq(r.changed_before_tests,changed,"exact new-family private changed paths");
    eq(r.commands.map(c=>c.label),labels,"exact actual22-command sequence");
    const versionPaths=[...Object.keys(cfg.fixed_tools),cfg.torch_python.path];
    const gitPrefix=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false",
      "-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false",
      "-c","gc.auto=0","-c","user.name=Hepta Native Fixture","-c","user.email=native-fixture@example.invalid",
      "-C",cfg.root+"/after"];
    const gitArgs={
      git_006:["init","--quiet","--template=","--initial-branch=fixture"],
      git_007:["add","--all"],
      git_008:["commit","--quiet","-m","unchanged actual model codec and formatting support"],
      git_009:["rev-parse","HEAD"],git_010:["rev-parse","HEAD^{tree}"],
      git_011:["status","--porcelain=v1","--untracked-files=all"],
      git_012:["diff","--name-only","--no-renames","-z","HEAD","--"],
      git_013:["ls-files","--others","--exclude-standard","-z"],
      git_017:["diff","--name-only","--no-renames","-z","HEAD","--"],
      git_018:["ls-files","--others","--exclude-standard","-z"],
      git_020:["diff","--name-only","--no-renames","-z","HEAD","--"],
      git_021:["ls-files","--others","--exclude-standard","-z"],
    };
    for(let i=0;i<r.commands.length;i++) {
      const c=r.commands[i],label=labels[i];
      need(c.timed_out===false&&c.output_limit_exceeded===false&&c.issue===null&&
        c.returncode===(label==="python_old_negative"?1:0),"actual untruncated command outcome "+label);
      finite(c.wall_seconds,0,180,"bounded command elapsed "+label);
      for(const stream of ["stdout","stderr"]) {
        eq(c[stream],{path:label+"."+stream,...pin(text(label+"."+stream))},"full command stream "+label+" "+stream);
        need(b.files[label+"."+stream].provenance==="actual_H_whole_file","never synthesize actual logs "+label);
      }
      if(i<6) {
        eq(c.argv,[versionPaths[i],"--version"],"actual existing tool version "+i);
        eq([c.cwd,c.timeout_seconds],[cfg.root,10],"version bounds "+i);
      } else if(gitArgs[label]) {
        eq(c.argv,[...gitPrefix,...gitArgs[label]],"exact private Git operation "+label);
        eq([c.cwd,c.timeout_seconds],[cfg.root,15],"private Git bounds "+label);
      } else if(label==="required_fmt") {
        eq(c.argv,["/home/qian-qi/.cargo/bin/just","fmt"],"actual required formatter command");
        eq([c.cwd,c.timeout_seconds],[cfg.root+"/after/codex-rs",30],"actual formatter context");
      } else {
        const phase=label.slice("python_".length),arm=phase==="after"?"after":"control";
        eq(c.argv,[cfg.torch_python.path,"-I","-B",cfg.root+"/WORKER.py",phase,pin(b.inputText).sha256],
          "whole actual worker invocation "+phase);
        eq([c.cwd,c.timeout_seconds],[cfg.root+"/"+arm,45],"actual worker context "+phase);
      }
    }

    const limits={AS:[1073741824,1073741824],CPU:[45,46],FSIZE:[16777216,16777216],
      NOFILE:[256,256],CORE:[0,0]};
    const actualMethods=[];
    for(const phase of ["old_positive","old_negative","after"]) {
      const path="python_"+phase+".RESULT.json",raw=text(path),w=JSON.parse(raw);
      need(b.files[path].provenance==="actual_H_whole_file","whole actual worker report "+phase);
      eq(w,r["python_"+phase],"entire worker report and parent copy "+phase);
      const ids=cfg.python_plans[phase].tests,arm=phase==="after"?"after":"control";
      need(w.schema==="hepta.public-state-credit.python-worker.v1"&&w.phase===phase&&w.arm===arm&&
        w.input_sha256===pin(b.inputText).sha256&&w.worker_exit_code===(phase==="old_negative"?1:0),
        "actual worker schema/phase/exit "+phase);
      eq(w.collected_ids,cfg.python_all_ids,"whole test collection "+phase);
      eq(w.requested_ids,ids,"exact selected methods "+phase);
      need(w.testsRun===ids.length,"actual method count "+phase);
      eq(w.runtime,cfg.runtime_expected,"same actual Torch runtime "+phase);
      need(Array.isArray(w.affinity)&&w.affinity.length===1&&Number.isInteger(w.affinity[0])&&w.affinity[0]>=0&&
        Number.isInteger(w.nice)&&w.nice>=15,"actual one CPU and nice "+phase);
      finite(w.wall_seconds,0,40,"worker complete publication budget "+phase);
      finite(w.cpu_seconds,0,45,"worker CPU observed "+phase);
      finite(w.peak_process_rss_bytes,0,Number.MAX_SAFE_INTEGER,"worker-only observed peak RSS "+phase);
      for(const [key,upper] of Object.entries(limits)) {
        const pair=w.actual_limits[key];
        need(Array.isArray(pair)&&pair.length===2&&pair.every((v,i)=>Number.isInteger(v)&&v>=0&&v<=upper[i])&&
          pair[0]<=pair[1],"actual inherited per-child ceiling "+phase+" "+key);
      }
      for(const key of ["foundation_encoder_forward_calls","foundation_encoder_parameter_vjps",
        "R3_diagnostic_calls","optimizer_calls","dependency_installations","function_monkeypatches"])
        need(w[key]===0,"unchanged limited runtime scope "+phase+" "+key);
      eq(Object.keys(w.module_origins).sort(),Object.keys(cfg.python_modules).sort(),"all actual imported modules "+phase);
      const originalSources=Object.fromEntries(cfg.expected_sources[arm].map(row=>[row.path,small(row)]));
      for(const [name,relative] of Object.entries(cfg.python_modules))
        eq(w.module_origins[name],{path:cfg.root+"/"+arm+"/"+relative,...originalSources[relative]},
           "actual original imported source "+phase+" "+name);
      const events=w.events;
      need(Array.isArray(events)&&events.every(e=>["start","stop","success","failure","subtest"].includes(e.event)),
           "only real non-skipped test events "+phase);
      eq(events.filter(e=>e.event==="start").map(e=>e.id),ids,"exact method entry order "+phase);
      eq(events.filter(e=>e.event==="stop").map(e=>e.id),ids,"exact method exit order "+phase);
      need(w.skips===0&&w.expected_failures===0&&w.unexpected_successes===0&&w.errors===0,
           "no skip/runtime error masquerades as a semantic result "+phase);
      const failures=events.filter(e=>e.event==="failure"),subs=events.filter(e=>e.event==="subtest"),
        successes=events.filter(e=>e.event==="success").map(e=>e.id);
      const stderr=text("python_"+phase+".stderr");
      need(stderr.includes("Ran "+ids.length+" tests in "),"whole real unittest summary "+phase);
      if(phase==="old_negative") {
        need(w.wasSuccessful===false&&w.successes===0&&w.failures===3&&successes.length===0,
             "exact two direct plus one subtest failure");
        eq(failures.map(e=>e.id),ids.slice(0,2),"two exact negative key methods");
        for(let i=0;i<2;i++) {
          const e=failures[i],site=cfg.failure_trace_witnesses[i];
          need(e.exception_type==="AssertionError"&&e.exception_message.includes(" == ")&&
            e.traceback.includes(site)&&e.traceback.includes("test_public_state_encoder_bridge.py")&&
            stderr.includes(site)&&stderr.includes(e.exception_message),"specific native key failure "+i);
        }
        eq(subs.map(e=>e.parameters),cfg.subtest_reasons.map(reason=>({reason})),"three control tape subtests");
        need(subs.every(e=>e.id===ids[2])&&subs[0].successful===false&&
          subs[0].exception_type==="AssertionError"&&subs[0].exception_message==="ValueError not raised"&&
          subs[0].traceback.includes("assertRaisesRegex(ValueError")&&
          subs.slice(1).every(e=>e.successful===true)&&stderr.includes("ValueError not raised")&&
          stderr.includes("FAILED (failures=3)"),"cache mutant and two remaining real rejections");
      } else {
        need(w.wasSuccessful===true&&w.failures===0&&w.successes===ids.length&&failures.length===0,
             "all original selected methods passed "+phase);
        eq(successes,ids,"all actual success events "+phase);
        need(subs.length===(phase==="after"?3:0)&&subs.every(e=>e.successful===true)&&
             stderr.includes("\nOK\n"),"exact successful subtests/harness footer "+phase);
        if(phase==="after")
          eq(subs.map(e=>e.parameters),cfg.subtest_reasons.map(reason=>({reason})),"all after tape subtests");
      }
      const summary=lineJSON(text("python_"+phase+".stdout"));
      eq(summary,{phase,report:pin(raw),testsRun:ids.length,wasSuccessful:phase!=="old_negative"},
         "whole native worker publication bound to raw report "+phase);
      actualMethods.push({phase,methods:ids,testsRun:w.testsRun,failures:w.failures,
        successes:w.successes,subtests:subs.map(e=>({id:e.id,parameters:e.parameters,successful:e.successful})),
        runtime:w.runtime,actual_limits:w.actual_limits,observed_process_peak_rss_bytes:w.peak_process_rss_bytes});
    }
    need(text("git_011.stdout")==="","private baseline was clean");
    need(/^[0-9a-f]{40}\n$/.test(text("git_009.stdout"))&&text("git_009.stdout").trim()===r.fixture_baseline_commit&&
      /^[0-9a-f]{40}\n$/.test(text("git_010.stdout"))&&text("git_010.stdout").trim()===r.fixture_baseline_tree,
      "actual local fixture commit and tree receipt");
    for(const [a,bLabel] of [["git_012","git_013"],["git_017","git_018"],["git_020","git_021"]]) {
      const paths=[...new Set((text(a+".stdout")+"\0"+text(bLabel+".stdout")).split("\0").filter(Boolean))].sort();
      eq(paths,changed,"actual complete changed paths "+a);
    }
    need(r.format_exit_code===0&&text("required_fmt.stdout").includes(
      "No changed files need formatting. Use --all for a full repository check."),
      "actual formatter completed with explicit empty selection");
    eq(r.format_scope,{
      actual_just_fmt_exit_zero:true,selected_paths:[],excluded_changed_paths:changed,
      owning_python_formatter_ran:false,post_format_tests:0,
      basis:"The frozen default selector excludes experiments/ Python. It still ran once.",
    },"truthful actual formatter scope");
    eq(r.formatted_sources,cfg.expected_sources.after.map(row=>({
      path:"formatted/"+row.path,...small(row)})),"whole actual formatter postimages");
    eq(r.format_differences,cfg.expected_sources.after.map(row=>({
      path:"diffs/"+row.path+".diff",...pin("")})),"all four exact empty source deltas");
    for(const key of ["foundation_encoder_forward_calls","foundation_encoder_parameter_vjps",
      "R3_diagnostic_calls","optimizer_calls","package_installs"])
      need(r[key]===0,"native execution scope remains zero "+key);
    need(r.upstream_refs_changed===false,"no upstream ref writes");
    finite(r.wall_seconds_before_publication,0,180,"whole work deadline");
    finite(m.publication_wall_seconds,0,200,"publication deadline observed");
    finite(r.parent_cpu_seconds,0,210,"actual parent CPU");
    finite(r.reaped_children_cpu_seconds,0,210,"actual cumulative reaped child CPU");
    need(Array.isArray(r.parent_actual_affinity)&&r.parent_actual_affinity.length===1&&r.parent_actual_nice>=15,
      "parent actual one CPU/nice profile");
    return {
      schema:"hepta.public-state-credit.native-independent-acceptance.v1",checks,
      native_execution_accepted:true,job_id:status.job_id,
      originals:{input:pin(b.inputText),request:pin(b.requestText),launch:pin(b.launchText),
        status:pin(b.statusText),output:pin(b.outputText),result:pin(b.resultText),manifest:pin(b.manifestText)},
      files:entryPins,file_provenance:provenance,all83_logical_files_complete:true,
      all48_reports_logs_and_result_received_as_actual_files:true,
      actual_methods:actualMethods,unique_methods:5,total_method_invocations:10,
      synthetic_control_negative_methods:3,historical_product_counterexample:false,
      actual_real_initial_scope:"Only the unchanged fusion method uses NeuralMedia.initial with its prepared synthetic sparse fixture.",
      foundation_encoder_forward_calls:0,foundation_encoder_parameter_VJPs:0,
      frozen_R3_modified:false,scientific_training_completed:false,
      formatted_equal_tested:true,owning_python_formatter_ran:false,post_format_tests:0,
      runtime_identity_scope:"12 selected on-disk files whole-hashed by the actual native parent before/after; no complete loaded-map or uniform floating-point error proof.",
      old_MKL_uniform_error_bridge_closed:false,
      H_request_limits:{cpu_quota_percent:request.cpu_quota_percent,memory_max_bytes:request.memory_max_bytes,
        nice:request.nice,timeout_seconds:request.timeout_seconds},
      no_aggregate_peak_RSS_measurement_claim:true,
    };
  }
  return {plan,knownCopies,verify};
}
