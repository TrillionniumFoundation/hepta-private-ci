function checkSCANPackage(raw,request,carrier,worker,sourceDelivery,reference,integrity) {
 const {pinText,utf8}=integrity; let checks=0;
 const need=(c,m)=>{checks++;if(!c)throw Error(m);};
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const exactPin=(row,text)=>{const p=pinText(text);need(row.bytes===p.bytes&&row.sha256===p.sha256&&row.git_blob===p.git_blob,"whole fixed bytes");};
 const strip=r=>({path:r.path,bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob});
 const c=JSON.parse(raw),root="/home/qian-qi/HeptaRuntimeTasks/ndu-r22-scan-publish-native-v1";
 need(c.schema==="hepta.R22.SCAN_PUBLISH_01.native-input.v1"&&c.root===root,"fixed schema/root");
 need(c.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&c.source_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","fixed snapshot");
 need(c.source_delivery.git_blob==="9a4eabb6ef3aee6bc99c1cd8f95b1d9abbbbd175","reviewed seven-path source delivery");
 need(utf8(raw).length<=1024*1024&&raw.endsWith("\n"),"whole bounded input");
 exactPin(c.carrier_source,carrier);exactPin(c.worker,worker);
 need(c.worker.content===worker,"worker literal bytes");
 need(request.host==="rog"&&request.executable==="/usr/bin/python3"&&request.cwd==="/","single fixed native target");
 need(eq(request.args,["-I","-B","-c",carrier,pinText(raw).sha256])&&request.stdin===raw,"exact carrier and raw stdin binding");
 need(request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===100,"H resource ceiling");
 need(eq(request.env,{PYTHONDONTWRITEBYTECODE:"1",PYTHONNOUSERSITE:"1"}),"fixed H environment");
 need(request.idempotency_key==="ndu-r22-scan-publish-native-v1-"+pinText(carrier).sha256.slice(0,12)+"-"+pinText(raw).sha256.slice(0,12),"stable unique key");
 need(eq(c.limits,{...reference.input.limits,work_seconds:80,publication_seconds:95,H_timeout_seconds:100}),"accepted resource profile, reduced total windows");
 need(eq(c.fixed_tools,reference.input.fixed_tools)&&eq(c.support,reference.input.support),"same complete tools and formatter support");
 need(c.baseline_sources.length===7&&c.payloads.length===7&&c.support.length===5,"minimal source counts");
 const all=[...c.baseline_sources,...c.support,...c.payloads];
 for(const r of all){
  need(typeof r.path==="string"&&!r.path.startsWith("/")&&!r.path.includes("\\")&&!r.path.split("/").includes(".."),"safe relative source path");
  exactPin(r,r.content);
 }
 need(new Set(c.baseline_sources.map(r=>r.path)).size===7&&new Set(c.payloads.map(r=>r.path)).size===7,"no duplicate actual file");
 const before=new Map(c.baseline_sources.map(r=>[r.path,r])),after=new Map(c.payloads.map(r=>[r.path,r]));
 need(eq(c.writer_paths,sourceDelivery.changes.map(r=>r.path)),"all six actual writers in reviewed order");
 for(const change of sourceDelivery.changes){
  const old=before.get(change.path),next=after.get(change.path);
  need(!!old&&!!next,"actual writer old/new retained");
  need(eq(strip(old),{path:change.path,...change.before}),"exact fixed original writer");
  need(next.git_blob===change.after.git_blob&&next.bytes===change.after.bytes&&next.sha256===change.after.sha256,"exact source-reviewed after image");
  need(next.new===false&&next.before_git_blob===old.git_blob&&eq(next.before,change.before),"no disguised replacement preimage");
 }
 const reader=before.get(sourceDelivery.unchanged_reader.path);
 need(!!reader&&eq(strip(reader),sourceDelivery.unchanged_reader)&&!after.has(reader.path),"actual reader unchanged");
 const test=after.get(sourceDelivery.test.path);
 need(!!test&&test.new===true&&test.before===null&&test.before_git_blob===null&&test.git_blob===sourceDelivery.test.git_blob,"one exact new test module");
 need(c.payloads.filter(r=>r.new).length===1&&c.python_module===test.path&&c.reader_path===reader.path,"only test addition");
 need(eq(c.expected_sources.control,[...c.baseline_sources.map(strip),strip(test)]),"all eight control source views");
 need(eq(c.expected_sources.after,[...c.baseline_sources.map(r=>strip(after.get(r.path)||r)),strip(test)]),"all eight candidate source views");
 const prefix="test_atomic_publication.AtomicPublicationTests.";
 const ids=["test_existing_target_is_never_replaced","test_reader_never_observes_unpublished_json","test_serial_roundtrip"].map(x=>prefix+x);
 need(eq(c.python_all_ids,ids),"complete three-method collection");
 need(eq(c.python_plans,{old_positive:{tests:[ids[0],ids[2]]},old_negative:{tests:[ids[1]]},after:{tests:ids}}),"exact old2/old1/after3 methods");
 need(eq(c.case_by_test,{[ids[0]]:"existing_target",[ids[1]]:"concurrent",[ids[2]]:"serial"}),"actual observation cases");
 for(const label of ["old_positive","old_negative","after"]){
  const arm=label==="after"?"after":"control",row=c.test_inputs[label],views=new Map(c.expected_sources[arm].map(r=>[r.path,r]));
  need(row.path==="python_"+label+".INPUT.json","phase file name");exactPin(row,row.content);
  const expected={schema:"hepta.scan.publish-test-input.v1",sources:c.writer_paths.map(path=>({...views.get(path),local_path:root+"/"+arm+"/"+path})),reader:{...views.get(reader.path),local_path:root+"/"+arm+"/"+reader.path}};
  need(eq(JSON.parse(row.content),expected),"six complete actual source pins and actual reader binding");
 }
 need(c.failure_sentinel===sourceDelivery.native_gate_plan.old_negative.sentinel,"required semantic old witness");
 const region=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i+1);need(i>=0&&j>i&&s.indexOf(a,i+1)<0,"unique source region");return s.slice(i,j);};
 need(region(carrier,"def child_limits():","def git(")===region(reference.carrier,"def child_limits():","def git("),"unchanged owned-child bounded capture and child limits");
 need(region(worker,"class RecordingResult","run = unittest.TextTestRunner")===region(reference.worker,"class RecordingResult","run = unittest.TextTestRunner"),"unchanged real unittest event recorder");
 need(carrier.includes('signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL')&&carrier.includes('WORK_SECONDS, PUBLICATION_SECONDS = 80, 95'),"ownership and whole work deadlines");
 need(carrier.includes('for directory in ("original", "control", "after", "formatted", "fixtures")'),"all original actual behavior artifacts included");
 need(carrier.includes('report["failures"] == 6 and report["errors"] == 0')&&carrier.includes('event["exception_message"] == cfg["failure_sentinel"]'),"old failures require exact semantic cause");
 need(carrier.includes('row["actual_reader_error"] == "JSONDecodeError"')&&carrier.includes('row["early_final_bytes"] == 0'),"old actual observation required");
 need(carrier.includes('row["early_final_exists"] is False')&&carrier.includes('row["actual_reader_waited_before_release"] is True'),"new publication observation required");
 need(carrier.includes('run_python("old_positive")')&&carrier.includes('run_python("old_negative")')&&carrier.includes('run_python("after")'),"all three actual phases");
 need(carrier.includes('need(out.splitlines() == [b"No changed files need formatting. Use --all for a full repository check."]'),"no misleading research Python formatting claim");
 need(carrier.indexOf('run_python("after")')<carrier.indexOf('capture("required_fmt"')&&!carrier.slice(carrier.indexOf('capture("required_fmt"')).includes('run_python('),"no post-format retest");
 need(carrier.includes('result["after_fmt"] == result["after_tests"]')&&carrier.includes('changed_paths() == result["changed_before_tests"]'),"all tested byte and path equality");
 need(!carrier.includes("compile_rust")&&!carrier.includes("rustc")&&!worker.includes("import numpy")&&!worker.includes("import torch"),"no Rust/model/dependency execution added");
 need(worker.includes('for name in sys.modules for root in ("torch", "numpy", "transformers")'),"actual worker rejects imported model/numerical packages");
 need(test.content.includes('exec(compile(selected, "<pinned actual writer definitions>", "exec"), namespace)')&&test.content.includes('prefix = loops[0].body[:4]')&&test.content.includes('namespace["json_bytes"] = blocked_encoder'),"transparent exact AST execution and scheduling barrier");
 need(c.scope.new_model_calls===0&&c.scope.complete_training_entrypoints===0&&c.scope.old_positive_source_subtests===12&&c.scope.old_negative_source_subtests===6&&c.scope.after_source_subtests===18,"finite scope and honest subtest denominators");
 return{schema:"hepta.R22.SCAN_PUBLISH_01.native-package-static-check.v1",checks,input:pinText(raw),carrier:pinText(carrier),worker:pinText(worker),request:pinText(JSON.stringify(request,null,2)+"\n"),fixed_sources:7,payloads:7,source_views_per_arm:8,old_positive_methods:2,old_positive_subtests:12,old_negative_methods:1,old_negative_subtests:6,after_methods:3,after_subtests:18,python_or_native_execution:false,source_byte_equality_checks_only:true};
}