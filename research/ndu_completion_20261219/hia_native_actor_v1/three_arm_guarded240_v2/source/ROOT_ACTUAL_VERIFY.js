"use strict";
function reviewBenchmark(h,input){
 const R={schema:"hepta.root.hia-three-arm-actual-review.v1",complete:false,checks:0,first_error:null,rows:0,score_values:0,projection_values:0,native_raw_returns:0,new_H:0,new_Reader:0,new_model:0,new_native_calls:0};
 const ck=(v,s)=>{R.checks++;if(!v)throw Error(s);},same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const raw=x=>x.encoding==="base64"?h.unb64(x.content):h.utf8(x.content);
 const pin=(b,p,n)=>{ck(b.length===p.bytes,n+" full length");ck(h.sha256(b)===p.sha256,n+" full SHA256");};
 function members(b){const m={};ck(b.members.length===b.member_count,"member inventory count");for(const x of b.members){pin(raw(x),x,x.name);ck(!m[x.name],"unique member");m[x.name]=x;}return m;}
 const js=(m,n)=>h.losslessJSON(m[n].content);
 function H(m,phase,expected){
  const request=js(m,phase+"/REQUEST.json"),start=h.unwrap(js(m,phase+"/H_START.original.json")),terminal=h.unwrap(js(m,phase+"/H_STATUS.original.json"));
  ck(start.audit_recorded&&start.job.id===expected.job_id&&start.job.request_digest===expected.request_digest&&start.job.launch_state==="launched","H start exact identity");
  ck(!start.reused,"H newly launched original");
  for(const k of ["host","executable","cwd","idempotency_key"])ck(start.job[k]===request[k],"H request "+k);
  ck(same(start.job.args,request.args),"H original argv");
  const materialize=phase==="materialization";ck(request.timeout_seconds===(materialize?60:120)&&request.memory_max_bytes===(materialize?536870912:1073741824)&&request.cpu_quota_percent===100&&request.nice===15,"bounded original H request");
  ck(terminal.job_id===expected.job_id&&terminal.exit_code===0&&terminal.output_complete&&terminal.output_durable&&terminal.terminal_publication_confirmed&&!terminal.cancelled&&!terminal.timed_out&&!terminal.automatic_retry,"complete H0");
  const buffers={stdout:[],stderr:[]},offset={stdout:0,stderr:0},eof={stdout:false,stderr:false};let pages=0;
  for(let i=0;;i++){const name=phase+"/H_READ_"+String(i).padStart(2,"0")+".original.json";if(!m[name])break;pages++;const page=h.unwrap(js(m,name));ck(page.job_id===expected.job_id,"H page identity");
   for(const k of ["stdout","stderr"]){const v=page[k],b=h.unhex(v.bytes_hex);ck(v.offset===offset[k]&&v.next_offset===offset[k]+b.length,"contiguous raw H bytes");buffers[k].push(...b);offset[k]=v.next_offset;eof[k]=v.eof;}}
  for(const k of ["stdout","stderr"])ck(eof[k]&&terminal.log_synced[k]&&!terminal.log_truncated[k]&&terminal.log_errors[k]===null&&terminal.log_bytes[k].seen===offset[k]&&terminal.log_bytes[k].stored===offset[k],"durable complete log "+k);
  ck(offset.stderr===0&&h.unutf8(new Uint8Array(buffers.stdout))===m[phase+"/STDOUT.json"].content,"original stdout reconstruction");
  return {job_id:expected.job_id,request_digest:expected.request_digest,fingerprint_decimal:String(start.job.request_fingerprint),exit_code:0,pages,stdout_bytes:offset.stdout,stderr_bytes:0};
 }
 try{
  ck(input.source_review.complete&&input.source_review.checks===454,"prior independent source review");
  const S=members(input.source),A=members(input.actual),root=input.actual.root;
  ck(Object.keys(A).length===64,"full actual 64 members");
  const binding=js(S,"source_v1/BENCHMARK_BINDING.json"),freeze=js(S,"source_v1/SOURCE_FREEZE.json"),cfg=js(S,"MATERIALIZE_STDIN.json"),budget=js(S,"BUDGET.json");
  ck(root===binding.root&&root===freeze.root&&root===cfg.root&&root.endsWith("-v2"),"fixed v2 namespace");
  for(const [name,p]of Object.entries(freeze.files))pin(raw(S["source_v1/"+name]),p,"source freeze "+name);
  for(const name of ["SOURCE_FREEZE.json","BENCHMARK_BINDING.json"])ck(A["source/"+name].content===S["source_v1/"+name].content,"actual frozen source copy");
  for(const name of ["PARENT_DELTA.patch","PARENT_DELTA.json","BUDGET.json","OUTPUT_PROTOCOL.json","CONTRACT.md"])ck(A["source/"+name].content===S[name].content,"actual contract copy");
  ck(A["materialization/REQUEST.json"].content===S["MATERIALIZE_REQUEST.json"].content&&A["benchmark/REQUEST.json"].content===S["EXECUTION_REQUEST.json"].content,"exact frozen requests");
  R.materialization_H=H(A,"materialization",input.actual.H.materialize);R.benchmark_H=H(A,"benchmark",input.actual.H.benchmark);
  const mr=js(A,"materialization/REQUEST.json"),rr=js(A,"benchmark/REQUEST.json");
  ck(mr.stdin===S["MATERIALIZE_STDIN.json"].content&&mr.args.at(-1)===h.sha256(mr.stdin),"frozen materialization stdin");
  ck(rr.args.at(-1)===h.sha256(S["source_v1/SOURCE_FREEZE.json"].content),"benchmark admits exact freeze");
  const mat=js(A,"materialization/STDOUT.json");
  ck(mat.complete&&mat.first_error===null&&mat.source_count===12&&mat.python_sources===9&&mat.root===root,"materialization complete");
  ck(Object.keys(mat.old_before).length===61&&same(mat.old_before,mat.old_after)&&same(mat.new_first,mat.new_second),"all protected originals and copies stable");
  for(const x of cfg.originals)ck(same(mat.old_before[x.name].pin,x.pin),"original protected pin");
  for(const x of cfg.files){pin(raw(x),x,"materialized source "+x.name);ck(same(mat.new_first[x.name].pin,{bytes:x.bytes,sha256:x.sha256}),"actual source pin");ck(h.sha256(raw(S["source_v1/"+x.name]))===x.sha256,"frozen materialization source");}
  for(const k of ["encoder_calls","fit_calls","model_calls","native_calls","imports_of_frozen_sources"])ck(mat[k]===0,"materialization zero execution "+k);
  ck(mat.work.opens===161&&mat.work.closes===161&&mat.work.compiled===9&&mat.work.fsyncs===15&&mat.work.written===145030&&mat.work.read_returned===23344958,"materialization actual bounded work");
  const outputs=Object.keys(A).filter(n=>n.startsWith("run_v1/"));ck(outputs.length===22,"22 original output files");
  R.output_bytes=outputs.reduce((n,k)=>n+A[k].bytes,0);ck(R.output_bytes===1024468,"complete original output byte extent");
  const manifest=js(A,"run_v1/OUTPUT_MANIFEST.json");ck(manifest.complete_before_final_H&&manifest.manifest_excludes_itself&&Object.keys(manifest.members).length===21&&Object.keys(manifest.partial_output_members).length===0,"complete output manifest");
  for(const [name,p]of Object.entries(manifest.members))pin(raw(A["run_v1/"+name]),p,"output manifest "+name);
  const chunks={},captures=new Set();let failedTransport=0;
  for(const name of Object.keys(A).filter(n=>n.startsWith("transport/")&&n.endsWith(".original.json"))){
   const wrapper=js(A,name);if(wrapper.isError){ck(name==="transport/INITIAL_SMALL_READ.original.json"&&wrapper.structuredContent.error_code==="INVALID_ARGUMENT","preserved initial read error only");failedTransport++;continue;}
   const v=h.unwrap(wrapper);
   if(v.files){ck(v.truncated===false&&v.encoding==="utf-8","full multi-file read");
    for(const f of v.files){const key="run_v1/"+f.path.split("/").at(-1),original=A[key];ck(original&&f.eof&&f.path===original.path&&f.version===original.version,"same output path and version");ck(f.size===original.bytes&&f.sha256===original.sha256&&f.text===original.content,"whole original file read");captures.add(key);}
   }else{const key="run_v1/"+v.path.split("/").at(-1),original=A[key];ck(original&&v.path===original.path&&v.version===original.version&&v.size===original.bytes,"range identity");const b=h.unb64(v.data_base64);ck(h.sha256(b)===v.chunk_sha256&&v.next_offset===v.offset+b.length,"raw range integrity");(chunks[key]??=[]).push({offset:v.offset,next:v.next_offset,eof:v.eof,b});}
  }
  for(const [key,parts]of Object.entries(chunks)){parts.sort((a,b)=>a.offset-b.offset);let off=0,bytes=[],eof=false;for(const p of parts){ck(p.offset===off,"range continuity");off=p.next;bytes.push(...p.b);eof=p.eof;}ck(eof&&h.unutf8(new Uint8Array(bytes))===A[key].content,"full pinned range reconstruction");captures.add(key);}
  ck(captures.size===22&&failedTransport===1,"every actual output recovered; original transport error retained");
  const result=js(A,"run_v1/RESULT.json");ck(result.complete&&result.first_error===null&&result.late_errors.length===0,"complete original experiment");
  for(const k of ["fits","flows","new_encoder_forwards","owner_calls","re_emissions"])ck(result[k]===0,"no hidden "+k);
  ck(!result.physical_fee_clock_or_whole_model_speed_claimed&&!result.old_181_proof_applies&&!result.universal_backend_refinement_proved,"limited interpretation retained");
  for(const [prefix,field]of [["INPUT","input"],["SOURCE","source"],["RUNTIME","runtime"]]){
   const before=js(A,"run_v1/"+prefix+"_BEFORE.json"),after=js(A,"run_v1/"+prefix+"_AFTER.json");
   ck(same(before,result[field+"_before"])&&same(after,result[field+"_after"]),"embedded original observations "+prefix);
   if(prefix==="RUNTIME"){const b={...before},a={...after};delete b.maps_raw_pin;delete a.maps_raw_pin;ck(same(b,a),"runtime contents/modules/environment stable");R.runtime_files=Object.keys(before.files).length;R.runtime_modules=Object.keys(before.modules).length;}
   else ck(same(before,after),"unchanged observed "+prefix);
  }
  ck(same(result.selectors_before,result.selectors_after)&&Object.values(result.selectors_before).every(x=>x===null),"no registry override");
  for(const [name,p]of Object.entries(freeze.files))ck(same(result.source_before[name].pin,p),"actual admitted source pin");
  for(const [name,rawText]of Object.entries(input.inputs)){
   if(!name.startsWith("inputs_v1/"))continue;const base=name.slice("inputs_v1/".length);pin(h.utf8(rawText),result.input_before["data/"+base].pin,"accepted finite input "+base);
  }
  const registration=js(A,"run_v1/REGISTRATION.json");
  ck(same(registration.parameters.parameters,binding.parameters)&&same(registration.parameters.model,binding.model)&&same(registration.parameters.identity,binding.identity),"same parameter and identity registration");
  ck(registration.public.rows===240&&!registration.public.private_P_table_read&&!registration.public.owner_state_reconstructed,"public-only packed finite inputs");
  pin(h.utf8(input.inputs["inputs_v1/PUBLIC_240.json"]),registration.public.source,"public source");
  pin(h.utf8(input.inputs["inputs_v1/READOUT_240.json"]),registration.public.retained_readout_pin,"accepted prior expected readout");
  ck(registration.public.packed.bytes===1543680&&registration.public.packed.sha256==="88dad41aa9b62a42b1cc969fc2ccef8c2811ec4e2afc09a24f0f50f99fde7ebe","same input ABI binary");
  const native=result.native;ck(native.complete&&native.load_attempts===1&&native.load_returns===1&&native.native_attempts===960&&native.native_returns===960,"actual native accounting");
  ck(same(native.elf,binding.elf)&&same(native.parameters,binding.parameters),"same ELF and guarded parameters");
  pin(raw(S["source_v1/ACTOR.so"]),native.elf,"actual ELF full source");
  const plan=binding.plan,order=plan.warmup_order.concat(...plan.measured_orders),journal=A["run_v1/BENCHMARK_JOURNAL.jsonl"].content.trimEnd().split("\n").map(x=>JSON.parse(x));
  ck(order.length===12&&journal.length===27&&journal[0].kind==="load_attempt"&&journal[1].kind==="loaded"&&journal.at(-1).kind==="complete","complete bounded execution journal");
  ck(result.journal.attempts===27&&result.journal.records_fsynced===27&&result.journal.records_written===27&&result.journal.closed,"durable execution journal accounting");
  const totals={},passes=[];let nativeCount=0,minMargin=null,headCalls=0;
  function time(v,label){ck(Number.isSafeInteger(v.wall_ns)&&v.wall_ns>=0&&Number.isSafeInteger(v.process_cpu_ns)&&v.process_cpu_ns>=0,"raw nonnegative monotonic timer "+label);}
  function signed64(hex,offset){let n=0n;for(let i=7;i>=0;i--)n=(n<<8n)|BigInt("0x"+hex.slice((offset+i)*2,(offset+i+1)*2));return n>=1n<<63n?n-(1n<<64n):n;}
  for(let i=0;i<12;i++){
   const arm=order[i],name="run_v1/PASS_"+String(i).padStart(2,"0")+"_"+arm+".json",p=js(A,name),summary=result.passes[i],warm=i<3,round=warm?-1:Math.floor((i-3)/3);
   ck(p.complete&&p.first_error===null&&p.partial_native_output_prefix===null&&p.partial_python_return_values===null&&p.ordinal===i&&p.arm===arm&&p.round===round&&p.warmup===warm,"fixed pass identity and full completion");
   ck(p.attempts===240&&p.returns===240&&p.rows.length===240&&p.matched_rows===240,"all rows attempted and returned");
   for(const key of ["arm","attempt_journal","attempts","compute","decode_and_validate","ordinal","pass_preparation","returns","round","warmup","work"])ck(same(p[key],summary[key]),"summary exactly joins original pass "+key);
   for(const key of ["attempt_journal","compute","decode_and_validate","pass_preparation"])time(p[key],key);time(summary.persistence_and_return_journal,"persistence");
   pin(raw(A[name]),summary.output,"pass summary pin");
   ck(p.compute_excludes_input_packing_native_decode_posthoc_validation_and_persistence&&p.compute_includes_python_loop_dispatch_and_counter_overhead,"measured API boundary disclosed");
   const attempt=journal[2+2*i],returned=journal[3+2*i];
   ck(attempt.kind==="pass_attempt"&&attempt.ordinal===i&&attempt.arm===arm&&attempt.native_completed_before===nativeCount&&attempt.planned_rows===240,"journal attempt");
   if(arm==="hia_fused")nativeCount+=240;
   ck(returned.kind==="pass_return"&&returned.ordinal===i&&returned.arm===arm&&returned.attempts===240&&returned.returns===240&&returned.complete&&returned.native_completed_after===nativeCount&&same(returned.output,summary.output),"journal actual return");
   for(let j=0;j<240;j++){
    const row=p.rows[j],expected=input.readout.rows[j];ck(row.index===j&&row.matched&&row.public_key_sha256===expected.public_key_sha256,"same public row and identity");
    ck(row.selected===expected.selected&&same(row.scores_q32,expected.scores_q32),"exact four score and selected equality");R.score_values+=4;
    const valid=row.scores_q32.map((v,a)=>[a,v]).filter(([a])=>expected.legal[a]);const best=Math.max(...valid.map(x=>x[1])),winners=valid.filter(x=>x[1]===best).map(x=>x[0]);ck(winners.length===1&&winners[0]===row.selected,"unique legal exact maximum");
    const others=valid.filter(x=>x[0]!==row.selected).map(x=>x[1]);if(others.length){const gap=best-Math.max(...others);minMargin=minMargin===null?gap:Math.min(minMargin,gap);}
    if(arm==="hia_fused"){
     ck(row.output_hex.length===80&&/^[0-9a-f]+$/.test(row.output_hex)&&row.status_word==="0"&&p.raw_status_words[j]==="0","full 40-byte native return and status");
     row.scores_q32.forEach((v,a)=>ck(signed64(row.output_hex,a*8)===BigInt(v),"raw little-endian signed score"));
     ck(signed64(row.output_hex,32)===BigInt(row.selected)&&row.input_unchanged&&row.parameters_unchanged&&row.output_guards_unchanged,"native selector and all buffer guards");
     R.native_raw_returns++;
    }else{ck(same(row.projection_q24,expected.projection_q24),"exact eight returned projections");R.projection_values+=8;}
    R.rows++;
   }
   if(arm==="original_reader"){ck(p.work.head_attempts===1920&&p.work.head_returns===1920&&p.work.projection_multiplies===2949120&&p.work.control_multiplies===30720&&p.work.critic_value_clips===0,"actual Reader accounting");headCalls+=p.work.head_returns;}
   if(arm==="python_fused")ck(p.work.rows===240&&p.work.side_products===737280&&p.work.control_products===30720&&p.work.side_RNE===1920&&p.work.control_RNE===960&&p.work.clips===0,"fused integer arithmetic accounting");
   if(arm==="hia_fused")ck(p.native_completed_after_compute===nativeCount&&p.raw_status_words.length===240,"actual native cumulative prefix");
   else ck(p.raw_status_words.length===0,"non-native arm no claimed native status");
   if(!warm){const total=totals[arm]??={wall_ns:0,process_cpu_ns:0};total.wall_ns+=p.compute.wall_ns;total.process_cpu_ns+=p.compute.process_cpu_ns;}
   passes.push(p);
  }
  for(const ratio of result.paired_compute_ratios){const n=passes.find(p=>!p.warmup&&p.round===ratio.round&&p.arm===ratio.numerator_arm),d=passes.find(p=>!p.warmup&&p.round===ratio.round&&p.arm===ratio.denominator_arm);ck(n&&d&&ratio.defined&&ratio.numerator_ns===n.compute[ratio.clock]&&ratio.denominator_ns===d.compute[ratio.clock],"raw paired timing operands");}
  const counts=result.actual_counts;ck(counts.rows_all_arms===2880&&counts.rows_per_arm_including_warmup===960&&counts.native_calls===nativeCount&&counts.original_critic_HEAD_calls===headCalls&&counts.native_loads===1&&counts.actual_task_HEAD_calls===0&&counts.actual_stateful_owner_selectors===0&&!counts.native_machine_instructions_measured,"actual work and limit scope");
  ck(nativeCount===960&&headCalls===7680&&R.rows===2880&&R.score_values===11520&&R.projection_values===15360&&R.native_raw_returns===960&&minMargin===33980416,"complete expected finite result");
  ck(result.elapsed_seconds_before_result<budget.run.final_seconds&&result.io_before_result.read_requested_bytes<=budget.run.read_cap&&result.io_before_result.write_requested_bytes<=budget.run.write_cap&&result.io_before_result.opens===result.io_before_result.closes,"finite original work bounds");
  for(const t of Object.values(result.timings))time(t,"non-compute overhead");
  const stdout=js(A,"benchmark/STDOUT.json");ck(stdout.complete&&stdout.completed_passes===12&&stdout.output_members===22&&stdout.output_directory===root+"/run_v1","actual H stdout joins output");
  R.measured_compute_totals_ns=totals;R.descriptive_wall_ratios={Reader_over_fused_python:totals.original_reader.wall_ns/totals.python_fused.wall_ns,fused_python_over_HIA:totals.python_fused.wall_ns/totals.hia_fused.wall_ns};
  R.min_exact_legal_margin_q32_raw=minMargin;R.pre_output_scale_margin=minMargin/16384;R.actual_original_HEAD_calls=headCalls;R.actual_native_calls=nativeCount;R.failed_read_transport_retained=failedTransport;
  R.claim_scope="One frozen 240-row API micro-workload, 3 warmups plus 9 measured passes. No whole-model throughput, physical fee, NDU improvement, statistical generalization or generic HIA backend proof.";
  R.complete=true;
 }catch(e){R.first_error=String(e.message);}
 return R;
}
return {reviewBenchmark};
