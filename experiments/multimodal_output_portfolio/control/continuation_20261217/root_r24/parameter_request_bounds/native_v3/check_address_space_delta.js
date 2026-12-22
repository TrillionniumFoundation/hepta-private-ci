function checkParameterAddressSpaceDelta(input, previous, I) {
 const checks=[],pin=s=>I.pinText(s);
 const need=(v,k)=>{if(!v)throw Error(k);checks.push(k);};
 const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
 const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
 const p=row=>({bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob});
 need(pin(input.previousChecker).git_blob==="5cccdc5acfe9b96dc4180460aa830423da1023d4","fixed prior 385 checker");
 need(pin(input.previousResult).git_blob==="394561afb3fbe9d2d07f722279bc478c137203a7","fixed prior complete static result");
 const prior=new Function(input.previousChecker+";return checkParameterHostWrapperDelta;")()(previous,I);
 need(prior.checks===385&&eq(prior,JSON.parse(input.previousResult)),"all prior 385 checks exact");
 for(const [name,sha]of Object.entries({carrier:"2e416a56931a026f6f95891852271523ef6b418c",helper:"a88a3e036339cb8d7b1dd7e118a05ac8b00aa2f4",wrapper:"b7616074848650037d980742f5b3694dc7f2c28b",input:"7e0eaf583be18ef930e1d88b710c90095282ee7e",request:"4ab1a13270c22ac6438e1d4d1af82a1aa8dfd70f"}))
  need(pin(previous[name]).git_blob===sha,"actual failed v2 "+name);
 const d=JSON.parse(input.deltas);
 need(d.carrier.length===7&&d.helper.length===3&&d.wrapper.length===3,"finite seven/three/three edits");
 for(const name of ["carrier","helper","wrapper"]){
  let s=previous[name];
  for(const [i,e]of d[name].entries()){need(s.split(e.before).length===2,name+" unique forward "+i);s=s.replace(e.before,e.after);}
  need(s===input[name],name+" exact full forward");
  for(const [i,e]of [...d[name]].reverse().entries()){need(s.split(e.after).length===2,name+" unique inverse "+i);s=s.replace(e.after,e.before);}
  need(s===previous[name],name+" exact full inverse");
 }
 const c=JSON.parse(input.input),old=JSON.parse(previous.input),r=JSON.parse(input.request),oldr=JSON.parse(previous.request);
 need(c.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v3"&&input.carrier.includes('ROOT = Path("'+c.root+'")'),"fresh v3 root");
 need(eq(c.carrier_source,pin(input.carrier))&&eq(c.dependency_contract.helper,pin(input.helper)),"whole carrier/helper bindings");
 need(input.carrier.split(input.helper).length===2,"exact one whole helper body");
 need(c.cargo_rustc_wrapper.path==="CARGO_RUSTC_WRAPPER.py"&&c.cargo_rustc_wrapper.content===input.wrapper&&eq(p(c.cargo_rustc_wrapper),pin(input.wrapper)),"whole wrapper binding");
 need(eq(c.dependency_contract.host_linker_policy.wrapper,pin(input.wrapper)),"existing host contract binds new wrapper");
 const reversed=JSON.parse(input.input);
 reversed.root=old.root;reversed.carrier_source=old.carrier_source;reversed.limits=old.limits;
 reversed.dependency_contract.helper=old.dependency_contract.helper;
 reversed.dependency_contract.host_linker_policy.wrapper=old.dependency_contract.host_linker_policy.wrapper;
 reversed.cargo_rustc_wrapper=old.cargo_rustc_wrapper;
 need(JSON.stringify(reversed,null,2)+"\n"===previous.input,"raw INPUT inverse recovers all original bytes");
 const oldLimits={...c.limits};delete oldLimits.child_address_space_bytes;delete oldLimits.H_memory_max_bytes;oldLimits.memory_bytes=old.limits.memory_bytes;
 need(eq(oldLimits,old.limits)&&c.limits.child_address_space_bytes===1073741824&&c.limits.H_memory_max_bytes===536870912,"only AS budget separated; every other limit unchanged");
 need(eq(r.args,["-I","-B","-c",input.carrier,pin(input.input).sha256])&&r.stdin===input.input,"whole actual argv/stdin");
 need(r.idempotency_key==="ndu-r24-parameter-request-bounds-v3-"+pin(input.carrier).sha256.slice(0,12)+"-"+pin(input.input).sha256.slice(0,12)&&r.idempotency_key!==oldr.idempotency_key,"unique new frozen key");
 const reverseRequest=JSON.parse(input.request);reverseRequest.args=oldr.args;reverseRequest.stdin=oldr.stdin;reverseRequest.idempotency_key=oldr.idempotency_key;
 need(JSON.stringify(reverseRequest,null,2)+"\n"===previous.request,"all remaining raw H fields unchanged");
 need(r.memory_max_bytes===536870912&&r.cpu_quota_percent===100&&r.nice===15&&r.timeout_seconds===210,"H limits unchanged exactly");
 need(pin(input.input).bytes<1048576&&pin(input.request).bytes<1048576,"complete request/input remain below 1MiB");
 for(const k of ["source_commit","source_tree","source_delivery","source_peer","scope","reference_accepted_profile",
 "fixed_tools","compiler_tools","compiler_policy","compiler_allocator","allocator_parser","allocator_prior_qualification",
 "baseline_sources","support","payloads","control_payloads","expected_sources","rust_suites","rust_tests",
 "dependency_sources","dependency_workspace_manifest","dependency_lock_seed","dependency_allowed_packages","formatter_contract"])
  need(eq(c[k],old[k]),"unchanged "+k);
 function fn(s,name){const m=new RegExp("^def "+name+"\\([^\\n]*\\):\\n","m").exec(s);if(!m)throw Error("missing function "+name);const tail=s.slice(m.index+m[0].length),end=tail.search(/^\S/m);return s.slice(m.index,m.index+m[0].length+(end<0?tail.length:end));}
 const names=[...previous.carrier.matchAll(/^def ([A-Za-z_]\w*)\(/gm)].map(x=>x[1]);
 const exceptions=new Set(["child_limits","capture","prepare_actual_dependencies"]);
 for(const name of names)if(!exceptions.has(name))need(fn(input.carrier,name)===fn(previous.carrier,name),"unchanged whole function "+name);
 need(fn(input.carrier,"child_limits").replace('("RLIMIT_AS", 1073741824, 1073741824)','("RLIMIT_AS", 536870912, 536870912)')===fn(previous.carrier,"child_limits"),"AS literal only; inherited soft/hard clamp unchanged");
 need(fn(input.carrier,"capture").replace('    row["memory_observation"] = memory_observation()\n',"")===fn(previous.carrier,"capture"),"capture only observes memory after exclusive reap; ownership unchanged");
 need(input.carrier.split('row["memory_observation"] = memory_observation()').length===2&&input.carrier.split('result["memory_observation"] = memory_observation()').length===2,"one command and one publication memory snapshot");
 const mem=fn(input.carrier,"memory_observation");
 need(mem.includes("resource.getrusage(resource.RUSAGE_SELF).ru_maxrss")&&mem.includes("resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss")&&mem.includes("resource.getrlimit(resource.RLIMIT_AS)"),"real read-only resource observations");
 need(mem.includes("not a per-command peak, process-tree sum, virtual-memory usage, or measured cgroup peak.")&&mem.includes('"parent_maxrss_kib"')&&mem.includes('"reaped_children_maxrss_kib"'),"explicit cumulative KiB scope");
 need(!mem.includes("setrlimit")&&!mem.includes("open(")&&!mem.includes("Popen"),"observation adds no process, control mutation, or filesystem scan");
 need(input.wrapper.includes('import os, resource, stat, sys')&&input.wrapper.includes('"rlimit_as_bytes": list(resource.getrlimit(resource.RLIMIT_AS))'),'actual pre-exec AS pair from resource API');
 need(input.wrapper.indexOf('"rlimit_as_bytes"')<input.wrapper.indexOf("os.execv")&&input.wrapper.includes('"schema": "hepta.parameter-bounds.cargo-rustc-forward.v2"'),"trace v2 observes before exec and never claims compiler success");
 need(input.helper.includes('set(row) == {"schema", "compiler", "cwd", "arguments", "host", "rlimit_as_bytes"}')&&input.helper.includes('0 < actual_as[0] <= actual_as[1] <= cfg["limits"]["child_address_space_bytes"]'),"complete schema and bounded inherited actual AS");
 need(input.helper.indexOf('result["cargo_rustc_forwards"] = forwards')<input.helper.indexOf('need(rc == 0, "REAL_DEPENDENCY_LIBRARY_BUILD_FAILED; not a semantic test failure")'),"failed actual compilation still retains full trace");
 need(input.helper.includes('"--target", "x86_64-unknown-linux-gnu"')&&input.helper.includes('"host and target fixed linker arguments"'),"real host/target forwarding retained");
 need(input.carrier.includes('result["product_gate_complete"], exit_code = True, 0')&&input.carrier.indexOf('result["product_gate_complete"], exit_code = True, 0')>input.carrier.indexOf('result["formatted_equal_tested"] = True'),"native product success still after actual semantic tests and fmt");
 for(const [name,sha]of Object.entries({failure:"54336f1f49e812454700c936a276599ed697778b",failureManifest:"de520816d977a5eec5bd16a299aa1c2a2defff37",failureStatus:"caff1863d2b4c7a4757e6a3de5e4a986a04ad9e9",failureOutput:"9dca9cc5166126f619d52b4a7aaa495a0e7335f5",failureStdout:"9240df92753c2c1eaf37762def475299839e17bb",failureStderr:"fd0c07b48dbb5c9b13a9f881a9f84a80cccae0fa",failureTrace:"fd22189b8fb278f1cc94d39f14f9de007abf786f",failureDependencies:"ead143533316543d92560fc71147d6d7b2e62318",diagnosis:"13ca09c74b9fea5b485f67c87b8cb7bd5dc8d65c"}))
  need(pin(input[name]).git_blob===sha,"whole original "+name);
 const f=JSON.parse(input.failure),m=JSON.parse(input.failureManifest),s=JSON.parse(input.failureStatus),o=JSON.parse(input.failureOutput);
 need(s.job_id==="1a29d98c7e8-d253-9faf"&&s.state==="failed"&&s.exit_code===1&&s.timed_out===false&&s.cancelled===false&&s.automatic_retry===false&&s.output_complete===true&&s.output_durable===true&&s.terminal_publication_confirmed===true,"definite actual v2 build failure");
 for(const channel of ["stdout","stderr"]){const row=o[channel],raw=I.utf8(row.text);
  need(row.offset===0&&row.eof===true&&row.next_offset===raw.length&&row.size===raw.length&&row.bytes_hex===Array.from(raw,x=>x.toString(16).padStart(2,"0")).join(""),"whole H "+channel);}
 const publication=JSON.parse(o.stdout.text);
 need(o.job_id===s.job_id&&publication.product_gate_complete===false&&eq(p(publication.result),pin(input.failure))&&eq(p(publication.manifest),pin(input.failureManifest)),"actual H result/manifest whole bindings");
 need(eq(f.input,pin(previous.input)),"actual v2 input identity");
 const build=f.commands.find(x=>x.label==="cargo_actual_library_build"),metadata=f.commands.find(x=>x.label==="cargo_offline_metadata");
 for(const [name,raw,row]of [["stdout",input.failureStdout,build.stdout],["stderr",input.failureStderr,build.stderr],["trace",input.failureTrace,f.cargo_rustc_forward_trace],["dependencies",input.failureDependencies,f.dependency_receipt]])
  need(eq(pin(raw),p(row)),"whole actual "+name);
 need(f.commands.length===18&&metadata.returncode===0&&build.returncode===101&&!build.timed_out&&!build.output_limit_exceeded&&build.issue===null,"metadata passed; real build failed101");
 need(f.old1_confirmed===false&&f.old2_semantic_confirmed===false&&f.after3_confirmed===false&&f.formatted_equal_tested===false&&f.product_gate_complete===false&&!f.commands.some(x=>/^(compile_|list_|rust_|required_fmt$)/.test(x.label)),"no product test or fmt was executed or counted");
 const forwards=input.failureTrace.trim().split("\n").map(JSON.parse),messages=input.failureStdout.trim().split("\n").map(JSON.parse),dep=JSON.parse(input.failureDependencies);
 need(forwards.length===15&&eq(forwards,f.cargo_rustc_forwards),"15 actual complete pre-exec forward records");
 const host=forwards.find(x=>x.host&&x.arguments.some(a=>a.endsWith("/generic-array-0.14.7/build.rs")));
 need(host&&host.arguments.includes("linker=/usr/bin/cc")&&host.arguments.includes("link-arg=-Wl,--threads=1"),"actual generic-array host received both fixed linker arguments");
 need(messages.some(x=>x.reason==="compiler-artifact"&&x.package_id.endsWith("#generic-array@0.14.7")&&x.target.kind.includes("custom-build"))&&messages.some(x=>x.reason==="build-script-executed"&&x.package_id.endsWith("#generic-array@0.14.7")),"prior host build blocker actually crossed");
 need(messages.filter(x=>x.reason==="compiler-artifact").length===10,"ten real dependency artifacts before types failure");
 const diagnostic=messages.find(x=>x.reason==="compiler-message"&&x.target.name==="codex_hepta_types");
 need(diagnostic&&diagnostic.message.rendered.includes("failed to create encoded metadata from file: Cannot allocate memory (os error 12)"),"actual types metadata allocation failure");
 need(messages.filter(x=>x.reason==="build-finished").length===1&&messages.find(x=>x.reason==="build-finished").success===false,"actual build-finished false");
 need(dep.archive_sha_matches_original_lock===true&&dep.source_bytes_match_original_archives===true&&dep.source_cache_extra_code_rejected===true&&dep.dependency_install_or_fetch_requested===false,"real preflight success with no installation");
 for(const [path,raw]of [["CARGO_RUSTC_EXEC.jsonl",input.failureTrace],["DEPENDENCIES.RESULT.json",input.failureDependencies],["cargo_actual_library_build.stdout",input.failureStdout],["cargo_actual_library_build.stderr",input.failureStderr]])
  need(m.files.some(x=>x.path===path&&eq(p(x),pin(raw))),"retained actual original "+path);
 need(!("memory_observation" in f)&&forwards.every(x=>!("rlimit_as_bytes"in x)),"old run has no invented AS/RSS observations");
 return {schema:"hepta.parameter-bounds.address-space-native-delta-check.v1",checks:385+checks.length,previous_checks:385,delta_checks:checks.length,check_names:checks,
  inputs:Object.fromEntries(Object.entries(input).map(([k,v])=>[k,pin(v)])),
  previous_inputs:Object.fromEntries(Object.entries(previous).map(([k,v])=>[k,pin(v)])),
  old_actual_job:s.job_id,new_native_runs:0,new_python_or_rust_execution:0,
  resource_scope:"Child virtual address-space cap 1GiB, stricter inherited caps preserved; H memory_max_bytes remains512MiB. CPU/wall/FSIZE/FD/CORE unchanged. RSS snapshots are not process-tree sums or cgroup peaks.",
  qualification_scope:"Only source/package/actual-old-failure review. Complete true dependencies and old1/old2/after3/fmt remain mandatory in a new actual run. No success or unique ENOMEM cause inferred."};
}
