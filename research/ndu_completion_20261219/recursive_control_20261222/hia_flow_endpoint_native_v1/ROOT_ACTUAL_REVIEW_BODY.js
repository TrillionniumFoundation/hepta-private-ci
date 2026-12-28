function verifyFlowActualRoot(actual,frozen,h){
 const checks=[],failures=[];const check=(name,pass)=>{checks.push({name,pass:!!pass});if(!pass)failures.push(name);};
 const stable=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(stable).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
 const equal=(x,y)=>stable(x)===stable(y),data=f=>f.encoding==="base64"?h.unb64(f.content):h.utf8(f.content);
 const same=(x,y)=>x.length===y.length&&x.every((v,i)=>v===y[i]);
 const files=new Map(actual.members.map(f=>[f.name,f])),source=new Map(frozen.members.map(f=>[f.name,f]));
 const json=n=>h.losslessJSON(files.get(n).content),src=n=>h.losslessJSON(source.get(n).content);
 const pin=f=>({bytes:f.bytes,sha256:f.sha256}),rawPin=s=>({bytes:h.utf8(s).length,sha256:h.sha256(h.utf8(s))});
 const root="/home/qian-qi/.cache/ndu-hia-flow-endpoint-native-282018-v1",policy=src("POLICY.json"),freeze=src("EXECUTION_FREEZE.json"),runtime=src("RUNTIME_OBSERVED.json");
 check("actual-source-cardinality",files.size===150&&actual.members.length===150&&source.size===42&&frozen.members.length===42);
 for(const [group,list]of[["actual",actual.members],["source",frozen.members]])for(const f of list){
  check(group+"-encoding:"+f.name,f.encoding==="utf-8"||f.encoding==="base64");
  const b=data(f);check(group+"-bytes:"+f.name,b.length===f.bytes);check(group+"-sha256:"+f.name,h.sha256(b)===f.sha256);
 }
 check("root-acceptance-not-rewritten",actual.root_final_acceptance===null);
 check("source-bundle-exact",equal(actual.source_bundle,{bytes:2567143,sha256:"616cf482b3e1e3cedd66d0d20b5c11ab97e5147adbaee326107c8a1c48c0b0f9",git_blob:"f048ebc7742cf096f97547f51ea4b288d6f7f45b"}));
 const mf=json("MEMBER_MANIFEST.json");check("member-manifest-count",mf.members.length===149);
 for(const f of mf.members)check("manifest:"+f.name,files.has(f.name)&&equal(pin(f),pin(files.get(f.name))));
 for(const f of actual.members.filter(f=>f.name.startsWith("source/"))){
  const relative=f.name.slice(7),key=/^(limb|outer|caller)\//.test(relative)?"source_v1/"+relative:relative;
  check("source-copy:"+relative,source.has(key)&&same(data(f),data(source.get(key))));
 }
 const ids={
  materialize:["1a2baf970c1-49c7-3dea","fc58ef4624dd3e14d58fcafc3121399277317910722cba35701a6590d3b60b1c","18183546580053605908"],
  emit:["1a2bb006aad-49c7-3ec6","19901719dadb1cb6ba148c231957285be9786900618ef092da46f7156350e4f3","1841997647407946934"],
  native:["1a2bb03639d-49c7-3f28","defed1e53d0e1b3ddf890d09467a27b45cb43d117d64531fd322474129021317","16068511303006559037"]};
 for(const stage of Object.keys(ids)){
  const start=json(stage+"/H_START_ORIGINAL.json"),status=json(stage+"/H_STATUS_ORIGINAL.json"),request=json(stage+"/REQUEST.json");
  check("H-identity:"+stage,start.job.id===ids[stage][0]&&status.job_id===ids[stage][0]&&start.job.request_digest===ids[stage][1]&&String(start.job.request_fingerprint)===ids[stage][2]);
  check("H-start:"+stage,start.reused===false&&start.launch.ok===true&&start.job.launch_error===null&&start.job.host==="rog");
  check("H-terminal:"+stage,status.exit_code===0&&status.state==="succeeded"&&status.output_complete===true&&status.output_durable===true&&status.terminal_publication_confirmed===true&&!status.cancelled&&!status.timed_out&&!status.automatic_retry);
  check("H-argv:"+stage,equal(start.job.args,request.args)&&start.job.executable===request.executable&&start.job.cwd===request.cwd&&start.job.idempotency_key===request.idempotency_key);
  check("H-request-contract:"+stage,request.host==="rog"&&request.executable==="/usr/bin/python3.14"&&request.cwd===(stage==="materialize"?"/home/qian-qi":root)&&Object.keys(request.env).length===0&&request.cpu_quota_percent===100&&request.nice===10&&request.timeout_seconds===policy.H_seconds[stage]&&request.memory_max_bytes===policy.memory_max_bytes[stage]&&request.idempotency_key===policy.keys[stage]);
  const pages=actual.members.filter(f=>f.name.startsWith(stage+"/H_READ_")).sort((x,y)=>x.name.localeCompare(y.name));
  for(const stream of ["stdout","stderr"]){
   let offset=0;const chunks=[];
   for(const f of pages){const page=h.losslessJSON(f.content),v=page[stream],b=h.unhex(v.bytes_hex);check("H-offset:"+f.name+":"+stream,page.job_id===ids[stage][0]&&v.offset===offset&&v.next_offset===offset+b.length);chunks.push(b);offset+=b.length;}
   const joined=new Uint8Array(offset);let n=0;for(const b of chunks){joined.set(b,n);n+=b.length;}
   const full=data(files.get(stage+"/"+stream+".bin")),last=h.losslessJSON(pages.at(-1).content)[stream];
   check("H-complete-bytes:"+stage+":"+stream,same(full,joined)&&last.eof===true&&last.size===full.length&&status.log_bytes[stream].seen===full.length&&status.log_bytes[stream].stored===full.length&&status.log_synced[stream]===true&&status.log_truncated[stream]===false&&status.log_errors[stream]===null);
  }
 }
 check("frozen-materialize-request",files.get("materialize/REQUEST.json").content===source.get("MATERIALIZE_REQUEST.json").content);
 for(const [stage,previous]of[["emit","materialize"],["native","emit"]]){
  const accept=json(stage+"/outputs/PRECEDING_H_ACCEPTANCE.json"),request=json(stage+"/REQUEST.json");
  const originalStart=json(previous+"/H_START_ORIGINAL.json"),originalStatus=json(previous+"/H_STATUS_ORIGINAL.json");
  check("accept-copy:"+stage,files.get(stage+"/outputs/PRECEDING_H_ACCEPTANCE.json").content===files.get(previous+"/SUCCESSOR_ACCEPTANCE.json").content&&equal(accept,h.losslessJSON(request.stdin)));
  check("accept-original-text:"+stage,accept.start_original_json===files.get(previous+"/H_START_ORIGINAL.json").content&&accept.status_original_json===files.get(previous+"/H_STATUS_ORIGINAL.json").content&&equal(accept.start_original_pin,rawPin(accept.start_original_json))&&equal(accept.status_original_pin,rawPin(accept.status_original_json)));
  check("accept-exact-integers:"+stage,String(accept.start.job.request_fingerprint)===ids[previous][2]&&equal(accept.start,originalStart)&&equal(accept.status,originalStatus));
  check("accept-status:"+stage,accept.phase===previous&&accept.stage_accepted===true&&accept.request_digest===ids[previous][1]&&accept.stdout_eof===true&&accept.stderr_eof===true&&equal(accept.stdout,pin(files.get(previous+"/stdout.bin")))&&equal(accept.stderr,pin(files.get(previous+"/stderr.bin"))));
  const result=json(stage+"/outputs/RESULT.json"),identity=result.predecessor_identity;
  check("execution-used-exact-predecessor:"+stage,identity.job_id===ids[previous][0]&&identity.request_digest===ids[previous][1]&&identity.request_fingerprint_decimal===ids[previous][2]&&identity.lossless_start_and_status===true&&identity.retained_negative_cases===2&&equal(identity.original_start,accept.start_original_pin)&&equal(identity.original_status,accept.status_original_pin));
 }
 const mat=json("materialize/outputs/MATERIALIZATION_RECEIPT.json");
 check("materialization-complete",mat.complete===true&&mat.first_error===null&&mat.source_count===92&&mat.compiled_new_python===6&&mat.HIA_imports===0&&mat.emissions===0&&mat.target_calls===0);
 check("materialization-stdout",same(data(files.get("materialize/stdout.bin")),data(files.get("materialize/outputs/MATERIALIZATION_RECEIPT.json"))));
 check("materialization-runtime-parent-stable",equal(mat.parent_before,mat.parent_after)&&mat.parent_before.length===84&&equal(mat.runtime_before,mat.runtime_after)&&mat.runtime_before.length===98);
 check("materialization-io",mat.io_before_final.opens===mat.io_before_final.closes&&mat.elapsed_before_final<policy.work_seconds.materialize);
 const selectors=(label,x,y)=>check(label,Object.keys(x).length===43&&Object.values(x).every(v=>v===null)&&equal(x,y)&&equal(x,policy.selectors));
 selectors("materialization-selectors",mat.selectors_before,mat.selectors_after);
 for(const f of freeze.files){const x=mat.created_before_receipt.find(x=>x.path==="source_v1/"+f.path);check("materialized-source:"+f.path,!!x&&x.complete===true&&equal(pin(x),pin(f)));}
 const emit=json("emit/outputs/RESULT.json"),native=json("native/outputs/RESULT.json");
 for(const[stage,result]of[["emit",emit],["native",native]]){
  check("complete-stage:"+stage,result.complete===true&&result.first_error===null&&result.phase===stage&&result.root_final_acceptance===null);
  check("stable-stage-source:"+stage,equal(result.source_before,result.source_after)&&result.source_before.length===92);
  for(const f of freeze.files){const x=result.source_before.find(x=>x.path===root+"/source_v1/"+f.path);check("source-pin:"+stage+":"+f.path,!!x&&equal(pin(x),pin(f)));}
  check("stable-observed-runtime:"+stage,equal(result.runtime_observed_before,result.runtime_observed_after)&&result.runtime_observed_before.length===98);
  for(const x of result.runtime_observed_before){const f=runtime.files.find(f=>f.resolved===x.path);check("runtime-pin:"+stage+":"+x.path,!!f&&equal(pin(x),pin(f))&&equal(x.metadata,f.metadata));}
  for(const when of["before","after"]){const loaded=result["loaded_"+when],recheck=result["loaded_"+when+"_recheck"];
   check("loaded-runtime-count:"+stage+":"+when,loaded.files.length===recheck.length);
   for(const x of loaded.files){const y=recheck.find(y=>y.path===x.path);check("loaded-runtime-recheck:"+stage+":"+when+":"+x.path,!!y&&equal(pin(x),pin(y))&&equal(x.metadata,y.metadata));}
   for(const x of loaded.actual_stdlib_extensions)check("actual-stdlib-profile:"+stage+":"+when+":"+x.path,x.path===x.module_path&&x.path.startsWith("/usr/lib/python3.14/")&&!x.path.includes("..")&&x.category==="actual_stdlib_extension");
  }
  selectors("stage-selectors:"+stage,result.selectors_before,result.selectors_after);
  check("work-budget:"+stage,result.elapsed_before_final<policy.work_seconds[stage]&&result.io_before_final.opens===result.io_before_final.closes);
  check("scope:"+stage,result.encoder_forwards===0&&result.teacher_calls===0&&result.fits===0&&result.graph_flow_callbacks===0&&result.exponential_evaluations===0&&result.solver_queries===0&&result.whole_language_or_backend_refinement_proved===false&&result.old_181_proof_applies===false);
  const output=json(stage+"/outputs/OUTPUT_MANIFEST.json");
  check("output-count:"+stage,output.files.length===(stage==="emit"?19:12));
  for(const f of output.files){const x=files.get(stage+"/outputs/"+f.name);check("output-pin:"+stage+":"+f.name,!!x&&f.complete===true&&equal(pin(f),pin(x)));}
  const summary=json(stage+"/stdout.bin");check("stdout-result:"+stage,summary.complete===true&&summary.phase===stage&&equal(summary.result,pin(files.get(stage+"/outputs/RESULT.json"))));
 }
 check("cross-stage-source",equal(emit.source_after,native.source_before));
 const emission=json("emit/outputs/EMISSION.json"),build=json("emit/outputs/BUILD_RECEIPT.json"),comparison=json("native/outputs/COMPARISON.json");
 check("embedded-emission",equal(emission,emit.emission));check("embedded-native",equal(comparison,native.native));
 check("canonical-core-structure",equal(src("source_v1/limb/FLOW_ENDPOINT_CORE.json"),json("emit/outputs/CORE_CANONICAL.json")));
 check("core-admission-pin",build.core_sha256===files.get("emit/outputs/CORE_CANONICAL.json").sha256&&build.core_sha256===build.input_sha256&&build.core_sha256===emission.admitted_core_sha256);
 check("original-direct-backend",build.ok===true&&build.claims.direct_machine_code===true&&build.claims.external_linker_used===true&&build.claims.c_codegen_used===false&&build.claims.rust_codegen_used===false&&build.claims.llvm_codegen_used===false&&build.claims.fallback_used===false&&build.claims.backend_refinement_proved===false);
 check("one-emission",emission.complete===true&&emission.first_error===null&&emission.emit_api_attempts===1&&emission.emit_api_returns===1&&emission.compile_api_attempts===1&&emission.compile_api_returns===1&&emission.native_target_executions===0);
 const elf=files.get("emit/outputs/FLOW_ENDPOINT.so");
 check("ELF-pin",elf.bytes===67112&&elf.sha256==="2cbe856924652fe0188cb01881f1f8947f4516017791c723c7afa25156902785"&&build.artifact_bytes===elf.bytes&&build.artifact_sha256===elf.sha256&&equal(comparison.elf_before,comparison.elf_after)&&equal(pin(comparison.elf_before),pin(elf)));
 check("machine-objects",build.machine_text_bytes===files.get("emit/outputs/FLOW_ENDPOINT_MACHINE_TEXT.bin").bytes&&build.machine_text_sha256===files.get("emit/outputs/FLOW_ENDPOINT_MACHINE_TEXT.bin").sha256&&build.object_sha256===files.get("emit/outputs/FLOW_ENDPOINT_OBJECT.o").sha256);
 check("ELF-entry",equal(comparison.inventory.dynamic_exports,["ndu_riccati_flow_endpoint_v1"])&&equal(comparison.inventory.unresolved_imports,["abort","calloc","free"])&&comparison.inventory.machine===62);
 check("two-linker-commands",emission.command_log.length===2&&emission.command_log.every(c=>c.returncode===0&&c.status==="completed"&&c.stdout_complete&&c.stderr_complete));
 for(let i=0;i<2;i++){check("linker-command:"+i,equal(json("emit/outputs/COMMAND_"+i+".json"),emission.command_log[i]));for(const stream of["stdout","stderr"])check("linker-stream:"+i+":"+stream,same(h.unhex(emission.command_log[i][stream+"_hex"]),data(files.get("emit/outputs/COMMAND_"+i+"_"+stream+".bin"))));}
 const transport=new Map();
 for(const f of actual.members.filter(f=>f.name.includes("/file_transport/"))){
  const v=h.losslessJSON(f.content),stage=f.name.split("/")[0],b=h.unb64(v.data_base64),key=stage+"/outputs/"+v.path.split("/").at(-1);
  check("transport-chunk:"+f.name,b.length===v.next_offset-v.offset&&h.sha256(b)===v.chunk_sha256);
  if(!transport.has(key))transport.set(key,[]);transport.get(key).push({v,b});
 }
 for(const[key,pages]of transport){pages.sort((x,y)=>x.v.offset-y.v.offset);const f=files.get(key),full=new Uint8Array(pages.at(-1).v.next_offset);let offset=0;
  for(const{v,b}of pages){check("transport-offset:"+key+":"+offset,v.offset===offset&&v.size===f.bytes&&v.version===pages[0].v.version);full.set(b,offset);offset+=b.length;}
  check("transport-whole:"+key,pages.at(-1).v.eof===true&&offset===f.bytes&&same(full,data(f)));
 }
 check("all-output-transport",transport.size===34);

 const Q=1n<<32n,S=1n<<48n,B=1n<<16n,U64=1n<<64n;
 const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
 const put=(b,k,v)=>{v=BigInt.asUintN(64,v);for(let i=0;i<8;i++){b[k*8+i]=Number(v&255n);v>>=8n;}};
 const get=(b,k)=>{let v=0n;for(let i=7;i>=0;i--)v=(v<<8n)|BigInt(b[k*8+i]);return v;};
 const signed=(b,k)=>BigInt.asIntN(64,get(b,k));
 const limbs=v=>Array.from({length:8},(_,i)=>Number((v>>(16n*BigInt(i)))&65535n));
 const frame=(e,z,m)=>{const b=new Uint8Array(232);put(b,0,e);put(b,1,z);put(b,2,m);for(let i=3;i<29;i++)put(b,i,0xa55aa55aa55aa55an);return b;};
 const formula=(e,z,m)=>{const n=4n*e*z*Q,d=4n*S*m*Q+(e-S)*z,q=n/d,r=n%d;return{lower:Number(-q-(r?1n:0n)),upper:Number(-q),numerator:String(n),denominator:String(d),quotient:String(q),remainder:String(r),n_limbs:limbs(n),d_limbs:limbs(d),r_limbs:limbs(r)};};
 const expected=[],intervals=[];
 const point=(name,e,z,m,family)=>{const index=expected.length;expected.push({index,name,family,arguments:[String(e),String(z),String(m)],input_hex:hex(frame(e,z,m)),length:232,pointer:"live",status:"0",expected:formula(e,z,m)});return index;};
 for(const m of[1n,2n,7n,31n,64n]){const cap=4n*Q*m;for(const e of[S,S+1n,2n*S,5n*S/2n-1n]){const values=[0n,1n,Q,cap/3n,cap/2n,cap-1n,cap];values.forEach((z,i)=>point("grid_m"+m+"_e"+e+"_z"+i,e,z,m,"point_grid"));}}
 for(const m of[1n,7n,64n]){const cap=4n*Q*m;for(const[zlo,zhi]of[[0n,0n],[cap/4n,cap/2n],[cap-1n,cap]])for(const[elo,ehi]of[[S,S],[S,5n*S/2n-1n],[2n*S,5n*S/2n-1n]]){
  const index=intervals.length,lower_case=point("interval_"+index+"_lower",ehi,zhi,m,"interval_endpoint"),upper_case=point("interval_"+index+"_upper",elo,zlo,m,"interval_endpoint");
  intervals.push({index,mass:Number(m),elo:String(elo),ehi:String(ehi),zlo:String(zlo),zhi:String(zhi),lower_case,upper_case});
 }}
 const reject=(name,status,b=frame(S,Q,1n),length=b.length,pointer="live")=>expected.push({index:expected.length,name,family:"rejection",input_hex:hex(b),length,pointer,status:String(status)});
 reject("short_length",10,frame(S,Q,1n).slice(0,224));reject("empty_live",10,new Uint8Array(0));
 {const b=new Uint8Array(240).fill(0x73);b.set(frame(S,Q,1n));reject("extent_guard",1n<<32n,b);}
 reject("null_nonempty",2n<<32n,frame(S,Q,1n),232,"null");reject("null_empty",10,new Uint8Array(0),0,"null");
 reject("e_below_scale",11,frame(S-1n,Q,1n));reject("e_exclusive_upper",11,frame(5n*S/2n,Q,1n));reject("e_u64_max",11,frame(U64-1n,Q,1n));
 reject("mass_zero",12,frame(S,Q,0n));reject("mass_65",12,frame(S,Q,65n));reject("mass_u64_max",12,frame(S,Q,U64-1n));
 reject("z_above_inclusive_cap",13,frame(S,4n*Q+1n,1n));reject("z_u64_max",13,frame(S,U64-1n,64n));
 const cases=json("native/outputs/CASES.json"),journal=files.get("native/outputs/NATIVE_JOURNAL.jsonl").content.trimEnd().split("\n").map(h.losslessJSON);
 check("fixed-directory",equal(cases.cases,expected)&&equal(cases.intervals,intervals)&&cases.point_calls===194&&cases.rejections===13&&cases.allocation_failure_not_forced===true);
 check("journal-order-cardinality",journal.length===417&&journal[0].kind==="load_attempt"&&journal[1].kind==="loaded"&&journal.at(-1).kind==="complete");
 check("journal-load-identity",journal[0].cases===207&&journal[0].elf.sha256===elf.sha256&&journal[0].entry==="ndu_riccati_flow_endpoint_v1");
 check("journal-pin",equal(pin(comparison.journal),pin(files.get("native/outputs/NATIVE_JOURNAL.jsonl")))&&comparison.journal.events===417);
 let success=0,rejections=0,maximumMagnitude=0n;const histogram={},actualPoints=[];

 for(let i=0;i<expected.length;i++){
  const c=expected[i],attempt=journal[2+2*i],ret=journal[3+2*i],report=comparison.calls[i];
  const before=h.unhex(c.input_hex),memory=h.unhex(ret.memory_hex),after=memory.slice(16,-16);
  check("native-attempt:"+i,attempt.kind==="attempt"&&attempt.index===i&&attempt.name===c.name&&attempt.input_hex===c.input_hex&&attempt.length===c.length&&attempt.pointer===c.pointer);
  check("native-return:"+i,ret.kind==="return"&&ret.index===i&&String(ret.status_word)===c.status);
  check("native-canary:"+i,memory.length===before.length+32&&memory.slice(0,16).every(x=>x===0x6d)&&memory.slice(-16).every(x=>x===0x6d));
  const inputSame=same(after.slice(0,24),before.slice(0,24)),frameSame=same(after,before),publicSame=same(after.slice(24,232),before.slice(24,232));
  check("native-input-tail:"+i,inputSame&&same(after.slice(232),before.slice(232)));
  check("native-reported-flags:"+i,report.index===i&&report.name===c.name&&report.family===c.family&&report.returned===true&&report.status_word===c.status&&report.expected_status===c.status&&report.canaries_unchanged===true&&report.input_unchanged===inputSame&&report.entire_frame_unchanged===frameSame&&report.public_result_unchanged===publicSame);
  histogram[c.status]=(histogram[c.status]||0)+1;
  if(c.status==="0"){
   success++;const e=c.expected,lo=signed(after,3),hi=signed(after,4),expectedMemory=before.slice();put(expectedMemory,3,BigInt(e.lower));put(expectedMemory,4,BigInt(e.upper));
   for(let k=0;k<8;k++){put(expectedMemory,k+5,BigInt(e.n_limbs[k]));put(expectedMemory,k+13,BigInt(e.d_limbs[k]));put(expectedMemory,k+21,BigInt(e.r_limbs[k]));}
   check("native-exact-full-frame:"+i,same(after,expectedMemory));
   check("native-outward-endpoints:"+i,lo===BigInt(e.lower)&&hi===BigInt(e.upper)&&lo>=-4n*Q&&hi<=0n&&lo<=hi&&hi-lo<=1n&&report.lower===e.lower&&report.upper===e.upper);
   const N=BigInt(e.numerator),D=BigInt(e.denominator),R=BigInt(e.remainder),quotient=BigInt(e.quotient);
   check("native-Euclidean-identity:"+i,N>=0n&&N<(1n<<124n)&&D>0n&&D<(1n<<90n)&&N===quotient*D+R&&R>=0n&&R<D&&lo*D<=-N&&-N<=hi*D);
   for(const[start,key,rkey]of[[5,"n_limbs","numerator_limbs"],[13,"d_limbs","denominator_limbs"],[21,"r_limbs","remainder_limbs"]]){
    const words=Array.from({length:8},(_,k)=>get(after,start+k));
    check("native-complete-limbs:"+i+":"+key,words.every((x,k)=>x>=0n&&x<B&&x===BigInt(e[key][k]))&&equal(report[rkey],e[key]));
   }
   actualPoints.push({lower:lo,upper:hi});if(-lo>maximumMagnitude)maximumMagnitude=-lo;
  }else{rejections++;check("native-rejection-no-write:"+i,frameSame&&publicSame);}
 }
 const intervalsActual=json("native/outputs/INTERVAL_COMPARISON.json");let contained=0;
 check("interval-report-contract",intervalsActual.complete===true&&intervalsActual.additional_native_calls===0&&intervalsActual.reference_checks===243&&intervalsActual.pairs.length===27);
 for(const plan of intervals){
  const lo=actualPoints[plan.lower_case].lower,hi=actualPoints[plan.upper_case].upper,report=intervalsActual.pairs[plan.index];
  check("interval-actual-endpoints:"+plan.index,report.index===plan.index&&report.lower_case===plan.lower_case&&report.upper_case===plan.upper_case&&BigInt(report.lower)===lo&&BigInt(report.upper)===hi&&lo>=-4n*Q&&lo<=hi&&hi<=0n);
  const elo=BigInt(plan.elo),ehi=BigInt(plan.ehi),zlo=BigInt(plan.zlo),zhi=BigInt(plan.zhi),m=BigInt(plan.mass);let index=0;
  for(const e of[elo,(elo+ehi)/2n,ehi])for(const z of[zlo,(zlo+zhi)/2n,zhi]){
   const N=4n*e*z*Q,D=4n*S*m*Q+(e-S)*z,r=report.interior_reference_checks[index++],ok=lo*D<=-N&&-N<=hi*D;
   check("interval-exact-rational:"+plan.index+":"+index,ok&&r.contained===true&&r.e===String(e)&&r.z===String(z));if(ok)contained++;
  }
 }

 check("native-totals",success===194&&rejections===13&&contained===243&&maximumMagnitude===4n*Q);
 check("one-native-entry-sequence",comparison.complete===true&&comparison.first_error===null&&comparison.target_load_attempts===1&&comparison.target_load_returns===1&&comparison.native_attempts===207&&comparison.native_returns===207&&comparison.cases===207&&comparison.comparisons===207&&comparison.successful_entry_calls===194&&comparison.actual_core_evaluator_calls===0&&comparison.model_or_DAG_rollouts===0&&comparison.universal_refinement_proved===false&&comparison.old_181_proof_applies===false);
 check("native-stage-counts",native.target_call_attempts===207&&native.target_calls===207&&native.flow_endpoint_successful_points===194&&emit.target_calls===0);
 check("static-helper-count-not-instrumented",comparison.internal_calls_per_success_from_frozen_CFG===6&&comparison.internal_helper_calls_separately_instrumented===false);
 check("retained-read-errors",files.get("materialize/read_errors/ERROR_0_ORIGINAL.txt").content.includes("deadline")&&files.get("materialize/read_errors/ERROR_1_ORIGINAL.txt").content.includes("deadline"));
 check("retained-review-corrections",files.has("materialize/CAPTURE_REVIEW_INITIAL_FAILURE.json")&&files.has("materialize/CAPTURE_REVIEW_CORRECTION.json")&&files.has("emit/CAPTURE_REVIEW_INITIAL_FAILURE.json")&&files.has("emit/CAPTURE_REVIEW_CORRECTION.json"));
 check("prior-metadata-defects-not-erased",policy.helper_actual_lineage.failed===2&&policy.helper_actual_lineage.complete_metadata_fidelity===false&&policy.helper_actual_lineage.native_arithmetic_and_stage_contract_accepted===true);
 return{schema:"hepta.hia.flow-endpoint-native.root-retained-review.v1",passed:failures.length===0,checks:checks.length,failures,
  qualification:{recorded_numeric_and_stage_contract:failures.length===0,exact_original_fingerprint_joins:!failures.some(x=>/accept-exact-integers|H-identity|execution-used-exact/.test(x))},
  observed:{success,rejections,interval_pairs:27,rational_inclusions:contained,maximum_magnitude:String(maximumMagnitude),histogram,transport_outputs:transport.size},
  scope:{new_native_calls:0,new_H_runs:0,exponential_evaluations:0,graph_rollouts:0,model_training:false,prior_word128_metadata_failures_retained:2,universal_backend_refinement:false},results:checks};
}
