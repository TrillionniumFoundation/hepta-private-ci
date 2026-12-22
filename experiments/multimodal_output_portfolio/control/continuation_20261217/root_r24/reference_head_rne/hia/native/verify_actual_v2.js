function hiaReferenceNativeReceiver(I,C){
"use strict";
const P=(function(I,C){
"use strict";
const ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1";
const INPUT="25717ba4464f24b24e8f32ddc62bd5b393d2a2e4";
const CARRIER="e6ed191ce4d2500a906c0b11afd23c82c3d0b98f";
const REQUEST="b3647e02f0fac1b771e8df319de3ce95313b8b61";
function pin(x){return{bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
function same(a,b){return a.bytes===b.bytes&&a.sha256===b.sha256&&a.git_blob===b.git_blob;}
function ordinary(s){return typeof s==="string"&&s!==""&&!s.startsWith("/")&&!s.includes("\\")&&!s.split("/").some(x=>x===""||x==="."||x==="..");}
function prepare(t){
 let checks=0;function need(x,m){checks++;if(!x)throw Error("HIA reception plan: "+m);}
 need(I.pinText(t.input).git_blob===INPUT&&I.pinText(t.carrier).git_blob===CARRIER&&I.pinText(t.request).git_blob===REQUEST,"whole fixed input/carrier/request");
 const cfg=JSON.parse(t.input),request=JSON.parse(t.request),bundle=JSON.parse(cfg.source_bundle.content);
 need(request.stdin===t.input&&request.args[4]===t.carrier&&cfg.root===ROOT,"original request binding");
 need(Array.isArray(t.source_parts)&&t.source_parts.length===6,"six whole source part inputs");
 const known=new Map();
 function add(path,bytes,origin){need(ordinary(path)&&!known.has(path),"unique known path");known.set(path,{bytes,pin:C.pin(bytes,I),origin});}
 add("INPUT.json",I.utf8(t.input),"complete fixed INPUT raw bytes");
 add("CARRIER.py",I.utf8(t.carrier),"complete actual -c source bound by REQUEST");
 add("COMPILER_MANIFEST.json",I.utf8(cfg.source_bundle.content),"INPUT.source_bundle.content");
 for(let i=0;i<6;i++){
  const raw=t.source_parts[i],row=bundle.packs[i];
  need(same(I.pinText(raw),row),"complete source part "+i);
  add("source-packs/"+row.name,I.utf8(raw),"whole immutable source part "+i);
  const part=JSON.parse(raw);need(part.part_index===i&&part.part_count===6,"part order");
  for(let j=0;j<part.files.length;j++){
   const f=part.files[j],bytes=I.utf8(f.content);need(same(C.pin(bytes,I),f),"whole source file");
   add("compiler/"+f.path,bytes,"source part "+i+" files["+j+"].content");
  }
 }
 for(let i=0;i<cfg.support.length;i++){const row=cfg.support[i],bytes=I.utf8(row.content);need(same(C.pin(bytes,I),row),"fixed support");for(const arm of["original","after"])add(arm+"/"+row.path,bytes,"INPUT.support["+i+"].content");}
 for(let i=0;i<cfg.files.length;i++){
  const row=cfg.files[i],bytes=row.encoding==="utf-8"?I.utf8(row.content):C.decode(row.content);need(same(C.pin(bytes,I),row),"fixed head input");
  for(const arm of["original","tested","after","formatted"])add(arm+"/"+row.path,bytes,"INPUT.files["+i+"].content decoded as "+row.encoding);
 }
 return{cfg,bundle,known,checks};
}
function plan(t){
 const q=prepare(t),r=JSON.parse(t.result),m=JSON.parse(t.manifest);let checks=q.checks;
 function need(x,n){checks++;if(!x)throw Error("HIA reception plan: "+n);}
 need(r.schema==="hepta.hia.reference-head.native-result.v1"&&m.schema==="hepta.hia.reference-head.native-manifest.v1","actual matching schemas");
 need(same(r.input,I.pinText(t.input)),"actual result input binding");
 need(Array.isArray(m.files)&&m.files.length>0&&m.files.length<=768,"finite complete actual manifest");
 const seen=new Set(),rows=[];
 for(const row of m.files){
  need(ordinary(row.path)&&!seen.has(row.path),"unique safe actual artifact");
  need(Number.isSafeInteger(row.bytes)&&row.bytes>=0&&row.bytes<=16777216&&/^[0-9a-f]{40}$/.test(row.git_blob)&&/^[0-9a-f]{64}$/.test(row.sha256),"complete artifact extent and pins");
  seen.add(row.path);const known=q.known.get(row.path);
  if(row.path==="RESULT.json"){need(same(row,I.pinText(t.result)),"whole already received RESULT");rows.push({path:row.path,...pin(row),mode:"already_received_complete_actual",origin:"t.result"});}
  else if(known&&same(row,known.pin))rows.push({path:row.path,...pin(row),mode:"reconstructed_known_input_copy",origin:known.origin});
  else if(row.path==="run/reference-head.so"&&row.bytes>1048576)rows.push({path:row.path,...pin(row),mode:"native_only_whole_hash_plus_required_file_info",origin:"actual linked ELF retained at runtime; ROOT whole bytes not asserted"});
  else rows.push({path:row.path,...pin(row),mode:"must_receive_complete_actual_bytes",known_input_differs:!!known});
 }
 need(seen.has("RESULT.json")&&seen.has("ARCHIVE_INDEX.json"),"actual result/index retained");
 need(m.archive.path==="EVIDENCE.zip"&&m.archive.bytes<=100663296&&m.archive.entry_count===m.files.length&&m.archive.all_entry_bytes_independently_read_back===true,"bounded native full archive preservation");
 const actualResponses=rows.filter(x=>/^run\/response-[0-3]\.bin$/.test(x.path));
 for(const x of actualResponses)need(x.mode==="must_receive_complete_actual_bytes","response bytes never reconstructed from oracle");
 if(r.native_execution_complete===true)need(actualResponses.length===4&&actualResponses.every(x=>x.bytes===12292),"successful task retains four full actual responses");
 return{schema:"hepta.hia.reference-head.actual-reception-plan.v1",checks,root:ROOT,
 result:I.pinText(t.result),manifest:I.pinText(t.manifest),input:I.pinText(t.input),request:I.pinText(t.request),
 carrier_declared_success:r.native_execution_complete===true,accepted:false,files:rows,
 required_whole_files:rows.filter(x=>x.mode==="must_receive_complete_actual_bytes").map(x=>x.path),
 known_reconstruction_files:rows.filter(x=>x.mode==="reconstructed_known_input_copy").length,
 archive:{...m.archive,mode:"native_only_whole_hash_plus_required_file_info"},
 external_required:["complete unique original H launch","complete authoritative H terminal plus explicit location","complete exact H stdout/stderr with byte counts and EOF","all required actual files in this plan","native H file_info for EVIDENCE.zip and any large ELF marked native-only"],
 scope:"This is a finite reception plan, not native acceptance. It also preserves failed partial runs. Identical known input copies are explicitly reconstructed, never claimed to have been separately fetched. Actual responses, execution logs, verification/build/call records and new object/text are always full actual originals."};
}
function knownCopies(t,paths){
 const q=prepare(t),out={};
 for(const path of paths){if(!q.known.has(path))throw Error("not a known input copy: "+path);const x=q.known.get(path);out[path]={encoding:"base64",content:C.encode(x.bytes)+"\n",pin:x.pin,provenance:"reconstructed_known_input_copy",origin:x.origin};}
 return out;
}
return{plan,knownCopies};
})(I,C);
const JOB="1a29e845a99-d253-b6e1";
const ROOT="/home/qian-qi/HeptaRuntimeTasks/ndu-hia-reference-head-native-v1";
const SCOPE="tools/research/hia_reference_head_rne_v1";
const KEY="ndu-hia-reference-head-native-v1-6fdc0a28e670e540b181";
const INPUT="25717ba4464f24b24e8f32ddc62bd5b393d2a2e4";
const CARRIER="e6ed191ce4d2500a906c0b11afd23c82c3d0b98f";
const REQUEST="b3647e02f0fac1b771e8df319de3ce95313b8b61";
const COMMIT="722e00d07d10ecc9546f5f2ec8a0de9733781fb5";
const COUNTERS={native_calls:3184,primitive_rows:2580,activation_rows:583,arithmetic_error_rows:711,head_cases:4,core_error_cases:13,abi_cases:4};
const METHODS=["test_01_primitive_rows","test_02_activation_rows","test_03_complete_heads","test_04_normal_errors","test_05_foreign_abi"];
const FOREIGN=[["reference_head_rne",208896],["reference_primitive_rne",12]];
const PROFILE="hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1";
const NO_SELECTION={all_HEPTA_HIA_keys_absent:true,environment_modified:false};
let checks=0;
function need(x,m){checks++;if(!x)throw Error("HIA actual receipt: "+m);}
function stable(x){if(Array.isArray(x))return"["+x.map(stable).join(",")+"]";if(x&&typeof x==="object")return"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";return JSON.stringify(x);}
function same(a,b,m){need(stable(a)===stable(b),m);}
function pin(x){need(x&&typeof x==="object","pin object");return{bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
function pinEqual(a,b,m){same(pin(a),pin(b),m);}
function finite(x){return typeof x==="number"&&Number.isFinite(x);}
function ordinary(s){return typeof s==="string"&&s!==""&&!s.startsWith("/")&&!s.includes("\\")&&!s.split("/").some(x=>x===""||x==="."||x==="..");}
function equalBytes(a,b,m){need(a.length===b.length&&a.every((v,i)=>v===b[i]),m);}
function bytes(x){need(x&&typeof x.content==="string","complete received content");need(x.encoding==="utf-8"||x.encoding==="base64","explicit received encoding");const b=x.encoding==="utf-8"?I.utf8(x.content):C.decode(x.content);if(x.encoding==="base64")need(C.encode(b)+"\n"===x.content,"canonical complete received base64");return b;}
function utf8(a){let s="";for(let i=0;i<a.length;){const b=a[i++];let n,v,min;if(b<128){s+=String.fromCharCode(b);continue;}if(b>=194&&b<=223){n=1;v=b&31;min=128;}else if(b>=224&&b<=239){n=2;v=b&15;min=2048;}else if(b>=240&&b<=244){n=3;v=b&7;min=65536;}else throw Error("invalid UTF8 lead");if(i+n>a.length)throw Error("incomplete UTF8");for(let j=0;j<n;j++){const q=a[i++];if((q&192)!==128)throw Error("invalid UTF8 continuation");v=v*64+(q&63);}if(v<min||v>1114111||(v>=55296&&v<=57343))throw Error("invalid UTF8 scalar");s+=String.fromCodePoint(v);}return s;}
function hex(a){return Array.from(a,x=>x.toString(16).padStart(2,"0")).join("");}
function unhex(s){need(typeof s==="string"&&/^(?:[0-9a-f]{2})*$/.test(s),"complete lowercase byte hex");return Uint8Array.from(s.match(/../g)||[],x=>parseInt(x,16));}
function strictLines(s,n,label){need(s.endsWith("\n")&&!s.includes("\r"),label+" complete LF");const r=s.slice(0,-1).split("\n");need(r.length===n,label+" row count");return r;}
function walkSafe(x){if(typeof x==="number")need(Number.isSafeInteger(x),"Core numeric token exact in JS");else if(Array.isArray(x))x.forEach(walkSafe);else if(x&&typeof x==="object")Object.values(x).forEach(walkSafe);}
function terminalFrom(t){
 need(typeof t.status==="string","complete original H status");
 const status=JSON.parse(t.status);need(Array.isArray(t.terminal_pointer)&&t.terminal_pointer.every(k=>typeof k==="string"||Number.isSafeInteger(k)),"explicit authoritative terminal pointer");
 let term=status;for(const k of t.terminal_pointer){need(term!==null&&typeof term==="object"&&Object.prototype.hasOwnProperty.call(term,k),"terminal pointer exists");term=term[k];}return term;
}
function replayDiff(before,patch){
 if(patch==="")return before;
 need(before.endsWith("\n")&&patch.endsWith("\n"),"complete LF format inputs");
 const src=before.slice(0,-1).split("\n"),lines=patch.slice(0,-1).split("\n"),out=[];
 let cursor=0,j=0,hunks=0;
 while(j<lines.length&&!lines[j].startsWith("@@")){need(/^(diff --git |index |--- |\+\+\+ )/.test(lines[j]),"ordinary full format diff header");j++;}
 while(j<lines.length){
  const h=/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*$/.exec(lines[j++]);need(h!==null,"complete unified hunk");
  const a=Number(h[1]),ac=h[2]===undefined?1:Number(h[2]),b=Number(h[3]),bc=h[4]===undefined?1:Number(h[4]);
  const start=ac===0?a:Math.max(0,a-1),newStart=bc===0?b:Math.max(0,b-1);
  need(start>=cursor&&start<=src.length,"ordered old hunk extent");out.push(...src.slice(cursor,start));cursor=start;need(out.length===newStart,"exact new hunk extent");
  let oldCount=0,newCount=0;
  while(j<lines.length&&!lines[j].startsWith("@@")){const line=lines[j++],tag=line[0],body=line.slice(1);need(tag===" "||tag==="-"||tag==="+","ordinary complete format hunk");if(tag!=="+"){need(cursor<src.length&&src[cursor]===body,"exact old format hunk");cursor++;oldCount++;}if(tag!=="-"){out.push(body);newCount++;}}
  need(oldCount===ac&&newCount===bc,"full format hunk counts");hunks++;
 }
 need(hunks>0,"nonempty difference has hunk");out.push(...src.slice(cursor));return out.join("\n")+"\n";
}
function config(t){
 need(I.pinText(t.input).git_blob===INPUT&&I.pinText(t.carrier).git_blob===CARRIER&&I.pinText(t.request).git_blob===REQUEST,"complete fixed input/carrier/request");
 const cfg=JSON.parse(t.input),req=JSON.parse(t.request),bundle=JSON.parse(cfg.source_bundle.content);
 need(cfg.root===ROOT&&req.stdin===t.input&&req.args[4]===t.carrier&&req.args[5]===I.pinText(t.input).sha256,"complete fixed source and stdin command binding");
 same([req.host,req.executable,req.cwd,req.cpu_quota_percent,req.memory_max_bytes,req.nice,req.timeout_seconds,req.idempotency_key],["rog","/usr/bin/python3","/",100,536870912,15,210,KEY],"frozen H resource profile");
 need(!Object.prototype.hasOwnProperty.call(req,"env"),"no request environment replacement");
 const inputRows=new Map(),inputBytes=new Map();
 for(const row of cfg.files){const b=row.encoding==="utf-8"?I.utf8(row.content):C.decode(row.content);pinEqual(C.pin(b,I),row,"whole seven fixed payload bytes");need(!inputRows.has(row.path),"unique fixed payload");inputRows.set(row.path,row);inputBytes.set(row.path,b);}
 for(const row of cfg.support){pinEqual(I.pinText(row.content),row,"whole fixed support");need(!inputRows.has(row.path),"unique support path");inputRows.set(row.path,row);inputBytes.set(row.path,I.utf8(row.content));}
 return{cfg,req,bundle,inputRows,inputBytes};
}
function verify(t){
 checks=0;const {cfg,req,bundle,inputRows,inputBytes}=config(t);
 const reception=P.plan(t);checks+=reception.checks;
 const r=JSON.parse(t.result),m=JSON.parse(t.manifest),index=new Map(m.files.map(x=>[x.path,x]));
 const received=new Map(),receivedRows=[],reconstructedRows=reception.files.filter(x=>x.mode==="reconstructed_known_input_copy").map(x=>({path:x.path,...pin(x),origin:x.origin,provenance:x.mode}));
 same(Object.keys(t.files||{}).sort(),[...reception.required_whole_files].sort(),"all and only required complete actual artifacts supplied");
 for(const path of reception.required_whole_files){const x=t.files[path];need(x.provenance==="complete_actual_runtime_bytes"&&x.copy_of===undefined,"actual runtime provenance, no oracle substitution: "+path);const b=bytes(x);pinEqual(C.pin(b,I),index.get(path),"complete actual artifact: "+path);received.set(path,b);receivedRows.push({path,...pin(index.get(path)),provenance:x.provenance});}
 received.set("RESULT.json",I.utf8(t.result));receivedRows.push({path:"RESULT.json",...I.pinText(t.result),provenance:"complete_actual_runtime_bytes"});
 function read(path){if(received.has(path))return received.get(path);const slash=path.indexOf("/"),arm=path.slice(0,slash),rel=path.slice(slash+1);need(["original","tested","after","formatted"].includes(arm)&&inputBytes.has(rel),"requested known input copy: "+path);const b=inputBytes.get(rel);pinEqual(C.pin(b,I),index.get(path),"known copy manifest equality: "+path);return b;}
 function text(path){return utf8(read(path));}
 function json(path){return JSON.parse(text(path));}
 function artifact(row,path){need(row&&row.path===path&&index.has(path),"artifact exact path: "+path);pinEqual(row,index.get(path),"artifact whole identity: "+path);}
 const launch=JSON.parse(t.launch),term=terminalFrom(t),output=JSON.parse(t.output);
 need(t.job_id===JOB,"frozen actual job identifier");
 need(launch.audit_recorded===true&&launch.reused===false&&launch.launch.ok===true&&launch.job.id===t.job_id&&launch.job.host==="rog"&&launch.job.idempotency_key===KEY,"unique actual audited launch");
 same(launch.job.args,req.args,"actual full native launch argv");
 need(launch.job.executable===req.executable&&launch.job.cwd===req.cwd&&launch.job.launch_state==="launched"&&launch.job.launch_error===null,"actual launched executable/root");
 same(launch.job.env_keys,[],"actual launch has no explicit environment overrides");
 need(term.job_id===t.job_id&&term.state==="succeeded"&&term.exit_code===0&&term.timed_out===false&&term.cancelled===false&&term.automatic_retry===false,"actual original terminal success, no timeout/cancel/retry");
 need(term.audit_recorded===true&&term.output_complete===true&&term.output_durable===true&&term.terminal_publication_confirmed===true&&term.terminal_publication_protocol===1,"authoritative durable complete H terminal");
 need(output.audit_recorded===true&&output.job_id===t.job_id,"actual whole H output identity");
 for(const stream of["stdout","stderr"]){const x=output[stream],b=I.utf8(x.text);need(x.offset===0&&x.next_offset===b.length&&x.size===b.length&&x.eof===true,"complete H output byte extent");equalBytes(unhex(x.bytes_hex),b,"H text and whole binary hex agree");need(term.log_bytes[stream].seen===b.length&&term.log_bytes[stream].stored===b.length&&term.log_synced[stream]===true&&term.log_truncated[stream]===false&&term.log_errors[stream]===null,"whole H output terminal binding");}
 need(output.stderr.text===""&&output.stdout.text.endsWith("\n")&&output.stdout.text.trim().split("\n").length===1,"one final publication, no uncaptured stderr");
 const publication=JSON.parse(output.stdout.text);
 need(publication.root===ROOT&&publication.exit_code===0&&publication.native_execution_complete===true&&publication.formatted_sources_qualified===false&&publication.installed_MCP_owner_qualified===false&&publication.old_mkl_uniform_bridge_closed===false,"final actual publication scope");
 pinEqual(publication.result,I.pinText(t.result),"whole RESULT final publication");pinEqual(publication.manifest,I.pinText(t.manifest),"whole MANIFEST final publication");same(publication.archive,m.archive,"final whole archive record");
 need(r.exit_code===0&&r.native_execution_complete===true&&r.five_methods_confirmed===true&&r.four_complete_responses_confirmed===true&&r.required_fmt_confirmed===true&&!r.error,"all actual parent gates passed");
 need(r.formatted_sources_qualified===false&&r.ROOT_acceptance_pending===true&&r.old_mkl_uniform_bridge_closed===false&&r.installed_MCP_owner_qualified===false&&r.full_model_calls===0&&r.training_calls===0&&r.package_installs===0,"parent boundaries retained");
 same(r.selection_before,NO_SELECTION,"no initial selector modification");same(r.selection_after,NO_SELECTION,"no final selector modification");
 need(r.profile===cfg.profile&&r.core_delivery===cfg.core_delivery,"new explicit profile and Core delivery");
 need(finite(r.wall_seconds_before_publication)&&r.wall_seconds_before_publication>=0&&r.wall_seconds_before_publication<=180&&finite(m.publication_wall_seconds)&&m.publication_wall_seconds>=r.wall_seconds_before_publication&&m.publication_wall_seconds<=200,"actual work/publication wall budgets");
 for(const k of["parent_cpu_seconds","reaped_children_cpu_seconds"])need(finite(r[k])&&r[k]>=0,"reported finite CPU component");
 same(r.native_counters,COUNTERS,"whole parent actual call counters");
 need(m.native_execution_complete===true&&m.formatted_sources_qualified===false&&m.ROOT_acceptance_pending===true&&m.not_a_filesystem_quota_or_strong_sandbox_claim===true&&m.installed_MCP_owner_qualified===false&&m.old_mkl_uniform_bridge_closed===false&&m.full_model_calls===0&&m.training_calls===0&&m.package_installs===0,"manifest actual scope retained");
 const archiveIndex=json("ARCHIVE_INDEX.json");need(archiveIndex.schema==="hepta.hia.reference-head.archive-index.v1"&&archiveIndex.native_execution_complete===true&&archiveIndex.formatted_sources_qualified===false,"complete runtime archive index");
 same(archiveIndex.files,m.files.filter(x=>x.path!=="ARCHIVE_INDEX.json"),"all actual inventory rows match original archive index");
 need(archiveIndex.output_total_bytes===archiveIndex.files.reduce((s,x)=>s+x.bytes,0)&&m.output_total_bytes===m.files.reduce((s,x)=>s+x.bytes,0)&&archiveIndex.output_total_bytes<=67108864,"complete inventory byte accounting");

 same(r.tools_before,cfg.fixed_tools,"actual accepted Python/Git/just/uv identities");
 same(r.tools_after,r.tools_before,"actual fixed tools unchanged");
 same(r.native_tools_after,r.native_tools_before,"actual GNU linker unchanged");
 need(Object.keys(r.native_tools_before).length===1&&r.native_tools_before[cfg.linker].requested===cfg.linker,"one observed explicit GNU linker");
 const ld=r.native_tools_before[cfg.linker];need(typeof ld.resolved==="string"&&ld.resolved.startsWith("/")&&ld.bytes>0&&/^[a-f0-9]{64}$/.test(ld.sha256),"whole observed linker identity");
 const gbase=["/usr/bin/git","-c","core.hooksPath=/dev/null","-c","commit.gpgsign=false","-c","core.autocrlf=false","-c","core.fsmonitor=false","-c","maintenance.auto=false","-c","gc.auto=0","-c","user.name=Hepta Native Fixture","-c","user.email=native-fixture@example.invalid","-C",ROOT+"/after"];
 const commands=[];function command(label,argv,cwd,timeout){commands.push({label,argv,cwd,timeout});}
 function git(args){command("git_"+String(commands.length).padStart(3,"0"),gbase.concat(args),ROOT,15);}
 function changed(){git(["diff","--name-only","--no-renames","-z","HEAD","--"]);git(["ls-files","--others","--exclude-standard","-z"]);}
 for(const [i,path]of Object.keys(cfg.fixed_tools).concat([cfg.linker]).entries())command("tool_version_"+i,[path,"--version"],ROOT,10);
 git(["init","--quiet","--template=","--initial-branch=fixture"]);git(["add","--all"]);git(["commit","--quiet","-m","unchanged formatter support only"]);git(["rev-parse","HEAD"]);git(["rev-parse","HEAD^{tree}"]);git(["status","--porcelain=v1","--untracked-files=all"]);
 changed();command("actual_hia_build_and_calls",null,ROOT,140);changed();
 command("required_fmt",["/home/qian-qi/.cargo/bin/just","fmt"],ROOT+"/after/codex-rs",30);changed();
 for(let i=0;i<3;i++){const path=cfg.files[i].path;command("format_diff_"+i,["/usr/bin/git","--no-pager","diff","--no-index","--no-color","--no-ext-diff","--no-textconv","--src-prefix=tested/","--dst-prefix=formatted/",ROOT+"/tested/"+path,ROOT+"/formatted/"+path],ROOT,10);}
 need(commands.length===22&&Array.isArray(r.commands)&&r.commands.length===22,"exact 22 parent commands, no post-format test");
 for(let i=0;i<commands.length;i++){
  const x=r.commands[i],e=commands[i];need(x.label===e.label&&x.cwd===e.cwd&&x.timeout_seconds===e.timeout,"fixed actual command order/cwd/timeout "+i);
  if(e.argv)same(x.argv,e.argv,"complete actual command argv "+i);else{same(x.argv.slice(0,7),["/usr/bin/python3","-I","-S","-B",ROOT+"/tested/"+SCOPE+"/build_and_call.py",ROOT,I.pinText(t.input).sha256],"actual isolated worker argv");need(x.argv.length===8&&typeof x.argv[7]==="string"&&finite(Number(x.argv[7]))&&Number(x.argv[7])>0,"actual positive finite absolute monotonic deadline");}
  need(x.timed_out===false&&x.output_limit_exceeded===false&&x.issue===null&&finite(x.wall_seconds)&&x.wall_seconds>=0,"complete command without timeout/capture issue");
  if(i<19)need(x.returncode===0,"real non-diff child exit 0");
  for(const stream of["stdout","stderr"]){const path=x.label+"."+stream;artifact(x[stream],path);need(read(path).length<=1048576,"full command log within successful memory cap");}
 }
 need(text("tool_version_4.stdout").startsWith("GNU ld "),"actual supported GNU ld identification");
 for(const i of[8,9])need(/^[a-f0-9]{40}\n$/.test(text("git_"+String(i).padStart(3,"0")+".stdout")),"actual private fixture Git identity");
 need(r.fixture_baseline_commit===text("git_008.stdout").trim()&&r.fixture_baseline_tree===text("git_009.stdout").trim()&&text("git_010.stdout")==="","whole actual clean support baseline");
 const payloadPaths=cfg.files.map(x=>x.path).sort();same(r.changed_before_tests,payloadPaths,"exact seven new source/fixture paths");
 for(const [a,b]of[[11,12],[14,15],[17,18]]){need(text("git_"+String(a).padStart(3,"0")+".stdout")==="","tracked formatter support unchanged");const raw=text("git_"+String(b).padStart(3,"0")+".stdout");need(raw.endsWith("\0"),"complete NUL path list");same(raw.slice(0,-1).split("\0").sort(),payloadPaths,"all exact new source paths retained");}
 const workerStdout=text("actual_hia_build_and_calls.stdout"),workerStderr=text("actual_hia_build_and_calls.stderr");
 need(workerStdout.endsWith("\n")&&workerStdout.trim().split("\n").length===1,"one complete worker publication");
 const workerPublication=JSON.parse(workerStdout);need(workerPublication.successful===true&&workerPublication.exit_code===0,"worker publication success");
 artifact(workerPublication.result,"run/BUILD_CALL_RESULT.json");artifact(r.actual_worker_result,"run/BUILD_CALL_RESULT.json");
 const testLines=workerStderr.split("\n").filter(x=>x.startsWith("test_"));
 need(testLines.length===5,"five and only five actual unittest method lines");
 METHODS.forEach((name,i)=>need(testLines[i].startsWith(name+" (")&&testLines[i].endsWith(" ... ok"),"actual exact named method successful"));
 need(/^Ran 5 tests in [0-9.]+s$/m.test(workerStderr)&&/\nOK\n$/.test(workerStderr)&&!/\.\.\. (?:skipped|FAIL|ERROR)/.test(workerStderr),"actual five-method zero-skip unittest terminal");
 const sourceRows=bundle.files.map(x=>({path:x.path,...pin(x)}));
 same(r.compiler_source_before,sourceRows,"all 298 actual compiler source inputs");
 same(r.compiler_source_after_tests,sourceRows,"all compiler source after native");
 same(r.compiler_source_after_fmt,sourceRows,"all compiler source after fmt");
 same(r.source_staging_inputs,bundle.packs.map(x=>({name:x.name,...pin(x)})),"whole six actual immutable staging parts");
 const originalRows=cfg.files.map(x=>({path:x.path,...pin(x)}));
 same(r.source_before,originalRows,"seven full actual tested inputs");
 same(r.source_after_tests,originalRows,"seven inputs unchanged after actual tests");
 const w=json("run/BUILD_CALL_RESULT.json");
 need(w.schema==="hepta.hia.reference-head.build-call-result.v1"&&w.successful===true&&w.exit_code===0&&!w.error&&!w.deadline_exhausted_before_publication,"actual worker success including publication gates");
 pinEqual(w.input,I.pinText(t.input),"worker full input identity");pinEqual(w.source_manifest,I.pinText(cfg.source_bundle.content),"worker official source manifest");
 need(w.official_source_commit===COMMIT&&w.portable_source_profile===true&&w.installed_MCP_owner_qualified===false&&w.old_MKL_uniform_bridge_closed===false&&w.full_model_calls===0&&w.training_calls===0&&w.package_installs===0,"worker independent portable source scope");
 for(const key of["verify_succeeded","emit_succeeded","compile_succeeded","native_calls_succeeded"])need(w[key]===true,"actual completed stage "+key);
 same(w.selection_before,NO_SELECTION,"worker original selectors absent");same(w.selection_after,NO_SELECTION,"worker selectors retained absent");
 need(finite(w.worker_wall_seconds)&&w.worker_wall_seconds>=0&&w.worker_wall_seconds<140&&finite(w.worker_cpu_seconds)&&w.worker_cpu_seconds>=0&&w.worker_cpu_seconds<55,"worker actual own CPU and wall budgets");
 const ceilings={RLIMIT_AS:[536870912,536870912],RLIMIT_CPU:[60,61],RLIMIT_FSIZE:[16777216,16777216],RLIMIT_NOFILE:[256,256],RLIMIT_CORE:[0,0]};
 same(Object.keys(w.limits).sort(),Object.keys(ceilings).sort(),"five actual inherited resource limits");
 for(const [key,cap]of Object.entries(ceilings)){const pair=w.limits[key];need(Array.isArray(pair)&&pair.length===2&&pair.every((v,i)=>Number.isSafeInteger(v)&&v>=0&&v<=cap[i])&&pair[0]<=pair[1],"actual resource cap retained or stricter: "+key);}
 for(const [field,path]of[["source_before","run/SOURCE_BEFORE.json"],["source_after","run/SOURCE_AFTER.json"],["canonical_core_file","run/VERIFIED_CORE.json"],["verification_file","run/VERIFICATION.json"],["object_file","run/GENERATED.o"],["machine_text_file","run/GENERATED.text"],["compile_receipt_file","run/COMPILE.json"],["commands_file","run/LINKER_COMMANDS.json"],["library","run/reference-head.so"]])artifact(w[field],path);
 same(json("run/SOURCE_BEFORE.json"),sourceRows,"actual worker entire source before");
 same(json("run/SOURCE_AFTER.json"),sourceRows,"actual worker entire source after");
 equalBytes(read("run/SOURCE_BEFORE.json"),read("run/SOURCE_AFTER.json"),"source record full byte equality");
 const sourceMap=new Map(bundle.files.map(x=>[x.path,x]));
 for(const key of["loaded_sources_after_verify","loaded_sources_after_emit","loaded_sources_after_compile","loaded_sources_after_calls"]){
  const rows=w[key];need(Array.isArray(rows)&&rows.length>0&&rows[0].module==="hepta"&&rows.length<=293,"actual loaded HIA source set");
  const seen=new Set();for(const x of rows){need(typeof x.module==="string"&&!seen.has(x.module)&&sourceMap.has(x.source),"unique actual loaded HIA module");seen.add(x.module);const p=x.module==="hepta"?"hepta/__init__.py":x.module.replaceAll(".","/")+".py";need(x.source===p,"ordinary module to actual source path");pinEqual(x,sourceMap.get(p),"actual loaded source exact fixed bytes");}
 }
 const boundNames=["hepta.hia_json_preflight_native","hepta.hia_loaded_source","hepta.hia_native_admission_io"];
 same(Object.keys(w.executed_source_bindings_before).sort(),boundNames,"three official executed-code checks");
 same(w.executed_source_bindings_after,w.executed_source_bindings_before,"official executed source checks unchanged");
 for(const x of Object.values(w.executed_source_bindings_before)){need(x&&typeof x==="object"&&!Array.isArray(x)&&Object.keys(x).length>0,"nonempty official source binding");for(const [filename,digest]of Object.entries(x)){need(sourceMap.has("hepta/"+filename)&&sourceMap.get("hepta/"+filename).sha256===digest,"official actual code-source identity belongs to frozen package");}}

 const submitted=cfg.files[0],originalCore=JSON.parse(submitted.content),canonicalBytes=read("run/VERIFIED_CORE.json"),canonicalCore=JSON.parse(utf8(canonicalBytes));
 walkSafe(originalCore);walkSafe(canonicalCore);same(canonicalCore,originalCore,"official canonical Core preserves full submitted document");
 pinEqual(w.submitted_core,submitted,"actual submitted complete Core");
 const verification=json("run/VERIFICATION.json"),canonicalPin=C.pin(canonicalBytes,I);
 need(verification.schema==="hepta.hia.program-verification.v1"&&verification.ok===true&&verification.functions_checked===15&&verification.blocks_checked===128&&verification.word_bits===64&&verification.source_required===false,"actual official full Core verification");
 need(verification.program_sha256===canonicalPin.sha256&&verification.input_sha256===canonicalPin.sha256,"official verification canonical identities");
 const scalarTypes=new Set(["i8","i16","i32","i64","u8","u16","u32","u64","isize","usize","bool","unit"]);
 const scalarEntries=originalCore.functions.filter(f=>f.params.every(p=>typeof p.type==="string"&&scalarTypes.has(p.type))&&f.returns.every(x=>typeof x==="string"&&scalarTypes.has(x))).map(f=>f.name).sort();
 need(originalCore.schema==="hepta.hia.program.v6"&&verification.profile==="closed-ssa-integer-byte-resources-range-fill-64-v6","fixed original primitive Core profile");
 same(verification.normalization,{input_sha256:canonicalPin.sha256,core_sha256:canonicalPin.sha256,input_schema:originalCore.schema,input_profile:verification.profile,core_schema:originalCore.schema,core_profile:verification.profile,structured_elaboration_rechecked:false,primitive_core_rechecked:true,source_ast_required:false,public_scalar_entrypoints:scalarEntries},"complete original primitive normalization and canonical identity");
 need(verification.claims.typed_closed_ssa_checked===true&&verification.claims.linear_resources_and_loan_provenance_checked===true&&verification.claims.whole_language_soundness_proved===false&&verification.claims.backend_refinement_proved===false,"official verification scope");
 const image=w.image;need(image.profile===PROFILE&&image.target==="x86_64-unknown-linux-gnu"&&image.machine_plan_sha256===null&&image.core_sha256===canonicalPin.sha256&&image.input_sha256===canonicalPin.sha256&&/^[a-f0-9]{64}$/.test(image.implementation_sha256),"actual explicit byte machine image identity");
 same(image.exports,FOREIGN.map(x=>x[0]),"exact exported byte functions");same(image.foreign_buffer_exports,FOREIGN,"actual immutable byte extents");
 need(image.function_frames.length===15,"actual complete frame inventory");
 same(image.function_frames.map(x=>x[0]).sort(),originalCore.functions.map(x=>x.name).sort(),"all actual function frame names");
 for(const frame of image.function_frames)need(frame.length===2&&Number.isSafeInteger(frame[1])&&frame[1]>=0&&frame[1]<=16777216,"bounded actual frame record");
 const compile=json("run/COMPILE.json");
 need(compile.schema==="hepta.hia.program.direct-native.v1"&&compile.ok===true&&compile.status==="native_emitted_not_executed"&&compile.profile===PROFILE&&compile.target===image.target&&compile.kind==="shared"&&compile.output===ROOT+"/run/reference-head.so"&&compile.machine_plan_sha256===null&&compile.implicit_profitability_optimizer_used===false&&compile.parent_death_guarded_linker===true,"actual official pre-call compile receipt");
 need(compile.input_sha256===image.input_sha256&&compile.core_sha256===image.core_sha256&&compile.implementation_sha256===image.implementation_sha256&&compile.object_sha256===index.get("run/GENERATED.o").sha256&&compile.machine_text_sha256===index.get("run/GENERATED.text").sha256&&compile.machine_text_bytes===index.get("run/GENERATED.text").bytes,"actual emission full object/text identities");
 need(compile.artifact_sha256===w.library.sha256&&compile.artifact_bytes===w.library.bytes,"actual published library identity");
 same(compile.exports,image.exports,"actual linked exports");same(compile.foreign_buffer_exports,FOREIGN,"actual compiled byte extents");
 same(compile.function_frames,Object.fromEntries(image.function_frames),"actual compiler frame record agrees");
 need(compile.toolchain.path===ld.resolved&&compile.toolchain.sha256===ld.sha256&&compile.toolchain.mode==="gnu-ld"&&compile.toolchain.role==="link_generated_object_only","actual GNU linker source-independent identity");
 for(const [key,value]of Object.entries({standalone_core_reverified:true,direct_machine_code:true,llvm_ir_used:false,llvm_codegen_used:false,assembler_used:false,source_ast_required:false,rust_reference_required:false,rust_codegen_used:false,c_codegen_used:false,fallback_used:false,external_linker_used:true,native_execution_qualified:false,backend_refinement_proved:false,whole_language_soundness_proved:false,self_hosted:false,foreign_buffer_entrypoints_exposed:true}))need(compile.claims[key]===value,"original compile claim boundary "+key);
 const linkerCommands=json("run/LINKER_COMMANDS.json");same(w.commands,linkerCommands,"whole actual child linker command record");need(linkerCommands.length===2,"GNU ld version and one real link");
 const flags=["-m","elf_x86_64","-shared","-z","defs","-z","noexecstack","-z","relro","-z","now","--build-id=none","--hash-style=both"];same(compile.flags,flags,"fixed actual GNU ld flags");
 same(linkerCommands[0].argv,[ld.resolved,"--version"],"actual GNU ld version invocation");
 const link=linkerCommands[1].argv;need(link.length===flags.length+5&&link[0]===ld.resolved,"actual finite link argv");same(link.slice(1,1+flags.length),flags,"actual link flags");
 const obj=link[1+flags.length],lib=link[4+flags.length];need(typeof obj==="string"&&obj.startsWith(ROOT+"/run/.hia-direct-")&&obj.endsWith("/program.o")&&obj.slice(0,-1)+"so"===lib,"actual private linked object/library path");
 same(link.slice(2+flags.length,4+flags.length),["-lc","-o"],"actual libc link and output flags");
 const linkerFiles=[];
 for(let i=0;i<2;i++){const row=linkerCommands[i];need(row.status==="completed"&&row.returncode===0&&!row.error,"real successful linker command");
  const guard=row.process_guard;need(guard.profile==="linux-pdeathsig-sigkill-exec-v1"&&guard.module==="hepta.hia_agent_exec"&&guard.sha256===sourceMap.get("hepta/hia_agent_exec.py").sha256,"actual original official parent-death guard");
  const args=guard.capture_argv;need(args.length===row.argv.length+7&&args[0]==="/usr/bin/python3"&&/^[1-9][0-9]*$/.test(args[6]),"actual same-PID guarded compiler execution");same(args.slice(1,6),["-B","-E","-s","-m","hepta.hia_agent_exec"],"official exact guard flags");same(args.slice(7),row.argv,"whole guarded tool argv");
  for(const stream of["stdout","stderr"]){const raw=unhex(row[stream+"_hex"]),path="run/linker-"+i+"."+stream;need(row[stream+"_complete"]===true&&row[stream+"_total_bytes"]===raw.length,"complete actual linker stream");equalBytes(read(path),raw,"whole actual linker stream hex");linkerFiles.push({path,...C.pin(raw,I),complete:true,declared_total_bytes:raw.length});}
 }
 same(w.linker_log_files,linkerFiles,"all four whole actual linker logs preserved");
 need(text("run/linker-0.stdout").startsWith("GNU ld ")&&compile.toolchain.version===text("run/linker-0.stdout").split("\n")[0],"actual toolchain version bound to raw version log");
 function elfHeader(path,type){if(received.has(path)){const b=read(path);need(b.length>=64&&hex(b.slice(0,7))==="7f454c46020101"&&(b[16]|b[17]<<8)===type&&(b[18]|b[19]<<8)===62,"received actual x86_64 ELF header: "+path);}}
 elfHeader("run/GENERATED.o",1);elfHeader("run/reference-head.so",3);

 const calls=json("run/NATIVE_CALLS.json"),derived=expectedRows(cfg),actualHeads=[];
 need(calls.schema==="hepta.hia.reference-head.native-calls.v1"&&calls.successful===true&&calls.tests_run===5&&calls.errors===0&&calls.failures===0&&calls.skipped===0,"five actual native methods without failure/skip");
 same(calls.methods,METHODS,"five frozen actual methods");same(calls.counters,COUNTERS,"actual all native counters");
 same(derived.counters,COUNTERS,"independently reconstructed fixed fixture denominators");
 need(calls.loaded_via_official_sealed_snapshot===true&&calls.restype==="ctypes.c_uint64"&&calls.both_status_words_checked===true&&calls.allocation_failure_native_tested===false&&calls.address_overflow_native_tested===false&&calls.post_format_retest===false,"actual borrowed ABI ownership/status/test boundaries");
 pinEqual(calls.library_pin,w.library,"actual library inspected by sealed caller");
 pinEqual(calls.parameter_pin,cfg.files.find(x=>x.path.endsWith("/THETA0_IMAGE_HEAD.f32")),"full original extracted image-head parameters");
 const supportNames=[["hepta.hia_agent_runner","hepta/hia_agent_runner.py"],["hepta.hia_program_selfhost","hepta/hia_program_selfhost.py"],["hepta.native_mapping_identity","hepta/native_mapping_identity.py"]];
 same(calls.official_support_sources,supportNames.map(([module,path])=>({module,...pin(sourceMap.get(path))})),"actual three whole official sealed-caller sources");
 need(calls.rows.length===3184,"all 3184 actual call records received");
 for(let i=0;i<derived.rows.length;i++)same(calls.rows[i],derived.rows[i],"complete actual native call record "+i);
 same(calls.response_files,derived.responses,"all actual complete response file records");
 const callResult=w.call_result;
 need(callResult.successful===true&&callResult.native_executed===true&&callResult.tests_run===5&&callResult.report_file.name==="NATIVE_CALLS.json","worker actual caller return");
 pinEqual(callResult.report_file,index.get("run/NATIVE_CALLS.json"),"whole caller report publication");
 pinEqual(callResult.library_pin,w.library,"caller-returned actual library");
 same(callResult.counters,COUNTERS,"caller-returned complete counters");same(callResult.response_files,derived.responses,"caller-returned response files");
 for(let i=0;i<4;i++){
  const h=derived.heads[i],path="run/response-"+i+".bin",b=read(path);
  equalBytes(b,C.decode(h.response_base64),"complete actual vector independently equals frozen oracle "+i);
  need(b.length===12292&&hex(b.slice(0,4))==="48524f31","complete actual HRO1 payload");
  pinEqual(C.pin(b,I),h.response_pin,"actual full response identity "+i);
  actualHeads.push({case:h.name,path,...C.pin(b,I),all_bytes_equal:true});
 }
 same(r.actual_head_responses,actualHeads,"parent full actual response comparisons");
 const formatRows=[];
 need(r.format_differences.length===3&&r.format_exit_code===0,"three actual full source diffs and fmt exit0");
 cfg.files.slice(0,3).forEach((row,i)=>{
  const before=utf8(inputBytes.get(row.path)),after=text("formatted/"+row.path),diff=text("format_diff_"+i+".stdout"),equal=before===after;
  need((diff==="")===equal,"complete actual diff distinguishes changed source");
  need(replayDiff(before,diff)===after,"full actual format diff replays entire postimage");
  equalBytes(read("after/"+row.path),read("formatted/"+row.path),"preserved format postimages exact");
  need(r.commands[19+i].returncode===(equal?0:1),"real Git source-diff exit distinction");
  same(r.format_differences[i],{path:row.path,equal,tested:I.pinText(before),formatted:I.pinText(after),full_diff:{path:"format_diff_"+i+".stdout",...I.pinText(diff)}},"complete source/diff identity record");
  formatRows.push({path:row.path,equal,tested:I.pinText(before),formatted:I.pinText(after),diff:I.pinText(diff),full_delta_replayed:true,semantic_equivalence_reviewed:false});
 });
 for(const row of cfg.files){for(const arm of["original","tested"])pinEqual(index.get(arm+"/"+row.path),row,"original actual-tested input retained");
  if(cfg.files.indexOf(row)>=3)for(const arm of["after","formatted"])pinEqual(index.get(arm+"/"+row.path),row,"actual immutable fixture/data after fmt");}
 for(const row of cfg.support)for(const arm of["original","after"])pinEqual(index.get(arm+"/"+row.path),row,"unchanged full formatter support");
 same(r.source_after_fmt,cfg.files.map(row=>({path:row.path,...pin(index.get("after/"+row.path))})),"all actual source/data postimages");
 same(r.formatted_sources,cfg.files.map(row=>({path:"formatted/"+row.path,...pin(index.get("formatted/"+row.path))})),"all preserved formatted input copies");
 const formatEqual=formatRows.every(x=>x.equal);
 need(r.formatted_equal_tested===formatEqual&&r.formatted_source_status===(formatEqual?"BYTE_IDENTICAL_PENDING_ROOT_ACCEPTANCE":"CHANGED_PENDING_COMPLETE_DELTA_REVIEW_AND_NEW_PIN_BINDING"),"formatted-source status preserves pending separate semantic review");
 const wanted=new Set(["INPUT.json","CARRIER.py","COMPILER_MANIFEST.json","RESULT.json","ARCHIVE_INDEX.json"]);
 for(const row of cfg.files)for(const arm of["original","tested","after","formatted"])wanted.add(arm+"/"+row.path);
 for(const row of cfg.support)for(const arm of["original","after"])wanted.add(arm+"/"+row.path);
 for(const row of bundle.files)wanted.add("compiler/"+row.path);
 for(const row of bundle.packs)wanted.add("source-packs/"+row.name);
 for(const row of r.commands)for(const stream of["stdout","stderr"])wanted.add(row.label+"."+stream);
 for(const name of["SOURCE_BEFORE.json","SOURCE_AFTER.json","VERIFIED_CORE.json","VERIFICATION.json","GENERATED.o","GENERATED.text","COMPILE.json","LINKER_COMMANDS.json","BUILD_CALL_RESULT.json","NATIVE_CALLS.json","reference-head.so",...Array.from({length:4},(_,i)=>"response-"+i+".bin"),"linker-0.stdout","linker-0.stderr","linker-1.stdout","linker-1.stderr"])wanted.add("run/"+name);
 need(wanted.size===410,"frozen complete successful inventory denominator");
 same([...index.keys()].sort(),[...wanted].sort(),"every expected runtime file and no unaccounted file");
 const nativeOnly=reception.files.filter(x=>x.mode==="native_only_whole_hash_plus_required_file_info"),fileInfo=t.native_file_info||{},retained=[];
 const requiredInfo=["EVIDENCE.zip",...nativeOnly.map(x=>x.path)],allowedInfo=new Set([...requiredInfo,"run/reference-head.so"]);
 need(requiredInfo.every(p=>Object.prototype.hasOwnProperty.call(fileInfo,p))&&Object.keys(fileInfo).every(p=>allowedInfo.has(p)),"complete native-only H metadata, no unrelated file info");
 for(const path of Object.keys(fileInfo).sort()){
  const raw=fileInfo[path],info=JSON.parse(raw),row=path==="EVIDENCE.zip"?m.archive:index.get(path);
  need(info.path===ROOT+"/"+path&&info.size===row.bytes&&info.sha256===row.sha256&&typeof info.version==="string"&&info.version!==""&&Number.isSafeInteger(info.mode)&&info.mode>=0,"whole actual file_info matches native hash/size");
  need(info.metadata&&info.metadata.link_count===1&&Number.isSafeInteger(info.metadata.uid)&&info.metadata.uid>0&&info.metadata.mode===info.mode,"ordinary actual retained file metadata");
  retained.push({path,...pin(row),file_info:I.pinText(raw),version:info.version,native_complete_streaming_hash:true,ROOT_full_bytes_received:received.has(path),scope:path==="EVIDENCE.zip"?"Native archive completely hashed and each entry read back; ZIP bytes not copied to ROOT.":"Actual library whole bytes received only when explicitly listed as a received artifact."});
 }
 need(receivedRows.length+reconstructedRows.length+nativeOnly.length===m.files.length,"all runtime manifest originals accounted for exactly once");
 return{schema:"hepta.hia.reference-head.native-independent-acceptance.v1",checks,job:t.job_id,
  input:I.pinText(t.input),carrier:I.pinText(t.carrier),request:I.pinText(t.request),launch:I.pinText(t.launch),status:I.pinText(t.status),terminal_pointer:t.terminal_pointer,whole_H_output:I.pinText(t.output),result:I.pinText(t.result),manifest:I.pinText(t.manifest),
  official_source_repository:bundle.repository,official_source_commit:COMMIT,official_source_files:298,official_source_bytes:4543566,official_core_verified:true,official_emit_and_compile_succeeded:true,
  native_execution_accepted:true,actual_methods:5,actual_failures:0,actual_skipped:0,counters:COUNTERS,actual_linker_commands:2,actual_parent_commands:22,
  complete_actual_responses:actualHeads,complete_actual_response_bytes:49168,complete_actual_output_words:12288,
  actual_fmt_exit:0,format_delta:formatRows,format_postimage_semantic_review_pending:!formatEqual,formatted_sources_qualified:false,no_post_format_native_call:true,
  raw_tested_sources:cfg.files.slice(0,3).map(x=>({path:x.path,...pin(x)})),
  actual_resource_limits:w.limits,worker_own_cpu_seconds:w.worker_cpu_seconds,worker_wall_seconds:w.worker_wall_seconds,whole_tree_CPU_measurement_claimed:false,H_resource_request:cfg.limits,actual_cgroup_limits_independently_observed:false,
  manifest_entries:m.files.length,received_complete_artifacts:receivedRows,received_complete_artifact_bytes:receivedRows.reduce((s,x)=>s+x.bytes,0),reconstructed_artifacts:reconstructedRows,reconstructed_artifact_bytes:reconstructedRows.reduce((s,x)=>s+x.bytes,0),native_only_artifacts:nativeOnly,native_file_info:retained,
  full_library_received:received.has("run/reference-head.so"),full_archive_received:false,
  installed_MCP_owner_qualified:false,old_mkl_uniform_bridge_closed:false,full_model_calls:0,training_calls:0,package_installs:0,allocation_failure_native_tested:false,address_overflow_native_tested:false,
  limitations:["All actual provenance depends on ROOT receiving the original authoritative H records; byte checks cannot authenticate an invented report.",
  "Only this fixed standalone portable source checkout and explicit borrowed-byte profile are qualified. Installed MCP scalar/owner profiles and old MKL are unchanged.",
  "Four full vectors are distinct from 3163 arithmetic rows and 17 validation/ABI calls. No full model, gradient, GPU or foundation-model quality claim follows.",
  "The official compile receipt intentionally remains native_emitted_not_executed; successful calls are supported by the separate real caller record.",
  "Unchanged source copies are reconstructed explicitly; actual responses, verification/build/call records, logs, generated object and text are received in full. Large ZIP bytes are retained only at runtime."]};
}

function expectedRows(cfg){
 const sources=new Map(cfg.files.map(x=>[x.path,x.content])),rows=[],responses=[];
 const status={NonFinite:1,Overflow:2,DivisionByZero:3,OutOfDomain:4,Shape:5,InvalidRequest:6,ParameterRange:7};
 let arithmeticErrors=0;
 function expected(s){if(s.startsWith("!")){need(Object.prototype.hasOwnProperty.call(status,s.slice(1)),"frozen error name");return[status[s.slice(1)],"a5a5a5a5"];}need(/^[a-f0-9]{8}$/.test(s),"exact expected binary32 bits");return[0,(s.match(/../g)||[]).reverse().join("")];}
 for(const [phase,count,file,width]of[["primitive",2580,"PRIMITIVES.tsv",4],["activation",583,"ACTIVATIONS.tsv",2]]){
  const lines=strictLines(sources.get(SCOPE+"/"+file),count,"fixed "+phase);
  lines.forEach((line,index)=>{const f=line.split("\t");need(f.length===width,"fixed arithmetic row fields");if(phase==="primitive")need(["add","mul","div"].includes(f[0])&&/^[a-f0-9]{8}$/.test(f[1])&&/^[a-f0-9]{8}$/.test(f[2]),"frozen primitive opcode/words");else need(/^[a-f0-9]{8}$/.test(f[0]),"frozen activation word");const [code,wanted]=expected(f[f.length-1]);arithmeticErrors+=Number(code!==0);rows.push({phase,index,abi:0,core:code,response_hex:wanted,expected_status:code,expected_hex:wanted});});
 }
 const heads=JSON.parse(sources.get(SCOPE+"/HEAD_CASES.json"));need(heads.length===4,"four frozen complete head cases");
 heads.forEach((h,index)=>{
  need([-1,0,1].includes(h.sigma)&&h.input_words.length===16&&h.input_words.every(x=>/^[a-f0-9]{8}$/.test(x)),"fixed head request");
  const request=new Uint8Array(72);request.set([72,82,70,49]);let offset=4;
  for(const word of [h.sigma>>>0,...h.input_words.map(x=>parseInt(x,16))]){for(let j=0;j<4;j++)request[offset++]=(word>>>(8*j))&255;}
  const response=C.decode(h.response_base64);need(response.length===12292,"whole frozen head output");pinEqual(C.pin(response,I),h.response_pin,"frozen complete head oracle");
  rows.push({phase:"head",index,name:h.name,abi:0,core:0,request_pin:C.pin(request,I),response_pin:pin(h.response_pin),expected_pin:pin(h.response_pin)});
  responses.push({name:"response-"+index+".bin",...pin(h.response_pin)});
 });
 const normal=[["parameter_shape",5,12292],["request_shape",5,12292],["response_shape",5,12291],["request_magic",6,12292],["sigma_outside_contract",6,12292],["input_nonfinite",1,12292],["input_above_cube",4,12292],["last_parameter_nonfinite",1,12292],["last_parameter_range",7,12292],["last_output_activation_rejected",4,12292]];
 const sentinels=new Map([12292,12291].map(n=>[n,C.pin(new Uint8Array(n).fill(165),I)]));
 for(const [name,core,count]of normal)rows.push({phase:"normal_error",name,abi:0,core,response_pin:sentinels.get(count)});
 for(const [name,core]of[["primitive_request_shape",5],["primitive_response_shape",5],["primitive_bad_opcode",6]])rows.push({phase:"normal_error",name,abi:0,core});
 for(const [name,abi,core]of[["extent",1,0],["nonnull_extent_null_pointer",2,0],["mutable_alias_refused",4,0],["readonly_alias_reaches_core_magic_check",0,6]])rows.push({phase:"abi",name,abi,core});
 return{rows,responses,heads,counters:{native_calls:rows.length,primitive_rows:2580,activation_rows:583,arithmetic_error_rows:arithmeticErrors,head_cases:heads.length,core_error_cases:13,abi_cases:4}};
}

function inspect(t){
 checks=0;const issues=[],pins={},out={schema:"hepta.hia.reference-head.partial-reception.v1",job:JOB,accepted:false,automatic_retry_authorized:false,request_replacement_authorized:false,issues};
 try{config(t);}catch(e){issues.push(String(e.message));}
 for(const key of["input","carrier","request","launch","status","output","result","manifest"])if(typeof t[key]==="string")pins[key]=I.pinText(t[key]);
 out.received_outer_pins=pins;
 let terminal=null;try{if(typeof t.status==="string"){terminal=terminalFrom(t);need(terminal.job_id===JOB,"partial original fixed job");out.authoritative_terminal_summary={job_id:terminal.job_id,state:terminal.state,exit_code:terminal.exit_code,timed_out:terminal.timed_out,cancelled:terminal.cancelled,output_complete:terminal.output_complete,output_durable:terminal.output_durable};}}catch(e){issues.push(String(e.message));terminal=null;}
 if(typeof t.result==="string")try{const r=JSON.parse(t.result);out.carrier_summary={schema:r.schema,exit_code:r.exit_code,native_execution_complete:r.native_execution_complete,five_methods_confirmed:r.five_methods_confirmed,four_complete_responses_confirmed:r.four_complete_responses_confirmed,required_fmt_confirmed:r.required_fmt_confirmed,error:r.error||null,commands:Array.isArray(r.commands)?r.commands.map(x=>({label:x.label,returncode:x.returncode,timed_out:x.timed_out,output_limit_exceeded:x.output_limit_exceeded,issue:x.issue})):null};}catch(e){issues.push("partial RESULT parse: "+String(e.message));}
 if(typeof t.result==="string"&&typeof t.manifest==="string")try{
  const p=P.plan(t);out.reception_plan=p;out.missing_complete_actual_paths=[];out.complete_partial_files=[];
  const index=new Map(p.files.map(x=>[x.path,x]));
  for(const path of p.required_whole_files){if(!t.files||!Object.prototype.hasOwnProperty.call(t.files,path)){out.missing_complete_actual_paths.push(path);continue;}
   const x=t.files[path];try{need(x.provenance==="complete_actual_runtime_bytes"&&x.copy_of===undefined,"partial actual provenance: "+path);const b=bytes(x);pinEqual(C.pin(b,I),index.get(path),"partial actual whole file: "+path);out.complete_partial_files.push({path,...pin(index.get(path))});
    if(path==="run/BUILD_CALL_RESULT.json"){const w=JSON.parse(utf8(b));out.worker_declared_stage_summary={exit_code:w.exit_code,successful:w.successful,verify_succeeded:w.verify_succeeded,emit_succeeded:w.emit_succeeded,compile_succeeded:w.compile_succeeded,native_calls_succeeded:w.native_calls_succeeded,error:w.error||null,deadline_exhausted_before_publication:w.deadline_exhausted_before_publication===true};}
   }catch(e){issues.push(String(e.message));}}
  out.supplied_unrequested_paths=Object.keys(t.files||{}).filter(path=>!p.required_whole_files.includes(path)).sort();
 }catch(e){issues.push("partial inventory: "+String(e.message));}
 const failed=terminal&&(terminal.state==="failed"||terminal.timed_out===true||terminal.cancelled===true||(Number.isInteger(terminal.exit_code)&&terminal.exit_code!==0));
 out.classification=failed?"ORIGINAL_TERMINAL_FAILURE_PRESERVED":"INCOMPLETE_OR_UNACCEPTED_ORIGINAL_EVIDENCE";
 out.checks=checks;out.scope="This preserves partial originals and declared stage progress only. It never accepts native success, treats tool failure as a semantic counterexample, relaxes a gate, or authorizes a new request/key.";
 return out;
}
function assess(t){try{return verify(t);}catch(error){const attempted=checks,partial=inspect(t);return{schema:"hepta.hia.reference-head.unaccepted-native-evidence.v1",accepted:false,native_execution_accepted:false,failed_gate:String(error.message),checks_before_failed_gate:attempted,partial,automatic_retry_authorized:false};}}
function expectations(t){checks=0;const {cfg}=config(t),x=expectedRows(cfg);same(x.counters,COUNTERS,"source-only reconstructed expected native call counts");return{schema:"hepta.hia.reference-head.expected-call-records.v1",checks,actual_native_execution:false,...x};}
return{plan:t=>P.plan(t),knownCopies:(t,paths)=>P.knownCopies(t,paths),verify,assess,inspect,expectations};
}
