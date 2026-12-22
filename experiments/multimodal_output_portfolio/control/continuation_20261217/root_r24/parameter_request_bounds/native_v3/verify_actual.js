function verifyParameterBoundsV3Completed(input,I,binarySource,allocatorSource) {
 const checks=[],need=(v,k)=>{if(!v)throw Error(k);checks.push(k);};
 const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
 const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b)),pin=s=>I.pinText(s);
 const p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob}),parse=JSON.parse;
 need(pin(binarySource).git_blob==="eb086125e40e7045467358b97ab12c443529d975","qualified lossless binary helper");
 const prefix='const I=new Function(load("standard_integrity_helper"))();';
 need(binarySource.startsWith(prefix),"exact helper dependency injection");
 const B=new Function("I",binarySource.slice(prefix.length))(I);
 need(pin(allocatorSource).git_blob==="5e9f91baf221dd57fdaebdc588d6104e61086ea5","qualified independent allocator grammar");
 need(pin(input.request).git_blob==="f08acba65e03f04077308863c817e47a9adc18a5","unique frozen fresh-v3 request");
 const request=parse(input.request),cfg=parse(request.stdin),result=parse(input.result),manifest=parse(input.manifest);
 need(pin(request.stdin).git_blob==="480b6f4f4f84905aa90f98b2dc2f60f80b330777"&&
  pin(request.args[3]).git_blob==="25cd4d8de4bda444aaa02bf683d91349e6980096","whole input and actual carrier");
 const launch=parse(input.launch),status=parse(input.status),output=parse(input.output),job=launch.job;
 need(launch.audit_recorded===true&&job.host===request.host&&job.cwd===request.cwd&&
  job.executable===request.executable&&eq(job.args,request.args)&&job.idempotency_key===request.idempotency_key&&
  eq([...job.env_keys].sort(),Object.keys(request.env).sort())&&job.launch_state==="launched"&&job.launch_error===null,
  "whole recorded actual launch binding");
 need(launch.launch.ok===true&&job.id===status.job_id&&job.id===output.job_id,"same actual native execution");
 need(launch.reused===false||(launch.reused===true&&typeof input.expectedJob==="string"&&input.expectedJob===job.id),
  "fresh launch or explicit same-known-job recovery only");
 if(input.expectedJob!==undefined)need(input.expectedJob===job.id,"ROOT frozen actual job identity");
 need(status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&status.cancelled===false&&
  status.automatic_retry===false&&status.output_complete===true&&status.output_durable===true&&
  status.terminal_publication_confirmed===true,"successful complete native terminal");
 for(const name of ["stdout","stderr"]){const row=output[name],bytes=I.utf8(row.text);
  need(row.offset===0&&row.eof===true&&row.size===bytes.length&&row.next_offset===bytes.length&&
   row.bytes_hex===Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join(""),"whole provider "+name);
  need(status.log_truncated[name]===false&&status.log_errors[name]===null&&status.log_synced[name]===true&&
   status.log_bytes[name].seen===bytes.length&&status.log_bytes[name].stored===bytes.length,"durable untruncated "+name);
 }

 need(output.stderr.text===""&&output.stdout.text.trim().split("\n").length===1,"one original terminal publication");
 const publication=parse(output.stdout.text);
 need(publication.root===cfg.root&&publication.exit_code===0&&publication.product_gate_complete===true&&
  eq(p(publication.result),pin(input.result))&&eq(p(publication.manifest),pin(input.manifest)),
  "native publication binds full result and manifest");
 need(result.schema==="hepta.R24.parameter-bounds.native-result.v1"&&eq(result.input,pin(request.stdin))&&
  result.source_commit===cfg.source_commit&&result.source_delivery===cfg.source_delivery,"fixed native result source identity");
 for(const k of ["product_gate_complete","old1_confirmed","old2_semantic_confirmed","after3_confirmed","formatted_equal_tested"])
  need(result[k]===true,"actual completed gate "+k);
 need(result.exit_code===0&&!result.error&&result.dependency_stage==="REAL_LIBRARIES_QUALIFIED"&&
  result.new_model_calls===0&&result.package_installs===0&&result.upstream_refs_changed===false,"real dependencies and unchanged execution scope");
 need(Number.isFinite(result.wall_seconds_before_publication)&&0<=result.wall_seconds_before_publication&&
  result.wall_seconds_before_publication<=180&&Number.isFinite(manifest.publication_wall_seconds)&&
  manifest.publication_wall_seconds<=200,"original actual total deadlines");
 need(manifest.schema==="hepta.R24.parameter-bounds.native-manifest.v1"&&manifest.product_gate_complete===true&&
  manifest.prepublication_only===true&&Array.isArray(manifest.files)&&manifest.files.length<=256,"complete bounded native manifest");
 const rows=new Map(),binaries=new Map(),texts=new Map(),nativeOnly=[];
 for(const row of [...result.rust_binaries,...result.dependency_artifacts]){
  need(!binaries.has(row.path),"unique qualified binary "+row.path);binaries.set(row.path,p(row));
 }
 const safePath=x=>typeof x==="string"&&x.length>0&&!x.startsWith("/")&&!x.includes("\\")&&
  x.split("/").every(y=>y&&y!=="."&&y!=="..");
 let total=0;
 for(const row of manifest.files){
  need(safePath(row.path)&&!rows.has(row.path)&&Number.isSafeInteger(row.bytes)&&0<=row.bytes&&row.bytes<=16777216&&
   /^[0-9a-f]{64}$/.test(row.sha256)&&/^[0-9a-f]{40}$/.test(row.git_blob),"whole manifest path/pin "+row.path);
  rows.set(row.path,row);total+=row.bytes;
  const artifact=input.artifacts[row.path];
  if(artifact===undefined){need(input.binaryMode==="qualified_native_postformat_readback"&&
    binaries.has(row.path)&&eq(binaries.get(row.path),p(row)),"no missing original except explicit native-qualified binary "+row.path);
   nativeOnly.push({path:row.path,...p(row)});continue;
  }
  need(artifact&&typeof artifact==="object"&&Object.keys(artifact).length===1,"one lossless original representation "+row.path);
  if(typeof artifact.text==="string"){
   need(!binaries.has(row.path)&&eq(pin(artifact.text),p(row)),"whole original UTF8 text "+row.path);texts.set(row.path,artifact.text);
  }else{
   need(typeof artifact.base64==="string"&&artifact.base64.length<=Math.ceil(row.bytes/3)*4,"bounded original binary representation "+row.path);
   const raw=B.b64decode(artifact.base64);need(eq(B.pinBytes(raw),p(row)),"whole original binary "+row.path);
   need(binaries.has(row.path),"UTF8 artifacts must retain whole original text "+row.path);
  }
 }

 need(total===manifest.output_total_bytes&&total<=96*1024*1024,"original full output aggregate bound");
 need(Object.keys(input.artifacts).every(k=>rows.has(k)),"no unlisted artifacts supplied as evidence");
 const used=new Set(binaries.keys());
 for(const [path,value]of binaries)need(rows.has(path)&&eq(p(rows.get(path)),value),"complete qualified binary declared "+path);
 const textFile=path=>{need(texts.has(path),"complete required original "+path);used.add(path);return texts.get(path);};
 const sameText=(path,text)=>need(textFile(path)===text,"whole exact original "+path);
 sameText("INPUT.json",request.stdin);sameText("CARRIER.py",request.args[3]);sameText("RESULT.json",input.result);
 sameText("JEMALLOC_CONFIRMATION.py",cfg.allocator_parser.content);sameText("CARGO_RUSTC_WRAPPER.py",cfg.cargo_rustc_wrapper.content);
 for(const row of cfg.baseline_sources.concat(cfg.support))sameText("original/"+row.path,row.content);
 for(const arm of ["control","after"])for(const row of cfg.expected_sources[arm]){
  const source=(arm==="control"?cfg.control_payloads:cfg.payloads).concat(cfg.baseline_sources).find(x=>x.path===row.path);
  sameText(arm+"/"+row.path,source.content);
 }
 for(const row of cfg.support)sameText("after/"+row.path,row.content);
 for(const row of cfg.payloads)sameText("formatted/"+row.path,row.content);
 for(const row of cfg.dependency_sources.concat([cfg.dependency_workspace_manifest]))sameText("dependency_workspace/"+row.path,row.content);
 const lock=textFile("DEPENDENCIES.RESOLVED.lock");sameText("dependency_workspace/codex-rs/Cargo.lock",lock);
 need(eq(result.tools_before,cfg.fixed_tools)&&eq(result.tools_after,cfg.fixed_tools)&&
  eq(result.compile_tools_before,cfg.compiler_tools)&&eq(result.compile_tools_after,cfg.compiler_tools),"whole pinned tools before/after");
 need(eq(result.cargo_tool_before,result.cargo_tool_after)&&result.cargo_tool_before.requested===cfg.compiler_policy.bin+"/cargo"&&
  result.cargo_tool_before.resolved===result.cargo_tool_before.requested,"same actual direct Cargo executable");
 const wrapper=result.cargo_rustc_wrapper_before;
 need(eq(p(wrapper),p(cfg.cargo_rustc_wrapper))&&wrapper.requested===cfg.root+"/CARGO_RUSTC_WRAPPER.py"&&
  wrapper.resolved===wrapper.requested&&wrapper.mode===448&&wrapper.uid>0&&
  eq(wrapper,result.cargo_rustc_wrapper_after_build),"same whole private executable wrapper");
 need(eq(result.source_before,result.after_tests)&&eq(result.after_tests,result.after_fmt),"all tested source postimages equal");
 for(const arm of ["control","after"])need(eq(result.source_before[arm],cfg.expected_sources[arm].map(x=>({path:x.path,...p(x)}))),
  "exact native tested view "+arm);
 const dependencySources=cfg.dependency_sources.concat([cfg.dependency_workspace_manifest]).map(x=>({path:x.path,...p(x)}));
 need(eq(result.dependency_sources_before,dependencySources)&&eq(result.dependency_sources_after,dependencySources)&&
  eq(result.dependency_lock_seed,p(cfg.dependency_lock_seed)),"actual complete dependency source before/after and original lock seed");
 need(eq(result.changed_before_tests,cfg.payloads.map(x=>x.path).sort())&&result.format_exit_code===0,"one exact product change and real fmt0");
 const expectedLabels=["tool_version_0","tool_version_1","tool_version_2","tool_version_3","tool_version_4","tool_version_5","tool_version_6",
  "git_007","git_008","git_009","git_010","git_011","git_012","git_013","git_014",
  "cargo_version","cargo_offline_metadata","cargo_actual_library_build","compile_control_parameter_bounds","list_control_parameter_bounds",
  "compile_after_parameter_bounds","list_after_parameter_bounds","rust_control_00","rust_control_01","rust_control_02",
  "rust_after_00","rust_after_01","rust_after_02","git_028","git_029","required_fmt","git_031","git_032"];
 need(eq(result.commands.map(x=>x.label),expectedLabels),"all33 exact actual commands; no post-format tests");
 const commands=new Map();
 for(const row of result.commands){
  need(!commands.has(row.label)&&row.timed_out===false&&row.output_limit_exceeded===false&&row.issue===null&&
   Number.isFinite(row.wall_seconds)&&0<=row.wall_seconds&&row.timeout_seconds<=30,
   "actual command completion "+row.label);commands.set(row.label,row);
  for(const channel of ["stdout","stderr"])need(eq(pin(textFile(row[channel].path)),p(row[channel])),"whole command log "+row.label+" "+channel);
  need(row.returncode===(["rust_control_01","rust_control_02"].includes(row.label)?101:0),"exact actual exit "+row.label);
 }
 const log=(label,channel="stdout")=>textFile(commands.get(label)[channel].path);
 need(log("cargo_version").startsWith("cargo 1.96.0 ")&&log("tool_version_4").startsWith("rustc 1.96.0 "),"observed fixed compiler releases");
 need(eq(commands.get("required_fmt").argv,["/home/qian-qi/.cargo/bin/just","fmt"])&&
  commands.get("required_fmt").cwd===cfg.root+"/after/codex-rs","actual required formatter invocation");

 const positiveInt=x=>Number.isSafeInteger(x)&&x>0;
 const memoryRows=[...result.commands.map(x=>x.memory_observation),result.memory_observation];
 let priorChild=0,priorParent=0;
 for(const [index,row]of memoryRows.entries()){
  need(row&&row.schema==="hepta.parameter-bounds.linux-memory-observation.v1"&&
   Number.isSafeInteger(row.parent_maxrss_kib)&&row.parent_maxrss_kib>=priorParent&&
   Number.isSafeInteger(row.reaped_children_maxrss_kib)&&row.reaped_children_maxrss_kib>=priorChild&&
   Array.isArray(row.parent_rlimit_as_bytes)&&row.parent_rlimit_as_bytes.length===2&&
   row.parent_rlimit_as_bytes.every(x=>Number.isSafeInteger(x)&&x>=-1)&&
   row.scope==="Linux cumulative largest reaped child and parent peak RSS in KiB; not a per-command peak, process-tree sum, virtual-memory usage, or measured cgroup peak.",
   "actual memory snapshot "+index);
  priorChild=row.reaped_children_maxrss_kib;priorParent=row.parent_maxrss_kib;
 }
 need(request.memory_max_bytes===536870912&&cfg.limits.child_address_space_bytes===1073741824&&
  cfg.limits.H_memory_max_bytes===536870912,"separate declared physical-accounting and virtual-AS budgets");
 const preflight=textFile("DEPENDENCIES.RESULT.json"),deps=parse(preflight),metadata=parse(log("cargo_offline_metadata"));
 need(eq(p(result.dependency_receipt),pin(preflight))&&deps.schema==="hepta.parameter-bounds.real-offline-dependencies.v1"&&
  eq(deps.metadata,pin(log("cargo_offline_metadata")))&&eq(deps.resolved_lock,pin(lock)),"whole actual offline preflight metadata/lock");
 need(pin(input.priorDependencies).git_blob==="ead143533316543d92560fc71147d6d7b2e62318","fixed actual v2 real-source preflight only");
 const oldDeps=parse(input.priorDependencies);
 need(eq(deps.registry_releases,oldDeps.registry_releases)&&eq(deps.resolved_lock,oldDeps.resolved_lock)&&
  deps.registry_release_count===9&&deps.registry_releases.length===9,"same nine original whole release/source receipts and resolved lock");
 for(const flag of ["archive_sha_matches_original_lock","source_bytes_match_original_archives","source_cache_extra_code_rejected"])
  need(deps[flag]===true,"actual preflight "+flag);
 need(deps.dependency_install_or_fetch_requested===false,"no dependency download or installation");
 need(metadata.version===1&&Array.isArray(metadata.packages)&&metadata.packages.length===11&&
  metadata.resolve&&metadata.resolve.nodes.length>=2&&metadata.resolve.nodes.length<=11,"actual complete two-local/nine-registry resolution");
 const packages=new Map(metadata.packages.map(x=>[x.id,x]));
 need(packages.size===11&&metadata.resolve.nodes.every(x=>packages.has(x.id)&&x.dependencies.every(y=>packages.has(y))),
  "complete unique actual resolved graph");
 const members=metadata.workspace_members.map(id=>packages.get(id)?.name).sort();
 need(eq(members,["codex-hepta-plasticity","codex-hepta-types"]),"both complete real local crates");
 const allowed=new Map(cfg.dependency_allowed_packages.map(x=>[x.name+"@"+x.version,x]));
 const libraryNames={ "codex-hepta-types":"codex_hepta_types","codex-hepta-plasticity":"codex_hepta_plasticity" };
 for(const pkg of metadata.packages){
  const allowance=allowed.get(pkg.name+"@"+pkg.version);
  need(allowance&&pkg.source===allowance.source,"actual original resolved dependency "+pkg.name);
  if(pkg.source===null){
   need(Object.hasOwn(libraryNames,pkg.name)&&deps.local_crate_ids[pkg.name]===pkg.id&&
    pkg.manifest_path===cfg.root+"/dependency_workspace/codex-rs/"+(pkg.name==="codex-hepta-types"?"hepta-types":"hepta-plasticity")+"/Cargo.toml",
    "actual local manifest/source "+pkg.name);
  }else{
   const receipt=deps.registry_releases.find(x=>x.name===pkg.name&&x.version===pkg.version);
   need(receipt&&receipt.source===pkg.source&&receipt.archive.sha256===allowance.checksum&&receipt.no_fetch_or_install===true&&
    receipt.source_root===pkg.manifest_path.slice(0,-"/Cargo.toml".length)&&
    receipt.archive_path.endsWith("/"+pkg.name+"-"+pkg.version+".crate")&&receipt.source_files.length>0,
    "actual original release identity "+pkg.name);
   const names=new Set();let bytes=0;
   for(const f of receipt.source_files){need(safePath(f.relative)&&!names.has(f.relative)&&Number.isSafeInteger(f.bytes)&&f.bytes>=0,
     "original release member "+pkg.name+"/"+f.relative);names.add(f.relative);bytes+=f.bytes;}
   need(bytes===receipt.source_total_bytes&&bytes<=33554432,"full release member byte sum "+pkg.name);
  }
 }
 const compiler=cfg.compiler_policy.bin+"/rustc",cargo=cfg.compiler_policy.bin+"/cargo",workspace=cfg.root+"/dependency_workspace/codex-rs";
 need(eq(commands.get("cargo_version").argv,[cargo,"--version"])&&
  eq(commands.get("cargo_offline_metadata").argv,[cargo,"metadata","--offline","--format-version","1","--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",workspace+"/Cargo.toml"])&&
  commands.get("cargo_offline_metadata").cwd===workspace,"actual fixed offline metadata invocation");
 need(eq(commands.get("cargo_actual_library_build").argv,[cargo,"build","--offline","--locked","--jobs","1","--lib","-p","codex-hepta-plasticity","--target","x86_64-unknown-linux-gnu","--message-format=json","--manifest-path",workspace+"/Cargo.toml"])&&
  commands.get("cargo_actual_library_build").cwd===workspace,"actual fixed complete real library build");
 const trace=textFile("CARGO_RUSTC_EXEC.jsonl"),forwards=trace.trim().split("\n").map(parse);
 need(I.utf8(trace).length<=1048576&&forwards.length>=1&&forwards.length<=64&&eq(pin(trace),result.cargo_rustc_forward_trace)&&
  eq(forwards,result.cargo_rustc_forwards),"whole original forwarding trace");
 for(const [index,f]of forwards.entries()){
  need(eq(Object.keys(f).sort(),["arguments","compiler","cwd","host","rlimit_as_bytes","schema"])&&
   f.schema==="hepta.parameter-bounds.cargo-rustc-forward.v2"&&f.compiler===compiler&&typeof f.host==="boolean"&&
   typeof f.cwd==="string"&&f.cwd.startsWith("/")&&Array.isArray(f.arguments)&&f.arguments.length>=1&&f.arguments.length<=260&&
   f.arguments.every(x=>typeof x==="string")&&f.arguments.reduce((n,x)=>n+I.utf8(x).length,0)<=65664,
   "actual full compiler forwarding "+index);
  const args=f.arguments,options=[];
  for(let i=0;i<args.length;i++){if(args[i]==="-C"){need(i+1<args.length,"whole codegen pair "+index+"/"+i);options.push(args[i+1]);}
   else if(args[i].startsWith("-C")&&args[i].length>2)options.push(args[i].slice(2));}
  need(options.includes("linker=/usr/bin/cc")&&options.includes("link-arg=-Wl,--threads=1")&&
   options.every(x=>!x.startsWith("linker=")||x==="linker=/usr/bin/cc")&&options.every(x=>!x.includes("--threads=")||x==="link-arg=-Wl,--threads=1")&&
   f.host===!args.some(x=>x==="--target"||x.startsWith("--target=")),"real host/target one-thread linker "+index);
  need(Array.isArray(f.rlimit_as_bytes)&&f.rlimit_as_bytes.length===2&&f.rlimit_as_bytes.every(positiveInt)&&
   f.rlimit_as_bytes[0]<=f.rlimit_as_bytes[1]&&f.rlimit_as_bytes[1]<=1073741824,"actual bounded pre-exec AS "+index);
 }
 const resolve=(cwd,path)=>{const parts=(path.startsWith("/")?path:cwd+"/"+path).split("/"),out=[];
  for(const part of parts){if(!part||part===".")continue;if(part===".."){if(!out.length)throw Error("source escape");out.pop();}else out.push(part);}
  return "/"+out.join("/");};
 const forwardedSource=(f,source)=>f.arguments.some(a=>a.endsWith(".rs")&&resolve(f.cwd,a)===source);
 const hostPkg=metadata.packages.find(x=>x.name==="generic-array"),hostSources=hostPkg.targets.filter(t=>eq(t.kind,["custom-build"])).map(t=>t.src_path);
 need(hostSources.length===1&&forwards.some(f=>f.host&&hostSources.some(x=>forwardedSource(f,x))),"actual generic-array host source forwarded");
 const messages=log("cargo_actual_library_build").trim().split("\n").map(parse),finished=messages.filter(x=>x.reason==="build-finished");
 need(finished.length===1&&finished[0].success===true,"real build-finished true");
 need(messages.some(x=>x.reason==="build-script-executed"&&x.package_id===hostPkg.id),"real host build script executed");
 const actualArtifacts=new Map(),localLibraries=new Map();
 for(const message of messages.filter(x=>x.reason==="compiler-artifact")){
  need(packages.has(message.package_id)&&forwards.some(f=>forwardedSource(f,message.target.src_path)),"actual source-backed compiler artifact "+message.target.name);
  for(const absolute of message.filenames){
   need(absolute.startsWith(cfg.root+"/cargo-target/")&&resolve("/",absolute)===absolute,"owned actual artifact "+absolute);
   const path=absolute.slice(cfg.root.length+1);
   need(rows.has(path)&&binaries.has(path)&&eq(p(rows.get(path)),binaries.get(path)),"complete admitted artifact "+path);actualArtifacts.set(path,p(rows.get(path)));
  }
  const pkg=packages.get(message.package_id);
  if(Object.hasOwn(libraryNames,pkg.name)&&eq(message.target.kind,["lib"])){
   const libs=message.filenames.filter(x=>x.endsWith(".rlib"));
   need(libs.length===1&&message.profile.test===false&&!localLibraries.has(message.target.name),"one real production rlib "+pkg.name);
   localLibraries.set(message.target.name,libs[0].slice(cfg.root.length+1));
  }
 }
 need(localLibraries.size===2&&actualArtifacts.size===result.dependency_artifacts.length&&actualArtifacts.size<=64&&
  [...actualArtifacts.values()].reduce((n,x)=>n+x.bytes,0)<=67108864,"complete bounded dependency artifact set");
 for(const a of result.dependency_artifacts)need(actualArtifacts.has(a.path)&&eq(actualArtifacts.get(a.path),p(a)),"whole reported dependency artifact "+a.path);
 need(eq(Object.keys(result.real_libraries).sort(),["codex_hepta_plasticity","codex_hepta_types"]),"only two real library admissions");
 for(const [name,path]of localLibraries)need(result.real_libraries[name].path===path&&eq(p(result.real_libraries[name]),actualArtifacts.get(path)),"actual admitted local library "+name);
 const directories=[...new Set([...actualArtifacts.keys()].filter(x=>x.endsWith(".rlib")).map(x=>cfg.root+"/"+x.slice(0,x.lastIndexOf("/"))))].sort();
 need(directories.length>0&&directories.length<=64&&eq(result.dependency_search_directories,directories),"all and only actual admitted rlib search paths");

 const suite=cfg.rust_suites[0];
 need(cfg.rust_suites.length===1&&suite.name==="parameter_bounds"&&suite.tests.length===5&&result.rust_binaries.length===2,"complete real target test module collection");
 for(const arm of ["control","after"]){
  const binary=result.rust_binaries.find(x=>x.arm===arm&&x.suite===suite.name),path="bin/"+arm+"-"+suite.name;
  need(binary&&binary.path===path&&eq([...binary.collected_ids].sort(),[...suite.tests].sort()),"actual complete test binary "+arm);
  const args=[compiler,"--edition=2024","--test","-C","debuginfo=0","-C","opt-level=0","-C","codegen-units=1","-C","linker=/usr/bin/cc","-C","link-arg=-Wl,--threads=1",
   "--extern","codex_hepta_types="+cfg.root+"/"+result.real_libraries.codex_hepta_types.path,
   "--extern","codex_hepta_plasticity="+cfg.root+"/"+result.real_libraries.codex_hepta_plasticity.path];
  for(const directory of directories)args.push("-L","dependency="+directory);
  args.push(cfg.root+"/"+arm+"/"+suite.source,"-o",cfg.root+"/"+path);
  need(eq(commands.get("compile_"+arm+"_parameter_bounds").argv,args)&&commands.get("compile_"+arm+"_parameter_bounds").cwd===cfg.root+"/"+arm,
   "actual real-library test compile "+arm);
  need(eq(commands.get("list_"+arm+"_parameter_bounds").argv,[cfg.root+"/"+path,"--list","--format","terse"])&&
   commands.get("list_"+arm+"_parameter_bounds").cwd===cfg.root+"/"+arm,"actual test collection invocation "+arm);
  const ids=[...log("list_"+arm+"_parameter_bounds").matchAll(/^(.+): test$/gm)].map(x=>x[1]);
  need(ids.length===5&&new Set(ids).size===5&&eq([...ids].sort(),[...suite.tests].sort())&&eq(ids,binary.collected_ids),
   "five actual native collected IDs "+arm);
 }
 need(Array.isArray(result.rust_tests)&&result.rust_tests.length===6,"six selected actual test methods");
 const testResults=[];
 for(const [arm,index]of [["control",0],["control",1],["control",2],["after",0],["after",1],["after",2]]){
  const spec=cfg.rust_tests[index],label="rust_"+arm+"_"+String(index).padStart(2,"0"),negative=arm==="control"&&spec.negative;
  const cmd=commands.get(label),record=result.rust_tests[testResults.length],raw=log(label),stderr=log(label,"stderr");
  need(eq(cmd.argv,[cfg.root+"/bin/"+arm+"-parameter_bounds","--exact",spec.id,"--nocapture","--test-threads=1","--color","never"])&&cmd.cwd===cfg.root+"/"+arm,
   "exact actual selected method "+label);
  const all=[...raw.matchAll(/^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;/gm)];
  const expected=negative?["FAILED","0","1","0","0","4"]:["ok","1","0","0","0","4"];
  need(all.length===1&&eq(all[0].slice(1),expected)&&raw.split("\n").includes("test "+spec.id+" ... "+(negative?"FAILED":"ok")),
   "actual one method /4 filtered /0 skipped "+label);
  need(eq(record,{arm,id:spec.id,suite:spec.suite,label,negative,actual_exit_code:negative?101:0,summary:expected,sentinel_confirmed:negative}),
   "native method receipt matches raw logs "+label);
  if(negative)need(stderr.includes("panicked at")&&stderr.includes(spec.id)&&spec.sentinels.every(x=>stderr.includes(x)),
   "specific old semantic Rust101 panic "+label);
  testResults.push({arm,id:spec.id,label,exit:cmd.returncode,passed:negative?0:1,failed:negative?1:0,filtered:4,ignored:0,semantic_witness:negative});
 }
 const allocatorLabels=["tool_version_4","compile_control_parameter_bounds","compile_after_parameter_bounds"];
 need(eq(result.compiler_allocator_confirmations.map(x=>x.label),allocatorLabels),"exact three newly observed allocator admissions");
 const fixtures={source_pin:pin(cfg.allocator_parser.content),literal_MALLOC_CONF:cfg.compiler_allocator.value,cases:[],case_count:3,positive_count:3,negative_count:0};
 for(const r of result.compiler_allocator_confirmations){
  const raw=log(r.label,"stderr");
  need(eq(p(r.stderr),pin(raw))&&r.stderr.path===r.label+".stderr"&&r.schema==="CE01.jemalloc-confirmation.v1"&&
   positiveInt(r.complete_startup_blocks)&&r.source_records===5*r.complete_startup_blocks&&
   r.option_records>=4*r.complete_startup_blocks&&r.raw_stderr_bytes===I.utf8(raw).length&&
   r.every_environment_source_exact===true&&r.every_later_source_explicitly_empty===true&&
   r.compiler_success_or_memory_fit_inferred===false&&
   eq(r.required_effective_options,{abort_conf:"true",confirm_conf:"true",narenas:"1",retain:"false"}),"actual full allocator record "+r.label);
  fixtures.cases.push({name:r.label,raw_text:raw,input_kind:"bytes_utf8",expected_pass:true,
   expected_blocks:r.complete_startup_blocks,expected_options:r.option_records,input_pin:pin(raw)});
 }
 const allocatorResult=new Function(allocatorSource+";return checkJemallocFixtures;")()(fixtures,cfg.allocator_parser.content,pin);
 need(allocatorResult.all_passed===true&&allocatorResult.positive_cases===3&&allocatorResult.negative_cases===0,"independent full actual allocator grammar");
 const reused=result.allocator_parser_reused_qualification;
 need(eq(reused.source,pin(cfg.allocator_parser.content))&&eq(reused.prior,cfg.allocator_prior_qualification)&&
  reused.fixture_cases_rerun===0&&reused.parameter_bounds_methods_counted===0,"reuse prior35 qualification without inflating new test count");
 const tools=[...Object.keys(cfg.fixed_tools),...Object.keys(cfg.compiler_tools)];
 need(tools.length===7,"exact actual preexisting tool closure");
 for(const [index,path]of tools.entries())need(eq(commands.get("tool_version_"+index).argv,[path,"--version"])&&
  commands.get("tool_version_"+index).cwd===cfg.root,"actual existing tool version "+index);
 const gitPrefix=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false","-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false","-c","gc.auto=0","-c","user.name=Hepta Native Fixture","-c","user.email=native-fixture@example.invalid","-C",cfg.root+"/after"];
 const gitArgs={
  git_007:["init","--quiet","--template=","--initial-branch=fixture"],git_008:["add","--all"],
  git_009:["commit","--quiet","-m","fixed main parameter module, real test hook and formatter subset"],
  git_010:["rev-parse","HEAD"],git_011:["rev-parse","HEAD^{tree}"],git_012:["status","--porcelain=v1","--untracked-files=all"],
  git_013:["diff","--name-only","--no-renames","-z","HEAD","--"],git_014:["ls-files","--others","--exclude-standard","-z"],
  git_028:["diff","--name-only","--no-renames","-z","HEAD","--"],git_029:["ls-files","--others","--exclude-standard","-z"],
  git_031:["diff","--name-only","--no-renames","-z","HEAD","--"],git_032:["ls-files","--others","--exclude-standard","-z"]};
 for(const [label,args]of Object.entries(gitArgs))need(eq(commands.get(label).argv,[...gitPrefix,...args])&&commands.get(label).cwd===cfg.root,"exact private Git "+label);
 need(/^[0-9a-f]{40}$/.test(result.fixture_baseline_commit)&&log("git_010")===result.fixture_baseline_commit+"\n"&&
  /^[0-9a-f]{40}$/.test(result.fixture_baseline_tree)&&log("git_011")===result.fixture_baseline_tree+"\n"&&log("git_012")==="","actual clean baseline commit/tree");
 for(const [label,next]of [["git_013","git_014"],["git_028","git_029"],["git_031","git_032"]]){
  const changed=[...new Set((log(label)+"\0"+log(next)).split("\0").filter(Boolean))].sort();
  need(eq(changed,cfg.payloads.map(x=>x.path).sort()),"actual exact source changes "+label+"/"+next);
 }
 for(const row of result.commands)for(const channel of ["stdout","stderr"])
  need(row[channel].path===row.label+"."+channel,"fixed original log path "+row.label+" "+channel);
 need(result.formatted_sources.length===cfg.payloads.length,"all formatted payload copies");
 for(const row of result.formatted_sources){
  const source=cfg.payloads.find(x=>"formatted/"+x.path===row.path);
  need(source&&eq(p(row),p(source))&&eq(p(rows.get(row.path)),p(source)),"actual formatter bytes remain tested "+row.path);
 }
 need(used.size===rows.size&&[...rows.keys()].every(x=>used.has(x)),"entire actual manifest inventory accounted for");
 need(Number.isFinite(result.reaped_children_cpu_seconds)&&result.reaped_children_cpu_seconds>=0&&
  Number.isFinite(result.parent_cpu_seconds)&&result.parent_cpu_seconds>=0,"actual finite CPU observations");
 return {schema:"hepta.R24.parameter-bounds.v3.actual-acceptance.v1",accepted:true,checks:checks.length,check_names:checks,
  actual_job:job.id,launch_reused:launch.reused,request:pin(input.request),input:pin(request.stdin),carrier:pin(request.args[3]),
  actual_result:pin(input.result),actual_manifest:pin(input.manifest),H_launch:pin(input.launch),H_status:pin(input.status),H_output:pin(input.output),
  inventory:{files:rows.size,bytes:total,whole_text_files:texts.size,whole_received_binary_files:binaries.size-nativeOnly.length,
   native_postformat_readback_only:nativeOnly},
  actual_dependencies:{registry_release_count:9,metadata_packages:11,compiler_forward_records:forwards.length,
   real_libraries:result.real_libraries,artifact_count:actualArtifacts.size,whole_trace:pin(trace),
   actual_preexec_AS_pairs:[...new Map(forwards.map(x=>[JSON.stringify(x.rlimit_as_bytes),x.rlimit_as_bytes])).values()]},
  selected_methods:{old_positive:1,old_semantic_negative:2,after_positive:3,per_method_filtered:4,ignored_or_skipped:0,rows:testResults},
  allocator:{actual_stderr_count:3,independent_grammar_checks:allocatorResult.checks,complete_blocks:result.compiler_allocator_confirmations.map(x=>({label:x.label,blocks:x.complete_startup_blocks})),prior_fixture35_not_rerun:true},
  format:{exit_code:0,all_tested_source_views_unchanged:true,tests_after_format:0,formatted_sources:result.formatted_sources},
  memory_observation:result.memory_observation,wall_seconds:result.wall_seconds_before_publication,
  scope:"Independent JavaScript replay of complete actual native reports/logs/source bindings, real dependency receipts, Rust harness counters and allocator grammar. No recompilation or model execution.",
  boundary:nativeOnly.length?"Listed binary artifacts were not copied/rebuilt here: identities are admitted only from the pinned successfully executed native carrier's whole stable reads before and after tests/fmt. All textual original evidence was fully received. External registry archive/source bytes were checked by that real native preflight and matched the earlier actual full source receipts; they were not all copied by this verifier.":"All manifest bytes were fully received and hash-checked; no binary was rebuilt here. External registry archive/source verification remains a claim of the pinned successful native preflight, compared with prior actual receipts.",
  canonical_product_push:"Not performed or authorized by this verifier; ROOT must compare the current canonical source before applying the already tested patch."};
}
