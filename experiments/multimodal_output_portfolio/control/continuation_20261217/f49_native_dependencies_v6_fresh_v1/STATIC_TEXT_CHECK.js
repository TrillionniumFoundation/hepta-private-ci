function verifyStaticV6(p, pinText) {
 let checks=0;
 const groups={};
 const need=(ok,group,label)=>{checks++;groups[group]=(groups[group]||0)+1;if(!ok)throw new Error(group+": "+label);};
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 for(const [name,text] of Object.entries(p.texts)){
  const pin=pinText(text);
  need(pin.bytes===p.pins[name].bytes,"identity",name+" bytes");
  need(pin.sha256===p.pins[name].sha256,"identity",name+" sha256");
  need(pin.git_blob===p.pins[name].git_blob,"identity",name+" Git");
 }
 const old=JSON.parse(p.texts.v4_request),actual=JSON.parse(p.texts.v4_actual_request),start=JSON.parse(p.texts.v4_start),next=JSON.parse(p.texts.v6_request);
 const before=JSON.parse(p.texts.v4_stdin),after=JSON.parse(p.texts.v6_input);
 need(old.stdin===p.texts.v4_stdin,"request","original stdin full bytes");
 need(old.args[3]===p.texts.v4_source&&actual.args[3]===p.texts.v4_source&&start.job.args[3]===p.texts.v4_source,"request","original source four-way");
 need(next.stdin===p.texts.v6_input&&next.args[3]===p.texts.v6_source,"request","new embedded input and source");
 need(same(old.args.slice(0,3),next.args.slice(0,3)),"request","interpreter flags");
 need(same(Object.keys(old).sort(),Object.keys(next).sort()),"request","request fields");
 for(const key of Object.keys(old).filter(k=>!["args","stdin","idempotency_key","env"].includes(k)))need(same(old[key],next[key]),"request","unchanged "+key);
 need(next.idempotency_key!==old.idempotency_key,"request","new attempt key");
 need(same(Object.keys(next.env).sort(),Object.keys(old.env).sort()),"request","same environment keys");
 for(const key of Object.keys(old.env).filter(k=>k!=="CARGO_TARGET_DIR"))need(next.env[key]===old.env[key],"request","same environment "+key);
 need(next.env.CARGO_TARGET_DIR==="/home/qian-qi/HeptaRuntimeTasks/f44-threadstore-initialization-lifecycle-v1/f49_native_build_cache_v6","request","new exclusive target");
 for(const key of ["executable","args","env","cpu_quota_percent","memory_max_bytes","nice","timeout_seconds"])need(same(old[key],actual[key]),"carrier","durable "+key);
 need(actual.job_id===start.job.id&&actual.job_id==="1a298ac45ac-d253-38da","carrier","actual job");
 need(actual.request_digest===start.job.request_digest,"carrier","request digest");
 need(actual.allow_detached_fallback===true&&actual.allow_job_network===true&&actual.cwd===null&&actual.default_cwd==="/home/qian-qi"&&actual.execution_mode==="operator","carrier","observed defaults");
 need(same(Object.keys(before).sort(),["pins","builds","v8_pair","module_lock","prior_terminal"].sort()),"input","original five objects");
 need(same(Object.keys(after).sort(),[...Object.keys(before),"recovery"].sort()),"input","only recovery added");
 for(const key of Object.keys(before))need(same(before[key],after[key]),"input","whole "+key);
 need(before.pins.length===27&&new Set(before.pins.map(r=>r.path)).size===27,"input","27 distinct paths");
 before.pins.forEach((row,i)=>need(same(row,after.pins[i]),"input","source row "+i));
 need(before.builds.length===6&&before.builds.flatMap(r=>r.bins).length===7&&new Set(before.builds.flatMap(r=>r.bins)).size===7,"input","six menus seven unique binaries");
 before.builds.forEach((row,i)=>need(same(row,after.builds[i]),"input","complete build "+i));
 let reverse=p.texts.v6_source;
 for(const [a,b] of [...p.replacements].reverse()){
  need(reverse.split(b).length===2,"source","unique reverse occurrence");
  reverse=reverse.replace(b,a);
 }
 need(reverse===p.texts.v4_source,"source","complete reverse reconstruction");
 const block=(text,left,right)=>text.slice(text.indexOf(left),text.indexOf(right,text.indexOf(left)));
 need(block(p.texts.v4_source,"def pin_file(","def source_gate(")===block(p.texts.v6_source,"def pin_file(","def source_gate("),"source","file pin helper unchanged");
 need(block(p.texts.v4_source,"def source_gate()","\ntry:")===block(p.texts.v6_source,"def source_gate()","\ndef recovery_gate()"),"source","27-path source gate unchanged");
 need(block(p.texts.v4_source," for build in spec[","except Exception as exc:")===block(p.texts.v6_source," for build in spec[","except Exception as exc:"),"source","all six invocation/selection/resource/postsource body unchanged");
 need(p.texts.v6_source.includes('out=task/"f49_native_dependency_build_v6";out.mkdir(exist_ok=False)'),"source","exclusive new output");
 need(p.texts.v6_source.includes('not target.exists() and not target.is_symlink()'),"source","original exclusive target guard");
 need(p.texts.v6_source.includes('assert not observed["v4_result"]["present"]'),"source","present old RESULT refuses");
 need(p.texts.v6_source.includes('timeout=max(1,6900-(time.monotonic()-started))'),"source","old Cargo timeout formula retained");
 need(!p.texts.v6_source.includes("cargo clean")&&!p.texts.v6_source.includes(".unlink(")&&!p.texts.v6_source.includes("killpg("),"source","no cache deletion or process termination added");
 const exit=JSON.parse(p.texts.v4_exit),witness=JSON.parse(p.texts.v4_witness);
 need(exit.job_id===actual.job_id&&exit.launch_nonce===actual.launch_nonce,"history","actual exit identity");
 need(exit.cancelled===true&&exit.exit_code===-15&&exit.timed_out===false&&exit.output_complete===true&&exit.output_durable===true,"history","actual cancelled status");
 need(witness.job_id===exit.job_id&&witness.launch_nonce===exit.launch_nonce&&witness.terminal_publication_protocol===exit.terminal_publication_protocol&&witness.exit_sha256===p.pins.v4_exit.sha256,"history","witness agrees");
 for(const stream of ["stdout","stderr"]){
  const text=p.texts["v4_"+stream],pin=pinText(text);
  need(same(exit.log_bytes[stream],{seen:pin.bytes,stored:pin.bytes}),"history",stream+" complete length");
  need(exit.log_errors[stream]===null&&exit.log_synced[stream]===true&&exit.log_truncated[stream]===false,"history",stream+" durable complete");
  need(same(after.recovery.logs[stream],pin),"history",stream+" preserved input pin");
 }
 need(same(after.recovery.exit,p.pins.v4_exit)&&same(after.recovery.terminal_witness,p.pins.v4_witness),"history","exit/witness pins");
 need(same(after.recovery.durable_request,p.pins.v4_actual_request)&&same(after.recovery.durable_stdin,p.pins.v4_stdin),"history","durable carrier pins");
 const rows=p.texts.v4_stdout.trimEnd().split("\n").map(x=>JSON.parse(x));
 const begun=rows.filter(r=>r.starting),completed=rows.filter(r=>r.completed);
 need(begun.length===6&&completed.length===5,"history","five completed, sixth started");
 need(same(begun.map(r=>r.starting),before.builds.map(r=>r.id)),"history","all original starting order");
 need(same(completed.map(r=>r.completed),before.builds.slice(0,5).map(r=>r.id)),"history","completed prefix order");
 begun.forEach((r,i)=>need(same(r.argv,["/home/qian-qi/.cargo/bin/cargo",...before.builds[i].argv.slice(1)]),"history","old argv "+i));
 completed.forEach((r,i)=>{need(r.exit===0,"history","completed exit "+i);need(same([...r.artifacts.map(a=>a.name)].sort(),[...before.builds[i].bins].sort()),"history","complete old prefix names "+i);});
 need(!rows.some(r=>Object.prototype.hasOwnProperty.call(r,"normal")),"history","no original final result line");
 const observed=JSON.parse(p.texts.observation_stdout),observedStatus=JSON.parse(p.texts.observation_status);
 need(observedStatus.job_id==="1a299095df1-d253-3fff"&&observedStatus.exit_code===0&&observedStatus.state==="succeeded"&&observedStatus.cancelled===false&&observedStatus.timed_out===false,"observation","normal readonly job");
 need(observedStatus.output_complete===true&&observedStatus.output_durable===true&&observedStatus.log_bytes.stdout.stored===p.pins.observation_stdout.bytes,"observation","complete observed output");
 need(observed.paths.length===3&&observed.paths.every(r=>r.present===false),"observation","three paths absent at observation");
 need(observed.free_bytes===219762778112,"observation","observed free bytes");
 need(observed.unit.returncode===0&&observed.unit.stderr===""&&observed.unit.stdout==="MainPID=0\nResult=success\nControlGroup=\nActiveState=inactive\nSubState=dead\n","observation","exact unit observation");
 need(exit.exit_code===-15&&exit.cancelled===true,"observation","unit Result does not replace old exit");
 for(const role of ["request","stdout","status"])need(same(after.recovery.observation[role],p.pins["observation_"+role]),"observation","bound "+role);
 need(after.recovery.fresh_target_required===true&&after.recovery.reuse_existing_private_cargo_target_as_cache_only===false&&after.recovery.old_target_disappearance_cause===null,"observation","fresh only and cause unknown");
 return {schema:"f49-v6-author-static-metadata-v1",normal:true,checks,groups,scope:"Pure JS text/JSON/identity checks only; no Python parsing, import, compiler, Cargo, test, H, native or project execution.",patch_roundtrip:p.patchStats,old_cancelled_preserved:true,old_v4_success_claimed:false,new_v6_job:null,new_v6_result:null};
}
