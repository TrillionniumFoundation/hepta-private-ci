function verifyB6704(input,result,manifest,rawByBlob,I,tree){
 const checks=[];function check(name,ok,details){checks.push({name,passed:!!ok,...(details===undefined?{}:{details})});}
 function canon(x){if(Array.isArray(x))return x.map(canon);if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])]));return x;}
 const eq=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b));
 const pins=x=>Object.fromEntries(["bytes","sha256","git_blob"].map(k=>[k,x[k]]));
 const sorted=x=>x.slice().sort((a,b)=>a.path.localeCompare(b.path));
 const m=new Map(manifest.files.map(x=>[x.path,x]));
 const raw=p=>rawByBlob[m.get(p).git_blob];
 check("42 distinct relative safe paths",manifest.files.length===42&&m.size===42&&manifest.files.every(x=>!x.path.startsWith("/")&&!x.path.split("/").includes("..")));
 check("374546 bytes complete",manifest.output_total_bytes===374546&&manifest.files.reduce((a,x)=>a+x.bytes,0)===374546);
 check("22 distinct originals",new Set(manifest.files.map(x=>x.git_blob)).size===22);
 for(const row of manifest.files)check("whole original "+row.path,typeof rawByBlob[row.git_blob]==="string"&&eq(I.pinText(rawByBlob[row.git_blob]),pins(row)));
 check("exact result source",eq(JSON.parse(raw("RESULT.json")),result));
 check("exact input source",eq(JSON.parse(raw("INPUT.json")),input)&&eq(result.input,pins(m.get("INPUT.json"))));
 check("fixed worker source",m.get("WORKER.py").git_blob==="8746267fac4275e622859e622881ef08f1468965");
 check("result schema",result.schema==="hepta.B67.check-bounds-only.native-result.v1");
 check("manifest schema",manifest.schema==="hepta.B67.check-bounds-only.native-manifest.v1");
 check("complete allowed flags",result.exit_code===0&&result.product_gate_complete===true&&manifest.product_gate_complete===true&&result.old_positive_confirmed===true&&result.old3_semantic_confirmed===true&&result.after11_confirmed===true);
 check("precise exclusions",result.strong_sandbox_qualified===false&&manifest.strong_sandbox_qualified===false&&result.unqualified_06_05_products_loaded===false&&result.no_bubblewrap_requested===true&&result.new_training===0);
 check("work/publication bounds",result.wall_seconds_before_publication>=0&&result.wall_seconds_before_publication<180&&manifest.publication_wall_seconds>=result.wall_seconds_before_publication&&manifest.publication_wall_seconds<200,{work:result.wall_seconds_before_publication,publication:manifest.publication_wall_seconds});
 check("exact frozen limits",eq(input.limits,{work_seconds:180,publication_seconds:200,H_timeout_seconds:210,child_wall_seconds:30,child_cpu_soft:60,child_cpu_hard:61,memory_bytes:536870912,child_file_size:16777216,child_open_files:256,H_cpu_quota_percent:100,H_nice:15}));
 check("fixed R19 source context",eq(result.source_context,input.source_context)&&result.source_context.R19_commit==="f6d5c02486119978e146d2bfaa59567c45fba503");
 check("26 baseline plus 4 support",input.baseline_sources.length===26&&input.support.length===4);
 const baseRows=input.baseline_sources.concat(input.support);
 check("independent fixture tree reconstruction",tree(baseRows)===result.fixture_baseline_tree&&result.fixture_baseline_tree==="b564ef417f1e039c63e81d343c3180d2bc471c89",{tree:tree(baseRows)});
 check("actual Git commit and tree stdout",raw("git_003.stdout").trim()===result.fixture_baseline_commit&&raw("git_004.stdout").trim()===result.fixture_baseline_tree);
 const originals=Object.fromEntries(baseRows.map(x=>[x.path,pins(x)]));
 check("30 originals unchanged",eq(result.original_before,originals)&&eq(result.original_after,originals));
 check("four tools exact unchanged",eq(result.tools_before,input.tools)&&eq(result.tools_after,input.tools)&&Object.keys(result.tools_before).length===4);
 for(const arm of ["control","after"]){
   for(const stage of ["source_before","after_tests","after_fmt"])check(stage+" "+arm+" complete 27-source identity",result[stage][arm].length===27&&eq(sorted(result[stage][arm]),sorted(input.expected_sources[arm])));
 }
 const expectedSyntax=["control","after"].flatMap(a=>input.expected_sources[a].filter(x=>x.path.endsWith(".py")).map(x=>a+"/"+x.path)).sort();
 check("52 exact compile inputs",result.syntax_compiled.length===52&&eq(result.syntax_compiled.slice().sort(),expectedSyntax));
 check("four changed paths exact",eq(result.changed_before_tests,input.payloads.map(x=>x.path).sort())&&input.payloads.length===4);
 for(const p of input.payloads){
   check("payload whole bytes "+p.path,eq(I.pinText(p.content),pins(p)));
   check("formatted output identical to tested "+p.path,eq(pins(m.get("formatted/"+p.path)),pins(p)));
 }
 check("formatted sources table same four",result.formatted_sources.length===4&&eq(sorted(result.formatted_sources),sorted(input.payloads.map(x=>({path:"formatted/"+x.path,...pins(x)})))));
 check("16 finite commands",result.commands.length===16&&new Set(result.commands.map(x=>x.label)).size===16);
 const expectedManifest=["INPUT.json","RESULT.json","WORKER.py",...["old_positive","old_negative","after"].map(a=>a+".RESULT.json"),...input.payloads.map(x=>"formatted/"+x.path),...result.commands.flatMap(x=>[x.label+".stdout",x.label+".stderr"])].sort();
 check("all commands and reports published without extra files",eq([...m.keys()].sort(),expectedManifest));
 for(const c of result.commands){
   check("actual bounded command "+c.label,c.issue===null&&c.timed_out===false&&c.output_limit_exceeded===false&&Number.isInteger(c.returncode)&&c.wall_seconds>=0&&c.wall_seconds<c.timeout_seconds&&c.timeout_seconds<=30);
   check("complete command stdout stderr "+c.label,eq(c.stdout,m.get(c.label+".stdout"))&&eq(c.stderr,m.get(c.label+".stderr"))&&c.stdout.bytes<=1024*1024&&c.stderr.bytes<=1024*1024);
   if(c.label.startsWith("git_"))check("Git rc0 controlled "+c.label,c.returncode===0&&c.argv[0]==="/usr/bin/git"&&c.argv.includes("core.hooksPath=/dev/null")&&c.argv.includes("commit.gpgsign=false"));
 }
 const counts={old_positive:2,old_negative:3,after:11};
 const failuresByLabel={old_positive:0,old_negative:3,after:0};
 for(const label of ["old_positive","old_negative","after"]){
   const r=JSON.parse(raw(label+".RESULT.json")),c=result.commands.find(x=>x.label===label),arm=label==="after"?"after":"control";
   check(label+" separate raw report equals embedded",eq(r,result[label]));
   check(label+" exact identity and native runtime",r.schema==="hepta.B67.check-bounds-only.worker-result.v1"&&r.label===label&&r.arm===arm&&r.input_sha256===result.input.sha256&&r.python_version==="3.14.4 (main, Aug 20 2026, 10:41:58) [GCC 15.2.0]");
   check(label+" complete selected and collected",eq(r.selected_test_ids,input.plans[label].tests)&&eq(r.collected_test_ids,input.all_ids[arm])&&r.collected_test_ids.length===11);
   check(label+" run and result counts",r.testsRun===counts[label]&&r.failures===failuresByLabel[label]&&r.successes===counts[label]-failuresByLabel[label]&&r.errors===0&&r.skips===0&&r.expected_failures===0&&r.unexpected_successes===0);
   check(label+" native exit",r.worker_exit_code===input.plans[label].exit_code&&c.returncode===r.worker_exit_code&&r.wasSuccessful===(label!=="old_negative"));
   check(label+" actual child arguments",eq(c.argv,["/usr/bin/python3","-I","-B",input.root+"/WORKER.py",input.root,label,result.input.sha256])&&c.cwd===input.root+"/"+arm+"/tools/hepta-engineering-control");
   check(label+" bounded real counters",eq(r.actual_input_counter_observations,input.counter_observations[label]));
   check(label+" no strong sandbox or child entry",r.no_strong_sandbox_claim===true&&r.unexpected_process_start_attempts.length===0&&r.unexpected_sandbox_admission_attempts.length===0);
   const stdout=JSON.parse(raw(label+".stdout"));
   check(label+" actual stdout report identity",stdout.label===label&&stdout.testsRun===counts[label]&&stdout.wasSuccessful===r.wasSuccessful&&eq(stdout.report,pins(m.get(label+".RESULT.json"))));
   for(const type of ["start","stop"])check(label+" exact "+type+" order",eq(r.events.filter(x=>x.event===type).map(x=>x.id),input.plans[label].tests));
   const outcomes=r.events.filter(x=>["success","failure","error","skip","expected_failure","unexpected_success"].includes(x.event));
   check(label+" exact one outcome per method",eq(outcomes.map(x=>x.id),input.plans[label].tests)&&outcomes.every(x=>x.event===(label==="old_negative"?"failure":"success")));
   check(label+" all subtests pass",r.events.filter(x=>x.event==="subtest").every(x=>x.successful===true));
   check(label+" stderr complete method count",raw(label+".stderr").includes("Ran "+counts[label]+" tests")&&raw(label+".stderr").trim().endsWith(label==="old_negative"?"FAILED (failures=3)":"OK"));
 }
 const neg=result.old_negative.events.filter(x=>x.event==="failure");
 for(const e of neg)check("exact old semantic witness "+e.id,e.exception_type==="AssertionError"&&e.exception_message===input.negative_witnesses[e.id]&&e.traceback.includes("AssertionError: "+e.exception_message)&&e.traceback.includes("/control/tools/hepta-engineering-control/"));
 check("old counts concrete 66/66/258",eq(result.old_negative.actual_input_counter_observations.map(x=>x.reads),[66,66,258]));
 check("after concrete 65/65/257/65/0/0/257/257",eq(result.after.actual_input_counter_observations.map(x=>x.reads),[65,65,257,65,0,0,257,257]));
 check("18 successful after subtests",result.after.events.filter(x=>x.event==="subtest").length===18);
 const fmt=result.commands.find(x=>x.label==="required_fmt"),fi=result.commands.indexOf(fmt);
 check("actual required fmt identity and rc0",eq(fmt.argv,["/home/qian-qi/.cargo/bin/just","fmt"])&&fmt.cwd===input.root+"/after/codex-rs"&&fmt.returncode===0&&result.format_exit_code===0&&result.required_fmt_confirmed===true);
 check("tests precede formatter with no reruns",["old_positive","old_negative","after"].every(x=>result.commands.findIndex(c=>c.label===x)<fi)&&result.commands.slice(fi+1).every(c=>c.label.startsWith("git_")));
 check("honest default fmt coverage",raw("required_fmt.stdout")==="No changed files need formatting. Use --all for a full repository check.\n"&&result.format_scope==="actual default changed-file just fmt; tools paths outside current formatter groups"&&result.formatted_equal_tested===true);
 check("raw logs agree unchanged 3 products 1 new test",["git_006.stdout","git_011.stdout","git_014.stdout"].every(x=>eq(raw(x).split("\0").filter(Boolean).sort(),input.payloads.filter(x=>!x.new).map(x=>x.path).sort()))&&["git_007.stdout","git_012.stdout","git_015.stdout"].every(x=>eq(raw(x).split("\0").filter(Boolean),input.payloads.filter(x=>x.new).map(x=>x.path))));
 return {schema:"hepta.B67.check-bounds-only.actual-peer-checks.v1",mode:"independent complete-original review; no native execution by reviewer",passed:checks.every(x=>x.passed),checks:checks.length,failures:checks.filter(x=>!x.passed),rows:checks,counts:{original_paths:manifest.files.length,original_bytes:manifest.output_total_bytes,unique_blobs:22,old_positive_methods:2,old_semantic_failures:3,after_methods:11,after_skips:0,actual_commands:16,syntax_compiled_sources:52},native_job_reported_by_root:"1a29c2e3f37-d253-7eea"};
}
