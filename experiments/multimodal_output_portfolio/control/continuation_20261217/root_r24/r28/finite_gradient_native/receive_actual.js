function finiteJointNativeReceiver(I) {
"use strict";
const FROZEN_INPUT="21d978330609508417bc52b1c2c5fbbb76034b0f";
const FROZEN_REQUEST="bb841e87c09ec84cdd972dc8cee426d42456d76a";
const MAX_FILE=2097152, MAX_TOTAL=33554432, MAX_COUNT=256;
let checks=0;
function need(v,m){checks++;if(!v)throw Error("finite joint native receipt: "+m);}
function plain(x){return x!==null&&typeof x==="object"&&!Array.isArray(x);}
function finite(x,depth=0){
 need(depth<=128,"bounded JSON nesting");
 if(typeof x==="number")need(Number.isFinite(x),"finite JSON number");
 else if(Array.isArray(x))for(const y of x)finite(y,depth+1);
 else if(plain(x))for(const [k,y] of Object.entries(x))finite(y,depth+1);
 else need(x===null||typeof x==="string"||typeof x==="boolean","JSON primitive");
}
function parse(s,cap=MAX_FILE){
 need(typeof s==="string"&&I.utf8(s).length<=cap,"complete bounded JSON text");
 const x=JSON.parse(s);finite(x);return x;
}
function normal(x){
 if(Array.isArray(x))return x.map(normal);
 if(plain(x))return Object.fromEntries(Object.keys(x).sort().map(k=>[k,normal(x[k])]));
 return x;
}
function eq(a,b){return JSON.stringify(normal(a))===JSON.stringify(normal(b));}
function recordPin(r){need(plain(r)&&Number.isSafeInteger(r.bytes)&&r.bytes>=0&&/^[0-9a-f]{64}$/.test(r.sha256)&&/^[0-9a-f]{40}$/.test(r.git_blob),"well formed whole-file pin");return {bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob};}
function pinBytes(b){const p=I.utf8("blob "+b.length+"\0"),o=new Uint8Array(p.length+b.length);o.set(p);o.set(b,p.length);return{bytes:b.length,sha256:I.sha256(b),git_blob:I.sha1(o)};}
function pinEqual(a,b){return eq(recordPin(a),recordPin(b));}
function safePath(p){need(typeof p==="string"&&p.length>0&&p.length<=1024&&/^[A-Za-z0-9_.\/-]+$/.test(p)&&!p.startsWith("/")&&p.split("/").every(s=>s!==""&&s!=="."&&s!==".."&&s!==".git"),"ordinary relative manifest path");return p;}
function base64(s){
 need(typeof s==="string"&&s.length<=Math.ceil(MAX_FILE/3)*4&&s.length%4===0&&/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s),"complete canonical base64 syntax");
 const abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",n=s.length/4*3-(s.endsWith("==")?2:s.endsWith("=")?1:0),out=new Uint8Array(n);
 let k=0;for(let i=0;i<s.length;i+=4){const a=abc.indexOf(s[i]),b=abc.indexOf(s[i+1]),c=s[i+2]==="="?0:abc.indexOf(s[i+2]),d=s[i+3]==="="?0:abc.indexOf(s[i+3]);if(k<n)out[k++]=(a<<2)|(b>>4);if(k<n)out[k++]=((b&15)<<4)|(c>>2);if(k<n)out[k++]=((c&3)<<6)|d;if(s[i+2]==="=")need((b&15)===0,"base64 zero tail bits");else if(s[i+3]==="=")need((c&3)===0,"base64 zero tail bits");}
 need(out.length<=MAX_FILE,"decoded complete-file bound");return out;
}
function utf8Text(b){
 let out="";for(let i=0;i<b.length;){const a=b[i++];let v,n,min;if(a<128){v=a;n=0;min=0;}else if(a>=194&&a<=223){v=a&31;n=1;min=128;}else if(a>=224&&a<=239){v=a&15;n=2;min=2048;}else if(a>=240&&a<=244){v=a&7;n=3;min=65536;}else throw Error("finite joint native receipt: invalid UTF8 lead");
 need(i+n<=b.length,"complete UTF8 sequence");while(n--){const c=b[i++];need((c&192)===128,"UTF8 continuation");v=(v<<6)|(c&63);}need(v>=min&&v<=1114111&&!(v>=55296&&v<=57343),"canonical scalar UTF8");out+=String.fromCodePoint(v);}
 return out;
}
function decode(row){
 need(plain(row)&&typeof row.content==="string","complete file representation");
 let b;if(row.encoding==="utf-8")b=I.utf8(row.content);else{need(row.encoding==="base64","declared utf8 or base64");b=base64(row.content);}
 need(b.length<=MAX_FILE,"file cap");return b;
}
function frozen(t){
 need(I.pinText(t.input).git_blob===FROZEN_INPUT&&I.pinText(t.request).git_blob===FROZEN_REQUEST,"unique frozen INPUT and REQUEST");
 const cfg=parse(t.input,1048576),req=parse(t.request,1048576);
 need(req.stdin===t.input&&req.args.length===5&&eq(req.args.slice(0,3),["-I","-B","-c"])&&I.pinText(req.args[3]).git_blob===cfg.carrier_source.git_blob&&req.args[4]===I.pinText(t.input).sha256,"complete frozen executable/stdin binding");
 need(cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-finite-joint-gradient-native-v1"&&req.host==="rog"&&req.executable==="/usr/bin/python3"&&req.cwd==="/"&&req.timeout_seconds===210&&req.memory_max_bytes===536870912&&req.cpu_quota_percent===100&&req.nice===15,"frozen actual native resource request");
 return{cfg,req};
}
function knownCopies(t,cfg,req){
 const known=Object.create(null),set=(path,text)=>{safePath(path);need(!(path in known),"unique known-copy path");known[path]=text;};
 set("INPUT.json",t.input);set("CARRIER.py",req.args[3]);set("WORKER.py",cfg.worker.content);set("NEGATIVE_CONTROL_DELTA.json",cfg.negative_control_delta.content);
 for(const r of [...cfg.baseline_sources,...cfg.support,...cfg.payloads])set("original/"+r.path,r.content);
 set("original/synthetic_negative_control.py",cfg.negative_control.content);
 for(const r of cfg.baseline_sources){set("control/"+r.path,r.content);set("after/"+r.path,r.content);}
 for(const r of cfg.support)set("after/"+r.path,r.content);
 set("control/"+cfg.payloads[0].path,cfg.negative_control.content);set("control/"+cfg.payloads[1].path,cfg.payloads[1].content);
 for(const r of cfg.payloads)set("after/"+r.path,r.content);
 for(const r of [...cfg.baseline_sources,...cfg.payloads]){set("formatted/"+r.path,r.content);set("diffs/"+r.path+".diff","");}
 return known;
}
function inventory(text){
 const mf=parse(text);need(mf.schema==="hepta.finite-joint-gradient.native-manifest.v1"&&Array.isArray(mf.files)&&mf.files.length>0&&mf.files.length<=MAX_COUNT,"bounded manifest");
 let total=0;const rows=Object.create(null),paths=[];
 for(const r of mf.files){safePath(r.path);need(!(r.path in rows)&&r.bytes<=MAX_FILE,"unique bounded manifest file");recordPin(r);rows[r.path]=r;paths.push(r.path);total+=r.bytes;}
 need(eq(paths,paths.slice().sort())&&total===mf.output_total_bytes&&total<=MAX_TOTAL,"sorted complete manifest and exact total");return{mf,rows,paths};
}
function plan(t){
 checks=0;const{cfg,req}=frozen(t),known=knownCopies(t,cfg,req),{mf,rows,paths}=inventory(t.manifest);
 const copies=[],actual=[];
 for(const path of paths){const row=rows[path];if(path in known&&pinEqual(I.pinText(known[path]),row))copies.push({path,...recordPin(row),provenance:"known_input_reconstruction"});else actual.push({path,...recordPin(row),provenance:"actual_H_whole_file"});}
 return{schema:"hepta.finite-joint-gradient-reception-plan.v1",checks,input:I.pinText(t.input),request:I.pinText(t.request),manifest:I.pinText(t.manifest),root:cfg.root,known_copies:copies,actual_required:actual,files:paths.length,total_bytes:mf.output_total_bytes,native_execution_accepted:false};
}
function expectedCommands(cfg,inputSha){
 const root=cfg.root,out=[],add=(label,argv,cwd,timeout,rc=0)=>out.push({label,argv,cwd,timeout_seconds:timeout,returncode:rc});
 for(const path of [...Object.keys(cfg.fixed_tools),cfg.torch_python.path])add("tool_version_"+out.length,[path,"--version"],root,10);
 const ga=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false","-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false","-c","gc.auto=0","-c","user.name=Hepta Native Fixture","-c","user.email=native-fixture@example.invalid","-C",root+"/after"];
 const git=(...a)=>add("git_"+String(out.length).padStart(3,"0"),[...ga,...a],root,15);
 git("init","--quiet","--template=","--initial-branch=fixture");git("add","--all");git("commit","--quiet","-m","unchanged actual model codec preference allocation and formatting support");
 git("rev-parse","HEAD");git("rev-parse","HEAD^{tree}");git("status","--porcelain=v1","--untracked-files=all");
 const changed=()=>{git("diff","--name-only","--no-renames","-z","HEAD","--");git("ls-files","--others","--exclude-standard","-z");};
 changed();
 for(const label of ["old_positive","old_negative","after"])add("python_"+label,[cfg.torch_python.path,"-I","-B",root+"/WORKER.py",label,inputSha],root+"/"+(label==="after"?"after":"control"),45,label==="old_negative"?1:0);
 changed();add("required_fmt",["/home/qian-qi/.cargo/bin/just","fmt"],root+"/after/codex-rs",30);changed();return out;
}

function verify(t){
 checks=0;const{cfg,req}=frozen(t),inputPin=I.pinText(t.input),root=cfg.root;
 const launch=parse(t.launch),status=parse(t.status),output=parse(t.output),res=parse(t.result),{mf,rows,paths}=inventory(t.manifest);
 need(launch.audit_recorded===true&&launch.reused===false&&launch.local_record_pending===false&&launch.launch.ok===true&&launch.job.launch_state==="launched"&&launch.job.launch_error===null,"original non-reused audited launch");
 const job=launch.job;need(typeof job.id==="string"&&job.id.length>0&&job.host===req.host&&job.executable===req.executable&&job.cwd===req.cwd&&job.idempotency_key===req.idempotency_key&&eq(job.args,req.args),"actual original job/code/key identity");
 need(status.job_id===job.id&&output.job_id===job.id&&status.audit_recorded===true&&output.audit_recorded===true,"one complete original H job");
 need(status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&status.cancelled===false&&status.automatic_retry===false&&status.output_complete===true&&status.output_durable===true&&status.terminal_publication_confirmed===true&&status.terminal_publication_protocol===1,"actual terminal success, no timeout/retry, durable complete publication");
 function stream(name){
  const s=output[name];need(plain(s)&&typeof s.text==="string"&&typeof s.bytes_hex==="string"&&s.offset===0&&s.eof===true&&s.size===s.next_offset&&s.size<=1048576,"whole original H stream "+name);
  const b=I.utf8(s.text),hex=Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
  need(hex===s.bytes_hex&&b.length===s.size&&status.log_bytes[name].seen===s.size&&status.log_bytes[name].stored===s.size&&status.log_synced[name]===true&&status.log_truncated[name]===false&&status.log_errors[name]===null,"H stream full hex/text/count binding "+name);return s.text;
 }
 const stdout=stream("stdout"),stderr=stream("stderr");need(stderr===""&&stdout.trim().split("\n").length===1,"one complete carrier line and empty outer stderr");
 const summary=parse(stdout);need(summary.root===root&&summary.exit_code===0&&summary.execution_gate_complete===true&&summary.result.path==="RESULT.json"&&summary.manifest.path==="MANIFEST.json"&&pinEqual(summary.result,I.pinText(t.result))&&pinEqual(summary.manifest,I.pinText(t.manifest)),"whole actual result and manifest outer binding");
 need(res.schema==="hepta.finite-joint-gradient.native-result.v1"&&pinEqual(res.input,inputPin)&&res.source_delivery===cfg.source_delivery&&res.execution_gate_complete===true&&res.exit_code===0&&res.ROOT_acceptance_pending===true&&!Object.hasOwn(res,"error"),"successful raw result bound to frozen family");
 need(mf.execution_gate_complete===true&&mf.prepublication_only===true&&mf.terminal_exit_zero_and_complete_H_receipt_still_required===true&&mf.not_a_filesystem_quota_or_strong_sandbox_claim===true&&Number.isFinite(mf.publication_wall_seconds)&&mf.publication_wall_seconds>=0&&mf.publication_wall_seconds<=200,"actual bounded manifest publication");
 need(res.wall_seconds_before_publication>=0&&res.wall_seconds_before_publication<=180&&res.parent_actual_affinity.length===1&&Number.isSafeInteger(res.parent_actual_affinity[0])&&res.parent_actual_nice>=15&&res.parent_cpu_seconds>=0&&res.reaped_children_cpu_seconds>=0,"parent actual work/affinity/nice observations");
 const known=knownCopies(t,cfg,req),received=Object.create(null),provenance=Object.create(null);
 need(plain(t.files),"complete reception file map");
 const desired=paths.filter(p=>p!=="RESULT.json").sort();
 need(eq(Object.keys(t.files).sort(),desired),"every manifest original supplied exactly once; RESULT supplied separately");
 need(Object.hasOwn(rows,"RESULT.json")&&pinEqual(rows["RESULT.json"],I.pinText(t.result)),"complete RESULT included in native manifest");
 received["RESULT.json"]=I.utf8(t.result);provenance["RESULT.json"]="actual_H_whole_file";
 for(const path of desired){
  const f=t.files[path],b=decode(f);need(pinEqual(pinBytes(b),rows[path]),"whole original identity "+path);
  need(f.provenance==="actual_H_whole_file"||f.provenance==="known_input_reconstruction","explicit reception provenance "+path);
  if(f.provenance==="known_input_reconstruction")need(Object.hasOwn(known,path)&&pinEqual(I.pinText(known[path]),rows[path])&&utf8Text(b)===known[path],"reconstruction only from exact pre-existing input "+path);
  received[path]=b;provenance[path]=f.provenance;
 }
 const text=(path)=>{need(Object.hasOwn(received,path),"required complete file "+path);return utf8Text(received[path]);};
 const actual=(path)=>need(provenance[path]==="actual_H_whole_file","actual generated evidence cannot be substituted "+path);
 for(const [path,s]of Object.entries(known))need(text(path)===s,"complete original/control/tested/formatted source "+path);

 const cmds=expectedCommands(cfg,inputPin.sha256);need(Array.isArray(res.commands)&&res.commands.length===cmds.length&&cmds.length===22,"all22 actual command records");
 const expectedSet=new Set([...Object.keys(known),"RESULT.json"]);
 for(let j=0;j<cmds.length;j++){
  const c=res.commands[j],e=cmds[j];need(eq(Object.fromEntries(Object.keys(e).map(k=>[k,c[k]])),e),"exact actual command "+j);
  need(c.issue===null&&c.timed_out===false&&c.output_limit_exceeded===false&&Number.isFinite(c.wall_seconds)&&c.wall_seconds>=0&&c.wall_seconds<=e.timeout_seconds+4,"actual command exited within original capture boundary "+e.label);
  for(const name of ["stdout","stderr"]){const path=e.label+"."+name;expectedSet.add(path);actual(path);need(c[name].path===path&&c[name].bytes<=1048576&&pinEqual(c[name],rows[path]),"whole bounded command log "+path);}
 }
 const phases=["old_positive","old_negative","after"],mediaNames=["a","b"].flatMap(tag=>["txt","png","wav","avi"].map(ext=>"catalogue_"+tag+"."+ext));
 for(const label of phases){expectedSet.add("python_"+label+".RESULT.json");for(const name of mediaNames)expectedSet.add("fixture_"+label+"/"+name);}
 need(eq([...expectedSet].sort(),paths),"exact complete successful evidence inventory, including all24 media files");
 for(const label of ["git_009","git_010"]){const s=text(label+".stdout");need(/^[0-9a-f]{40}\n$/.test(s),"actual private Git object output");need(s.trim()===res[label==="git_009"?"fixture_baseline_commit":"fixture_baseline_tree"],"private baseline object binding");}
 need(text("git_011.stdout")==="","actual baseline clean");
 const changed=cfg.payloads.map(r=>r.path).sort(),changedBytes=changed.map(p=>p+"\0").join("");
 for(const [a,b] of [["git_012","git_013"],["git_017","git_018"],["git_020","git_021"]])need(text(a+".stdout")===""&&text(b+".stdout")===changedBytes,"same exactly two untracked new source paths");
 need(eq(res.changed_before_tests,changed)&&eq(res.source_before,cfg.expected_sources)&&eq(res.after_tests,cfg.expected_sources)&&eq(res.after_fmt,cfg.expected_sources),"whole original and candidate sources unchanged across tests/fmt");
 need(res.format_exit_code===0&&res.formatted_equal_tested===true&&text("required_fmt.stdout").includes("No changed files need formatting. Use --all for a full repository check."),"actual just fmt no selected paths");
 need(eq(res.format_scope,{actual_just_fmt_exit_zero:true,selected_paths:[],excluded_changed_paths:changed,owning_python_formatter_ran:false,post_format_tests:0,basis:"The frozen default selector excludes experiments/ Python. It still ran once."}),"exact formatter exclusions and no retest claim");
 const formatted=cfg.expected_sources.after.map(r=>({path:"formatted/"+r.path,...recordPin(r)})),diffs=cfg.expected_sources.after.map(r=>({path:"diffs/"+r.path+".diff",...I.pinText("")}));
 need(eq(res.formatted_sources,formatted)&&eq(res.format_differences,diffs),"all whole postimages and empty diffs");
 need(eq(res.tools_before,cfg.fixed_tools)&&eq(res.tools_after,cfg.fixed_tools)&&eq(res.torch_python_before,res.torch_python_after)&&eq(res.runtime_files_before,res.runtime_files_after),"selected tool/runtime on-disk identities unchanged");
 const py=res.torch_python_before;for(const k of ["path","bytes","sha256","mode","uid","gid"]){if(k==="path")need(py.requested===cfg.torch_python.path&&py.resolved===cfg.torch_python.path,"same regular Torch interpreter");else need(py[k]===cfg.torch_python[k],"Torch interpreter observed identity "+k);}
 need(res.runtime_files_before.length===cfg.runtime_files.length&&cfg.runtime_files.length===12,"twelve selected complete runtime files");
 for(let j=0;j<cfg.runtime_files.length;j++){const a=res.runtime_files_before[j],b=cfg.runtime_files[j];need(a.path===b.path&&a.bytes===b.bytes&&a.sha256===b.sha256,"whole selected runtime identity "+j);recordPin(a);}
 for(const k of ["foundation_encoder_forward_calls","foundation_encoder_parameter_vjps","R3_diagnostic_calls","optimizer_calls","package_installs"])need(res[k]===0,"no expanded scientific/provider claim "+k);
 need(res.upstream_refs_changed===false&&res.historical_product_counterexample===false&&res.synthetic_control2_positive===true&&res.synthetic_control3_semantic_negative===true&&res.after5_confirmed===true,"exact synthetic2/3/5 functional result scope");

 const mediaByName=Object.create(null),phaseSummaries=[];
 for(const label of phases){
  const prefix="python_"+label,reportPath=prefix+".RESULT.json";actual(reportPath);
  const rawReport=text(reportPath),r=parse(rawReport),ids=cfg.python_plans[label].tests,negative=label==="old_negative",arm=label==="after"?"after":"control";
  need(eq(r,res[prefix])&&r.schema==="hepta.finite-joint-gradient.python-worker.v1"&&r.phase===label&&r.arm===arm&&r.input_sha256===inputPin.sha256,"complete standalone and nested worker report "+label);
  need(eq(r.runtime,cfg.runtime_expected)&&eq(r.collected_ids,cfg.python_all_ids)&&eq(r.requested_ids,ids)&&r.testsRun===ids.length&&r.worker_exit_code===(negative?1:0),"actual runtime/collection/phase exit "+label);
  need(r.affinity.length===1&&Number.isSafeInteger(r.affinity[0])&&r.nice>=15&&r.wall_seconds>=0&&r.wall_seconds<=40&&r.cpu_seconds>=0&&Number.isFinite(r.peak_process_rss_bytes)&&r.peak_process_rss_bytes>0,"actual bounded worker observations "+label);
  const ceilings={AS:[1073741824,1073741824],CPU:[45,46],FSIZE:[16777216,16777216],NOFILE:[256,256],CORE:[0,0]};
  for(const [k,cap]of Object.entries(ceilings)){const a=r.actual_limits[k];need(Array.isArray(a)&&a.length===2&&a.every((v,i)=>Number.isSafeInteger(v)&&v>=0&&v<=cap[i])&&a[0]<=a[1],"actual inherited child limit "+label+"/"+k);}
  for(const k of ["foundation_encoder_forward_calls","foundation_encoder_parameter_vjps","R3_diagnostic_calls","optimizer_calls","dependency_installations","function_monkeypatches"])need(r[k]===0,"no undeclared work "+label+"/"+k);
  need(r.historical_model_or_quality_study===false&&r.full_gradient_words_native_hashed_not_copied===true,"limited functional/native-hash scope "+label);
  const es=cfg.expected_sources[arm],byPath=Object.fromEntries(es.map(x=>[x.path,x]));
  need(eq(r.compiled_sources,es)&&eq(Object.keys(r.module_origins).sort(),Object.keys(cfg.python_modules).sort()),"all seven actual selected-Python compiled/imported modules "+label);
  for(const [name,path]of Object.entries(cfg.python_modules))need(eq(r.module_origins[name],{path:root+"/"+arm+"/"+path,...recordPin(byPath[path])}),"full actual import identity "+label+"/"+name);
  const workerOut=text(prefix+".stdout");need(workerOut.trim().split("\n").length===1,"one complete worker publication line");
  need(eq(parse(workerOut),{phase:label,report:I.pinText(rawReport),testsRun:ids.length,wasSuccessful:!negative}),"actual worker stdout binds whole report "+label);
  const e=r.events;need(Array.isArray(e)&&eq(e.filter(x=>x.event==="start").map(x=>x.id),ids)&&eq(e.filter(x=>x.event==="stop").map(x=>x.id),ids),"all exact methods started/stopped "+label);
  need(r.errors===0&&r.skips===0&&r.expected_failures===0&&r.unexpected_successes===0&&e.every(x=>["start","stop","success","failure"].includes(x.event))&&e.length===3*ids.length,"zero skipped or extra/error methods "+label);
  const failures=e.filter(x=>x.event==="failure"),success=e.filter(x=>x.event==="success"),log=text(prefix+".stderr");
  for(const id of ids)need(log.includes(id.split(".").pop()),"full actual test stderr names each selected method");
  if(negative){
   need(r.wasSuccessful===false&&r.successes===0&&r.failures===3&&success.length===0&&eq(failures.map(x=>x.id),ids),"all three synthetic controls failed semantically");
   for(const x of failures)need(x.exception_type==="AssertionError"&&x.exception_message==="TOTAL_PROBABILITY_GRAPH_DETACHED"&&x.traceback.includes('test.fail("TOTAL_PROBABILITY_GRAPH_DETACHED")')&&x.traceback.includes("test_finite_joint_gradient.py"),"actual helper traceback witness");
   need(log.includes("FAILED (failures=3)")&&log.includes("TOTAL_PROBABILITY_GRAPH_DETACHED"),"negative full stderr completion");
  }else{
   need(r.wasSuccessful===true&&r.failures===0&&r.successes===ids.length&&failures.length===0&&eq(success.map(x=>x.id),ids),"all exact positive/after methods passed");
   need(/(?:^|\n)OK\s*$/.test(log),"positive full stderr completion");
  }
  const obs=r.observations;need(Array.isArray(obs)&&obs.length===(label==="after"?9:negative?2:4),"complete phase observations "+label);
  const [first,second]=obs;
  need(first.kind==="public_catalogue_frozen_before_reference_targets"&&first.target_or_model_arguments_to_constructor===0&&first.TRAIN_or_EVAL_cohort===false&&first.historical_checkpoint===false&&second.kind==="identity_reference_targets_created_after_catalogue","public support before identity-reference targets");
  need(eq(first.files.map(x=>x.path),mediaNames),"all eight complete actual-codec payload names");
  let mediaBytes=0;for(const row of first.files){const path="fixture_"+label+"/"+row.path;actual(path);need(pinEqual(row,rows[path])&&row.bytes<=32768,"whole emitted media binding "+path);mediaBytes+=row.bytes;
   if(Object.hasOwn(mediaByName,row.path))need(pinEqual(mediaByName[row.path],row),"all three independently emitted fixture sets are identical");else mediaByName[row.path]=recordPin(row);
  }
  need(first.support_bytes===4*mediaBytes&&first.support_bytes<=1048576,"entire repeated joint-support byte bound");
  const ss=[first.files.slice(0,4).map(x=>x.sha256),first.files.slice(4).map(x=>x.sha256)];need(eq(first.support_pins,[ss,ss,ss,ss]),"all fixed allocation/outcome complete byte identities");
  need(eq(second.quality,cfg.fixture_quality)&&eq(second.actual_payoff_Q32,cfg.fixture_payoff_Q32),"independent exact codec qualities and registered integer payoffs");
  need(eq(r.full_graph_call_tallies,cfg.functional_call_tallies[label]),"actual complete graph invocation tallies "+label);
  if(!negative){
   const direct=obs[2];need(direct.kind==="actual_original_head_and_operator"&&direct.all4_heads_zero_and_plus1_checked===true&&eq(direct.exact_expected,["-40","291"])&&eq(direct.missing_dp,["-104","291"])&&Math.abs(direct.actual_dy_dp+40/291)<=2e-14,"actual original innovation semantics and exact local dy+dp");
   need(obs[3].kind==="public_support_and_exact_cube","actual public-support and value-cube method");
  }
  phaseSummaries.push({phase:label,report:I.pinText(rawReport),tests:ids.length,successes:r.successes,semantic_failures:r.failures,skips:r.skips,wall_seconds:r.wall_seconds,cpu_seconds:r.cpu_seconds,peak_process_rss_bytes:r.peak_process_rss_bytes,full_graph_calls:r.full_graph_call_tallies});
 }

 const after=res.python_after,graphs=after.observations.slice(4,8),graphSummaries=[];
 need(eq(after.observations.slice(4).map(r=>r.kind),["complete_actual_finite_graph","complete_actual_finite_graph","complete_actual_finite_graph","complete_actual_finite_graph","actual_shared_policy_finite_differences"]),"exact four actual graphs and FD observation");
 for(let j=0;j<4;j++){
  const r=graphs[j],[budget,arm]=cfg.full_graph_cases[j];
  need(r.remaining===budget&&r.arm===arm&&r.decisions===(budget===1?1:9)&&r.joint_edges===(budget===1?9:81)&&r.terminal_paths===(budget===1?9:73)&&eq(r.external_weight,[1,8])&&Number.isFinite(r.objective)&&r.objective>=0&&r.objective<=1,"exact finite graph/one external root weight "+j);
  need(r.parameter_bytes_unchanged===true&&r.foundation_encoder_calls===0&&r.embedding_is_only_an_input_leaf===true&&r.full_gradient_words_native_hashed===true&&r.full_gradient_words_copied===false,"actual shared gradient and input-leaf-only scope");
  need(eq(r.parameter_comparisons.map(p=>({name:p.name,shape:p.shape})),cfg.selected_parameters.map(p=>({name:p.name,shape:p.shape}))),"all17 whole parameter/input tensor comparisons");
  for(let k=0;k<r.parameter_comparisons.length;k++){
   const a=r.parameter_comparisons[k],want=cfg.selected_parameters[k];
   need(a.max_absolute_error>=0&&a.max_actual_magnitude>=0&&a.fixed_allowance===2e-7+2e-5*a.max_actual_magnitude&&a.max_absolute_error<=a.fixed_allowance,"original full-gradient numerical tolerance");
   for(const name of ["automatic_full_words","manual_full_words"])need(recordPin(a[name]).bytes===want.bytes,"whole native gradient identity and exact byte width");
  }
  need(eq(Object.keys(r.group_magnitudes).sort(),cfg.nonzero_gradient_groups.slice().sort())&&Object.values(r.group_magnitudes).every(x=>Number.isFinite(x)&&x>0),"all nine actual model/input groups receive credit");
  need(recordPin(r.model_fixture.checkpoint).bytes===3308492&&recordPin(r.model_fixture.embedding).bytes===12288&&r.model_fixture.requires_grad.length===17&&r.model_fixture.requires_grad.every(x=>x===true),"declared actual sparse model/input snapshot, not historical checkpoint");
  const lay=r.model_fixture.layout;let offset=0;
  const el=cfg.selected_parameters.slice(0,16).map(p=>{const q={name:p.name,shape:p.shape,offset,bytes:p.bytes};offset+=p.bytes;return q;});
  need(lay.parameters===827123&&lay.static_output_feedback===false&&lay.sha256===r.model_fixture.checkpoint.sha256&&eq(lay.layout,el),"whole original parameter layout");
  graphSummaries.push({remaining:budget,arm,objective:r.objective,external_root_weight:[1,8],decisions:r.decisions,edges:r.joint_edges,terminal_paths:r.terminal_paths,group_magnitudes:r.group_magnitudes,parameter_comparisons:r.parameter_comparisons,model_fixture:r.model_fixture});
 }
 const fd=after.observations[8],fdKeys=["mean","implicit_cubic_q8over9"].flatMap(arm=>[1/256,1/1024].map(epsilon=>[arm,epsilon]));
 need(fd.same_parameter_used_at_both_levels===true&&fd.parameter_bytes_restored===true&&fd.uniform_F32_error_bound_claimed===false&&eq(fd.records.map(r=>[r.arm,r.epsilon]),fdKeys),"fixed actual FD schedule and full restoration");
 for(const r of fd.records)need(Math.abs(r.analytic)>1e-4&&r.fixed_tolerance===2e-5&&r.absolute_error===Math.abs(r.centered_difference-r.analytic)&&r.absolute_error<=2e-5,"complete native centered-difference check");
 const files=paths.map(path=>({path,...recordPin(rows[path]),provenance:provenance[path]})),actualFiles=files.filter(r=>r.provenance==="actual_H_whole_file"),copies=files.filter(r=>r.provenance==="known_input_reconstruction");
 const inputPins=Object.fromEntries(["input","request","launch","status","output","result","manifest"].map(k=>[k,I.pinText(t[k])]));
 return{schema:"hepta.finite-joint-gradient-native-acceptance.v1",native_execution_accepted:true,checks,input_pins:inputPins,job_id:job.id,idempotency_key:req.idempotency_key,root,
 complete_manifest_files:files.length,complete_logical_bytes:mf.output_total_bytes,actual_file_count:actualFiles.length,known_input_reconstruction_count:copies.length,files,
 actual_commands:cmds.length,unique_methods:5,method_invocations:10,phases:phaseSummaries,full_graphs:graphSummaries,finite_differences:fd,
 complete_emitted_media_files:24,unique_emitted_media_files:Object.keys(mediaByName).length,complete_emitted_media_pins:mediaByName,
 full_parameter_gradient_words_compared_and_hashed_natively:true,full_parameter_gradient_words_received:false,
 actual_just_fmt_exit_zero:true,selected_formatter_paths:[],excluded_changed_paths:changed,owning_python_formatter_ran:false,all_source_bytes_unchanged:true,post_format_tests:0,
 foundation_encoder_forward_calls:0,foundation_encoder_parameter_vjps:0,historical_checkpoint_or_theta_ball_qualified:false,TRAIN_or_EVAL_cohort:false,
 frozen_R3_execution_or_modification:false,optimizer_calls:0,scientific_quality_or_baseline_advantage_claimed:false,
 synthetic_negative_is_historical_product_counterexample:false,shared_gradient_scope:"Actual finite fixed-byte catalogue law on explicit sparse NeuralMedia functional fixtures, both mean/cubic arms, one/two decisions; embedding remains a leaf input, no foundation provider.",
 runtime_scope:"12 whole selected on-disk files before/after; not loaded-mapping attestation, full transitive environment, or uniform numerical error proof.",
 metadata_scope:"Full first-observed structured H values serialized once and preserved by the caller; no opaque HTTP lexical envelope claim. Native generated evidence is whole received; exact known copies are explicitly reconstructed.",
 external_binaries_copied:false,H_calls_by_receiver:0,ref_changes_by_receiver:0};
}
function preserveFailure(t,reason){
 checks=0;need(typeof reason==="string"&&reason.length<=4096,"bounded failure explanation");
 const pins=Object.create(null),filePins=[],invalid=[];let total=0;
 for(const k of ["input","request","launch","status","output","result","manifest"])if(typeof t[k]==="string"){need(I.utf8(t[k]).length<=MAX_FILE,"bounded preserved metadata");pins[k]=I.pinText(t[k]);}
 if(plain(t.files)){
  need(Object.keys(t.files).length<=MAX_COUNT,"bounded preserved partial inventory");
  for(const path of Object.keys(t.files).sort()){try{safePath(path);const b=decode(t.files[path]);total+=b.length;need(total<=MAX_TOTAL,"partial file total bound");filePins.push({path,...pinBytes(b),declared_provenance:t.files[path].provenance||null});}catch(e){invalid.push({path,error:String(e.message)});}}
 }
 return{schema:"hepta.finite-joint-gradient-preserved-partial-reception.v1",native_execution_accepted:false,scientific_result_claimed:false,automatic_retry_or_replacement:false,reason,input_pins:pins,available_files:filePins,unverified_or_invalid_files:invalid,
 absent_metadata:["launch","status","output","result","manifest"].filter(k=>!(k in pins)),verified_complete_receipt:false,
 instruction:"Keep every available original and terminal status under their immutable pins. This diagnostic neither replays the job nor treats an earlier internal success flag as terminal acceptance."};
}
return{plan,verify,preserveFailure,boundedFileBytes:decode,strictUTF8:utf8Text};
}
