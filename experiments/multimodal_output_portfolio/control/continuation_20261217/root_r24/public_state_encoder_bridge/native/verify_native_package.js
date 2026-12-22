function verifyPublicStateCreditNativePackage(I, build, x, inputText, requestText, carrierBasis, workerBasis) {
  let checks=0;
  const need=(ok,m)=>{checks++;if(!ok)throw Error("bridge native static: "+m);};
  const equal=(a,b,m)=>need(JSON.stringify(a)===JSON.stringify(b),m);
  const pin=s=>I.pinText(s);
  function block(raw,name,kind="def") {
    const m=new RegExp("^"+kind+" "+name+"(?:\\(|:)","m").exec(raw);
    need(m!==null,"function exists "+name);
    const lines=raw.slice(m.index).split("\n");let n=1;
    for(;n<lines.length;n++)if(lines[n]&&!/^\s/.test(lines[n]))break;
    return lines.slice(0,n).join("\n").trimEnd()+"\n";
  }
  const built=build(I,x);
  need(built.inputText===inputText,"whole exact INPUT builder replay");
  need(built.requestText===requestText,"whole exact REQUEST builder replay");
  const cfg=JSON.parse(inputText),request=JSON.parse(requestText);
  equal(cfg,built.input,"parsed input whole equality");
  equal(request,built.request,"parsed request whole equality");
  need(pin(inputText).bytes<=1048576,"stdin under original bound");
  need(request.stdin===inputText,"request retains exact input bytes");
  need(request.args[3]===x.carrier && request.args[4]===pin(inputText).sha256,"carrier and input command binding");
  equal(request.args.slice(0,3),["-I","-B","-c"],"isolated actual parent invocation");
  equal([request.host,request.executable,request.cwd],["rog","/usr/bin/python3","/"],"exact H target");
  equal([request.cpu_quota_percent,request.memory_max_bytes,request.nice,request.timeout_seconds],
        [100,536870912,15,210],"H resource profile");
  equal(request.env,{PYTHONDONTWRITEBYTECODE:"1",PYTHONNOUSERSITE:"1"},"only explicit isolation environment");
  need(request.idempotency_key==="ndu-public-state-credit-native-v1-"+pin(x.carrier).sha256.slice(0,12)+"-"+pin(inputText).sha256.slice(0,12),
       "stable fresh native key");
  const root="/home/qian-qi/HeptaRuntimeTasks/ndu-public-state-credit-native-v1";
  equal([cfg.root,/^ROOT = Path\("([^"]+)"\)/m.exec(x.carrier)[1],/^ROOT = Path\("([^"]+)"\)/m.exec(x.worker)[1]],
        [root,root,root],"three exact ROOT literals agree");
  equal(cfg.limits,{work_seconds:180,publication_seconds:200,H_timeout_seconds:210,
    child_wall_seconds:45,worker_publication_seconds:40,child_cpu_soft:45,child_cpu_hard:46,
    child_address_space_bytes:1073741824,H_memory_max_bytes:536870912,
    child_file_size:16777216,child_open_files:256,H_cpu_quota_percent:100,H_nice:15},
    "complete resource contract");
  need(pin(carrierBasis).git_blob==="c0c33529f41be47a7fdc42c6a189d09949b51369","accepted carrier ancestor");
  need(pin(workerBasis).git_blob==="31b4d68fe8c6946bcd9a72aa35d54e1dce7c6854","accepted worker ancestor");
  const reused=["need","pin","expected","canonical","remaining","file_pin","read_regular","verify",
    "write_new","tool_state","capture","git","changed_paths","source_state","apply"];
  const helperPins={};
  for(const n of reused) {
    const a=block(carrierBasis,n),b=block(x.carrier,n);
    need(a===b,"whole unchanged carrier helper "+n);helperPins[n]=pin(b);
  }
  const originalChild=block(carrierBasis,"child_limits"),newChild=block(x.carrier,"child_limits");
  need(originalChild.replace('("RLIMIT_AS", 536870912, 536870912), ("RLIMIT_CPU", 60, 61)',
    '("RLIMIT_AS", 1073741824, 1073741824), ("RLIMIT_CPU", 45, 46)')===newChild,
    "only explicit Torch AS/CPU change in child resource helper");
  for(const n of ["need","pin","read_bounded","flatten"])
    need(block(workerBasis,n)===block(x.worker,n),"whole unchanged worker helper "+n);
  need(block(workerBasis,"RecordingResult","class")===block(x.worker,"RecordingResult","class"),
       "whole unchanged real unittest event recorder");
  const capture=block(x.carrier,"capture");
  need(capture.indexOf("os.waitid(")<capture.indexOf("os.killpg(")&&
       capture.indexOf("os.killpg(")<capture.indexOf("process.wait("),"retained leader before destructive signal and reap");
  need(!/process\.(?:poll|communicate)\(/.test(capture),"no premature reaping path");
  need(x.carrier.includes('signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL')&&
       x.carrier.includes("exclusive child waiter"),"ownership precondition kept");
  need(capture.includes("os.WNOWAIT")&&capture.includes("min(START + WORK_SECONDS, started + timeout)"),
       "shared monotonic deadline and WNOWAIT retained");
  need(x.carrier.includes('"deadline after publication flush"')&&
       x.worker.trim().endsWith('check_budget()\nraise SystemExit(report["worker_exit_code"])'),
       "both post-flush publication gates");
  equal(cfg.carrier_source,pin(x.carrier),"carrier source identity");
  equal(Object.fromEntries(["bytes","sha256","git_blob"].map(k=>[k,cfg.worker[k]])),pin(x.worker),"worker source identity");
  need(cfg.worker.content===x.worker,"whole worker embedded");
  const allRows=[...cfg.baseline_sources,...cfg.payloads,...cfg.support,cfg.negative_control];
  need(allRows.length===10,"exact two originals two new five support and one control");
  for(const row of allRows) {
    equal(Object.fromEntries(["bytes","sha256","git_blob"].map(k=>[k,row[k]])),pin(row.content),"whole row "+row.path);
    need(!row.path.startsWith("/")&&!row.path.includes("\\")&&!row.path.split("/").includes(".."),
         "ordinary relative path "+row.path);
  }
  need(new Set(cfg.baseline_sources.map(r=>r.path)).size===2&&new Set(cfg.payloads.map(r=>r.path)).size===2,
       "unique originals and payloads");
  const sourceByName={neural_media_codecs:x.codec,neural_media_model:x.model,
                     public_state_encoder_bridge:x.bridge,test_public_state_encoder_bridge:x.tests};
  for(const [name,content] of Object.entries(sourceByName)) {
    const path=cfg.python_modules[name];
    need(typeof path==="string","complete module path "+name);
    const after=cfg.expected_sources.after.find(r=>r.path===path);
    const control=cfg.expected_sources.control.find(r=>r.path===path);
    equal(after,{path,...pin(content)},"exact actual after module "+name);
    equal(control,{path,...pin(name==="public_state_encoder_bridge"?x.control:content)},
          "exact actual control module "+name);
  }
  equal([cfg.expected_sources.control.length,cfg.expected_sources.after.length],[4,4],"whole imported closures");
  need(cfg.payloads.every(r=>r.new===true)&&cfg.negative_control.new===false,"new API plus isolated overwrite");
  equal(cfg.negative_control.before,pin(x.bridge),"control overwrite starts from exact final bridge");
  const delta=JSON.parse(x.delta);
  need(delta.kind==="synthetic_isolated_negative_control_not_historical_product"&&delta.edits.length===2,
       "explicit nonhistorical mutation contract");
  equal(delta.source,pin(x.bridge),"mutation source");
  equal(delta.control,pin(x.control),"mutation control");
  equal(delta.unchanged_test_source,pin(x.tests),"unchanged five tests");
  let modified=x.bridge;
  for(const edit of delta.edits) {
    need(modified.split(edit.before).length===2,"one exact forward mutation "+edit.tag);
    modified=modified.replace(edit.before,edit.after);
  }
  need(modified===x.control,"whole two-mutation control replay");
  for(const edit of [...delta.edits].reverse()) {
    need(modified.split(edit.after).length===2,"one exact reverse mutation "+edit.tag);
    modified=modified.replace(edit.after,edit.before);
  }
  need(modified===x.bridge,"whole reverse recovers original new API");
  need(!delta.claims.actual_historical_failure&&!delta.claims.frozen_R3_defect,"no invented historical failure");
  const cls="test_public_state_encoder_bridge.PublicStateAndCreditTests.";
  const methods=["test_payload_is_retained_beyond_latent","test_plant_context_and_budget_are_retained",
    "test_private_sign_is_not_a_state_coordinate","test_cached_or_disconnected_tape_is_rejected",
    "test_actual_fusion_credit_composes_once"].map(m=>cls+m);
  equal(cfg.python_all_ids,[...methods].sort(),"exact complete five-method collection");
  equal(cfg.python_plans,{old_positive:{tests:[methods[2],methods[4]],expected_exit_code:0},
    old_negative:{tests:[methods[0],methods[1],methods[3]],expected_exit_code:1},
    after:{tests:methods,expected_exit_code:0}},"exact control2/control3/after5 sequence");
  equal(cfg.subtest_reasons,["cache leaf","wrong expansion bytes","unused parameter"],"three tape reasons");
  equal(cfg.failure_trace_witnesses,["self.assertNotEqual(left.key(), right.key())",
    "self.assertNotEqual(root.key(), child.key())"],"exact semantic assertion sites");
  equal([...x.tests.matchAll(/^    def (test_\w+)\(self\):/gm)].map(m=>cls+m[1]),methods,
       "actual original test method definitions");
  need((x.tests.match(/model\.initial\(/g)||[]).length===2,"two original fusion calls in one method");
  need(x.tests.indexOf("model.initial(")>x.tests.indexOf("def test_actual_fusion_credit_composes_once"),
       "real initial only in fusion method");
  need(!/skip|mock|patch\(/.test(x.tests),"original prepared tests have no skips or substitutes");
  need(x.tests.includes("parameter * 1")&&x.tests.includes('original.NeuralMedia(static=False)')&&
       x.tests.includes('model.weights["adapter_w"][mode, row, row] = 1'),
       "explicit synthetic adapter/unit fixture with real original class");
  need(x.worker.includes("tests.original is original and tests.bridge is bridge and tests.torch is torch")&&
       x.worker.includes('original.codec is sys.modules["neural_media_codecs"]'),
       "real module connections checked");
  need(x.worker.includes('original.NeuralMedia.initial.__module__ == "neural_media_model"'),
       "no replacement fusion implementation");
  need(x.worker.includes("unittest.TextTestRunner(")&&x.worker.includes(".run(suite)"),
       "real unittest execution");
  need(x.worker.includes('need(name not in sys.modules')&&
       x.worker.includes("source == ROOT / arm / relative"),"exact private source imports");
  const runPython=block(x.carrier,"run_python");
  for(const phrase of [
    'rc == report["worker_exit_code"] == expected_rc',
    'report["failures"] == 3 and report["errors"] == 0',
    'event["exception_type"] == "AssertionError"',
    'bad["exception_message"] == "ValueError not raised"',
    'all(e["successful"] for e in subtests[1:])',
    'report["skips"] == report["expected_failures"] == report["unexpected_successes"] == 0',
    '"test_public_state_encoder_bridge.py" in event["traceback"]',
  ]) need(runPython.includes(phrase),"native acceptance clause "+phrase);
  const order=['run_python("old_positive")','run_python("old_negative")','run_python("after")',
               'capture("required_fmt"'];
  const positions=order.map(s=>x.carrier.indexOf(s));
  need(positions.every((v,i)=>v>=0&&(i===0||v>positions[i-1])),"native phases before formatter");
  need(x.carrier.lastIndexOf("run_python(")===positions[2],"no test after formatter");
  need(x.carrier.includes('ROOT / "formatted"')&&x.carrier.includes('ROOT / "diffs"')&&
       x.carrier.includes("difflib.unified_diff("),"full postimages and precise deltas retained");
  need(x.carrier.includes('"formatted_equal_tested"] = result["after_fmt"] == result["after_tests"]')&&
       x.carrier.includes('need(result["formatted_equal_tested"]'),"tested-byte equality required");
  const prior=JSON.parse(x.prior_input);
  equal(cfg.support,prior.support,"all five actual formatter supports unchanged");
  equal(cfg.fixed_tools,{...prior.fixed_tools,
    "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustfmt":
      prior.compiler_tools["/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustfmt"]},
    "previously observed tools only");
  need(cfg.payloads.every(r=>r.path.startsWith("experiments/")&&r.path.endsWith(".py")),
       "new Python source paths outside default formatter scope");
  const formatter=cfg.support.find(r=>r.path==="scripts/format.py").content;
  need(formatter.includes('(("sdk/python",), python_sdk_formatter_group)')&&
       formatter.includes('(("scripts", ".github"), python_scripts_formatter_group)'),
       "actual owning Python selector");
  need(x.carrier.includes("No changed files need formatting. Use --all for a full repository check.")&&
       x.carrier.includes('"owning_python_formatter_ran": False'),"truthful actual empty formatter selection");
  const b=x.backend.trim().split("\n").map(JSON.parse)[1],info=JSON.parse(x.python_info);
  equal(cfg.runtime_files,b.identity_files,"whole actual selected runtime file list");
  need(cfg.runtime_files.length===12&&new Set(cfg.runtime_files.map(r=>r.path)).size===12,
       "12 distinct previously observed runtime files");
  let runtimeBytes=0;
  for(const row of cfg.runtime_files) {
    need(row.path.startsWith("/")&&Number.isSafeInteger(row.bytes)&&row.bytes>0&&row.bytes<=512*1024*1024,
         "bounded known runtime file "+row.path);
    need(/^[0-9a-f]{64}$/.test(row.sha256),"runtime whole SHA "+row.path);runtimeBytes+=row.bytes;
  }
  equal(cfg.torch_python,{path:info.path,bytes:info.size,sha256:info.sha256,
    mode:info.metadata.mode,uid:info.metadata.uid,gid:info.metadata.gid},"whole actual private Python observation");
  equal(cfg.runtime_expected,{python:b.python,torch:b.torch,torch_git_version:b.torch_git_version,
    torch_config_sha256:b.torch_config_sha256,torch_threads:[1,1],torch_root:b.torch_root,
    default_dtype:b.queries.default_dtype,cpu_autocast:b.queries.autocast_cpu_enabled,
    inference_mode:false,grad_enabled:true},"all actual worker runtime gates");
  need(b.uniform_error_bridge_proved===false&&
       x.carrier.includes("No /proc mapping/inode attestation or uniform floating-point error proof is inferred."),
       "metadata/functional tests do not claim old MKL error bridge");
  const plannedLabels=Array.from({length:6},(_,i)=>"tool_version_"+i)
    .concat(["git_006","git_007","git_008","git_009","git_010","git_011","git_012","git_013",
      "python_old_positive","python_old_negative","python_after","git_017","git_018",
      "required_fmt","git_020","git_021"]);
  const files=["INPUT.json","CARRIER.py","WORKER.py","NEGATIVE_CONTROL_DELTA.json","RESULT.json",
    ...["old_positive","old_negative","after"].map(s=>"python_"+s+".RESULT.json"),
    ...plannedLabels.flatMap(s=>[s+".stdout",s+".stderr"]),
    ...[...cfg.baseline_sources,...cfg.support,...cfg.payloads].map(r=>"original/"+r.path),
    "original/synthetic_negative_control.py",
    ...cfg.expected_sources.control.map(r=>"control/"+r.path),
    ...[...cfg.baseline_sources,...cfg.support,...cfg.payloads].map(r=>"after/"+r.path),
    ...cfg.expected_sources.after.map(r=>"formatted/"+r.path),
    ...cfg.expected_sources.after.map(r=>"diffs/"+r.path+".diff"),
  ].sort();
  need(plannedLabels.length===22&&files.length===83&&new Set(files).size===83,
       "complete 22-command/83-manifest-file success plan");
  need(cfg.scope.foundation_encoder_calls===0&&cfg.scope.foundation_encoder_parameter_vjps===0&&
       cfg.scope.R3_runs===0&&cfg.scope.optimizer_calls===0&&
       cfg.scope.synthetic_negative_control&& !cfg.scope.historical_product_counterexample&&
       !cfg.scope.same_frozen_R3_study_modified, "limited independent qualification scope");
  need(x.carrier.includes('"terminal_exit_zero_and_complete_H_receipt_still_required": True'),
       "actual terminal not replaced by an in-process success field");
  return {
    schema:"hepta.public-state-credit.native-static-result.v1",checks,
    whole_input:pin(inputText),whole_request:pin(requestText),
    input_pins:Object.fromEntries(Object.keys(x).sort().map(k=>[k,pin(x[k])])),
    reused_carrier_helpers:helperPins,
    reused_worker_helper_count:4,reused_recorder_class:true,
    child_profile_delta:"AS 512MiB to already-observed Torch1GiB; CPU60/61 to45/46; H RSS ceiling remains512MiB.",
    semantic_schedule:{synthetic_control_positive_methods:2,synthetic_control_negative_methods:3,
      after_methods:5,total_method_invocations:10,unique_methods:5,
      negative_direct_assertions:2,negative_cache_subtests:1,total_tape_subtests:6},
    planned_command_labels:plannedLabels,planned_manifest_files:files,
    selected_runtime_file_bytes_per_whole_pass:runtimeBytes,
    selected_runtime_whole_hash_passes:2,
    source_qualification:"Original bridge/tests unchanged; control is explicit new-API mutation only.",
    format_scope:"Actual just fmt required after tests; default selection empty for the two experiments/ Python paths. No post-format tests.",
    native_executed:false,H_calls:false,python_executed:false,
    foundation_encoder_execution_proved:false,scientific_model_training_proved:false,
    old_MKL_uniform_error_bridge_proved:false,
  };
}