function checkParameterHostWrapperDelta(input,I) {
 const checks=[],pin=s=>I.pinText(s);
 const need=(v,k)=>{if(!v)throw Error(k);checks.push(k);};
 const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
 const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
 const p=row=>({bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob});
 const oldMap={carrier:input.oldCarrier,input:input.oldInput,request:input.oldRequest,
  acceptedCarrier:input.acceptedCarrier,acceptedInput:input.acceptedInput,
  mainObservation:input.mainObservation,dependencyHelper:input.oldHelper,deltas:input.oldDeltas};
 need(pin(input.oldChecker).git_blob==="aecc8c2c42c3c0795a4fbf13caba0e282dfd7f2f","fixed original 282 checker");
 need(pin(input.oldStaticResult).git_blob==="349fbea0afe6cf110f43eab78aff21fa2c22aefb","fixed original static result");
 const prior=new Function(input.oldChecker+";return checkParameterBoundsNativePacket;")()(oldMap,I);
 need(prior.checks===282&&eq(prior,JSON.parse(input.oldStaticResult)),"all original 282 checks exact");
 need(pin(input.oldCarrier).git_blob==="7399977bf83576e0882e50766dc3c27b33dbbc75"&&
      pin(input.oldInput).git_blob==="80917db1b4ce8f77f0eb194ca7b90a9ad74309ca"&&
      pin(input.oldRequest).git_blob==="1d4cdc3cf25489cc3979c7be3022d95f9c3469cc","actual failed request and source identities");
 const d=JSON.parse(input.deltas);
 for(const [name,before,after] of [["carrier",input.oldCarrier,input.carrier],["helper",input.oldHelper,input.helper]]) {
  let value=before;for(const [i,e] of d[name].entries()){need(value.split(e.before).length===2,name+" edit unique "+i);value=value.replace(e.before,e.after);}
  need(value===after,name+" exact forward delta");
  for(const [i,e] of [...d[name]].reverse().entries()){need(value.split(e.after).length===2,name+" inverse unique "+i);value=value.replace(e.after,e.before);}
  need(value===before,name+" exact inverse delta");
 }
 need(d.carrier.length===3&&d.helper.length===6,"three carrier and six helper finite edits");
 const c=JSON.parse(input.input),old=JSON.parse(input.oldInput),r=JSON.parse(input.request),oldr=JSON.parse(input.oldRequest);
 need(c.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r24-parameter-request-bounds-native-v2"&&
      input.carrier.includes('ROOT = Path("'+c.root+'")'),"unique fresh v2 root");
 need(eq(c.carrier_source,pin(input.carrier))&&eq(c.dependency_contract.helper,pin(input.helper)),"new actual source bindings");
 need(input.carrier.includes(input.helper)&&input.carrier.split(input.helper).length===2,"one whole helper in carrier");
 need(pin(input.wrapper).git_blob==="b7616074848650037d980742f5b3694dc7f2c28b"&&
      c.cargo_rustc_wrapper.path==="CARGO_RUSTC_WRAPPER.py"&&c.cargo_rustc_wrapper.content===input.wrapper&&
      eq(p(c.cargo_rustc_wrapper),pin(input.wrapper)),"whole frozen forwarding source");
 need(eq(c.dependency_contract.host_linker_policy.wrapper,pin(input.wrapper))&&
      eq(c.dependency_contract.host_linker_policy.arguments,["-C","linker=/usr/bin/cc","-C","link-arg=-Wl,--threads=1"]),"same fixed linker policy");
 const reversed=JSON.parse(input.input);reversed.root=old.root;reversed.carrier_source=old.carrier_source;
 reversed.dependency_contract.helper=old.dependency_contract.helper;
 delete reversed.cargo_rustc_wrapper;delete reversed.dependency_contract.host_linker_policy;
 need(JSON.stringify(reversed,null,2)+"\n"===input.oldInput,"whole raw input inverse byte equal");
 need(eq(r.args,["-I","-B","-c",input.carrier,pin(input.input).sha256])&&r.stdin===input.input,"whole executable and stdin binding");
 need(r.idempotency_key==="ndu-r24-parameter-request-bounds-v2-"+pin(input.carrier).sha256.slice(0,12)+"-"+pin(input.input).sha256.slice(0,12)&&
      r.idempotency_key!==oldr.idempotency_key,"new single-use key");
 const rq=JSON.parse(input.request);rq.args=oldr.args;rq.stdin=oldr.stdin;rq.idempotency_key=oldr.idempotency_key;
 need(JSON.stringify(rq,null,2)+"\n"===input.oldRequest,"all other raw H fields unchanged");
 for(const k of ["limits","fixed_tools","compiler_tools","compiler_policy","compiler_allocator","allocator_parser","allocator_prior_qualification",
 "baseline_sources","support","payloads","control_payloads","expected_sources","rust_suites","rust_tests",
 "dependency_sources","dependency_workspace_manifest","dependency_lock_seed","dependency_allowed_packages"])
  need(eq(c[k],old[k]),"unchanged exact "+k);
 need(pin(input.input).bytes<=1048576&&r.memory_max_bytes===536870912&&r.cpu_quota_percent===100&&r.timeout_seconds===210,
      "original input and H ceilings");

 const funcs=s=>{const out={},matches=[...s.matchAll(/^def ([a-zA-Z_0-9]+)\([^\n]*\):/gm)];for(const m of matches){let end=s.indexOf("\n",m.index)+1;while(end<s.length){const at=s.indexOf("\n",end),line=s.slice(end,at<0?s.length:at);if(line.length&&/^\S/.test(line))break;end=at<0?s.length:at+1;}out[m[1]]=s.slice(m.index,end).trimEnd();}return out;};
 const a=funcs(input.oldCarrier),b=funcs(input.carrier);
 for(const k of ["need","pin","expected","canonical","remaining","file_pin","read_regular","verify","write_new","tool_state","child_limits","capture","git","changed_paths","source_state","apply","compiler_environment","parse_jemalloc_confirmation","record_compiler_configuration","compile_rust","run_rust"])
  need(a[k]===b[k],"unchanged actual helper "+k);
 for(const code of ['"--target", "x86_64-unknown-linux-gnu"','"build", "--offline", "--locked", "--jobs", "1", "--lib"',
   '"metadata", "--offline"', 'REAL_DEPENDENCY_LIBRARY_BUILD_FAILED; not a semantic test failure',
   'DEPENDENCY_OFFLINE_METADATA_FAILED; not a semantic test failure'])
  need(input.oldHelper.includes(code)&&input.helper.includes(code),"original dependency behavior "+code);
 need(input.helper.includes('RUSTC_WRAPPER=str(ROOT / "CARGO_RUSTC_WRAPPER.py"), RUSTC_WORKSPACE_WRAPPER=""'),
      "all Cargo rustc invocations use only the fixed wrapper");
 need(input.wrapper.startsWith("#!/usr/bin/python3 -I\n")&&
      input.wrapper.includes('sys.argv[1] == RUSTC')&&
      input.wrapper.includes('os.execv(RUSTC, [RUSTC, *arguments])')&&
      !/subprocess|os\.system|os\.fork|Popen|shell=True/.test(input.wrapper),"isolated interpreter and one exact execv without extra compiler process");
 need(input.wrapper.includes('if option not in options:')&&
      input.wrapper.includes('arguments.extend(["-C", option])')&&
      input.wrapper.includes('"linker=/usr/bin/cc", "link-arg=-Wl,--threads=1"'),
      "only missing existing linker options inserted; target duplicates avoided");
 need(input.wrapper.includes('compile_call = "--crate-name" in arguments')&&
      input.wrapper.includes('or any(x.startswith("--crate-name=") for x in arguments)'),
      "version probes passed through; crate invocations guarded");
 need(input.wrapper.includes("os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC")&&
      input.wrapper.includes("info.st_size + len(raw) <= TRACE_LIMIT")&&
      input.wrapper.includes("stat.S_IMODE(info.st_mode) == 0o600")&&
      input.wrapper.includes("info.st_nlink == 1")&&input.wrapper.includes("os.fsync(fd)"),
      "whole bounded private append trace, no symlink or new arbitrary output");
 need(input.helper.includes('write_new(ROOT / "CARGO_RUSTC_EXEC.jsonl", b"")')&&
      input.helper.includes("os.chmod(wrapper, 0o700)")&&input.helper.includes("verify(wrapper, wrapper_row)"),
      "fixed source whole readback before private execute bit");
 need(input.helper.includes('result["cargo_rustc_forwards"] = forwards')&&
      input.helper.indexOf('result["cargo_rustc_forwards"] = forwards')<input.helper.indexOf('need(rc == 0, "REAL_DEPENDENCY_LIBRARY_BUILD_FAILED'),
      "actual forwarding observations retained before dependency failure gate");
 need(input.helper.includes('1 <= len(forwards) <= 64')&&input.helper.includes('read_regular(ROOT / "CARGO_RUSTC_EXEC.jsonl", LOG_LIMIT)'),
      "original one MiB read limit and 64-record admission");
 need(input.helper.includes('"actual generic-array host build script receives the fixed linker flags"')&&
      input.helper.includes('"each qualified actual compiler artifact has its whole forwarding record"'),
      "actual host source and all artifacts explicitly tied to forwarding evidence");
 need(input.carrier.includes('"whole forwarding source and actual trace unchanged after tests and fmt"')&&
      input.carrier.indexOf('"whole forwarding source and actual trace unchanged after tests and fmt"')>
      input.carrier.indexOf('capture("required_fmt"'),"new source and trace postimages checked after original fmt");
 const f=JSON.parse(input.failure),m=JSON.parse(input.failureManifest),status=JSON.parse(input.failureStatus),out=JSON.parse(input.failureOutput);
 need(pin(input.failure).git_blob==="516727a5204d0dd754c724bf504f4aebead53f5e"&&
      pin(input.failureManifest).git_blob==="f81363ca649798aebe521195513bb5da92818c0a","actual original failure exact");
 need(pin(input.failureStatus).git_blob==="15f49873994af7dbc9db45541f2d8e5489b92bf2"&&
      pin(input.failureOutput).git_blob==="26b105c41e22eae7a1ac06110becbfd4417938e0"&&
      status.job_id==="1a29d7eda59-d253-9cc5"&&status.state==="failed"&&status.exit_code===1&&
      status.timed_out===false&&status.cancelled===false&&status.automatic_retry===false&&
      status.output_complete===true&&status.output_durable===true&&status.terminal_publication_confirmed===true,
      "definite original native failure, never a success or timeout counterexample");
 for(const channel of ["stdout","stderr"]){const row=out[channel],raw=I.utf8(row.text);
  need(row.offset===0&&row.eof===true&&row.next_offset===raw.length&&row.size===raw.length&&
       row.bytes_hex===Array.from(raw,x=>x.toString(16).padStart(2,"0")).join(""),
       "complete original native "+channel);}
 const publication=JSON.parse(out.stdout.text);
 need(out.job_id===status.job_id&&out.stdout.offset===0&&out.stdout.eof===true&&out.stderr.eof===true&&
      eq(p(publication.result),pin(input.failure))&&eq(p(publication.manifest),pin(input.failureManifest))&&
      publication.product_gate_complete===false,"whole original terminal result and manifest binding");
 const fbuild=f.commands.find(x=>x.label==="cargo_actual_library_build"),fmeta=f.commands.find(x=>x.label==="cargo_offline_metadata");
 for(const [name,textValue,row] of [["build stdout",input.failureStdout,fbuild.stdout],["build stderr",input.failureStderr,fbuild.stderr],
      ["dependency receipt",input.failureDependencies,f.dependency_receipt]])
  need(eq(pin(textValue),p(row)),"whole actual "+name);
 need(fmeta.returncode===0&&fbuild.returncode===101&&!fbuild.timed_out&&
      f.commands.every(x=>!/^compile_|^list_|^rust_|^required_fmt$/.test(x.label))&&
      !f.old1_confirmed&&!f.old2_semantic_confirmed&&!f.after3_confirmed&&!f.product_gate_complete,
      "preflight success then build failure before every selected test and fmt");
 const fd=JSON.parse(input.failureDependencies),messages=input.failureStdout.trim().split("\n").map(JSON.parse);
 need(fd.archive_sha_matches_original_lock===true&&fd.source_bytes_match_original_archives===true&&
      fd.source_cache_extra_code_rejected===true&&fd.dependency_install_or_fetch_requested===false,
      "original real dependencies admitted without installation");
 const diagnostic=messages.find(x=>x.reason==="compiler-message"&&x.target.kind.includes("custom-build"));
 need(diagnostic.package_id.endsWith("#generic-array@0.14.7")&&
      diagnostic.message.rendered.includes("Resource temporarily unavailable")&&
      diagnostic.message.rendered.includes("-fuse-ld=lld")&&!diagnostic.message.rendered.includes("--threads=1"),
      "specific actual missing host linker argument");
 need(m.files.some(x=>x.path==="DEPENDENCIES.RESULT.json"&&eq(p(x),pin(input.failureDependencies))),
      "original failure preflight retained in original manifest");
 return {schema:"hepta.parameter-bounds.host-wrapper-native-delta-check.v1",checks:282+checks.length,
  original_checks:282,delta_checks:checks.length,check_names:checks,
  inputs:Object.fromEntries(Object.entries(input).map(([k,v])=>[k,pin(v)])),
  old_native_job:status.job_id,new_native_runs:0,new_python_or_rust_execution:0,
  source_scope:"Same product, 63 real crate sources, archive validation, actual dependency build, old1/old2/after3, resources and fmt. Only private host/target linker forwarding and its necessary whole evidence are added.",
  pending:"ROOT native execution and complete actual result acceptance; static source admission is not test success."};
}
