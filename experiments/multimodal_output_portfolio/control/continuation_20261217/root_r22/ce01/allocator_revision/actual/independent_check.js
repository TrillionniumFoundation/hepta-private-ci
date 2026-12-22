function auditActualCE(rawResult,rawManifest,rawInput,rawRequest,rawLaunch,files,pinText) {
 const R=JSON.parse(rawResult),M=JSON.parse(rawManifest),cfg=JSON.parse(rawInput),Q=JSON.parse(rawRequest),L=JSON.parse(rawLaunch),checks=[];
 const need=(ok,name)=>{checks.push({name,passed:!!ok});if(!ok)throw Error(name);};
 function stable(x){if(x===null||typeof x!=="object")return JSON.stringify(x);if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";}
 const same=(a,b)=>stable(a)===stable(b),bare=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
 const entries=new Map(M.files.map(f=>[f.path,f]));
 const text=p=>{need(entries.has(p)&&typeof files[entries.get(p).git_blob]==="string","whole text present "+p);return files[entries.get(p).git_blob];};
 need(M.files.length===179&&entries.size===179,"all179uniqueoriginalpaths");
 need(M.output_total_bytes===29027849&&M.files.reduce((n,f)=>n+f.bytes,0)===M.output_total_bytes,"manifestcompletebytecount");
 need(M.files.every(f=>Number.isInteger(f.bytes)&&f.bytes>=0&&f.bytes<=16777216),"manifestperfilehardbound");
 need(M.output_total_bytes<=96*1024**2&&M.files.length<=256,"manifesttotaloutputbounds");
 const binaryRows=M.files.filter(f=>f.path.startsWith("bin/")),textRows=M.files.filter(f=>!f.path.startsWith("bin/"));
 need(binaryRows.length===4&&textRows.length===175&&textRows.reduce((n,f)=>n+f.bytes,0)===1367065,"exactfourbinaries175textsplit");
 for(const f of textRows)need(typeof files[f.git_blob]==="string"&&same(pinText(files[f.git_blob]),bare(f)),"fullrawidentity "+f.path);
 need(text("RESULT.json")===rawResult&&text("INPUT.json")===rawInput,"rawresultinputidentity");
 need(same(R.input,pinText(rawInput)),"actualinputbinding");
 need(Q.stdin===rawInput&&Q.args.length===5&&same(Q.args.slice(0,3),["-I","-B","-c"])&&Q.args[3]===text("CARRIER.py")&&Q.args[4]===R.input.sha256,"exactsubmittedrawstdinandsource");
 need(Q.cpu_quota_percent===100&&Q.memory_max_bytes===536870912&&Q.nice===15&&Q.timeout_seconds===210,"unchangedHrequestbounds");
 need(L.job.id==="1a29c70079d-d253-84f5"&&L.job.host===Q.host&&L.job.executable===Q.executable&&same(L.job.args,Q.args)&&L.job.idempotency_key===Q.idempotency_key&&L.launch.ok&&!L.reused,"uniqueoriginallaunchidentity");
 need(same(cfg.limits,{work_seconds:180,publication_seconds:200,H_timeout_seconds:210,child_wall_seconds:30,child_cpu_soft:60,child_cpu_hard:61,memory_bytes:536870912,child_file_size:16777216,child_open_files:256,H_cpu_quota_percent:100,H_nice:15}),"samecompletecarrierlimits");
 need(R.schema==="hepta.R21.CE01.native-result.v1"&&R.exit_code===0&&R.product_gate_complete&&!R.error,"nativeproductgateexit0");
 need(R.old4_confirmed&&R.old6_semantic_confirmed&&R.after10_confirmed&&R.formatted_equal_tested,"reportedgatespresent");
 need(M.product_gate_complete&&M.prepublication_only&&M.not_a_filesystem_quota_or_strong_sandbox_claim,"honestmanifestscope");
 need(R.wall_seconds_before_publication>0&&R.wall_seconds_before_publication<=180&&M.publication_wall_seconds>=R.wall_seconds_before_publication&&M.publication_wall_seconds<=200,"workandpublicationwalllimits");
 need(R.parent_cpu_seconds>=0&&R.reaped_children_cpu_seconds>=0&&R.new_model_calls===0&&R.package_installs===0&&R.upstream_refs_changed===false,"reportednoaddedwork");
 need(same(R.tools_before,cfg.fixed_tools)&&same(R.tools_after,R.tools_before)&&same(R.compile_tools_after,R.compile_tools_before),"fixedtoolsbeforeafter");
 need(cfg.baseline_sources.length===19&&cfg.support.length===5&&cfg.payloads.length===8&&cfg.payloads.filter(x=>x.new).length===4,"fullclosure19plus5plus8");
 for(const f of cfg.baseline_sources.concat(cfg.support))need(text("original/"+f.path)===f.content&&same(pinText(f.content),bare(f)),"originalbound "+f.path);
 for(const arm of ["control","after"]){need(same(R.source_before[arm],cfg.expected_sources[arm])&&R.source_before[arm].length===23,"exact23codesource "+arm);for(const f of cfg.expected_sources[arm])need(same(bare(entries.get(arm+"/"+f.path)),bare(f)),"admittedarm "+arm+"/"+f.path);}
 need(same(R.after_tests,R.source_before)&&same(R.after_fmt,R.after_tests),"all46sourcesunchangedthroughtestsandfmt");
 for(const f of cfg.support)need(text("after/"+f.path)===f.content,"formatterclosureunchanged "+f.path);
 const originalTarget=cfg.baseline_sources.find(x=>x.path===cfg.control_test_hook.path);
 need(cfg.control_test_hook.content===originalTarget.content+cfg.test_hook_suffix&&text("control/"+originalTarget.path)===cfg.control_test_hook.content,"controlprivatefunctionbodyunchangedonlytesthook");
 const shifts=[...rawInput.matchAll(/"shifts"\s*:\s*\[([^\]]+)\]/g)];
 need(shifts.length===1,"oneexactrawshiftlist");
 const wanted=[1073741824n,18014398509481984n,36028797018963968n,-36028797018963968n];
 need(shifts[0][1].split(",").map(x=>x.trim()).every((x,i)=>/^-?\d+$/.test(x)&&BigInt(x)===wanted[i])&&shifts[0][1].split(",").length===4,"losslessintegerinputshifts");
 const commands=new Map(R.commands.map(c=>[c.label,c]));
 need(R.commands.length===41&&commands.size===41,"all41uniquecommands");
 const expectedNonzero={rust_control_02:101,rust_control_03:101,rust_control_04:101,python_old_negative:1};
 for(const c of R.commands){need(!c.timed_out&&!c.output_limit_exceeded&&c.issue===null&&c.wall_seconds>=0&&c.wall_seconds<=c.timeout_seconds+3,"actualboundedcommand "+c.label);need(c.returncode===(expectedNonzero[c.label]||0),"actualexit "+c.label);for(const channel of ["stdout","stderr"])need(same(c[channel],entries.get(c.label+"."+channel))&&c[channel].bytes<=1048576,"completespool "+c.label+"."+channel);}
 const fixtures=JSON.parse(cfg.allocator_fixtures.content),parser=R.allocator_parser_fixture_qualification;
 need(same(JSON.parse(text("ALLOCATOR_PARSER_FIXTURES.RESULT.json")),parser),"separateactualparserreport");
 need(parser.cases===35&&parser.positive_passes===4&&parser.negative_ValueError_rejections===31&&parser.CE_methods_counted===0&&parser.compiler_fit_proven===false&&parser.all_passed&&parser.rows.length===35,"35nativeparserfixturesnotCEmethods");
 for(let i=0;i<35;i++){const f=fixtures.cases[i],r=parser.rows[i];need(r.name===f.name&&r.expected_pass===f.expected_pass&&r.input_kind===f.input_kind&&r.passed,"parserfixtureidentity "+f.name);if(f.expected_pass){const expected={schema:"CE01.jemalloc-confirmation.v1",complete_startup_blocks:f.expected_blocks,source_records:f.expected_blocks*5,option_records:f.expected_options,required_effective_options:{abort_conf:"true",confirm_conf:"true",narenas:"1",retain:"false"},every_environment_source_exact:true,every_later_source_explicitly_empty:true,raw_stderr_bytes:pinText(f.raw_text).bytes,compiler_success_or_memory_fit_inferred:false};need(same(r.summary,expected),"parserfullpositivedict "+f.name);}else need(r.rejected_with==="ValueError"&&typeof r.message==="string"&&r.message.length>0,"parseronlyValueError "+f.name);}
 const confirmationLabels=["tool_version_4","compile_control_data","compile_control_direct","compile_after_data","compile_after_direct"];
 need(same(R.compiler_allocator_confirmations.map(x=>x.label),confirmationLabels),"fiveactualconfigurations");
 for(const label of confirmationLabels){const c=R.compiler_allocator_confirmations.find(x=>x.label===label);need(text(label+".stderr")===fixtures.cases[0].raw_text&&c.complete_startup_blocks===1&&c.source_records===5&&c.option_records===4&&c.raw_stderr_bytes===682&&c.every_environment_source_exact&&c.every_later_source_explicitly_empty&&!c.compiler_success_or_memory_fit_inferred&&same(c.required_effective_options,parser.rows[0].summary.required_effective_options)&&same(c.stderr,entries.get(label+".stderr"))&&commands.get(label).returncode===0,"wholeconfigplusactualsuccess "+label);}
 need(text("tool_version_4.stdout").startsWith("rustc 1.96.0 "),"actualrequiredRustversion");

 for(const arm of ["control","after"])for(const suite of cfg.rust_suites){
  const label="compile_"+arm+"_"+suite.name,c=commands.get(label),list=commands.get("list_"+arm+"_"+suite.name),bin=R.rust_binaries.find(x=>x.arm===arm&&x.suite===suite.name);
  const base="/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc";
  const args=[base,"--edition=2021","--test","-C","debuginfo=0","-C","opt-level=0","-C","codegen-units=1","-C","linker=/usr/bin/cc","-C","link-arg=-Wl,--threads=1",cfg.root+"/"+arm+"/"+suite.source,"-o",cfg.root+"/bin/"+arm+"-"+suite.name];
  need(same(c.argv,args)&&c.returncode===0&&c.cwd===cfg.root+"/"+arm,"fullrealRustcrate "+label);
  need(list.returncode===0&&same(list.argv,[cfg.root+"/bin/"+arm+"-"+suite.name,"--list","--format","terse"]),"realRustcollectioncommand "+label);
  const ids=text("list_"+arm+"_"+suite.name+".stdout").trim().split("\n").map(x=>{need(x.endsWith(": test"),"Rustlistgrammar "+x);return x.slice(0,-6);});
  need(same([...ids].sort(),[...suite.tests].sort())&&same(ids,bin.collected_ids)&&new Set(ids).size===ids.length,"fullRustinventory "+label);
  need(same(bare(bin),bare(entries.get(bin.path)))&&bin.bytes<=16777216,"samebinarypinsbeforeafter "+label);
 }
 const rustOrder=[...cfg.rust_tests.filter(x=>!x.negative),...cfg.rust_tests.filter(x=>x.negative)];
 need(R.rust_tests.length===10,"exacttenRustexecutionsincludingoldcontrols");
 for(const [arm,specs]of [["control",rustOrder],["after",cfg.rust_tests]])for(let i=0;i<specs.length;i++){
  const s=specs[i],label="rust_"+arm+"_"+String(i).padStart(2,"0"),c=commands.get(label),r=R.rust_tests.find(x=>x.label===label),negative=arm==="control"&&s.negative;
  const out=text(label+".stdout"),err=text(label+".stderr"),matches=[...out.matchAll(/^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;/gm)];
  need(matches.length===1,"singleactualRustsummary "+label);const summary=matches[0].slice(1),wantedSummary=[negative?"FAILED":"ok",negative?"0":"1",negative?"1":"0","0","0",String(cfg.rust_suites.find(x=>x.name===s.suite).tests.length-1)];
  need(same(summary,wantedSummary)&&same(r.summary,wantedSummary)&&out.split("\n").includes("test "+s.id+" ... "+(negative?"FAILED":"ok")),"exactRustselectedtestandnoskip "+label);
  need(r.arm===arm&&r.id===s.id&&r.suite===s.suite&&r.negative===negative&&r.actual_exit_code===c.returncode&&r.sentinel_confirmed===negative,"Rustreportbinding "+label);
  need(same(c.argv,[cfg.root+"/bin/"+arm+"-"+s.suite,"--exact",s.id,"--nocapture","--test-threads=1","--color","never"]),"exactRusttestentry "+label);
  if(negative)need(err.includes(s.sentinel)&&err.includes("panicked at")&&err.includes(s.id),"requiredRustsemanticwitness "+label);else need(err==="","positiveRuststderr "+label);
 }

 for(const phase of ["old_positive","old_negative","after"]){
  const label="python_"+phase,report=R[label],raw=text(label+".RESULT.json"),actual=JSON.parse(raw),plan=cfg.python_plans[phase],arm=phase==="after"?"after":"control",events=report.events;
  need(same(actual,report)&&same(JSON.parse(text(label+".stdout")).report,pinText(raw)),"wholePythonreportstdoutbinding "+phase);
  need(report.phase===phase&&report.arm===arm&&report.input_sha256===R.input.sha256&&report.testsRun===plan.tests.length&&same(report.requested_ids,plan.tests)&&same(report.collected_ids,cfg.python_all_ids),"Pythoncollectionandinput "+phase);
  need(report.worker_exit_code===commands.get(label).returncode&&same(commands.get(label).argv,["/usr/bin/python3","-I","-B",cfg.root+"/WORKER.py",phase,R.input.sha256]),"actualPythonentryexit "+phase);
  need(report.skips===0&&report.expected_failures===0&&report.unexpected_successes===0,"Pythonzeroskips "+phase);
  need(same(events.filter(e=>e.event==="start").map(e=>e.id),plan.tests)&&same(events.filter(e=>e.event==="stop").map(e=>e.id),plan.tests),"everyPythonmethodenteredandstopped "+phase);
  need(report.numpy_version==="2.3.5"&&report.numpy_module==="/usr/lib/python3/dist-packages/numpy/__init__.py"&&report.python_version.startsWith("3.14.4 "),"actualPythonNumPyidentity "+phase);
  for(const [name,path]of Object.entries(cfg.python_modules)){const o=report.module_origins[name];need(o.path===cfg.root+"/"+arm+"/"+path&&same(bare(o),bare(entries.get(arm+"/"+path))),"actualadjacentmodule "+phase+"/"+name);}
  const sub=events.filter(e=>e.event==="subtest"),fail=events.filter(e=>e.event==="failure");
  if(phase==="old_negative"){
   need(!report.wasSuccessful&&report.worker_exit_code===1&&report.successes===0&&report.failures===2&&report.errors===4&&events.filter(e=>e.event==="error").length===0,"onlyspecifiedoldPythonfailures");
   need(same(fail.map(e=>e.id),plan.tests.slice(0,2))&&fail.every((e,i)=>e.exception_type==="AssertionError"&&e.exception_message.includes(cfg.python_failure_sentinels[i])),"twoAuditsemanticassertions");
   need(sub.length===4&&sub.every((e,i)=>e.id===plan.tests[2]&&!e.successful&&e.exception_type==="ValueError"&&e.exception_message==="saved CE mismatch"&&e.traceback.includes("feedback_parent.py")&&e.traceback.includes("_saved_metrics")&&e.parameters.shift===Number(wanted[i])),"fouractualsavedmetricsemanticerrors");
   need(text(label+".stderr").includes("Ran 3 tests")&&text(label+".stderr").includes("FAILED (failures=2, errors=4)"),"oldPythonfullharnessstderr");
  }else{
   need(report.wasSuccessful&&report.worker_exit_code===0&&report.successes===plan.tests.length&&report.failures===0&&report.errors===0&&same(events.filter(e=>e.event==="success").map(e=>e.id),plan.tests),"allrealPythonpositives "+phase);
   need(sub.length===(phase==="after"?4:0)&&sub.every((e,i)=>e.successful&&e.parameters.shift===Number(wanted[i])),"exactsuccessfulsavedmetricsubtests "+phase);
   need(text(label+".stderr").includes("Ran "+plan.tests.length+" tests")&&text(label+".stderr").trim().endsWith("OK"),"Pythonpositivefullstderr "+phase);
  }
  // Report shifts are FLOAT64 JSON tokens. INPUT shifts are separately checked losslessly as integers.
  const tokens=[...raw.matchAll(/"shift"\s*:\s*([^,\s}\]]+)/g)].map(x=>x[1]);
  need(tokens.length===(phase==="old_positive"?0:4)&&tokens.every((x,i)=>/[.eE]/.test(x)&&Number(x)===Number(wanted[i])),"rawPythonfloatshiftsemantics "+phase);
 }

 const wantedChanges=cfg.payloads.map(x=>x.path).sort();
 need(same(R.changed_before_tests,wantedChanges)&&R.formatted_sources.length===8,"exacheighttestedchanges");
 for(const f of cfg.payloads){need(text("after/"+f.path)===f.content&&text("formatted/"+f.path)===f.content,"payloadtestedformattedbyteidentity "+f.path);const rec=R.formatted_sources.find(x=>x.path==="formatted/"+f.path);need(rec&&same(rec,entries.get(rec.path)),"formattedreportbinding "+f.path);}
 const fmt=commands.get("required_fmt"),fi=R.commands.findIndex(c=>c.label==="required_fmt");
 need(fmt.returncode===0&&R.format_exit_code===0&&same(fmt.argv,["/home/qian-qi/.cargo/bin/just","fmt"])&&fmt.cwd===cfg.root+"/after/codex-rs","actualrequiredjustfmt");
 need(R.commands.slice(fi+1).every(c=>c.label.startsWith("git_"))&&!R.commands.slice(fi+1).some(c=>/rust_|python_|compile_/.test(c.label)),"nohiddenretestafterformat");
 for(const [modified,newfiles]of [["git_013","git_014"],["git_036","git_037"],["git_039","git_040"]]){
  const parts=[...text(modified+".stdout").split("\0"),...text(newfiles+".stdout").split("\0")].filter(Boolean);
  need(same([...new Set(parts)].sort(),wantedChanges),"actualGitdiffsameeight "+modified);
 }
 need(text("git_010.stdout").trim()===R.fixture_baseline_commit&&text("git_011.stdout").trim()===R.fixture_baseline_tree&&text("git_012.stdout")==="","actualprivatefixturebaseline");
 const oldPositive=R.rust_tests.filter(x=>x.arm==="control"&&!x.negative).length+R.python_old_positive.testsRun;
 const oldNegative=R.rust_tests.filter(x=>x.arm==="control"&&x.negative).length+R.python_old_negative.testsRun;
 const after=R.rust_tests.filter(x=>x.arm==="after").length+R.python_after.testsRun;
 need(oldPositive===4&&oldNegative===6&&after===10,"old4old6after10methodcounts");
 need(cfg.payloads.filter(x=>x.path.endsWith(".rs")).length===4,"fourchangedRustformatterpaths");
 return {schema:"CE01.v4.actual-independent-evidence-check.v1",status:"PASS_FIXED_SOURCE_NATIVE_QUALIFICATION",checks:checks.length,all_passed:checks.every(x=>x.passed),rows:checks,
  raw_result:pinText(rawResult),raw_manifest:pinText(rawManifest),raw_input:pinText(rawInput),raw_request:pinText(rawRequest),raw_launch:pinText(rawLaunch),
  full_text_read_count:175,full_text_bytes:1367065,manifest_original_count:179,manifest_original_bytes:29027849,
  binary_limit:"Four executable binary payloads were not downloaded by this child; their pre-test and post-test full-file pins, original manifest entries, actual compile/list and selected-test logs agree. Their originals remain at the ROOT-controlled native evidence location.",
  command_count:41,allocator_parser_cases:35,compiler_configuration_admissions:5,real_compiles:4,old_positive_methods:oldPositive,old_negative_methods:oldNegative,after_positive_methods:after,feedback_negative_suberrors:4,zero_skips:true,
  tested_and_formatted_payloads:cfg.payloads.map(x=>({path:x.path,...bare(x)})),
  work_wall_seconds:R.wall_seconds_before_publication,publication_wall_seconds:M.publication_wall_seconds,
  parent_cpu_seconds:R.parent_cpu_seconds,reaped_children_cpu_seconds:R.reaped_children_cpu_seconds,
  safe_number_boundary:"All evidence identities hash original raw text. INPUT shift integer lexemes are verified with BigInt before Number semantics. Actual worker shift fields are Python float64 JSON tokens and are compared as float64 values. The unsafe numeric launch fingerprint is never used to reserialize or hash evidence.",
  native_reruns_by_reviewer:0,H_calls_by_reviewer:0,ref_changes_by_reviewer:0};
}
return auditActualCE;
