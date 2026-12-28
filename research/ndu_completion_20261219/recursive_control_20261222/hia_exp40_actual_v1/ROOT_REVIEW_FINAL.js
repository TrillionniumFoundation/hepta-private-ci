function verifyExp40ActualRoot(actual,original,recovery,h){
 const checks=[],failures=[];
 const ck=(name,ok)=>{checks.push({name,passed:!!ok});if(!ok)failures.push(name);};
 const stable=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(stable).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
 const eq=(a,b)=>stable(a)===stable(b),same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
 const data=f=>f.encoding==="base64"?h.unb64(f.content):h.utf8(f.content);
 const pin=f=>({bytes:f.bytes,sha256:f.sha256}),rawpin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(h.utf8(s))});
 const M=new Map(actual.members.map(f=>[f.name,f])),O=new Map(original.members.map(f=>[f.name,f])),R=new Map(recovery.members.map(f=>[f.name,f]));
 const j=n=>h.losslessJSON(M.get(n).content),r=n=>h.losslessJSON(R.get(n).content);
 const root="/home/qian-qi/.cache/ndu-hia-riccati40-native-282018-recovery-v1";
 ck("member-cardinality",M.size===134&&actual.members.length===134);
 for(const f of actual.members){const b=data(f);ck("member-bytes:"+f.name,b.length===f.bytes);ck("member-sha:"+f.name,h.sha256(b)===f.sha256);}
 const manifest=j("MEMBER_MANIFEST.json");ck("manifest-count",manifest.members.length===133);
 for(const f of manifest.members)ck("manifest:"+f.name,M.has(f.name)&&eq(pin(f),pin(M.get(f.name))));
 ck("source-parent",eq(actual.source_bundle,{bytes:3371695,sha256:"d7cbfc0f63594e7be406fceec83c59d3b73cbf99d5cdc1cf8cab140636224595",git_blob:"17640bc010065ef23ae5ec2bbf50dbfa1bac8e32"}));
 for(const f of actual.members.filter(f=>f.name.startsWith("source/"))){
  const name=f.name.slice(7),source=R.get(name)??R.get("recovery/"+name)??O.get(name);
  ck("accepted-source-copy:"+name,!!source&&same(data(f),data(source)));
 }
 ck("unrewritten-root-acceptance",actual.Root_final_acceptance===null);
 const ids={
  materialize:["1a2bb376e38-49c7-4522","b00a70dccfa91e05007901e7ba999fb63a22e779a2bef355fe853bc5d9506b48","12685075394121506309"],
  emit:["1a2bb39831c-49c7-4561","1d2e3934d0f1db807aa5c2e9cb285aaac72346bc0989af290bebfba7ad75d119","2102680975035194240"],
  native:["1a2bb3f115e-49c7-4631","421e9c512a5ee0e7ee76561af00f5d0bdec52cc21d5b0017040d9cc92b50e8b0","4764417328221708519"]
 };
 const policy=r("recovery/POLICY.json"),starts={},statuses={};
 for(const phase of Object.keys(ids)){
  const prefix="H/"+phase+"/",start=j(prefix+"H_START.original.json"),status=j(prefix+"H_STATUS.original.json"),req=j(prefix+"REQUEST.json");starts[phase]=start;statuses[phase]=status;
  ck("H-identity:"+phase,start.job.id===ids[phase][0]&&status.job_id===ids[phase][0]&&start.job.request_digest===ids[phase][1]&&String(start.job.request_fingerprint)===ids[phase][2]);
  ck("H-start:"+phase,start.reused===false&&start.launch.ok===true&&start.job.launch_error===null&&start.job.host==="rog");
  ck("H-success:"+phase,status.exit_code===0&&status.state==="succeeded"&&status.output_complete===true&&status.output_durable===true&&status.terminal_publication_confirmed===true&&!status.cancelled&&!status.timed_out&&!status.automatic_retry);
  ck("H-request:"+phase,eq(start.job.args,req.args)&&start.job.cwd===req.cwd&&start.job.executable===req.executable&&start.job.idempotency_key===req.idempotency_key);
  ck("H-fixed-budget:"+phase,req.host==="rog"&&req.executable==="/usr/bin/python3.14"&&req.cpu_quota_percent===100&&req.nice===10&&Object.keys(req.env).length===0&&req.timeout_seconds===policy.H_seconds[phase]&&req.memory_max_bytes===policy.memory_max_bytes[phase]&&req.idempotency_key===policy.keys[phase]);
  const pages=j(prefix+"H_READ_TRANSPORT.json");
  for(const stream of ["stdout","stderr"]){
   let offset=0;const chunks=[];let last;
   for(const page of pages){const texts=page.original_tool.content.filter(c=>c.type==="text");ck("H-original-one:"+phase+":"+page.label+":"+stream,texts.length===1&&!page.original_tool.isError);const v=h.losslessJSON(texts[0].text);last=v[stream];const b=h.unhex(last.bytes_hex);ck("H-range:"+phase+":"+page.label+":"+stream,v.job_id===ids[phase][0]&&last.offset===offset&&last.next_offset===offset+b.length&&page.request[stream+"_offset"]===offset);offset+=b.length;chunks.push(b);}
   const all=new Uint8Array(offset);let o=0;for(const b of chunks){all.set(b,o);o+=b.length;}
   ck("H-complete-stream:"+phase+":"+stream,same(all,data(M.get(prefix+stream+".bin")))&&last.eof===true&&last.size===offset&&status.log_bytes[stream].seen===offset&&status.log_bytes[stream].stored===offset&&status.log_synced[stream]===true&&status.log_truncated[stream]===false&&status.log_errors[stream]===null);
  }
 }
 ck("materialize-request-exact",M.get("H/materialize/REQUEST.json").content===R.get("recovery/MATERIALIZE_REQUEST.json").content);

 for(const [phase,prior]of [["emit","materialize"],["native","emit"]]){
  const accept=j("original/"+phase+"/PRECEDING_H_ACCEPTANCE.json"),req=j("H/"+phase+"/REQUEST.json");
  ck("acceptance-copy:"+phase,M.get("original/"+phase+"/PRECEDING_H_ACCEPTANCE.json").content===M.get("review/"+prior+"/ACCEPTANCE.json").content&&eq(accept,h.losslessJSON(req.stdin)));
  ck("acceptance-original:"+phase,accept.start_original_json===M.get("H/"+prior+"/H_START.original.json").content&&accept.status_original_json===M.get("H/"+prior+"/H_STATUS.original.json").content&&eq(accept.start_original_pin,rawpin(accept.start_original_json))&&eq(accept.status_original_pin,rawpin(accept.status_original_json)));
  ck("acceptance-lossless:"+phase,eq(accept.start,starts[prior])&&eq(accept.status,statuses[prior])&&String(accept.start.job.request_fingerprint)===ids[prior][2]&&accept.stage_accepted===true&&accept.stdout_eof===true&&accept.stderr_eof===true);
  const identity=j("original/"+phase+"/RESULT.json").predecessor_identity;
  ck("actual-predecessor:"+phase,identity.job_id===ids[prior][0]&&identity.request_digest===ids[prior][1]&&identity.request_fingerprint_decimal===ids[prior][2]&&identity.lossless_start_and_status===true&&identity.retained_negative_cases===2);
 }
 const originals=actual.members.filter(f=>f.name.startsWith("original/"));
 ck("actual-output-total",originals.length===34&&originals.reduce((n,f)=>n+f.bytes,0)===2222535);
 for(const file of originals){
  const name=file.name.slice(9),tr=j("transport/"+name+".transport.json"),expected=data(file);
  ck("transport-file-pin:"+name,eq(tr.whole_pin,pin(file))&&tr.original_text_is_authority===true&&tr.chunk_count===tr.calls.filter(c=>!c.original_tool.isError).length);
  let offset=0,last;const chunks=[];
  for(const call of tr.calls){
   if(call.original_tool.isError){ck("transport-error-preserved:"+name+":"+call.attempt,j("transport/READ_FAILURES.json").binary_errors.some(x=>x.name===tr.name&&x.phase===tr.phase&&x.chunk_index===call.chunk_index&&x.attempt===call.attempt&&eq(x.original_tool,call.original_tool)));continue;}
   const ts=call.original_tool.content.filter(c=>c.type==="text");
   ck("transport-original:"+name+":"+call.chunk_index,ts.length===1&&!call.original_tool.isError);
   const page=h.losslessJSON(ts[0].text),b=h.unb64(page.data_base64);last=page;
   ck("transport-range:"+name+":"+call.chunk_index,page.offset===offset&&call.request.offset===offset&&page.next_offset===offset+b.length&&page.size===expected.length&&page.version===tr.version&&page.path===call.request.path&&call.request.host==="rog");
   ck("transport-chunk-pin:"+name+":"+call.chunk_index,h.sha256(b)===page.chunk_sha256);
   if(offset>0)ck("transport-version-request:"+name+":"+call.chunk_index,call.request.expected_version===tr.version);
   offset+=b.length;chunks.push(b);
  }
  const all=new Uint8Array(offset);let off=0;for(const b of chunks){all.set(b,off);off+=b.length;}
  ck("transport-whole:"+name,same(all,expected)&&last.eof===true&&last.next_offset===expected.length);
 }
 const freeze=r("recovery/EXECUTION_FREEZE.json"),runtime=r("recovery/RUNTIME_OBSERVED.json");
 const mat=j("original/materialize/MATERIALIZATION_RECEIPT.json");
 ck("materialization-complete",mat.complete===true&&mat.first_error===null&&mat.source_count===103&&mat.compiled_new_python===6&&mat.target_calls===0&&mat.emissions===0&&mat.HIA_imports===0&&mat.root===root);
 ck("materialization-stdout",M.get("H/materialize/stdout.bin").content===M.get("original/materialize/MATERIALIZATION_RECEIPT.json").content);
 ck("materialization-parent-retention",mat.parent_before.length===94&&eq(mat.parent_before,mat.parent_after));
 ck("materialization-recovery-retention",mat.recovery_before.length===109&&eq(mat.recovery_before,mat.recovery_after)&&r("recovery/RECOVERY_LINEAGE.json").files.every(f=>{const lin=r("recovery/RECOVERY_LINEAGE.json"),o=mat.recovery_before.find(x=>x.path===lin.old_root+"/"+f.path);return !!o&&eq(pin(o),pin(f))&&(f.metadata?eq(o.metadata,f.metadata):f.version===[o.metadata[0],o.metadata[1],o.metadata[6],o.metadata[7],o.metadata[8]].join(":"));}));
 ck("materialization-runtime",mat.runtime_before.length===98&&eq(mat.runtime_before,mat.runtime_after));
 ck("materialization-selectors",Object.keys(mat.selectors_before).length===43&&eq(mat.selectors_before,policy.selectors)&&eq(mat.selectors_before,mat.selectors_after));
 for(const f of freeze.files){const created=mat.created_before_receipt.find(x=>x.path==="source_v1/"+f.path);ck("materialized-source:"+f.path,!!created&&created.complete===true&&eq(pin(created),pin(f)));}
 for(const phase of ["emit","native"]){
  const result=j("original/"+phase+"/RESULT.json"),manifest=j("original/"+phase+"/OUTPUT_MANIFEST.json");
  ck("actual-complete:"+phase,result.complete===true&&result.first_error===null&&result.phase===phase&&result.root_final_acceptance===null);
  ck("actual-source-retention:"+phase,result.source_before.length===103&&eq(result.source_before,result.source_after)&&eq(result.source_before,j("original/"+phase+"/SOURCE_BEFORE.json"))&&eq(result.source_after,j("original/"+phase+"/SOURCE_AFTER.json")));
  for(const f of freeze.files){const observed=result.source_before.find(x=>x.path===root+"/source_v1/"+f.path);ck("actual-source-pin:"+phase+":"+f.path,!!observed&&eq(pin(observed),pin(f)));}
  ck("actual-runtime-retention:"+phase,result.runtime_observed_before.length===98&&eq(result.runtime_observed_before,result.runtime_observed_after)&&eq(result.selectors_before,policy.selectors)&&eq(result.selectors_after,policy.selectors));
  for(const f of result.runtime_observed_before){const expected=runtime.files.find(x=>(x.resolved??x.path)===f.path);ck("actual-runtime-pin:"+phase+":"+f.path,!!expected&&eq(pin(f),pin(expected))&&eq(f.metadata,expected.metadata));}
  for(const suffix of ["before","after"]){const observed=result["loaded_"+suffix].files,rechecked=result["loaded_"+suffix+"_recheck"];ck("actual-loaded-recheck-count:"+phase+":"+suffix,observed.length===rechecked.length);for(const f of observed){const check=rechecked.find(x=>x.path===f.path);ck("actual-loaded-recheck:"+phase+":"+suffix+":"+f.path,!!check&&eq(pin(f),pin(check))&&eq(f.metadata,check.metadata));}}
  for(const f of result.loaded_before.files){const after=result.loaded_after.files.find(x=>x.path===f.path);ck("loaded-file-retained:"+phase+":"+f.path,!!after&&eq(f,after));}
  for(const f of manifest.files){const entry=M.get("original/"+phase+"/"+f.name);ck("actual-manifest:"+phase+":"+f.name,!!entry&&f.complete===true&&eq(pin(f),pin(entry)));}
  ck("actual-no-model:"+phase,result.encoder_forwards===0&&result.fits===0&&result.solver_queries===0&&result.teacher_calls===0&&result.graph_flow_callbacks===0&&result.old_181_proof_applies===false&&result.whole_language_or_backend_refinement_proved===false);
 }

 const emitted=j("original/emit/EMISSION.json"),build=j("original/emit/BUILD_RECEIPT.json");
 const elf=M.get("original/emit/RICCATI40.so"),object=M.get("original/emit/RICCATI40_OBJECT.o"),machine=M.get("original/emit/RICCATI40_MACHINE_TEXT.bin");
 ck("native-elf-pinned",elf.bytes===120480&&elf.sha256==="6f52921343211c3d121b7b2e955f018e13734908a93c7a33a79a3e51f79def1b");
 ck("emission-complete",emitted.complete===true&&emitted.first_error===null&&emitted.emit_api_attempts===1&&emitted.emit_api_returns===1&&emitted.compile_api_attempts===1&&emitted.compile_api_returns===1&&emitted.native_target_executions===0);
 ck("emitted-image-joins",eq(pin(emitted.artifact),pin(elf))&&eq(emitted.image.object,pin(object))&&eq(emitted.image.text,pin(machine))&&eq(emitted.build_receipt,build));
 ck("emitted-core-equality",eq(j("original/emit/CORE_CANONICAL.json"),h.losslessJSON(O.get("source_v1/limb/RICCATI40_CORE.json").content)));
 ck("emitted-core-pins",emitted.core.sha256==="b5a1005b510af6ea42af80678a449f68410027341c84e6aa3d82754277798853"&&build.core_sha256===M.get("original/emit/CORE_CANONICAL.json").sha256&&build.object_sha256===object.sha256&&build.machine_text_sha256===machine.sha256);
 const entries=["ndu_riccati_exp40_v1","ndu_riccati_outward_v1"];
 ck("original-borrowed-ABI",eq(build.foreign_buffer_exports,[[entries[0],64],[entries[1],104]])&&eq(build.exports,entries)&&eq(build.binary_inventory.unresolved_imports,["abort","calloc","free"])&&build.target==="x86_64-unknown-linux-gnu");
 ck("original-no-fallback",build.claims.direct_machine_code===true&&build.claims.c_codegen_used===false&&build.claims.llvm_codegen_used===false&&build.claims.rust_codegen_used===false&&build.claims.fallback_used===false);
 ck("original-storage-bounds",emitted.private_peak_heap_bytes===752&&Object.keys(build.function_frames).length===4&&Object.values(build.function_frames).every(x=>x<=65536)&&Object.values(build.function_frames).reduce((a,b)=>a+b,64)<=65536);
 for(let i=0;i<2;i++){const cmd=j("original/emit/COMMAND_"+i+".json");ck("link-command:"+i,cmd.returncode===0&&cmd.status==="completed"&&cmd.stdout_complete===true&&cmd.stderr_complete===true&&eq(cmd,emitted.command_log[i]));ck("link-logs:"+i,same(h.unhex(cmd.stdout_hex),data(M.get("original/emit/COMMAND_"+i+"_stdout.bin")))&&same(h.unhex(cmd.stderr_hex),data(M.get("original/emit/COMMAND_"+i+"_stderr.bin"))));}
 const result=j("original/native/RESULT.json"),native=result.native,directory=j("original/native/CASES.json");
 ck("native-comparison-copy",eq(native,j("original/native/COMPARISON.json")));
 ck("native-once",native.target_load_attempts===1&&native.target_load_returns===1&&native.native_attempts===109&&native.native_returns===109&&native.comparisons===109&&native.complete===true&&native.first_error===null&&native.calls.length===109&&directory.cases.length===109);
 ck("native-unchanged-ELF",eq(native.elf_before,native.elf_after)&&eq(pin(native.elf_before),pin(elf)));
 ck("native-scope",native.actual_core_evaluator_calls===0&&native.original_Rust_executed===false&&native.platform_exp_calls===0&&native.model_or_DAG_rollouts===0&&native.private_helper_calls_separately_instrumented===false&&native.universal_refinement_proved===false);
 const events=M.get("original/native/NATIVE_JOURNAL.jsonl").content.trim().split("\n").map(h.losslessJSON);
 ck("journal-exact-count",events.length===221&&events[0].kind==="load_attempt"&&events[1].kind==="loaded"&&events.at(-1).kind==="complete"&&events.at(-1).native_returns===109&&eq(pin(events[0].elf),pin(elf)));
 const Q=1n<<32n,S=1n<<48n,D=1n<<38n;
 const ceil=(n,d)=>n/d+(n%d===0n?0n:1n);
 const expCache=new Map();
 function expRef(u){if(expCache.has(String(u)))return expCache.get(String(u));let lo=S,hi=S,lt=S,ht=S;const steps=[];if(u!==0n)for(let n=1n;n<=40n;n++){lt=lt*u/(n*D);ht=ceil(ht*u,n*D);lo+=lt;hi+=ht;steps.push({n:Number(n),lo_term:String(lt),hi_term:String(ht),lower_sum:String(lo),upper_sum:String(hi)});}const tail=u===0n?0n:ceil(ht*u*42n,41n*(42n*D-u)),upper=hi+tail;const out={words:[lo,upper,u===0n?0n:40n,lt,ht,tail,upper-lo],steps};expCache.set(String(u),out);return out;}
 const flow=(e,z,m)=>{const n=4n*e*z*Q,d=4n*S*m*Q+(e-S)*z;return [-ceil(n,d),-(n/d)];};
 const read64=(b,o)=>{let n=0n;for(let i=7;i>=0;i--)n=(n<<8n)|BigInt(b[o+i]);return n;};
 const signed=n=>n>=(1n<<63n)?n-(1n<<64n):n;

 const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
 function frame(entry,args){const n=entry===entries[0]?8:13,b=new Uint8Array(n*8);for(let k=0;k<n;k++){let v=k<args.length?args[k]:0xa55aa55aa55aa55an;for(let i=0;i<8;i++){b[8*k+i]=Number(v&255n);v>>=8n;}}return b;}
 const expectedCases=[];
 function point(name,entry,args,expected){expectedCases.push({index:expectedCases.length,name,entry,family:entry===entries[0]?"exp":"composed",arguments:args.map(String),input_hex:hex(frame(entry,args)),pointer:"live",length:entry===entries[0]?64:104,status:"0",expected_words:expected.map(String)});}
 const us=[0n,1n,2n,Q-1n,Q,Q+1n,2n*Q-1n,2n*Q,2n*Q+1n,3n*Q,4n*Q,6n*Q,8n*Q,9n*Q,12n*Q,16n*Q-1n,16n*Q,16n*Q+1n,18n*Q,24n*Q,27n*Q,32n*Q-1n,32n*Q,32n*Q+1n,36n*Q,42n*Q,48n*Q,54n*Q-1n,54n*Q];
 for(const u of us)point("exp_u_"+u,entries[0],[u],expRef(u).words);
 for(const m of [1n,7n,64n])for(const u of [0n,1n,2n*Q,54n*Q]){const cap=4n*Q*m;const zs=[[0n,0n],[cap/4n,cap/4n],[cap/2n,cap/4n],[cap,cap-1n],[cap,cap]];for(let k=0;k<zs.length;k++){const [zl,zu]=zs[k],e=expRef(u).words;point("flow_m"+m+"_u"+u+"_z"+k,entries[1],[u,zl,zu,m],[flow(e[1],zl,m)[0],flow(e[0],zu,m)[1],...e]);}}
 function reject(name,entry,args,status,extra={}){const raw=extra.raw??frame(entry,args);expectedCases.push({index:expectedCases.length,name,entry,family:"rejection",input_hex:hex(raw),pointer:extra.pointer??"live",length:extra.length??(entry===entries[0]?64:104),status:String(status)});}
 for(const [entry,args]of [[entries[0],[Q]],[entries[1],[Q,Q,Q,1n]]]){const pre=entry===entries[0]?"exp_":"flow_",orig=frame(entry,args),extent=orig.length;reject(pre+"short",entry,args,10n,{raw:orig.slice(0,-8),length:extent-8});reject(pre+"empty_live",entry,args,10n,{raw:new Uint8Array(),length:0});const extra=new Uint8Array(extent+8);extra.set(orig);extra.fill(0x73,extent);reject(pre+"extent_guard",entry,args,1n<<32n,{raw:extra,length:extent+8});reject(pre+"null_nonempty",entry,args,2n<<32n,{pointer:"null"});reject(pre+"null_empty",entry,args,10n,{raw:new Uint8Array(),length:0,pointer:"null"});for(const value of [54n*Q+1n,(1n<<64n)-1n])reject(pre+"u_"+value,entry,[value,...args.slice(1)],11n);}
 for(const m of [0n,65n,(1n<<64n)-1n])reject("flow_mass_"+m,entries[1],[Q,Q,Q,m],12n);
 reject("flow_z_order",entries[1],[Q,Q-1n,Q,1n],13n);reject("flow_z_over_cap",entries[1],[Q,4n*Q+1n,Q,1n],13n);reject("flow_z_max",entries[1],[Q,(1n<<64n)-1n,Q,64n],13n);
 ck("frozen-directory-reconstructed",eq(expectedCases,directory.cases)&&expectedCases.length===109);
 let successful=0,rejected=0,terms=0n,nonzero=0;const returned=[];
 for(let i=0;i<109;i++){
  const item=expectedCases[i],call=native.calls[i],attempt=events[2+2*i],ret=events[3+2*i];
  ck("journal-attempt:"+i,eq(attempt,{kind:"attempt",index:i,entry:item.entry,name:item.name,input_hex:item.input_hex,length:item.length,pointer:item.pointer}));
  ck("journal-return:"+i,ret.kind==="return"&&ret.index===i&&ret.entry===item.entry&&ret.status_word===item.status&&call.index===i&&call.name===item.name&&call.entry===item.entry&&call.returned===true&&call.status_word===ret.status_word&&call.expected_status===item.status);
  const original=h.unhex(item.input_hex),all=h.unhex(ret.memory_hex),bytes=all.slice(16,-16),inputs=item.entry===entries[0]?8:32;
  ck("return-canaries:"+i,all.length===original.length+32&&all.slice(0,16).every(x=>x===0x6d)&&all.slice(-16).every(x=>x===0x6d)&&call.canaries_unchanged===true);
  ck("return-input:"+i,same(bytes.slice(0,inputs),original.slice(0,inputs))&&call.input_unchanged===true);
  if(item.status==="0"){
   successful++;const wordCount=item.entry===entries[0]?7:9,actualWords=[];
   for(let k=0;k<wordCount;k++){let v=read64(bytes,inputs+8*k);if(item.entry===entries[1]&&k<2)v=signed(v);actualWords.push(v);}
   ck("return-all-output-words:"+i,eq(actualWords.map(String),item.expected_words)&&eq(call.output_words,item.expected_words));
   returned.push({index:i,item,words:actualWords});const expWords=item.entry===entries[0]?actualWords:actualWords.slice(2);terms+=expWords[2];if(item.arguments[0]!=="0")nonzero++;
  }else{rejected++;ck("rejection-whole-frame:"+i,same(bytes,original)&&call.entire_frame_unchanged===true&&call.public_result_unchanged===true);}
 }
 ck("actual-success-counts",successful===89&&rejected===20&&terms===2920n&&nonzero===73&&native.returned_series_terms_total===2920&&native.nonzero_exp_evaluations===73);
 for(const u of us){const ref=expRef(u),saved=directory.reference_exp[String(u)];ck("reference-retained-steps:"+u,eq(saved.words.map(String),ref.words.map(String))&&eq(saved.steps,ref.steps));}

 const abs=n=>n<0n?-n:n;let rationalOps=0,gcdSteps=0;
 const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const c=a%b;a=b;b=c;gcdSteps++;}return a;};
 const rat=(n,d=1n)=>{rationalOps++;if(d===0n||abs(n).toString(2).length>8192||abs(d).toString(2).length>8192)throw Error("root rational domain");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);n/=g;d/=g;if(abs(n).toString(2).length>4096||d.toString(2).length>4096)throw Error("root rational bound");return[n,d];};
 const add=(a,b)=>rat(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>rat(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),mul=(a,b)=>rat(a[0]*b[0],a[1]*b[1]),div=(a,b)=>rat(a[0]*b[1],a[1]*b[0]),le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const enclosures=new Map();
 for(const u of us){const x=rat(u,D);let term=rat(1n),sum=rat(1n);if(u!==0n)for(let n=1n;n<=40n;n++){term=div(mul(term,x),rat(n));sum=add(sum,term);}const tail=u===0n?rat(0n):div(mul(mul(term,x),rat(42n)),mul(rat(41n),sub(rat(42n),x)));enclosures.set(String(u),[sum,add(sum,tail)]);}
 for(const row of returned){
  const u=BigInt(row.item.arguments[0]),[l,r]=enclosures.get(String(u)),e=row.item.entry===entries[0]?row.words:row.words.slice(2);
  ck("independent-rational-exponential:"+row.index,le(rat(e[0],S),l)&&le(l,r)&&le(r,rat(e[1],S))&&e[1]-e[0]<=54n&&e[1]*2n<5n*S);
  if(row.item.entry===entries[1]){const [,zl,zu,m]=row.item.arguments.map(BigInt);const exact=(ex,z)=>div(mul(rat(-4n*z*Q),ex),add(rat(4n*m*Q),mul(sub(ex,rat(1n)),rat(z))));const low=exact(r,zl),high=exact(l,zu);ck("independent-rational-composed:"+row.index,le(rat(row.words[0]),low)&&le(low,high)&&le(high,rat(row.words[1]))&&row.words[0]>=-4n*Q&&row.words[1]<=0n);}
 }
 const failuresRetained=j("transport/READ_FAILURES.json");
 ck("retained-transport-errors",failuresRetained.binary_errors.length===3&&failuresRetained.binary_errors.every(x=>x.original_tool.isError===true)&&failuresRetained.async_error_retained===true&&failuresRetained.scientific_reruns===0);
 const summary=j("SUMMARY.json"),lineage=j("SOURCE_LINEAGE.json");
 ck("retained-original-unknown",summary.old_emit_historical_execution_outcome==="unknown"&&lineage.old_emit.historical_execution_outcome==="unknown"&&lineage.old_emit.business_effects_reverted===false&&lineage.old_emit.old_key_replayed_after_fence===false);
 ck("scope-not-upgraded",summary.scope.counted_graph_adopted===false&&summary.scope.Rust_FFI_adopted===false&&summary.scope.owner_adopted===false&&summary.native.performance_comparison===false);
 return {schema:"hepta.hia.riccati40-recovery-root-actual-review.v1",checks,passed:checks.length-failures.length,failed:failures.length,failures,all_passed:failures.length===0,actual_native_calls:109,successful_exp:29,successful_composed:60,rejections:20,actual_output_files:34,root_repeated_target_calls:0,root_H_calls:0,root_rational_operations:rationalOps,root_gcd_steps:gcdSteps,unique_exp_arguments:29,scope:"original byte transport and execution identities; source/runtime preservation; independent integer/rational recomputation of already returned values; not a rerun, natural-model qualification, global compiler refinement, or graph adoption"};
}
return verifyExp40ActualRoot;