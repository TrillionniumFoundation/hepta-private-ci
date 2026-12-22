function referenceHeadNativeReceiver(I, C) {
  "use strict";
  const ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-reference-head-rne-native-v1";
  const SCOPE="tools/research/reference_head_rne_v1";
  const JOB="1a29e1be6d5-d253-ae57";
  const INPUT={bytes:544064,sha256:"bb238e73d4ea78badf6e7f9f9159006a9611c37d3a09f3bbd6fd4cbf3593a902",git_blob:"de8cfa2dd3ee155cbac108f1ba9273ef3cdc9132"};
  const CARRIER={bytes:37584,sha256:"0516a078a8fa48a8ca7955bbc7eb0553725f1fc8763b44c6d20b3f710eddeea3",git_blob:"097f85e71de23e44f4bba6921a5c4dbf985439e7"};
  const REQUEST={bytes:600719,sha256:"e3fe7271dde4426fc38a6d868159f766ac37723d28d092120f036bc3e58a789f",git_blob:"100e1944168157b689c2ede2d5a43999a223d5d2"};
  const KEY="ndu-reference-head-rne-native-v1-0516a078a8fa-bb238e73d4ea";
  let checks=0;
  function need(ok,label){checks++;if(!ok)throw Error("reference-head receipt: "+label);}
  function stable(x){if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";if(x&&typeof x==="object")return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";return JSON.stringify(x);}
  function same(a,b,label){need(stable(a)===stable(b),label);}
  function pinOnly(x){return {bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
  function pinEqual(a,b,label){same(pinOnly(a),pinOnly(b),label);}
  function ordinary(p){return typeof p==="string"&&p!==""&&!p.startsWith("/")&&!p.includes("\\")&&!p.split("/").some(x=>x===""||x==="."||x==="..");}
  function rawBytes(x){need(x&&typeof x.content==="string","whole received content");need(x.encoding==="utf-8"||x.encoding==="base64","whole received encoding");const a=x.encoding==="utf-8"?I.utf8(x.content):C.decode(x.content);if(x.encoding==="base64")need(C.encode(a)+"\n"===x.content,"canonical received base64");return a;}
  function utf8(a){let s="";for(let i=0;i<a.length;){const b=a[i++];let n,v,min;if(b<128){s+=String.fromCharCode(b);continue;}if(b>=194&&b<=223){n=1;v=b&31;min=128;}else if(b>=224&&b<=239){n=2;v=b&15;min=2048;}else if(b>=240&&b<=244){n=3;v=b&7;min=65536;}else throw Error("invalid UTF8 lead");if(i+n>a.length)throw Error("incomplete UTF8");for(let j=0;j<n;j++){const q=a[i++];if((q&192)!==128)throw Error("invalid UTF8 continuation");v=v*64+(q&63);}if(v<min||v>1114111||(v>=55296&&v<=57343))throw Error("invalid UTF8 scalar");s+=String.fromCodePoint(v);}return s;}
  function equalBytes(a,b,label){need(a.length===b.length&&a.every((v,i)=>v===b[i]),label);}
  function input(t){
    pinEqual(I.pinText(t.input),INPUT,"complete fixed INPUT");
    pinEqual(I.pinText(t.carrier),CARRIER,"complete fixed carrier");
    const cfg=JSON.parse(t.input);
    need(cfg.root===ROOT&&cfg.profile==="hepta.head-rational-rne-binary32.v1","fixed root/profile");
    const known={};
    function add(path,a,source){need(!known[path],"unique reconstruction path");known[path]={bytes:a,source};}
    add("INPUT.json",I.utf8(t.input),"fixed INPUT");
    add("CARRIER.py",I.utf8(t.carrier),"fixed carrier");
    for(const [path,key] of [["AUTHOR_TESTS.rs","author_test_original"],["OBSERVATION_PATCH.diff","observation_patch"],["JEMALLOC_CONFIRMATION.py","allocator_parser"]]){
      const a=I.utf8(cfg[key].content);pinEqual(C.pin(a,I),cfg[key],"fixed "+path);add(path,a,"fixed INPUT."+key);
    }
    for(const row of cfg.support){
      const a=I.utf8(row.content);pinEqual(C.pin(a,I),row,"fixed support");
      for(const arm of ["original","after"])add(arm+"/"+row.path,a,"fixed formatter support "+row.path);
    }
    for(const row of cfg.files){
      const a=row.encoding==="utf-8"?I.utf8(row.content):C.decode(row.content);
      pinEqual(C.pin(a,I),row,"fixed native payload "+row.path);
      if(row.encoding==="base64"){need(C.encode(a)+"\n"===row.content,"fixed canonical base64");pinEqual(I.pinText(row.content),row.encoded_pin,"fixed encoded payload");}
      for(const arm of ["original","tested"])add(arm+"/"+row.path,a,"fixed native input "+row.path);
      if(!row.path.endsWith(".rs"))for(const arm of ["after","formatted"])add(arm+"/"+row.path,a,"fixed unchanged native data "+row.path);
    }
    return {cfg,known};
  }
  function layout(t){
    const {cfg,known}=input(t),r=JSON.parse(t.result),m=JSON.parse(t.manifest);
    need(r.schema==="hepta.reference-head.native-result.v1"&&m.schema==="hepta.reference-head.native-manifest.v1","actual schemas");
    pinEqual(r.input,INPUT,"result input binding");
    need(Array.isArray(m.files)&&m.files.length<=256,"finite manifest");
    const index=new Map();
    for(const row of m.files){
      need(ordinary(row.path)&&!index.has(row.path),"unique safe manifest path");
      need(Number.isSafeInteger(row.bytes)&&row.bytes>=0&&row.bytes<=16777216&&/^[a-f0-9]{40}$/.test(row.git_blob)&&/^[a-f0-9]{64}$/.test(row.sha256),"manifest identity");
      index.set(row.path,row);
    }
    pinEqual(index.get("RESULT.json")||{},I.pinText(t.result),"whole actual result identity");
    need(Array.isArray(r.commands)&&r.commands.length===29,"complete expected command count");
    const read=new Set(["RESULT.json","ARCHIVE_INDEX.json"]);
    for(const row of r.commands)for(const ext of ["stdout","stderr"]){
      need(row[ext].path===row.label+"."+ext&&ordinary(row[ext].path),"command evidence path");
      read.add(row[ext].path);pinEqual(row[ext],index.get(row[ext].path)||{},"command manifest binding");
    }
    for(const row of cfg.files.slice(0,2))read.add("formatted/"+row.path);
    for(let i=0;i<4;i++)read.add("runs/03/actual-head-"+i+".bin");
    const deferred="bin/reference_head_tests";
    const want=[...Object.keys(known),...read,deferred,...cfg.files.slice(0,2).map(r=>"after/"+r.path)].sort();
    same([...index.keys()].sort(),want,"complete exact published inventory");
    const rows=[];
    for(const [path,row] of [...index].sort((a,b)=>a[0]<b[0]?-1:1)){
      if(known[path]){pinEqual(row,C.pin(known[path].bytes,I),"reconstructed identity "+path);rows.push({path,...pinOnly(row),mode:"reconstructed_from_fixed_input",source:known[path].source});}
      else if(path===deferred)rows.push({path,...pinOnly(row),mode:"native_only_complete_hash_and_file_info"});
      else if(path.startsWith("after/"))rows.push({path,...pinOnly(row),mode:"reconstructed_from_received_formatted_source",source:"formatted/"+path.slice(6)});
      else rows.push({path,...pinOnly(row),mode:"must_receive_complete_actual_bytes"});
    }
    need(m.archive.path==="EVIDENCE.zip"&&m.archive.bytes<=100663296&&m.archive.entry_count===m.files.length&&m.archive.all_entry_bytes_independently_read_back===true,"runtime complete archive scope");
    return {cfg,known,r,m,index,rows};
  }
  function plan(t){
    checks=0;const q=layout(t);
    return {schema:"hepta.reference-head.receipt-plan.v1",job:JOB,root:ROOT,checks,
      result_pin:I.pinText(t.result),manifest_pin:I.pinText(t.manifest),
      files:q.rows,archive:{...q.m.archive,mode:"native_only_complete_hash_and_file_info"},
      external_required:["complete raw H launch","complete raw H status including authoritative terminal","complete process stdout and stderr, bound to terminal byte counts","native file_info for bin/reference_head_tests","native file_info for EVIDENCE.zip"],
      mandatory_actual_response_bytes:49168,
      source_before_scope:"Complete fixed raw source reconstruction is explicit; native manifest identity is checked.",
      source_after_scope:"Both complete formatted Rust files must be received. Their after/ copies can be explicitly reconstructed from those actual bytes.",
      not_accepted_yet:true,old_mkl_uniform_bridge_closed:false};
  }
  function allocator(raw){
    const required=[["abort_conf","true"],["confirm_conf","true"],["narenas","1"],["retain","false"]];
    const labels=["string specified via --with-malloc-conf","string pointed to by the global variable malloc_conf",'"name" of the file referenced by the symbolic link named /etc/malloc.conf',"value of the environment variable MALLOC_CONF","string pointed to by the global variable malloc_conf_2_conf_harder"];
    need(typeof raw==="string"&&I.utf8(raw).length<=1048576&&!raw.includes("\0"),"whole allocator stderr");
    let source=0,next=1,blocks=0,sources=0,options=0,effective={},env=[];
    for(const line of raw.match(/[^\n]*\n|[^\n]+$/g)||[]){
      if(!line.includes("<jemalloc>:")){need(source===0,"diagnostics only outside allocator block");continue;}
      need(line.startsWith("<jemalloc>:")&&line.endsWith("\n"),"allocator complete line");
      const body=line.slice(0,-1);
      if(body.startsWith("<jemalloc>: malloc_conf #")){
        const ordinal=Number(body.slice("<jemalloc>: malloc_conf #".length)[0]);
        need(Number.isInteger(ordinal)&&ordinal>=1&&ordinal<=5,"allocator source ordinal");
        const prefix="<jemalloc>: malloc_conf #"+ordinal+" ("+labels[ordinal-1]+'): "';
        need(ordinal===next&&body.startsWith(prefix)&&body.length>prefix.length&&body.endsWith('"'),"allocator exact header");
        const value=body.slice(prefix.length,-1);
        need(/^[\x20-\x7e]*$/.test(value),"allocator printable source");
        if(ordinal===1){effective={};env=[];}
        if(ordinal===4)need(value==="abort_conf:true,confirm_conf:true,narenas:1,retain:false","allocator actual environment exact");
        sources++;
        if(ordinal===5){need(value==="","allocator no later override");same(env,required,"four ordered actual sets");same(effective,Object.fromEntries(required),"effective allocator settings");blocks++;source=0;next=1;}
        else{source=ordinal;next=ordinal+1;}
      }else{
        const prefix="<jemalloc>: -- Set conf value: ";
        need(source!==0&&body.startsWith(prefix),"allocator settings inside block");
        const rest=body.slice(prefix.length),sep=rest.indexOf(":");
        need(sep>0,"allocator option separator");
        const key=rest.slice(0,sep),value=rest.slice(sep+1);
        need(/^[A-Za-z_][A-Za-z_0-9]*$/.test(key)&&/^[\x20-\x7e]*$/.test(value),"allocator option grammar");
        if(source===4){same([key,value],required[env.length],"actual allocator ordered set");env.push([key,value]);}
        if(required.some(x=>x[0]===key))effective[key]=value;
        options++;
      }
    }
    need(source===0&&blocks>0,"complete actual allocator startup blocks");
    return {schema:"CE01.jemalloc-confirmation.v1",complete_startup_blocks:blocks,source_records:sources,option_records:options,
      required_effective_options:Object.fromEntries(required),every_environment_source_exact:true,
      every_later_source_explicitly_empty:true,raw_stderr_bytes:I.utf8(raw).length,compiler_success_or_memory_fit_inferred:false};
  }
  function verify(t){
    checks=0;const {cfg,known,r,m,index,rows}=layout(t);
    pinEqual(I.pinText(t.request),REQUEST,"whole original request");
    const req=JSON.parse(t.request),launch=JSON.parse(t.launch);
    need(req.stdin===t.input&&req.args[3]===t.carrier&&req.args[4]===INPUT.sha256,"exact launched source/input argument");
    same([req.host,req.executable,req.cwd,req.cpu_quota_percent,req.memory_max_bytes,req.nice,req.timeout_seconds,req.idempotency_key],
      ["rog","/usr/bin/python3","/",100,536870912,15,210,KEY],"unchanged H request profile");
    need(launch.reused===false&&launch.audit_recorded===true&&launch.launch.ok===true&&launch.job.id===JOB&&launch.job.host==="rog"&&launch.job.idempotency_key===KEY,"actual unique audited launch");
    same(launch.job.args,req.args,"complete actual launch argv");
    need(launch.job.executable===req.executable&&launch.job.cwd===req.cwd&&launch.job.launch_error===null&&launch.job.launch_state==="launched","actual launch identity");
    const status=JSON.parse(t.status);
    need(Array.isArray(t.terminal_pointer)&&t.terminal_pointer.every(k=>typeof k==="string"||Number.isSafeInteger(k)),"explicit authoritative terminal location");
    let terminal=status;for(const k of t.terminal_pointer){need(terminal!==null&&typeof terminal==="object"&&Object.prototype.hasOwnProperty.call(terminal,k),"terminal pointer exists");terminal=terminal[k];}
    need(terminal.job_id===JOB&&terminal.state==="succeeded"&&terminal.exit_code===0&&terminal.timed_out===false&&terminal.cancelled===false&&terminal.automatic_retry===false,"successful original terminal, no timeout/cancel/retry");
    need(terminal.output_complete===true&&terminal.output_durable===true&&terminal.terminal_publication_confirmed===true&&terminal.terminal_publication_protocol===1,"durable complete terminal");
    for(const [name,raw] of [["stdout",t.stdout],["stderr",t.stderr]]){
      need(typeof raw==="string","complete H log text");
      const bytes=I.utf8(raw).length;
      need(terminal.log_bytes[name].seen===bytes&&terminal.log_bytes[name].stored===bytes&&terminal.log_synced[name]===true&&terminal.log_truncated[name]===false&&terminal.log_errors[name]===null,"complete H "+name+" bound to terminal");
    }
    need(t.stderr===""&&t.stdout.endsWith("\n")&&t.stdout.trim().split("\n").length===1,"one final publication and no uncaptured stderr");
    const publication=JSON.parse(t.stdout);
    need(publication.root===ROOT&&publication.exit_code===0&&publication.native_execution_complete===true&&publication.formatted_sources_qualified===false,"actual final publication scope");
    pinEqual(publication.result,I.pinText(t.result),"published whole RESULT");
    pinEqual(publication.manifest,I.pinText(t.manifest),"published whole MANIFEST");
    same(publication.archive,m.archive,"published complete archive metadata");

    const actual=new Map(),receivedRows=[],reconstructedRows=[];
    const must=rows.filter(x=>x.mode==="must_receive_complete_actual_bytes").map(x=>x.path);
    same(Object.keys(t.files).sort(),must.filter(x=>x!=="RESULT.json").sort(),"all and only required actual artifacts");
    actual.set("RESULT.json",I.utf8(t.result));
    receivedRows.push({path:"RESULT.json",...I.pinText(t.result),acquisition:"received_complete"});
    for(const path of must){
      if(path==="RESULT.json")continue;
      const entry=t.files[path];
      need(entry&&entry.copy_of===undefined,"full actual bytes required, no expected-response substitution");
      const a=rawBytes(entry);pinEqual(C.pin(a,I),index.get(path),"whole received actual "+path);
      actual.set(path,a);receivedRows.push({path,...C.pin(a,I),acquisition:"received_complete"});
    }
    for(const row of rows){
      if(row.mode==="reconstructed_from_fixed_input"){actual.set(row.path,known[row.path].bytes);reconstructedRows.push({...row,acquisition:"reconstructed_not_fetched"});}
      else if(row.mode==="reconstructed_from_received_formatted_source"){
        const a=actual.get(row.source);need(a instanceof Uint8Array,"received formatted source before reconstruction");
        pinEqual(C.pin(a,I),row,"post-format duplicate identity");actual.set(row.path,a);
        reconstructedRows.push({...row,acquisition:"reconstructed_not_fetched"});
      }
    }
    const readText=path=>{need(actual.has(path),"complete text source "+path);return utf8(actual.get(path));};
    const ar=JSON.parse(readText("ARCHIVE_INDEX.json"));
    need(ar.schema==="hepta.reference-head.archive-index.v1"&&ar.native_execution_complete===true&&ar.formatted_sources_qualified===false,"actual archive index scope");
    same(ar.files,m.files.filter(x=>x.path!=="ARCHIVE_INDEX.json"),"whole archive manifest inventory correspondence");
    need(ar.output_total_bytes===ar.files.reduce((s,x)=>s+x.bytes,0)&&m.output_total_bytes===m.files.reduce((s,x)=>s+x.bytes,0),"complete byte-count denominators");
    need(m.native_execution_complete===true&&m.formatted_sources_qualified===false&&m.ROOT_acceptance_pending===true&&m.old_mkl_uniform_bridge_closed===false&&m.not_a_filesystem_quota_or_strong_sandbox_claim===true,"manifest qualified scope");
    need(Number.isFinite(m.publication_wall_seconds)&&m.publication_wall_seconds>=0&&m.publication_wall_seconds<=200,"actual publication deadline");
    need(r.native_execution_complete===true&&r.five_methods_confirmed===true&&r.four_complete_responses_confirmed===true&&r.required_fmt_confirmed===true&&r.exit_code===0&&!r.error,"actual completed method gates");
    need(r.formatted_sources_qualified===false&&r.ROOT_acceptance_pending===true&&r.old_mkl_uniform_bridge_closed===false&&r.full_model_calls===0&&r.training_calls===0&&r.package_installs===0,"preserved scientific scope");
    need(r.profile===cfg.profile&&r.reference_delivery===cfg.reference_delivery,"new registered profile binding");
    need(Number.isFinite(r.wall_seconds_before_publication)&&r.wall_seconds_before_publication>=0&&r.wall_seconds_before_publication<=180,"actual work deadline");
    for(const x of [r.reaped_children_cpu_seconds,r.parent_cpu_seconds])need(Number.isFinite(x)&&x>=0,"reported nonnegative actual CPU");
    same(r.tools_before,cfg.fixed_tools,"fixed actual tools before");
    same(r.tools_after,r.tools_before,"fixed tools after");
    same(r.compile_tools_before,cfg.compiler_tools,"fixed actual compiler before");
    same(r.compile_tools_after,r.compile_tools_before,"compiler tools after");
    const initial=cfg.files.map(x=>({path:x.path,...pinOnly(x)}));
    same(r.source_before,initial,"exact raw source before tests");
    same(r.source_after_tests,initial,"exact raw source after tests");
    same(r.changed_before_tests,cfg.files.map(x=>x.path).sort(),"exact changed native path set");
    const expectedCommands=[],rustBin="/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin";
    function command(label,argv,cwd,timeout){expectedCommands.push({label,argv,cwd,timeout});}
    function git(args){const label="git_"+String(expectedCommands.length).padStart(3,"0");command(label,["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false","-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false","-c","gc.auto=0","-c","user.name=Hepta Native Fixture","-c","user.email=native-fixture@example.invalid","-C",ROOT+"/after",...args],ROOT,15);}
    const toolPaths=[...Object.keys(cfg.fixed_tools),rustBin+"/rustc",rustBin+"/rustfmt","/usr/bin/cc"];
    toolPaths.forEach((p,i)=>command("tool_version_"+i,[p,"--version"],ROOT,10));
    git(["init","--quiet","--template=","--initial-branch=fixture"]);
    git(["add","--all"]);git(["commit","--quiet","-m","exact unchanged formatter support only"]);
    git(["rev-parse","HEAD"]);git(["rev-parse","HEAD^{tree}"]);git(["status","--porcelain=v1","--untracked-files=all"]);
    function changed(){git(["diff","--name-only","--no-renames","-z","HEAD","--"]);git(["ls-files","--others","--exclude-standard","-z"]);}
    changed();
    const bin=ROOT+"/bin/reference_head_tests";
    command("compile_reference_head",[rustBin+"/rustc","--edition=2021","--test","-C","debuginfo=0","-C","opt-level=0","-C","codegen-units=1","-C","linker=/usr/bin/cc","-C","link-arg=-Wl,--threads=1",ROOT+"/after/"+cfg.rust_suite.source,"-o",bin],ROOT+"/after",30);
    command("list_reference_head",[bin,"--list","--format","terse"],ROOT+"/after",10);
    cfg.rust_suite.tests.forEach((name,i)=>command("rust_reference_"+String(i).padStart(2,"0"),[bin,"--exact",name,"--nocapture","--test-threads=1","--color","never"],ROOT+"/runs/"+String(i).padStart(2,"0"),20));
    changed();command("required_fmt",["/home/qian-qi/.cargo/bin/just","fmt"],ROOT+"/after/codex-rs",30);changed();
    cfg.files.slice(0,2).forEach((row,i)=>command("format_diff_"+i,["/usr/bin/git","--no-pager","diff","--no-index","--no-color","--no-ext-diff","--no-textconv","--src-prefix=tested/","--dst-prefix=formatted/",ROOT+"/tested/"+row.path,ROOT+"/formatted/"+row.path],ROOT,10));
    same(r.commands.map(x=>({label:x.label,argv:x.argv,cwd:x.cwd,timeout:x.timeout_seconds})),expectedCommands,"all actual commands and order, no post-fmt tests");
    for(const row of r.commands){
      need(row.issue===null&&row.timed_out===false&&row.output_limit_exceeded===false&&Number.isFinite(row.wall_seconds)&&row.wall_seconds>=0,"complete bounded command "+row.label);
      need(Number.isInteger(row.returncode)&&row.stdout.bytes<=1048576&&row.stderr.bytes<=1048576,"complete command return and log bounds");
      if(!row.label.startsWith("format_diff_"))need(row.returncode===0,"actual successful command "+row.label);
    }
    need(readText("tool_version_4.stdout").startsWith("rustc 1.96.0 "),"actual compiler version");
    const allocatorLabels=["tool_version_4","compile_reference_head"];
    same(r.compiler_allocator_confirmations.map(x=>x.label),allocatorLabels,"both actual allocator observations");
    allocatorLabels.forEach((label,i)=>{
      const parsed=allocator(readText(label+".stderr"));
      same(r.compiler_allocator_confirmations[i],{label,stderr:{path:label+".stderr",...pinOnly(index.get(label+".stderr"))},...parsed},"actual complete allocator parsing "+label);
    });
    const reuse=r.allocator_parser_reused_qualification;
    pinEqual(reuse.source,cfg.allocator_parser,"prior-qualified parser source binding");
    same(reuse.prior,cfg.allocator_prior_qualification,"complete prior parser qualification reference");
    need(reuse.fixture_cases_rerun===0&&reuse.CE05_methods_counted===0,"old fixtures not counted as new execution");
    const ids=[...readText("list_reference_head.stdout").matchAll(/^(.+): test$/gm)].map(x=>x[1]);
    same(ids.slice().sort(),cfg.rust_suite.tests.slice().sort(),"five real collected method IDs");
    need(ids.length===5&&new Set(ids).size===5,"no duplicate collected tests");
    same(r.rust_binary.collected_ids,ids,"reported collection matches full stdout");
    need(r.rust_binary.path==="bin/reference_head_tests","actual binary path");
    pinEqual(r.rust_binary,index.get(r.rust_binary.path),"complete native binary hash binding");
    need(r.rust_tests.length===5,"five actual method receipts");
    cfg.rust_suite.tests.forEach((name,i)=>{
      const label="rust_reference_"+String(i).padStart(2,"0"),out=readText(label+".stdout");
      const summaries=[...out.matchAll(/^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;/gm)].map(x=>x.slice(1));
      same(summaries,[["ok","1","0","0","0","4"]],"native zero-skip method summary "+name);
      need(out.split("\n").filter(x=>x==="test "+name+" ... ok").length===1,"actual selected method pass line");
      same(r.rust_tests[i],{id:name,ordinal:i,label,cwd:"runs/"+String(i).padStart(2,"0"),actual_exit_code:0,summary:summaries[0]},"actual test record");
    });
    need(r.actual_head_responses.length===4,"four complete actual response records");
    cfg.response_oracles.forEach((oracle,i)=>{
      const path="runs/03/actual-head-"+i+".bin",a=actual.get(path),b=known["tested/"+oracle.path].bytes;
      need(a.length===12292&&utf8(a.slice(0,4))==="HRO1","complete actual response framing");
      equalBytes(a,b,"all 12292 actual response bytes equal independent oracle");
      pinEqual(C.pin(a,I),oracle,"actual oracle identity");
      same(r.actual_head_responses[i],{case:oracle.case,path,...pinOnly(oracle),oracle_path:"tested/"+oracle.path,all_bytes_equal:true},"actual complete response receipt");
    });
    function replayDiff(before,patch){
      if(patch==="")return before;
      need(before.endsWith("\n")&&patch.endsWith("\n"),"complete LF format inputs");
      const src=before.slice(0,-1).split("\n"),lines=patch.slice(0,-1).split("\n"),out=[];
      let cursor=0,j=0,hunks=0;
      while(j<lines.length&&!lines[j].startsWith("@@")){
        need(/^(diff --git |index |--- |\+\+\+ )/.test(lines[j]),"ordinary full format diff header");j++;
      }
      while(j<lines.length){
        const h=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*$/.exec(lines[j++]);
        need(h!==null,"complete unified hunk header");
        const a=Number(h[1]),ac=h[2]===undefined?1:Number(h[2]),b=Number(h[3]),bc=h[4]===undefined?1:Number(h[4]);
        const start=ac===0?a:Math.max(0,a-1),newStart=bc===0?b:Math.max(0,b-1);
        need(start>=cursor&&start<=src.length,"ordered old hunk extent");out.push(...src.slice(cursor,start));cursor=start;
        need(out.length===newStart,"exact new hunk extent");
        let oldCount=0,newCount=0;
        while(j<lines.length&&!lines[j].startsWith("@@")){
          const line=lines[j++],tag=line[0],body=line.slice(1);
          need(tag===" "||tag==="-"||tag==="+","ordinary no-truncation format hunk");
          if(tag!=="+" ){need(cursor<src.length&&src[cursor]===body,"exact old hunk content");cursor++;oldCount++;}
          if(tag!=="-"){out.push(body);newCount++;}
        }
        need(oldCount===ac&&newCount===bc,"complete hunk counts");hunks++;
      }
      need(hunks>0,"nonempty format diff has a hunk");out.push(...src.slice(cursor));return out.join("\n")+"\n";
    }
    const formatRows=[];
    need(r.format_differences.length===2&&r.format_exit_code===0,"two source differences and actual fmt0");
    cfg.files.slice(0,2).forEach((row,i)=>{
      const before=readText("tested/"+row.path),after=readText("formatted/"+row.path),diff=readText("format_diff_"+i+".stdout"),equal=before===after;
      need((diff==="")===equal,"complete actual source diff distinguishes changes");
      need(replayDiff(before,diff)===after,"full actual formatter diff reproduces entire postimage");
      const command=r.commands.find(x=>x.label==="format_diff_"+i);
      need(command.returncode===(equal?0:1),"real Git diff exit distinction");
      same(r.format_differences[i],{path:row.path,equal,tested:I.pinText(before),formatted:I.pinText(after),full_diff:{path:"format_diff_"+i+".stdout",...I.pinText(diff)}},"format source/report/full-diff binding");
      formatRows.push({path:row.path,equal,tested:I.pinText(before),formatted:I.pinText(after),diff:I.pinText(diff),full_delta_replayed:true,semantic_equivalence_reviewed:false});
    });
    same(r.source_after_fmt,cfg.files.map(row=>({path:row.path,...pinOnly(index.get("after/"+row.path))})),"complete post-format source/data identities");
    same(r.formatted_sources,cfg.files.map(row=>({path:"formatted/"+row.path,...pinOnly(index.get("formatted/"+row.path))})),"complete preserved formatter postimages");
    const formatEqual=formatRows.every(x=>x.equal);
    need(r.formatted_equal_tested===formatEqual&&r.formatted_source_status===(formatEqual?"BYTE_IDENTICAL_PENDING_ROOT_ACCEPTANCE":"CHANGED_PENDING_COMPLETE_DELTA_REVIEW_AND_NEW_PIN_BINDING"),"no automatic qualification of changed formatted pins");

    const retained=[];
    same(Object.keys(t.native_file_info).sort(),["EVIDENCE.zip","bin/reference_head_tests"],"both native-only large artifact receipts");
    for(const path of ["bin/reference_head_tests","EVIDENCE.zip"]){
      const raw=t.native_file_info[path],info=JSON.parse(raw),p=path==="EVIDENCE.zip"?m.archive:index.get(path);
      need(info.path===ROOT+"/"+path&&info.size===p.bytes&&info.sha256===p.sha256&&typeof info.version==="string"&&info.version!==""&&Number.isInteger(info.mode),"actual regular-file info agrees with complete runtime hash");
      retained.push({path,...pinOnly(p),file_info_pin:I.pinText(raw),actual_file_info_version:info.version,
        native_complete_streaming_hash:true,ROOT_full_bytes_received:false,scope:"Complete bytes retained at runtime; only full runtime hash and H regular-file metadata received."});
    }
    need(actual.size+retained.filter(x=>x.path!=="EVIDENCE.zip").length===m.files.length,"every manifest original accounted for exactly once");
    return {schema:"hepta.reference-head.native-independent-acceptance.v1",checks,job:JOB,
      input:INPUT,carrier:CARRIER,request:REQUEST,launch:I.pinText(t.launch),status:I.pinText(t.status),
      terminal_pointer:t.terminal_pointer,complete_process_stdout:I.pinText(t.stdout),complete_process_stderr:I.pinText(t.stderr),
      result:I.pinText(t.result),manifest:I.pinText(t.manifest),manifest_entries:m.files.length,
      native_execution_accepted:true,actual_methods:5,actual_failed:0,actual_ignored:0,
      actual_primitive_fixture_rows:2580,actual_activation_fixture_rows:583,
      fixed_head_response_cases:4,complete_actual_response_bytes:49168,complete_actual_output_words:12288,
      actual_compiler_confirmations:2,actual_compile_commands:1,actual_fmt_exit:0,
      raw_tested_sources:cfg.files.slice(0,2).map(row=>({path:row.path,...pinOnly(row)})),
      format_delta:formatRows,format_postimage_semantic_review_pending:!formatEqual,formatted_sources_qualified:false,
      no_post_format_test_or_compile:true,
      received_complete_artifacts:receivedRows,received_complete_artifact_bytes:receivedRows.reduce((s,x)=>s+x.bytes,0),
      reconstructed_artifacts:reconstructedRows,reconstructed_artifact_bytes:reconstructedRows.reduce((s,x)=>s+x.bytes,0),
      native_only_artifacts:retained,full_large_archive_received:false,full_large_binary_received:false,
      full_model_calls:0,training_calls:0,old_mkl_uniform_bridge_closed:false,
      limitations:["This receiver checks received bytes and exact saved native records. ROOT still reviews raw authoritative H evidence and the complete formatting semantic delta.",
        "The four complete output vectors are separate from additional validation/error-path calls in the fifth method.",
        "No original MKL/tanh/addmm implementation is qualified by the new integer reference backend."]};
  }
  return {plan,verify};
}
