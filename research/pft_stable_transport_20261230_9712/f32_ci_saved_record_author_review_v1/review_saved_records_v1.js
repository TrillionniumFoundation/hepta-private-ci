"use strict";
// Read-only saved-record review. No filesystem, imports, process, Rust, Cargo,
// tests, model, or CI calls. The original CI author wrote this reviewer.
// sha256Utf8 below is used only for byte identity.
function sha256Utf8(s) {
 const u=unescape(encodeURIComponent(s)), a=Array.from(u,c=>c.charCodeAt(0)), bits=a.length*8;
 a.push(128); while(a.length%64!==56)a.push(0);
 for(let i=7;i>=0;i--)a.push(Math.floor(bits/2**(8*i))&255);
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],rr=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let off=0;off<a.length;off+=64){
  const w=new Array(64);for(let i=0;i<16;i++)w[i]=((a[off+i*4]<<24)|(a[off+i*4+1]<<16)|(a[off+i*4+2]<<8)|a[off+i*4+3])>>>0;
  for(let i=16;i<64;i++){const s0=rr(w[i-15],7)^rr(w[i-15],18)^(w[i-15]>>>3),s1=rr(w[i-2],17)^rr(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;}
  let [aa,b,c,d,e,f,g,hh]=h;
  for(let i=0;i<64;i++){const S1=rr(e,6)^rr(e,11)^rr(e,25),ch=(e&f)^(~e&g),t1=(hh+S1+ch+K[i]+w[i])>>>0,S0=rr(aa,2)^rr(aa,13)^rr(aa,22),maj=(aa&b)^(aa&c)^(b&c),t2=(S0+maj)>>>0;hh=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=aa;aa=(t1+t2)>>>0;}
  [aa,b,c,d,e,f,g,hh].forEach((v,i)=>h[i]=(h[i]+v)>>>0);
 }
 return h.map(x=>x.toString(16).padStart(8,'0')).join('');
}

function reviewSavedF32CIRecordsV1(texts, manifest) {
  const R={schema:"pft.f32-ci.saved-record-author-review.v1",status:"entered",
    author_was_original_ci_author:true,new_scientific_qualification:false,
    checks:[],checks_passed:0,checks_failed:0,input_identities:[],
    findings:{},error:null};
  function check(id,ok) {
    if(typeof id!=="string"||id.length>128||R.checks.length>=4096)throw Error("CHECK_RECORD_CAP");
    const pass=ok===true;R.checks.push({id,pass});
    if(pass)R.checks_passed++;else R.checks_failed++;
    return pass;
  }
  function requireCheck(id,ok){if(!check(id,ok))throw Error("REQUIRED_RECORD_CHECK_FAILED");}
  function bytes(s){return unescape(encodeURIComponent(s)).length;}
  function canonical(v) {
    if(Array.isArray(v))return "["+v.map(canonical).join(",")+"]";
    if(v!==null&&typeof v==="object")return "{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+canonical(v[k])).join(",")+"}";
    return JSON.stringify(v);
  }
  function equal(a,b){return canonical(a)===canonical(b);}
  function index(rows,key) {
    if(!Array.isArray(rows)||rows.length>1000)throw Error("ROW_CAP");
    const m=new Map();for(const row of rows){if(m.has(row[key]))throw Error("DUPLICATE_RECORD_KEY");m.set(row[key],row);}return m;
  }
  function decimalMicros(value) {
    if(typeof value!=="number"||!Number.isFinite(value)||value<0)throw Error("CPU_NUMBER");
    const m=/^(\d+)(?:\.(\d{1,6}))?$/.exec(String(value));
    if(!m)throw Error("CPU_DECIMAL_PRECISION");
    return Number(m[1])*1000000+Number((m[2]||"").padEnd(6,"0"));
  }
  function lockPackages(text) {
    // Bounded reader for SHA-bound Cargo.lock package tables, not general TOML.
    const packages=[];
    for(const block of text.split(/^\[\[/m).slice(1)){
      if(!block.startsWith("package]]\n"))continue;
      const p={};
      for(const key of ["name","version","source","checksum"]){
        const matches=[...block.matchAll(new RegExp("^"+key+' = ("[^"\\\\]*")$',"gm"))];
        if(matches.length>1)throw Error("LOCK_DUPLICATE_FIELD");
        if(matches.length)p[key]=JSON.parse(matches[0][1]);
      }
      if(typeof p.name!=="string"||typeof p.version!=="string")throw Error("LOCK_PACKAGE");
      const dep=/^dependencies = \[\n([\s\S]*?)^\]/m.exec(block);
      p.dependencies=dep?dep[1].split("\n").filter(x=>x.trim()).map(x=>JSON.parse(x.trim().replace(/,$/,""))):[];
      packages.push(p);
    }
    if(packages.length>3000)throw Error("LOCK_PACKAGE_CAP");
    return packages;
  }
  try {
    requireCheck("input.manifest.schema",manifest.schema==="pft.f32-ci.saved-review-inputs.v1");
    requireCheck("input.roster",equal(Object.keys(texts).sort(),manifest.files.map(x=>x.logical_name).sort()));
    requireCheck("input.file_count",manifest.files.length<=64);
    let total=0;
    for(let i=0;i<manifest.files.length;i++){
      const pin=manifest.files[i],s=texts[pin.logical_name];
      requireCheck("input.text."+i,typeof s==="string");
      const size=bytes(s);total+=size;
      requireCheck("input.cap."+i,size<=524288&&total<=4194304);
      const digest=sha256Utf8(s);
      requireCheck("input.identity."+i,size===pin.bytes&&digest===pin.sha256);
      R.input_identities.push({logical_name:pin.logical_name,bytes:size,sha256:digest});
    }
    R.findings.input_text_bytes=total;
    const art=name=>texts["artifact/"+name];
    const base="research/pft_stable_transport_20261230_9712/f32_full_vocabulary_cell_adapter_v1/ci_v1/";
    const src=name=>texts["source/"+base+name];
    const receipt=JSON.parse(art("CI_RECEIPT.json"));
    const download=JSON.parse(texts["basis/DOWNLOAD_READBACK.json"]);
    const freeze=JSON.parse(texts["basis/PUBLISHED_FREEZE.json"]);
    const inputs=JSON.parse(src("SOURCE_INPUTS.json"));
    const registry=JSON.parse(src("REGISTRY_SOURCE_METADATA.json"));
    const rootReview=JSON.parse(texts["basis/ROOT_REVIEW.json"]);
    const run=JSON.parse(texts["basis/RUN_AUTHORITY_PROJECTION.json"]);
    const artNames=Object.keys(texts).filter(k=>k.startsWith("artifact/")).map(k=>k.slice(9)).sort();
    requireCheck("artifact.roster.27",artNames.length===27&&equal(artNames,download.members.map(x=>x.path).sort()));
    check("artifact.total_bytes",download.total_uncompressed_bytes===1374271&&
      artNames.reduce((n,p)=>n+bytes(art(p)),0)===1374271);
    check("artifact.archive.identity",download.archive.bytes===1378043&&
      download.archive.sha256==="58d7b58bc57f03b75399c55d0e8dcf7d9d07bc536ea79172c5be991e3185c4f3");
    for(let i=0;i<download.members.length;i++){
      const x=download.members[i];check("artifact.download_pin."+i,bytes(art(x.path))===x.bytes&&sha256Utf8(art(x.path))===x.sha256);
    }
    const sums=texts["basis/LOCAL_SHA256SUMS_BEFORE.txt"].trim().split("\n");
    const observed=new Map(sums.map(line=>{
      const m=/^([a-f0-9]{64})  (.+)$/.exec(line);if(!m)throw Error("SHA256SUM_LINE");
      return [m[2].split("/").pop(),m[1]];
    }));
    check("artifact.local_zip_hash",observed.size===28&&observed.get("PFT_F32_Vocab_CI_Run_53118138258.zip")===download.archive.sha256);
    for(let i=0;i<download.members.length;i++){const x=download.members[i];check("artifact.local_file_hash."+i,observed.get(x.path)===x.sha256);}
    check("authority.run",run.id===53118138258&&run.status==="completed"&&run.conclusion==="success"&&run.run_attempt===1&&run.event==="push");
    check("authority.commit",run.head_sha==="f6181e51d938506becbc9c2e0fcdabb8805c2b4e"&&receipt.event_sha===run.head_sha&&download.source_commit===run.head_sha);
    check("authority.receipt_run",receipt.run_id==="53118138258"&&download.source_run===53118138258);
    check("receipt.terminal",receipt.schema==="pft.f32-vocabulary.ci.v1"&&receipt.status==="completed_passed"&&receipt.tests_passed===9);
    check("receipt.production_commit",receipt.production_commit==="92d7285263766dce888f7d18ec46f4e5f1960fa1"&&inputs.production_commit===receipt.production_commit);
    check("receipt.calls",equal(receipt.calls,{cargo_fetch_attempted:1,cargo_build_attempted:1,test_binary_attempted:1}));
    const groups=[["candidate",4],["ci",9],["production",226]];
    for(const [name,count]of groups){
      check("source."+name+".counts",receipt[name+"_before"].length===count&&receipt[name+"_after"].length===count);
      check("source."+name+".before_after",equal(receipt[name+"_before"],receipt[name+"_after"]));
      check("source."+name+".unique_paths",index(receipt[name+"_before"],"path").size===count);
    }
    check("source.stage.counts",receipt.staged_sources.length===228&&receipt.staged_sources_after.length===228);
    check("source.stage.before_after",equal(receipt.staged_sources,receipt.staged_sources_after));
    check("source.final_verified_flag",receipt.source_and_lock_after_verified===true);
    const candidates=index(receipt.candidate_before,"path");
    for(let i=0;i<inputs.candidate_files.length;i++){
      const p=inputs.candidate_files[i];
      check("source.candidate.pin."+i,equal(candidates.get(p.path),p));
      check("source.candidate.retained_text."+i,bytes(texts[p.path])===p.bytes&&sha256Utf8(texts[p.path])===p.sha256);
    }
    const ci=index(receipt.ci_before,"path");
    check("source.ci.freeze_roster",freeze.files.length===9&&equal([...ci.keys()].sort(),freeze.files.map(p=>p.path).sort()));
    for(let i=0;i<freeze.files.length;i++){
      const p=freeze.files[i];check("source.ci.pin."+i,equal(ci.get(p.path),p));
      check("source.ci.retained_text."+i,bytes(texts["source/"+p.path])===p.bytes&&sha256Utf8(texts["source/"+p.path])===p.sha256);
    }
    const prod=index(receipt.production_before,"path");
    check("source.production.manifest_roster",inputs.production_files.length===226&&equal([...prod.keys()].sort(),inputs.production_files.map(p=>p.path).sort()));
    for(let i=0;i<inputs.production_files.length;i++){
      const p=inputs.production_files[i],v=prod.get(p.path);
      check("source.production.pin."+i,!!v&&v.path===p.path&&v.bytes===p.bytes&&v.git_blob===p.git_blob&&/^[a-f0-9]{64}$/.test(v.sha256)&&(!p.sha256||v.sha256===p.sha256));
    }
    check("source.production.total",inputs.selected_production_bytes===1206099&&
      receipt.source_materialization_expected_bytes===1206099&&receipt.production_before.reduce((n,p)=>n+p.bytes,0)===1206099);
    const expectedStage=receipt.production_before.filter(p=>p.path.startsWith("codex-rs/hepta-types/")||p.path.startsWith("codex-rs/utils/hia-native/"))
      .map(p=>({path:"isolated/"+p.path.slice("codex-rs/".length),bytes:p.bytes,sha256:p.sha256}));
    check("source.stage.original_copy_count",expectedStage.length===222);
    for(const p of inputs.candidate_files)expectedStage.push({path:"isolated/hepta-types/"+p.path.slice("candidate/".length),bytes:p.bytes,sha256:p.sha256});
    for(const [file,name]of [["Cargo.toml","MINIMAL_WORKSPACE.toml"],["Cargo.lock","Cargo.lock"]])
      expectedStage.push({path:"isolated/"+file,bytes:bytes(src(name)),sha256:sha256Utf8(src(name))});
    const staged=index(receipt.staged_sources,"path");
    check("source.stage.roster",staged.size===228&&equal([...staged.keys()].sort(),expectedStage.map(p=>p.path).sort()));
    for(let i=0;i<expectedStage.length;i++)check("source.stage.link."+i,equal(staged.get(expectedStage[i].path),expectedStage[i]));
    check("source.root_amendment.only_future",texts["basis/OLD_DRIVER.py"].replace("from __future__ import annotations\n","")===src("run_f32_ci.py"));
    check("source.root_amendment.admitted",rootReview.root_amendment.new_driver_sha256===sha256Utf8(src("run_f32_ci.py"))&&
      rootReview.root_amendment.deleted_exact_line==="from __future__ import annotations"&&rootReview.root_amendment.source_freeze_and_delivery_recomputed===true);
    check("artifact.original_lock",sha256Utf8(art("ORIGINAL_Cargo.lock"))===prod.get("codex-rs/Cargo.lock").sha256);
    check("artifact.original_types_manifest",sha256Utf8(art("ORIGINAL_hepta_types_Cargo.toml"))===prod.get("codex-rs/hepta-types/Cargo.toml").sha256);
    check("artifact.scoped_lock",art("SCOPED_Cargo.lock")===src("Cargo.lock"));
    check("artifact.minimal_workspace",art("MINIMAL_WORKSPACE.toml")===src("MINIMAL_WORKSPACE.toml"));


    const names=["locate_rustc","locate_cargo","rustc_version","cargo_version","dependency_fetch","compile","synthetic_tests"];
    const limits=[
      ...Array.from({length:4},()=>({affinity:[0],as_per_process_bytes:536870912,cleanup_seconds:5,cpu_per_process:[5,10],fsize_per_file_bytes:1048576,log_combined_bytes:65536,wall_seconds:15})),
      {affinity:[0],as_per_process_bytes:536870912,cleanup_seconds:5,cpu_per_process:[15,20],fsize_per_file_bytes:33554432,log_combined_bytes:4194304,wall_seconds:60},
      {affinity:[0],as_per_process_bytes:2147483648,cleanup_seconds:5,cpu_per_process:[120,125],fsize_per_file_bytes:268435456,log_combined_bytes:8388608,wall_seconds:150},
      {affinity:[0],as_per_process_bytes:268435456,cleanup_seconds:5,cpu_per_process:[90,95],fsize_per_file_bytes:0,log_combined_bytes:8388608,wall_seconds:120}
    ];
    requireCheck("stages.roster",equal(receipt.stages.map(x=>x.name),names));
    let childMicros=0,stageWalls=0,maxRss=0,logBytes=0;
    const stageCosts=[];
    for(let i=0;i<7;i++){
      const s=receipt.stages[i],key="stage."+s.name;
      check(key+".launch",s.popen_attempted===1&&s.popen_returned===1&&Number.isSafeInteger(s.pid)&&s.pid>0);
      check(key+".terminal",s.exit_code===0&&s.failure===null&&s.terminal_unknown===false);
      check(key+".completion",s.all_pipes_eof===true&&s.complete_child_cost_available===true);
      check(key+".cleanup",s.group_kill_sent===false&&s.owned_pidfd_signals===0);
      check(key+".limits",equal(s.limits,limits[i]));
      check(key+".owned_reaped",s.reaped.length===1&&s.reaped[0].pid===s.pid&&s.reaped[0].exit_code===0);
      const cpu=s.reaped.reduce((n,x)=>n+decimalMicros(x.user_seconds)+decimalMicros(x.system_seconds),0);
      check(key+".cpu",cpu===decimalMicros(s.cpu_seconds)&&cpu===decimalMicros(s.observed_reaped_cpu_seconds));
      check(key+".rss",s.maxrss_kib===Math.max(...s.reaped.map(x=>x.maxrss_kib))&&s.maxrss_kib===s.observed_reaped_maxrss_kib);
      check(key+".within_recorded_limits",s.cpu_seconds<=s.limits.cpu_per_process[0]&&s.wall_seconds_to_cleanup_end<=s.limits.wall_seconds+s.limits.cleanup_seconds&&s.maxrss_kib*1024<s.limits.as_per_process_bytes);
      let streamBytes=0;
      for(const stream of ["stdout","stderr"]){
        const txt=art(s.name+"."+stream+".log"),size=bytes(txt),digest=sha256Utf8(txt);streamBytes+=size;
        check(key+"."+stream+".complete",size===s[stream+"_bytes_seen"]&&size===s[stream+"_file_bytes"]);
        check(key+"."+stream+".hash",digest===s[stream+"_file_sha256"]&&digest===s[stream+"_retained_sha256"]);
      }
      check(key+".log_cap",streamBytes===s.retained_bytes&&streamBytes<=s.limits.log_combined_bytes);
      childMicros+=cpu;stageWalls+=s.wall_seconds_to_cleanup_end;maxRss=Math.max(maxRss,s.maxrss_kib);logBytes+=streamBytes;
      stageCosts.push({name:s.name,cpu_microseconds:cpu,wall_seconds_to_cleanup_end:s.wall_seconds_to_cleanup_end,maxrss_kib:s.maxrss_kib,stdout_bytes:s.stdout_file_bytes,stderr_bytes:s.stderr_file_bytes,exit_code:s.exit_code,all_pipes_eof:s.all_pipes_eof,complete_child_cost_available:s.complete_child_cost_available});
      const snap=JSON.parse(art("stage_"+String(i+1).padStart(2,"0")+"_"+s.name+".json"));
      check(key+".snapshot_status",snap.status==="entered"&&snap.run_id===receipt.run_id&&snap.event_sha===receipt.event_sha);
      check(key+".snapshot_stage_prefix",equal(snap.stages,receipt.stages.slice(0,i+1)));
      for(const [g]of groups)check(key+".snapshot_"+g,equal(snap[g+"_before"],receipt[g+"_before"])&&snap[g+"_after"].length===0);
      check(key+".snapshot_staged",equal(snap.staged_sources,receipt.staged_sources)&&snap.staged_sources_after.length===0);
      check(key+".snapshot_calls",equal(snap.calls,{cargo_fetch_attempted:i>=4?1:0,cargo_build_attempted:i>=5?1:0,test_binary_attempted:i>=6?1:0}));
    }
    const prepared=JSON.parse(art("prepared.json"));
    check("prepared.snapshot",prepared.status==="entered"&&equal(prepared.stages,receipt.stages.slice(0,4))&&equal(prepared.staged_sources,receipt.staged_sources)&&equal(prepared.calls,{cargo_fetch_attempted:0,cargo_build_attempted:0,test_binary_attempted:0}));
    check("commands.locate",equal(receipt.stages[0].argv.slice(1),["which","--toolchain","stable","rustc"])&&equal(receipt.stages[1].argv.slice(1),["which","--toolchain","stable","cargo"]));
    check("commands.version",equal(receipt.stages[2].argv,[art("locate_rustc.stdout.log").trim(),"-vV"])&&equal(receipt.stages[3].argv,[art("locate_cargo.stdout.log").trim(),"-vV"]));
    check("commands.fetch",equal(receipt.stages[4].argv,[receipt.stages[3].argv[0],"fetch","--locked","--target","x86_64-unknown-linux-gnu"]));
    check("commands.compile",equal(receipt.stages[5].argv,[receipt.stages[3].argv[0],"test","--locked","--offline","-p","codex-hepta-types","--no-default-features","--test","f32_vocab_boundary","--no-run","--jobs","1","--message-format=json-render-diagnostics"]));
    check("commands.test",equal(receipt.stages[6].argv.slice(1),["--test-threads=1","--nocapture"]));
    check("toolchain.version_logs",receipt.rustc.version===art("rustc_version.stdout.log").trim()&&receipt.cargo.version===art("cargo_version.stdout.log").trim());
    check("toolchain.rustc_actual",receipt.rustc.version.startsWith("rustc 1.100.1 ")&&receipt.rustc.version.includes("release: 1.100.1\n"));
    check("toolchain.compatibility_scope",receipt.toolchain_scope==="preinstalled stable compatibility build; not claimed to reproduce declared Rust 1.96.0");

    const scoped=lockPackages(art("SCOPED_Cargo.lock")),original=lockPackages(art("ORIGINAL_Cargo.lock"));
    const registryPkgs=scoped.filter(p=>p.source==="registry+https://github.com/rust-lang/crates.io-index");
    check("lock.roster",scoped.length===19&&registryPkgs.length===17);
    const expectedPkgNames=["block-buffer@0.10.4","cc@1.2.55","cfg-if@1.0.4","cpufeatures@0.2.17","crypto-common@0.1.7","diff@0.1.13","digest@0.10.7","find-msvc-tools@0.1.9","generic-array@0.14.7","libc@0.2.192","pretty_assertions@1.4.1","sha2@0.10.9","sha2-asm@0.6.4","shlex@1.3.0","typenum@1.20.0","version_check@0.9.5","yansi@1.0.1"].sort();
    check("lock.registry_expected",equal(registryPkgs.map(p=>p.name+"@"+p.version).sort(),expectedPkgNames));
    const archiveMap=index(receipt.dependency_archives,"file");
    const official=new Map(registry.packages.map(x=>[x.metadata.name+"@"+x.metadata.vers,x.metadata]));
    check("lock.archive_roster",archiveMap.size===17&&official.size===17);
    let compressed=0;
    for(let i=0;i<registryPkgs.length;i++){
      const p=registryPkgs[i],key=p.name+"@"+p.version,a=archiveMap.get(p.name+"-"+p.version+".crate"),o=official.get(key);
      const prior=original.filter(x=>x.name===p.name&&x.version===p.version&&x.source===p.source);
      check("lock.registry_pin."+i,prior.length===1&&prior[0].checksum===p.checksum&&o?.cksum===p.checksum);
      check("dependency.archive_pin."+i,!!a&&a.identity_validated===true&&a.sha256===p.checksum&&Number.isSafeInteger(a.bytes)&&a.bytes>0);
      compressed+=a.bytes;
    }
    const downloaded=[...art("dependency_fetch.stderr.log").matchAll(/^\s+Downloaded (\S+) v(\S+)$/gm)].map(m=>m[1]+"@"+m[2]).sort();
    check("dependency.download_log",equal(downloaded,expectedPkgNames));
    check("dependency.compressed_bytes",compressed===1452854&&receipt.dependency_archive_bytes_retained===compressed);
    const cargoEvents=art("compile.stdout.log").trim().split("\n").map(s=>JSON.parse(s));
    requireCheck("compile.event_cap",cargoEvents.length<=100);
    const artifacts=cargoEvents.filter(x=>x.reason==="compiler-artifact");
    const compiled=artifacts.map(x=>{
      const m=/#([^#@]+)@([^@]+)$/.exec(x.package_id);if(!m)throw Error("PACKAGE_ID");
      return {package:m[1],version:m[2],target:x.target.name,kind:x.target.kind,features:x.features,profile:x.profile};
    });
    check("compile.artifacts_and_receipt",compiled.length===21&&equal(compiled,receipt.compiled_packages));
    check("compile.finished",cargoEvents.filter(x=>x.reason==="build-finished").length===1&&cargoEvents.at(-1).reason==="build-finished"&&cargoEvents.at(-1).success===true);
    const actualPkgNames=[...new Set(compiled.map(x=>x.package+"@"+x.version))].sort();
    check("compile.package_roster",equal(actualPkgNames,expectedPkgNames.filter(x=>!x.startsWith("libc@")).concat(["codex-hepta-types@0.0.0"]).sort()));
    check("compile.real_types",compiled.some(x=>x.package==="codex-hepta-types"&&x.kind.includes("lib")&&x.features.length===0));
    check("compile.sha2_asm",compiled.some(x=>x.package==="sha2-asm"&&x.kind.includes("lib"))&&compiled.some(x=>x.package==="sha2"&&x.features.includes("asm")));
    check("compile.no_hia_native",compiled.every(x=>x.package!=="codex-utils-hia-native"&&!x.features.includes("hia-native")));
    const testsArtifact=artifacts.filter(x=>x.target.name==="f32_vocab_boundary"&&x.target.kind.includes("test"));
    check("compile.test_executable",testsArtifact.length===1&&testsArtifact[0].executable===receipt.stages[6].argv[0]);
    check("compile.bench_not_executed",artifacts.some(x=>x.target.name==="platform-types-registry-bench")&&receipt.stages.every(x=>!x.argv[0].endsWith("platform-types-registry-bench")));
    const expectedTests=[
      "absolute_patch_preserves_every_other_row_and_does_not_accumulate",
      "bundle_and_token_changes_are_rejected_before_owner_admission",
      "indeterminate_retention_stays_pending_without_second_dispatch",
      "invalid_query_falls_back_but_gate_errors_never_run_head",
      "live_fences_block_or_keep_raw_output_without_acceptance",
      "payload_and_late_geometry_failures_are_rejected",
      "returned_bad_body_and_head_payloads_survive_validation_failure",
      "route_one_uses_absolute_rows_and_duplicate_never_dispatches",
      "route_zero_preserves_complete_logits_and_uses_parent"];
    const testLog=art("synthetic_tests.stdout.log");
    const passed=[...testLog.matchAll(/^test cell_f32_vocab::tests::(\w+) \.\.\. ok$/gm)].map(m=>m[1]);
    check("tests.nine_exact_names",equal(passed,expectedTests));
    check("tests.zero_other_outcomes",testLog.includes("test result: ok. 9 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;")&&testLog.split("\n").filter(x=>x.startsWith("test cell_f32_vocab::")).length===9);
    for(let i=0;i<expectedTests.length;i++)check("tests.source_name."+i,texts["candidate/src/cell_f32_vocab_tests.rs"].includes("fn "+expectedTests[i]+"("));
    check("binary.recorded_identity",receipt.test_binary.bytes===10504368&&receipt.test_binary.sha256==="39e8a2e88d55ac99a5c09a519eba744d953a9364d3f504db5880811ad95176ca");
    check("artifact.no_binary_crate_source_bodies",artNames.every(p=>!/\.(?:rs|crate|so|o|rlib|rmeta)$/.test(p)&&!p.includes("f32_vocab_boundary-")));
    check("cost.external_unknowns",receipt.checkout_cost===null&&receipt.artifact_upload_cost===null&&receipt.network_wire_bytes===null);
    check("cost.parent_cutoff",receipt.outer_cost_cutoff==="before final JSON serialization/write and final stdout; checkout/upload excluded");
    check("cost.io_scope",receipt.io_scope==="source/metadata helper I/O only; excludes streamed pipe writes, subprocess I/O and final receipt");
    const parentMicros=decimalMicros(receipt.outer_cpu_seconds_to_cutoff);
    R.findings={...R.findings,
      run:{id:run.id,head_sha:run.head_sha,status:run.status,conclusion:run.conclusion,attempt:run.run_attempt},
      source_counts:{candidate:4,ci:9,production:226,staged:228},source_unchanged:receipt.source_and_lock_after_verified,
      stages:stageCosts,total_reaped_child_cpu_microseconds:childMicros,
      parent_cpu_microseconds_to_cutoff:parentMicros,known_cpu_microseconds_child_plus_parent_cutoff:childMicros+parentMicros,
      sum_sequential_stage_wall_seconds:stageWalls,outer_wall_seconds_to_cutoff:receipt.outer_wall_seconds_to_cutoff,
      stage_wall_already_inside_outer_wall:true,max_individual_child_rss_kib:maxRss,parent_maxrss_kib_to_cutoff:receipt.outer_maxrss_kib_to_cutoff,
      simultaneous_total_peak_rss_not_measured:true,log_bytes:logBytes,
      compressed_cached_crate_bytes:compressed,cargo_home_logical_bytes:receipt.cargo_home_logical_bytes,
      network_wire_bytes:null,checkout_cost:null,upload_cost:null,
      rustc:receipt.rustc,cargo:receipt.cargo,python:receipt.python,runner_image:receipt.runner_image,
      compiled_package_names:actualPkgNames,compiler_artifact_records:compiled.length,sha2_asm_compiled:true,hia_native_compiled:false,
      compile_warnings:["Unavailable enum variant never constructed","read_original trait method never used"],
      tests:expectedTests,artifact_members:artNames.length,artifact_uncompressed_bytes:1374271,archive_bytes:1378043,
      original_test_binary_identity_record_only:receipt.test_binary,
      original_test_binary_body_in_collected_artifact:false,crate_bodies_in_collected_artifact:false,production_source_bodies_in_collected_artifact:false,
      source_bodies_available_separately_in_pinned_git:true,io:receipt.io,io_scope:receipt.io_scope,
      author_review_scope:"Original CI author; independent saved-record consistency program, not an independent implementation, production owner, model, workspace CI, or hardware attestation.",
      job_and_artifact_authority:"Original root download/CI records; this review also read the run API. Direct job/artifact API paths were unsupported by the connector and not claimed as additional observations."
    };
    R.status=R.checks_failed===0?"completed_passed":"completed_failed";
  } catch(e) {
    R.status="not_established";
    R.error={name:String(e?.name||"Error").slice(0,64),message:String(e?.message||"").slice(0,256)};
  }
  return R;
}
