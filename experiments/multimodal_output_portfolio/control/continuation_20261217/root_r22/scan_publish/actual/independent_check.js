function auditScanActual(rawResult,rawManifest,rawInput,rawRequest,files,pinText){
 const R=JSON.parse(rawResult),M=JSON.parse(rawManifest),C=JSON.parse(rawInput),Q=JSON.parse(rawRequest),rows=[];
 const need=(ok,name)=>{rows.push({name,passed:!!ok});if(!ok)throw Error(name);};
 function stable(x){if(x===null||typeof x!=="object")return JSON.stringify(x);if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";}
 const same=(a,b)=>stable(a)===stable(b),bare=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob}),E=new Map(M.files.map(f=>[f.path,f]));
 const txt=p=>{need(E.has(p)&&typeof files[E.get(p).git_blob]==="string","fulltext "+p);return files[E.get(p).git_blob];};
 need(M.files.length===135&&E.size===135&&M.output_total_bytes===2753446&&M.files.reduce((n,f)=>n+f.bytes,0)===2753446,"all135wholeoriginals");
 for(const f of M.files)need(typeof files[f.git_blob]==="string"&&same(pinText(files[f.git_blob]),bare(f)),"rawidentity "+f.path);
 need(M.files.every(f=>f.bytes<=16777216)&&M.output_total_bytes<=96*1024**2&&M.files.length<=256,"manifestoutputbounds");
 need(txt("RESULT.json")===rawResult&&txt("INPUT.json")===rawInput&&same(R.input,pinText(rawInput)),"wholeactualresultinputbinding");
 need(Q.stdin===rawInput&&same(Q.args,["-I","-B","-c",txt("CARRIER.py"),R.input.sha256]),"exactsubmittedsourceandrawstdin");
 need(Q.host==="rog"&&Q.cpu_quota_percent===100&&Q.memory_max_bytes===536870912&&Q.nice===15&&Q.timeout_seconds===100,"fixedHresourceprofile");
 need(C.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r22-scan-publish-native-v1"&&same(C.limits,{work_seconds:80,publication_seconds:95,H_timeout_seconds:100,child_wall_seconds:30,child_cpu_soft:60,child_cpu_hard:61,memory_bytes:536870912,child_file_size:16777216,child_open_files:256,H_cpu_quota_percent:100,H_nice:15}),"samecompletecarrierresourceprofile");
 need(R.schema==="hepta.R22.SCAN_PUBLISH_01.native-result.v1"&&R.exit_code===0&&R.product_gate_complete&&!R.error,"actualnativegateexit0");
 need(R.old12_positive_subtests_confirmed&&R.old6_semantic_subtests_confirmed&&R.after18_subtests_confirmed&&R.formatted_equal_tested,"nativegateflags");
 need(M.product_gate_complete&&M.prepublication_only&&M.not_a_filesystem_quota_or_strong_sandbox_claim,"honestmanifestscope");
 need(R.wall_seconds_before_publication>0&&R.wall_seconds_before_publication<=80&&M.publication_wall_seconds>=R.wall_seconds_before_publication&&M.publication_wall_seconds<=95,"actualwholewallboundaries");
 need(R.new_model_calls===0&&R.package_installs===0&&R.upstream_refs_changed===false,"noextraexecution");
 need(same(R.tools_before,C.fixed_tools)&&same(R.tools_after,R.tools_before),"actualfixedtoolsunchanged");
 need(txt("WORKER.py")===C.worker.content&&same(pinText(txt("WORKER.py")),bare(C.worker)),"actualfixedworker");
 for(const f of C.baseline_sources.concat(C.support))need(txt("original/"+f.path)===f.content&&same(pinText(f.content),bare(f)),"originalsource "+f.path);
 for(const f of C.support)need(txt("after/"+f.path)===f.content,"formattersupport "+f.path);
 for(const arm of ["control","after"]){need(R.source_before[arm].length===8&&same(R.source_before[arm],C.expected_sources[arm]),"exacteightcodesources "+arm);for(const f of C.expected_sources[arm])need(same(bare(E.get(arm+"/"+f.path)),bare(f)),"admittedactualsource "+arm+"/"+f.path);}
 need(same(R.after_tests,R.source_before)&&same(R.after_fmt,R.after_tests),"all16codesourcebytesunchanged");
 const commands=new Map(R.commands.map(c=>[c.label,c]));
 need(R.commands.length===20&&commands.size===20,"all20actualcommands");
 for(const c of R.commands){need(c.issue===null&&!c.timed_out&&!c.output_limit_exceeded&&c.wall_seconds>=0&&c.wall_seconds<=c.timeout_seconds+3,"boundedrealcommand "+c.label);need(c.returncode===(c.label==="python_old_negative"?1:0),"realexit "+c.label);for(const channel of ["stdout","stderr"])need(same(c[channel],E.get(c.label+"."+channel))&&c[channel].bytes<=1048576,"fullcapture "+c.label+"."+channel);}

 const phaseSummary=[];
 for(const phase of ["old_positive","old_negative","after"]){
  const label="python_"+phase,P=R[label],arm=phase==="after"?"after":"control",ids=C.python_plans[phase].tests,events=P.events;
  const reportRaw=txt(label+".RESULT.json"),observationRaw=txt(label+".OBSERVATIONS.json"),phaseRaw=txt(label+".INPUT.json");
  need(same(JSON.parse(reportRaw),P)&&same(JSON.parse(txt(label+".stdout")).report,pinText(reportRaw)),"wholeworkerreportbinding "+phase);
  need(phaseRaw===C.test_inputs[phase].content&&same(pinText(phaseRaw),bare(C.test_inputs[phase]))&&same(P.test_manifest,pinText(phaseRaw)),"wholephasemanifest "+phase);
  need(same(JSON.parse(observationRaw),P.function_observations)&&same(P.observation_record,{path:label+".OBSERVATIONS.json",...pinText(observationRaw)}),"wholeobservations "+phase);
  need(P.phase===phase&&P.arm===arm&&P.input_sha256===R.input.sha256&&P.testsRun===ids.length&&same(P.collected_ids,C.python_all_ids)&&same(P.requested_ids,ids),"exactmethodcollection "+phase);
  need(same(commands.get(label).argv,["/usr/bin/python3","-I","-B",C.root+"/WORKER.py",phase,R.input.sha256])&&P.worker_exit_code===commands.get(label).returncode,"exactPythonentryandexit "+phase);
  need(P.skips===0&&P.expected_failures===0&&P.unexpected_successes===0,"zeroskipsandexpectedfailures "+phase);
  need(same(events.filter(x=>x.event==="start").map(x=>x.id),ids)&&same(events.filter(x=>x.event==="stop").map(x=>x.id),ids),"allmethodsenteredandstopped "+phase);
  const testSource=C.expected_sources[arm].find(x=>x.path===C.python_module);
  need(same(P.test_module_origin,{path:C.root+"/"+arm+"/"+C.python_module,...bare(testSource)}),"actualtestmodule "+phase);
  const sub=events.filter(x=>x.event==="subtest"),expectedSub=ids.flatMap(id=>C.writer_paths.map(path=>[id,{source:path}]));
  need(same(sub.map(x=>[x.id,x.parameters]),expectedSub)&&!events.some(x=>x.event==="failure"||x.event==="error"),"allorderedsubtestsandnosetupfailure "+phase);
  const O=P.function_observations;
  need(O.schema==="hepta.scan.publish-function-observations.v1"&&O.actual_source_count===6&&O.model_imports===0&&O.model_executions===0,"noactualmodelexecution "+phase);
  const wantedObs=ids.flatMap(id=>C.writer_paths.map(path=>[C.case_by_test[id],path]));
  need(same(O.observations.map(x=>[x.case,x.source]),wantedObs),"allcompleteorderedobservations "+phase);
  if(phase==="old_negative"){
   need(!P.wasSuccessful&&P.successes===0&&P.failures===6&&P.errors===0&&sub.length===6&&P.testsRun===1,"exactoldoneMethodSixFailures");
   for(const e of sub)need(!e.successful&&e.exception_type==="AssertionError"&&e.exception_message===C.failure_sentinel&&e.traceback.includes("test_reader_never_observes_unpublished_json"),"specificsemanticoldsubtest "+e.parameters.source);
   for(const o of O.observations)need(o.case==="concurrent"&&o.early_final_exists===true&&o.early_final_bytes===0&&o.early_final_sha256===pinText("").sha256&&o.actual_reader_waited_before_release===false&&o.actual_reader_error==="JSONDecodeError"&&o.threads_joined===true,"oldrealemptyfinalanddecodeerror "+o.source);
   need(txt(label+".stderr").includes("Ran 1 test")&&txt(label+".stderr").includes("FAILED (failures=6)"),"fulloldnegativeharness");
  }else{
   need(P.wasSuccessful&&P.successes===ids.length&&P.failures===0&&P.errors===0&&sub.length===(phase==="after"?18:12)&&sub.every(x=>x.successful)&&same(events.filter(x=>x.event==="success").map(x=>x.id),ids),"allpositivemethodsandsubtests "+phase);
   for(const o of O.observations)if(o.case==="concurrent")need(o.early_final_exists===false&&o.early_final_bytes===null&&o.early_final_sha256===null&&o.actual_reader_waited_before_release===true&&o.actual_reader_error===null&&o.threads_joined===true,"newwaitthencompletepublication "+o.source);else if(o.case==="existing_target")need(o.unchanged===true,"existingtargetpreserved "+phase+"/"+o.source);else need(o.case==="serial"&&o.bytes===96,"complete96Bserialroundtrip "+phase+"/"+o.source);
   need(txt(label+".stderr").includes("Ran "+ids.length+" tests")&&txt(label+".stderr").trim().endsWith("OK"),"completepositiveharness "+phase);
  }
  phaseSummary.push({phase,methods:P.testsRun,successful_methods:P.successes,failed_subtests:P.failures,subtests:sub.length,errors:P.errors,skips:P.skips});
 }

 const value={selected:{child_params_sha256:"synthetic-unit-fixture",name:"base"}},body=JSON.stringify(value,null,2)+"\n",original='{"selected":{"name":"original"}}\n',wantedFixturePaths=[];
 for(const phase of ["old_positive","old_negative","after"])for(const id of C.python_plans[phase].tests)for(let i=0;i<6;i++){
  const method=id.slice(id.lastIndexOf(".")+1),base="fixtures/"+phase+"/"+method+"_"+i+"/families/",final=base+"seq_grad_full.json";
  wantedFixturePaths.push(final);
  need(txt(final)===(method==="test_existing_target_is_never_replaced"?original:body),"wholeactualfixture "+final);
  if(phase==="after"&&method==="test_existing_target_is_never_replaced"){const temp=base+".seq_grad_full.json.publishing";wantedFixturePaths.push(temp);need(txt(temp)===body,"retaineddiagnostictemporary "+temp);}
 }
 need(wantedFixturePaths.length===42&&same([...wantedFixturePaths].sort(),M.files.filter(f=>f.path.startsWith("fixtures/")).map(f=>f.path).sort()),"all42actualfixturesretained");
 const changes=C.payloads.map(x=>x.path).sort();
 need(same(R.changed_before_tests,changes)&&R.formatted_sources.length===7,"exactsevenchangedpaths");
 for(const f of C.payloads){need(txt("after/"+f.path)===f.content&&txt("formatted/"+f.path)===f.content,"testedandformattedpayload "+f.path);need(same(R.formatted_sources.find(x=>x.path==="formatted/"+f.path),E.get("formatted/"+f.path)),"formattedpinrecord "+f.path);}
 const fmt=commands.get("required_fmt"),fi=R.commands.findIndex(c=>c.label==="required_fmt");
 need(fmt.returncode===0&&R.format_exit_code===0&&same(fmt.argv,["/home/qian-qi/.cargo/bin/just","fmt"])&&fmt.cwd===C.root+"/after/codex-rs","actualrequiredformatter");
 need(txt("required_fmt.stdout")==="No changed files need formatting. Use --all for a full repository check.\n","exactemptyformatterselectionmessage");
 need(R.commands.slice(fi+1).every(x=>x.label.startsWith("git_")),"noafterformatretest");
 for(const [a,b]of [["git_010","git_011"],["git_015","git_016"],["git_018","git_019"]])need(same([...new Set(txt(a+".stdout").split("\0").concat(txt(b+".stdout").split("\0")).filter(Boolean))].sort(),changes),"sameactualGitdiff "+a);
 need(txt("git_007.stdout").trim()===R.fixture_baseline_commit&&txt("git_008.stdout").trim()===R.fixture_baseline_tree&&txt("git_009.stdout")==="","actualprivatefixturebaseline");
 return {schema:"hepta.SCAN_PUBLISH_01.actual-independent-evidence-check.v1",status:"PASS_ACTUAL_FIXED_FUNCTION_QUALIFICATION",checks:rows.length,all_passed:rows.every(x=>x.passed),rows,
  raw_result:pinText(rawResult),raw_manifest:pinText(rawManifest),raw_input:pinText(rawInput),raw_request:pinText(rawRequest),
  full_originals:135,full_original_bytes:2753446,all_originals_text:true,all_original_full_hashes_verified:true,fixture_files:42,
  phases:phaseSummary,commands:20,no_timeouts_or_output_limit_exceedance:true,actual_formatter_exit:0,Python_formatter_selected:false,source_views_unchanged:16,formatted_postimages_unchanged:7,
  work_wall_seconds:R.wall_seconds_before_publication,publication_wall_seconds:M.publication_wall_seconds,parent_cpu_seconds:R.parent_cpu_seconds,reaped_children_cpu_seconds:R.reaped_children_cpu_seconds,
  source_payloads:C.payloads.map(f=>({path:f.path,...bare(f)})),
  scope:"One JSON final-name publication defect across six fixed sites. Actual original-function tests only, no full model/encoder/training and no historical failure attribution.",
  native_reruns_by_reviewer:0,H_calls_by_reviewer:0,ref_mutations_by_reviewer:0};
}
return auditScanActual;
