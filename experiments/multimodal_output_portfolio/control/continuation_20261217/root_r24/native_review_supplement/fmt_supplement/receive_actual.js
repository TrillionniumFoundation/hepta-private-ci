function makeR24SupplementFmtReceiver(I,frozen) {
 "use strict";
 if(!frozen||frozen.schema!=="hepta.R24.supplemental.fmt-receiver-binding.v1"||
    !/^[a-z0-9][a-z0-9-]{0,31}$/.test(frozen.batch_id)||!Array.isArray(frozen.requests)||
    frozen.requests.length<1||frozen.requests.length>16)throw Error("pre-execution frozen receiver binding required");
 const REQUESTS=frozen.requests,INPUTS=frozen.inputs,COUNTS=frozen.counts,BYTES=frozen.bytes,SELECTED=frozen.selected;
 const LIST=frozen.source_list.git_blob,CARRIER="86a08a80bfc7ce872256da4db00d8616c6ef2a50";
 if(![INPUTS,COUNTS,BYTES,SELECTED].every(x=>Array.isArray(x)&&x.length===REQUESTS.length)||
    !COUNTS.every(x=>Number.isInteger(x)&&x>=1&&x<=74)||!BYTES.every(x=>Number.isSafeInteger(x)&&x>=0)||
    !SELECTED.every((x,i)=>Number.isInteger(x)&&x>=0&&x<=COUNTS[i])||
    COUNTS.reduce((a,b)=>a+b,0)!==frozen.total_count||BYTES.reduce((a,b)=>a+b,0)!==frozen.total_bytes)
   throw Error("complete bounded frozen counts");
 const DEP="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/parameter_request_bounds/native_v3/actual/dependency_workspace/";
 const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
 const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
 const p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob}),pin=s=>I.pinText(s);
 const safe=x=>typeof x==="string"&&x.length>0&&!x.startsWith("/")&&!x.includes("\\")&&!/[\u0000-\u001f\u007f]/.test(x)&&x.split("/").every(y=>y&&y!=="."&&y!==".."&&y!==".git");
 function prepare(input,need) {
  need(input&&typeof input==="object"&&typeof input.request==="string"&&typeof input.result==="string"&&typeof input.manifest==="string","whole request/result/manifest text");
  const request=JSON.parse(input.request),cfg=JSON.parse(request.stdin),part=cfg.part,result=JSON.parse(input.result),manifest=JSON.parse(input.manifest);
  need(Number.isInteger(part)&&part>=0&&part<REQUESTS.length&&cfg.schema==="hepta.R24.supplemental.fmt-input.v1"&&cfg.batch_id===frozen.batch_id,"fixed supplemental part");
  need(eq(pin(input.request),p(REQUESTS[part]))&&eq(pin(request.stdin),p(INPUTS[part]))&&pin(request.args[3]).git_blob===CARRIER&&eq(pin(request.args[3]),p(frozen.carrier)),"frozen whole request/input/carrier");
  need(eq(pin(cfg.source_list.content),p(frozen.source_list))&&pin(cfg.source_list.content).git_blob===LIST,"frozen complete source list");
  need(request.host==="rog"&&request.executable==="/usr/bin/python3"&&request.cwd==="/"&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===100&&eq(request.env,{PYTHONDONTWRITEBYTECODE:"1",PYTHONNOUSERSITE:"1"})&&eq(request.args.slice(0,3),["-I","-B","-c"])&&request.args.length===5&&request.args[4]===pin(request.stdin).sha256,"same original native request profile");
  need(eq(cfg.limits,{work_seconds:80,publication_seconds:95,H_timeout_seconds:100,child_cpu_soft:40,child_cpu_hard:41,memory_bytes:536870912,child_file_size:16777216,child_open_files:256,H_cpu_quota_percent:100,H_nice:15}),"same original resource limits");
  const inventory=JSON.parse(cfg.source_list.content),allPaths=inventory.files.map(x=>x.path);
  need(inventory.schema==="hepta.R24.source-format-input-list.v1"&&inventory.count===frozen.total_count&&inventory.files.length===frozen.total_count&&inventory.total_bytes===frozen.total_bytes&&Array.isArray(cfg.partitions)&&cfg.partitions.length===REQUESTS.length,"whole inventory and partition binding");
  need(eq([...cfg.partitions.flat()].sort(),[...allPaths].sort())&&new Set(cfg.partitions.flat()).size===allPaths.length,"complete disjoint partition paths");
  const parts=cfg.partitions.map(paths=>inventory.files.filter(r=>paths.includes(r.path)));
  need(eq(parts.map(x=>x.map(r=>r.path)),cfg.partitions)&&eq(parts.map(x=>x.length),COUNTS)&&eq(parts.map(x=>x.reduce((n,r)=>n+r.bytes,0)),BYTES)&&eq(parts.map(x=>x.filter(r=>r.path.endsWith(".rs")).length),SELECTED),"exact frozen partition layout");
  need(eq(cfg.files.map(({content,...row})=>row),parts[part])&&cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r24-fmt-supplement-"+frozen.batch_id+"-part"+String(part).padStart(2,"0")+"-v1","exact selected files and fresh root");
  need(cfg.files.length===COUNTS[part]&&cfg.files.reduce((a,b)=>a+b.bytes,0)===BYTES[part],"fixed subset count and bytes");
  need(manifest.schema==="hepta.R24.supplemental.fmt-manifest.v1"&&manifest.batch_id===frozen.batch_id&&manifest.part===part&&Array.isArray(manifest.files)&&manifest.files.length<=256,"bounded same-part manifest");
  const cache=new Map(),supplied=new Set();
  function remember(text,key) {
   need(typeof text==="string","full UTF8 content, never pin-only");
   const identity=pin(text);
   if(key!==undefined){need(key===identity.git_blob,"whole cached original identity");supplied.add(key);}
   need(!cache.has(identity.git_blob)||cache.get(identity.git_blob)===text,"same Git identity has same full content");
   cache.set(identity.git_blob,text);return identity;
  }
  remember(input.result);remember(request.stdin);remember(request.args[3]);remember(cfg.source_list.content);remember("");
  for(const row of cfg.files.concat(cfg.support)){need(eq(pin(row.content),p(row)),"whole frozen inline original "+row.path);remember(row.content);}
  need(input.blobs===undefined||(input.blobs&&typeof input.blobs==="object"&&!Array.isArray(input.blobs)),"optional full original content map");
  for(const [key,text] of Object.entries(input.blobs||{}))remember(text,key);
  const rows=new Map(),missing=new Map();let total=0;
  for(const row of manifest.files){
   need(safe(row.path)&&!rows.has(row.path)&&Number.isSafeInteger(row.bytes)&&row.bytes>=0&&row.bytes<=16777216&&/^[0-9a-f]{64}$/.test(row.sha256)&&/^[0-9a-f]{40}$/.test(row.git_blob),"ordinary whole manifest member "+row.path);
   rows.set(row.path,row);total+=row.bytes;
   if(cache.has(row.git_blob))need(eq(pin(cache.get(row.git_blob)),p(row)),"complete available original "+row.path);
   else{
    if(!missing.has(row.git_blob))missing.set(row.git_blob,{...p(row),paths:[]});
    const v=missing.get(row.git_blob);need(eq(p(v),p(row)),"same missing identity agrees");v.paths.push(row.path);
   }
  }
  need(total===manifest.output_total_bytes&&total<=4*1024*1024,"complete declared total at most4MiB");
  need(eq(p(rows.get("RESULT.json")||{}),pin(input.result)),"manifest whole RESULT binding");
  return {request,cfg,part,result,manifest,cache,rows,missing,supplied,total};
 }
 function plan(input) {
  let checks=0;const need=(v,k)=>{if(!v)throw Error(k);checks++;},v=prepare(input,need);
  return {schema:"hepta.R24.supplemental.fmt-reception-plan.v1",part:v.part,source_gate:"Exact frozen packet identity only; this plan does not accept a native result.",
   manifest:pin(input.manifest),declared_files:v.rows.size,declared_bytes:v.total,missing_unique:[...v.missing.values()],
   missing_unique_bytes:[...v.missing.values()].reduce((a,b)=>a+b.bytes,0),available_full_unique:new Set([...v.rows.values()].filter(r=>v.cache.has(r.git_blob)).map(r=>r.git_blob)).size,
   maximum_chunk_bytes:65536,require_one_stable_version_per_native_file:true,checks};
 }
 function patchPairs(diff,pairs,need) {
  if(pairs.length===0){need(diff==="","empty complete diff iff unchanged");return;}
  need(diff.endsWith("\n"),"complete unified diff terminator");
  const lines=diff.match(/[^\n]*\n/g)||[];let i=0;
  const split=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
  for(const pair of pairs){
   need(lines[i++]==="--- a/"+pair.path+"\n"&&lines[i++]==="+++ b/"+pair.path+"\n","exact unified headers "+pair.path);
   const old=split(pair.before),out=[];let at=0,hunks=0;
   while(i<lines.length&&lines[i].startsWith("@@ ")){
    const m=/^@@ -([0-9]+)(?:,([0-9]+))? \+([0-9]+)(?:,([0-9]+))? @@\n$/.exec(lines[i++]);
    need(Boolean(m),"ordinary unified hunk");const a=Number(m[1]),an=m[2]===undefined?1:Number(m[2]),b=Number(m[3]),bn=m[4]===undefined?1:Number(m[4]);
    need([a,an,b,bn].every(Number.isSafeInteger)&&an>=0&&bn>=0,"bounded integer diff range");
    const oldAt=an===0?a:a-1,newAt=bn===0?b:b-1;
    need(oldAt>=at&&oldAt<=old.length&&newAt>=0,"nonoverlapping original hunk");
    out.push(...old.slice(at,oldAt));at=oldAt;need(out.length===newAt,"matching new hunk location");
    let read=0,written=0;
    while(read<an||written<bn){
     need(i<lines.length,"complete hunk body");const line=lines[i++],mark=line[0];need(mark===" "||mark==="+"||mark==="-","ordinary diff body");
     let body=line.slice(1);
     if(lines[i]==="\\ No newline at end of file\n"){need(body.endsWith("\n"),"newline marker follows line");body=body.slice(0,-1);i++;}
     if(mark!="+"){need(at<old.length&&old[at]===body,"exact original hunk line "+pair.path);at++;read++;}
     if(mark!="-"){out.push(body);written++;}
     need(read<=an&&written<=bn,"hunk does not exceed declared range");
    }
    need(read===an&&written===bn,"exact old/new hunk counts");hunks++;
   }
   need(hunks>0,"changed file has hunks");out.push(...old.slice(at));
   need(out.join("")===pair.after,"full patch reconstructs formatted original "+pair.path);
  }
  need(i===lines.length,"no omitted or extra diff sections");
 }
 function verify(input) {
  let checks=0;const need=(v,k)=>{if(!v)throw Error(k);checks++;};
  const v=prepare(input,need),{request,cfg,part,result,manifest,cache,rows,total}=v;
  need(v.missing.size===0,"all manifest originals must be present as complete UTF8 content");
  need(typeof input.launch==="string"&&typeof input.status==="string"&&typeof input.output==="string","whole original H launch/status/output");
  const launch=JSON.parse(input.launch),status=JSON.parse(input.status),output=JSON.parse(input.output),job=launch.job;
  need(job&&launch.audit_recorded===true&&job.host===request.host&&job.cwd===request.cwd&&job.executable===request.executable&&eq(job.args,request.args)&&job.idempotency_key===request.idempotency_key&&eq([...job.env_keys].sort(),Object.keys(request.env).sort())&&job.launch_state==="launched"&&job.launch_error===null,"actual launch visible fields bind exact request");
  need(launch.launch.ok===true&&job.id===status.job_id&&job.id===output.job_id,"same actual native job");
  need(launch.reused===false||(launch.reused===true&&typeof input.expectedJob==="string"&&input.expectedJob===job.id),"fresh launch or explicit same-known-job reconciliation");
  if(input.expectedJob!==undefined)need(input.expectedJob===job.id,"ROOT independently known job");
  need(status.audit_recorded===true&&status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&status.cancelled===false&&status.automatic_retry===false&&status.output_complete===true&&status.output_durable===true&&status.terminal_publication_confirmed===true&&output.audit_recorded===true,"successful durable complete H terminal");
  for(const name of ["stdout","stderr"]){
   const row=output[name];need(row&&typeof row.text==="string","whole H text channel");const raw=I.utf8(row.text);
   need(row.offset===0&&row.eof===true&&row.size===raw.length&&row.next_offset===raw.length&&row.bytes_hex===Array.from(raw,x=>x.toString(16).padStart(2,"0")).join(""),"whole original H "+name);
   need(status.log_truncated[name]===false&&status.log_errors[name]===null&&status.log_synced[name]===true&&status.log_bytes[name].seen===raw.length&&status.log_bytes[name].stored===raw.length,"untruncated durable H "+name);
  }
  need(output.stderr.text===""&&output.stdout.text.trim().split("\n").length===1,"single complete terminal publication");
  const pub=JSON.parse(output.stdout.text);
  need(pub.root===cfg.root&&pub.exit_code===0&&pub.required_fmt_completed===true&&pub.result.path==="RESULT.json"&&pub.manifest.path==="MANIFEST.json"&&eq(p(pub.result),pin(input.result))&&eq(p(pub.manifest),pin(input.manifest)),"actual terminal binds whole RESULT/MANIFEST");
  need(result.schema==="hepta.R24.supplemental.fmt-result.v1"&&result.batch_id===frozen.batch_id&&result.part===part&&result.root===cfg.root&&eq(result.input,pin(request.stdin))&&eq(result.source_list,pin(cfg.source_list.content))&&eq(result.partition_counts,COUNTS)&&eq(result.partition_bytes,BYTES),"actual exact source and partition");
  for(const k of ["required_fmt_completed","all_differences_disclosed","original_publication_bytes_preserved","completion_not_universal_format_or_science_pass"])need(result[k]===true,"completed native "+k);
  need(result.exit_code===0&&result.error===undefined&&result.tests_rerun===false&&result.new_model_calls===0&&result.package_installs===0&&result.upstream_refs_changed===false&&result.ROOT_acceptance_pending===true,"native successful formatting-only scope");
  need(Number.isFinite(result.wall_seconds_before_publication)&&result.wall_seconds_before_publication>=0&&result.wall_seconds_before_publication<=80&&Number.isFinite(manifest.publication_wall_seconds)&&manifest.publication_wall_seconds>=result.wall_seconds_before_publication&&manifest.publication_wall_seconds<=95,"actual original total deadlines");
  for(const k of ["required_fmt_completed","all_differences_disclosed","all_fixed_source_bytes_unchanged","publication_difference_review_required","tests_rerun"])need(manifest[k]===result[k],"manifest/result flag "+k);
  need(manifest.not_a_strong_sandbox_or_filesystem_quota_claim===true,"no excess sandbox claim");
  const expectedPaths=new Set(["INPUT.json","SOURCE_LIST.json","CARRIER.py","FORMAT_SELECTION.json","FORMAT.diff","RESULT.json"]);
  const used=new Set(),get=path=>{need(rows.has(path),"manifest declares "+path);used.add(path);return cache.get(rows.get(path).git_blob);};
  const exact=(path,text)=>need(get(path)===text,"whole exact original "+path);
  exact("INPUT.json",request.stdin);exact("CARRIER.py",request.args[3]);exact("SOURCE_LIST.json",cfg.source_list.content);exact("RESULT.json",input.result);
  for(const row of cfg.support){expectedPaths.add("support/"+row.path);exact("support/"+row.path,row.content);}
  const before={},after={},formatted=[],changed=[],pairs=[];
  for(const row of cfg.files){
   const bp="before/"+row.path,ap="formatted/"+row.path;expectedPaths.add(bp);expectedPaths.add(ap);exact(bp,row.content);
   const text=get(ap);before[row.path]=p(row);after[row.path]=pin(text);formatted.push({path:ap,...pin(text)});
   if(text!==row.content){changed.push({path:row.path,role:row.role,before:p(row),after:pin(text)});pairs.push({path:row.path,before:row.content,after:text});}
  }
  need(eq(result.before_fmt,before)&&eq(result.original_source_after,before)&&eq(result.after_fmt,after)&&eq(result.formatted_sources,formatted)&&eq(result.format_differences,changed),"full source before/after/difference records");
  need(result.all_fixed_source_bytes_unchanged===(changed.length===0)&&result.publication_difference_review_required===(changed.length>0)&&pub.all_fixed_source_bytes_unchanged===(changed.length===0),"completion differs from byte invariance and publication review");
  need(eq(p(result.format_diff),pin(get("FORMAT.diff")))&&result.format_diff.path==="FORMAT.diff","whole actual unified diff identity");
  patchPairs(get("FORMAT.diff"),pairs,need);
  const paths=cfg.files.map(x=>x.path),rust=paths.filter(x=>x.endsWith(".rs")).sort(),excluded=paths.filter(x=>!x.endsWith(".rs"));
  need(rust.length===SELECTED[part]&&eq(result.changed_before_fmt,[...paths].sort()),"actual selected paths and original changed routing");
  const rustCommands=[],contexts=[];
  for(const path of rust){
   let edition,cwd,manifestPath=null,workspace=null,basis;
   if(path.startsWith(DEP)){
    const crate=path.slice(DEP.length).split("/")[1];need(crate==="hepta-types"||crate==="hepta-plasticity","actual adjacent crate");
    manifestPath=DEP+"codex-rs/"+crate+"/Cargo.toml";workspace=DEP+"codex-rs/Cargo.toml";
    need(Object.hasOwn(before,manifestPath)&&Object.hasOwn(before,workspace),"complete preserved Cargo context");
    edition="2024";cwd=cfg.root+"/repo/"+manifestPath.slice(0,-"/Cargo.toml".length);basis="Actual preserved adjacent crate and workspace edition";
   }else{
    edition="2021";cwd=cfg.root+"/repo/"+path.slice(0,path.lastIndexOf("/"));basis="Actual frozen selector fallback in the isolated staged scope. ROOT separately binds upstream ancestor absence at publication_parent before freezing the request; this is not a production compile edition.";
   }
   rustCommands.push({argv:["rustfmt","--edition",edition,"--config","imports_granularity=Item,skip_children=true","--",cfg.root+"/repo/"+path],cwd});
   contexts.push({path,edition,manifest:manifestPath,workspace,basis});
  }
  const sel=result.formatter_selection;
  need(sel&&eq(sel.groups,rust.length?[{name:"Rust",commands:rustCommands}]:[])&&eq(sel.selected_paths,rust)&&eq(sel.contexts,contexts)&&eq(sel.excluded_paths,excluded)&&sel.no_excluded_language_formatting_claim===true&&sel.scope_not_full_repository_format===true,"actual unchanged selector and exact edition contexts");
  need(eq(JSON.parse(get("FORMAT_SELECTION.json")),sel),"whole selection artifact");
  for(const path of excluded)need(eq(after[path],before[path]),"excluded language remains unchanged "+path);
  need(eq(result.tools_before,cfg.tools)&&eq(result.tools_after,cfg.tools),"full actual pinned tools unchanged");
  const ga=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false","-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false","-c","gc.auto=0","-c","user.name=Hepta Native Fixture","-c","user.email=native-fixture@example.invalid","-C",cfg.root+"/repo"];
  const gitSpecs=[
   ["git_000",["init","--quiet","--template=","--initial-branch=fixture"]],
   ["git_001",["add","--all"]],
   ["git_002",["commit","--quiet","-m","fixed actual R24 formatter support only"]],
   ["git_003",["rev-parse","HEAD"]],["git_004",["rev-parse","HEAD^{tree}"]],
   ["git_005",["status","--porcelain=v1","--untracked-files=all"]],
   ["git_006",["diff","--name-only","--no-renames","-z","HEAD","--"]],
   ["git_007",["ls-files","--others","--exclude-standard","-z"]],
   ["required_fmt",null],
   ["git_009",["diff","--name-only","--no-renames","-z","HEAD","--"]],
   ["git_010",["ls-files","--others","--exclude-standard","-z"]]
  ],logs=new Map();
  need(Array.isArray(result.commands)&&eq(result.commands.map(x=>x.label),gitSpecs.map(x=>x[0])),"exact11 bounded commands; no tests or post-format scientific calls");
  for(let i=0;i<gitSpecs.length;i++){
   const row=result.commands[i],[label,args]=gitSpecs[i],fmt=args===null;
   need(eq(row.argv,fmt?["/home/qian-qi/.cargo/bin/just","fmt"]:ga.concat(args))&&row.cwd===(fmt?cfg.root+"/repo/codex-rs":cfg.root)&&row.timeout_seconds===(fmt?30:15),"exact command "+label);
   need(row.returncode===0&&row.issue===null&&row.timed_out===false&&row.output_limit_exceeded===false&&Number.isFinite(row.wall_seconds)&&row.wall_seconds>=0,"actual complete exit0 "+label);
   for(const name of ["stdout","stderr"]){
    const path=label+"."+name;expectedPaths.add(path);
    need(row[name].path===path&&eq(p(row[name]),pin(get(path)))&&row[name].bytes<=1024*1024,"complete bounded original log "+path);logs.set(path,get(path));
   }
  }
  need(result.format_exit_code===0,"real just fmt exit0");
  need(/^[0-9a-f]{40}$/.test(result.fixture_baseline_commit)&&logs.get("git_003.stdout")===result.fixture_baseline_commit+"\n"&&/^[0-9a-f]{40}$/.test(result.fixture_baseline_tree)&&logs.get("git_004.stdout")===result.fixture_baseline_tree+"\n"&&logs.get("git_005.stdout")==="","actual clean support baseline");
  for(const prefix of [["git_006","git_007"],["git_009","git_010"]]){
   need(logs.get(prefix[0]+".stdout")==="","tracked support unchanged in Git");
   const raw=logs.get(prefix[1]+".stdout");need(raw.endsWith("\0")&&eq(raw.slice(0,-1).split("\0").sort(),[...paths].sort()),"all untracked source paths preserved");
  }
  need(rows.size===2*COUNTS[part]+33&&eq([...rows.keys()].sort(),[...expectedPaths].sort()),"complete exact original file inventory");
  need(used.size===rows.size,"every original consumed from full contents");
  return {schema:"hepta.R24.supplemental.fmt-root-acceptance.v1",status:"COMPLETE_FORMATTING_EVIDENCE",part,job_id:job.id,
   original_pins:Object.fromEntries(["request","launch","status","output","result","manifest"].map(k=>[k,pin(input[k])])),
   required_fmt_completed:true,all_fixed_source_bytes_unchanged:changed.length===0,publication_difference_review_required:changed.length>0,
   scientific_or_historical_sources_automatically_replaced:false,full_repository_format_claim:false,
   source_paths:COUNTS[part],source_bytes:BYTES[part],selected_rust_paths:rust.length,excluded_paths:excluded.length,
   original_files:rows.size,original_total_bytes:total,whole_unique_contents:new Set([...rows.values()].map(r=>r.git_blob)).size,
   differences:changed,complete_diff:pin(get("FORMAT.diff")),commands:11,model_calls:0,tests_rerun:false,checks};
 }
 function verifyBatch(parts) {
  if(!Array.isArray(parts)||parts.length!==REQUESTS.length)throw Error("every frozen original formatter input required");
  const r=parts.map(verify).sort((a,b)=>a.part-b.part);
  if(!eq(r.map(x=>x.part),Array.from({length:REQUESTS.length},(_,i)=>i)))throw Error("one result per frozen part");
  const paths=parts.flatMap(x=>JSON.parse(JSON.parse(x.request).stdin).files.map(y=>y.path));
  if(paths.length!==frozen.total_count||new Set(paths).size!==frozen.total_count)throw Error("exact disjoint full source list");
  return {schema:"hepta.R24.supplemental.fmt-batch-acceptance.v1",batch_id:frozen.batch_id,source_list_git:LIST,parts:r,source_paths:frozen.total_count,source_bytes:frozen.total_bytes,
   selected_rust_paths:SELECTED.reduce((a,b)=>a+b,0),excluded_paths:frozen.total_count-SELECTED.reduce((a,b)=>a+b,0),all_required_fmt_completed:true,
   all_fixed_source_bytes_unchanged:r.every(x=>x.all_fixed_source_bytes_unchanged),
   publication_difference_review_required:r.some(x=>x.publication_difference_review_required),
   review_and_preserve_originals_before_any_publication_substitution:true,new_semantic_or_neural_qualification:false};
 }
 return {plan,verify,verifyBatch};
}
