// Artifact-only independent review; no ELF, solver, model or subprocess execution.
function auditHiaNativeActual(a, sha256) {
  "use strict";
  const checks = [];
  const ck = (name, ok, detail) => checks.push({name,passed:ok===true,...(ok===true||detail===undefined?{}:{detail})});
  const norm = v => Array.isArray(v)?v.map(norm):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,norm(v[k])])):v;
  const eq = (x,y) => JSON.stringify(norm(x))===JSON.stringify(norm(y));
  const hashEq = (s,p) => { const q=sha256(s);return q.bytes===p.bytes&&q.sha256===p.sha256; };
  const pin = x => ({bytes:x.bytes,sha256:x.sha256});
  const version = m => [m[0],m[1],m[6],m[7],m[8]].join(":");
  const js = n => JSON.parse(a.originals[n]);
  const lines = n => { const s=a.originals[n];ck("log_newline:"+n,s.endsWith("\n"));return s.trimEnd().split("\n").map(JSON.parse); };
  const root="/home/qian/.cache/ndu-hia-k256-native-readout-282018-v1";
  const run=root+"/run_v1", source=root+"/source_v1";
  const job="1a2b903e092-49c7-d7b";
  const st=a.status,rd=a.read,mf=js("OUTPUT_MANIFEST.json");
  ck("H_identity",st.job_id===job&&rd.job_id===job&&st.audit_recorded===true&&rd.audit_recorded===true);
  ck("H_success",st.state==="succeeded"&&st.exit_code===0&&st.output_complete&&st.output_durable&&st.terminal_publication_confirmed);
  ck("H_no_retry_timeout_cancel",!st.automatic_retry&&!st.timed_out&&!st.cancelled);
  ck("H_logs",eq(st.log_bytes,{stderr:{seen:0,stored:0},stdout:{seen:312,stored:312}})&&eq(st.log_synced,{stderr:true,stdout:true})&&eq(st.log_truncated,{stderr:false,stdout:false})&&eq(st.log_errors,{stderr:null,stdout:null}));
  for(const stream of ["stdout","stderr"]){
    const x=rd[stream], bytes=Array.from(x.bytes_hex.matchAll(/../g),m=>parseInt(m[0],16));
    const txt=String.fromCharCode(...bytes);
    ck("H_stream:"+stream,x.offset===0&&x.eof===true&&x.size===bytes.length&&x.next_offset===bytes.length&&txt===x.text&&sha256(x.text).bytes===bytes.length);
  }
  const hs=JSON.parse(rd.stdout.text),result=js("RESULT.json");
  ck("H_summary",hs.passed===true&&hs.output_members_including_manifest===37&&hs.output_root===run&&hs.first_error===null&&eq(hs.counts,result.counts));
  ck("manifest_schema",mf.schema==="hepta.hia.k256-native-output-manifest.v1");
  ck("manifest_wholepin",hashEq(a.originals["OUTPUT_MANIFEST.json"],{bytes:12038,sha256:"fec4f0b8eb9a5da65ba77b6ead57c20aa52ca924ed8975db9859d6beb6f7f8c6"}));
  const batches=["valid",...Array.from({length:6},(_,i)=>"bounds_"+String(i).padStart(2,"0"))];
  const required=["ADMISSION.json","CALLS.json","COMPARISONS.json","INPUTS_AFTER.json","INPUTS_BEFORE.json","REFERENCE.json","RESULT.json","RUNTIME_FINAL.json",
    ...batches.flatMap(b=>["argv.json","receipt.json","stdout.jsonl","stderr.bin"].map(s=>"commands/"+b+"."+s))].sort();
  ck("manifest_exact36",eq(mf.members.map(x=>x.name).sort(),required)&&new Set(mf.members.map(x=>x.name)).size===36);
  ck("original_exact38",eq(Object.keys(a.originals).sort(),[...required,"OUTPUT_MANIFEST.json","../transport_v1/MATERIALIZATION.json"].sort()));
  const byName=Object.fromEntries(mf.members.map(x=>[x.name,x]));
  let total=0;
  for(const m of mf.members){
    ck("member_pin:"+m.name,hashEq(a.originals[m.name],m));
    ck("member_path:"+m.name,m.path===run+"/"+m.name&&!m.name.includes(".."));
    ck("member_metadata:"+m.name,m.metadata.length===9&&m.metadata.every(x=>typeof x==="string"&&/^\d+$/.test(x))&&m.metadata[2]==="33152"&&m.metadata[3]==="1000"&&m.metadata[4]==="1000"&&m.metadata[5]==="1"&&m.metadata[6]===String(m.bytes));
    const r=a.readIdentity.find(x=>x.name===m.name);
    ck("member_transport:"+m.name,!!r&&r.path===m.path&&r.bytes===m.bytes&&r.sha256===m.sha256&&r.version===version(m.metadata));
    total+=m.bytes;
  }
  ck("output_bytes",total===544732&&total===mf.bytes_excluding_manifest&&total+12038===556770);
  const mi=a.manifestFinal;
  ck("manifest_final_unchanged",mi.size===12038&&mi.sha256===sha256(a.originals["OUTPUT_MANIFEST.json"]).sha256&&mi.version===a.manifestFirst.version&&mi.mode===384&&mi.metadata.uid===1000&&mi.metadata.gid===1000&&mi.metadata.link_count===1);
  ck("manifest_first_read",a.manifestFirst.offset===0&&a.manifestFirst.next_offset===12038&&a.manifestFirst.eof===true&&a.manifestFirstText===a.originals["OUTPUT_MANIFEST.json"]&&a.manifestFirst.chunk_sha256===mi.sha256);
  for(let i=0;i<4;i++){
    const b=a.batches[i];ck("read_batch_complete:"+i,!b.truncated&&b.encoding==="utf-8"&&b.snapshot_scope==="independent_file"&&b.atomic_snapshot===false&&b.files.length<=16);
    for(const f of b.files) ck("read_complete:"+f.path,f.eof===true&&typeof f.text==="string"&&hashEq(f.text,{bytes:f.size,sha256:f.sha256}));
  }
  let binaryText="",off=0;
  for(let i=0;i<a.validChunks.length;i++){
    const c=a.validChunks[i],s=a.validChunkTexts[i],p=sha256(s);
    ck("binary_chunk:"+i,c.path===run+"/commands/valid.stdout.jsonl"&&c.offset===off&&c.next_offset===off+p.bytes&&c.size===130119&&c.version===version(byName["commands/valid.stdout.jsonl"].metadata)&&p.sha256===c.chunk_sha256&&c.eof===(i===1));
    binaryText+=s;off+=p.bytes;
  }
  ck("binary_full_read",off===130119&&binaryText===a.originals["commands/valid.stdout.jsonl"]);
  const mat=js("../transport_v1/MATERIALIZATION.json"),ins=js("INPUTS_BEFORE.json"),after=js("INPUTS_AFTER.json");
  ck("materialization_pin",hashEq(a.originals["../transport_v1/MATERIALIZATION.json"],{bytes:6094,sha256:"a2c88bfd1ef38b35a8db066c9f69b91f6cf63700f0525e03ca10a02172a59f8e"}));
  ck("materialization_scope",mat.passed===true&&mat.new_root===root&&mat.source_compile_only===6&&mat.launcher_materializer_compile_calls===1&&mat.source_imports_during_materialization===0&&mat.target_loads_during_materialization===0&&mat.actual_native_result===null);
  ck("materialization_payload",hashEq(a.request.stdin,{bytes:642029,sha256:mat.payload_sha256})&&mat.payload_sha256==="ae780809e78c81f2aaed8de473beec9ba5a434f4e0fba57825d498e8e6d61e7e");
  ck("request_identity_budget",a.request.host==="x230"&&a.request.idempotency_key==="ndu-hia-k256-native-readout-282018-v1"&&a.request.timeout_seconds===120&&a.request.memory_max_bytes===536870912&&a.request.cpu_quota_percent===100&&a.request.nice===10);
  const payload=JSON.parse(a.request.stdin),freeze=JSON.parse(payload.source_freeze_utf8),fp=sha256(payload.source_freeze_utf8);
  ck("source_freeze",fp.bytes===1003&&fp.sha256==="d75ffca2f094f70bbbf641854d09bc0e20372af4f5ca710a462def6238db56f4"&&eq(fp,mat.source_freeze)&&payload.sources.length===6&&freeze.files.length===6);
  ck("inputs_before_after",a.originals["INPUTS_BEFORE.json"]===a.originals["INPUTS_AFTER.json"]&&eq(ins,after));
  ck("parent_exact11",eq(Object.keys(ins.parent).sort(),Object.keys(a.parentInputs).sort())&&Object.keys(ins.parent).length===11);
  for(const [name,p] of Object.entries(a.parentInputs)) ck("frozen_parent_fields:"+name,Object.entries(p).every(([k,v])=>eq(ins.parent[name][k],v))&&ins.parent[name].metadata.length===9);
  ck("source_exact7",eq(Object.keys(ins.source).sort(),[...freeze.files.map(x=>x.path),"SOURCE_FREEZE.json"].sort()));
  for(const s of payload.sources){
    const f=freeze.files.find(x=>x.path===s.path);
    ck("frozen_source:"+s.path,!!f&&hashEq(s.content,f)&&s.bytes===f.bytes&&s.sha256===f.sha256&&eq(pin(ins.source[s.path]),pin(f))&&ins.source[s.path].path===source+"/"+s.path&&eq(ins.source[s.path],mat.files["source_v1/"+s.path]));
  }
  ck("freeze_materialized",eq(pin(ins.source["SOURCE_FREEZE.json"]),fp)&&eq(ins.source["SOURCE_FREEZE.json"],mat.files["source_v1/SOURCE_FREEZE.json"]));
  ck("materialization_exact11",eq(Object.keys(mat.files).sort(),[...Object.keys(ins.source).map(x=>"source_v1/"+x),"inputs_v1/FIXED88_K256.json","inputs_v1/ORIGINAL_CORE.json","inputs_v1/ORIGINAL_OBJECT.o","inputs_v1/ORIGINAL_FINAL.elf"].sort()));
  for(const [name,f] of Object.entries(mat.files)) ck("materialized_metadata:"+name,f.path===root+"/"+name&&f.metadata.length===9&&f.metadata[2]==="33152"&&f.metadata[3]==="1000"&&f.metadata[4]==="1000"&&f.metadata[5]==="1"&&f.metadata[6]===String(f.bytes));
  ck("retained_subjects",eq(mat.retained_before,mat.retained_after)&&eq(Object.keys(mat.retained_before).sort(),["ORIGINAL_CORE.json","ORIGINAL_FINAL.elf","ORIGINAL_OBJECT.o"]));
  for(const n of Object.keys(mat.retained_before)) ck("retained_subject:"+n,eq(mat.retained_before[n],ins.parent[n])&&eq(pin(mat.files["inputs_v1/"+n]),pin(ins.parent[n])));
  const fixture=JSON.parse(payload.fixture_utf8),fixturePin=sha256(payload.fixture_utf8);
  ck("fixture_pin",fixturePin.bytes===552838&&fixturePin.sha256==="0a957ce9220a4b69a9a98fb6f4e37505fe4c25d1389a043753ea0d63737646ba"&&eq(fixturePin,pin(mat.files["inputs_v1/FIXED88_K256.json"]))&&fixture.rows.length===88);
  const admission=js("ADMISSION.json"),elfPin=pin(ins.parent["ORIGINAL_FINAL.elf"]),target=mat.files["inputs_v1/ORIGINAL_FINAL.elf"];
  ck("admission_ABI",admission.ISA==="x86_64"&&admission.ABI==="SysV AMD64 uint64_t(uint64_t,uint64_t)"&&eq(admission.ELF,{e_entry:0,export_bytes:67,export_vaddr:5319,kind:"ET_DYN"})&&admission.host_uname[4]==="x86_64");
  ck("admission_binding",admission.binding.entry_symbol==="k256_j"&&admission.binding.entry_offset===1191&&admission.binding.linked_text_vaddr===4128&&admission.binding.linked_text_file_offset===4128&&admission.binding.dynamic_binding==="NOW"&&admission.binding.final_image_sha256===elfPin.sha256&&admission.binding.object_sha256===ins.parent["ORIGINAL_OBJECT.o"].sha256);
  ck("admission_relocations",eq(admission.binding.relocations,[{addend:-4,displacement:-1205,linked_target:4112,offset:1185,symbol:"abort",type:4},{addend:-4,displacement:-1249,linked_target:4128,offset:1245,symbol:"__hia_native_fn_0",type:4}]));
  ck("execution_authority_distinct",admission.new_execution===true&&admission.proof_receipt_is_execution_authority===false);
  ck("no_other_science",["compiler_calls","emitter_calls","solver_calls"].every(k=>admission[k]===0)&&["F32_conversion_calls","compiler_calls","emitter_calls","fits","model_forwards","solver_calls"].every(k=>result[k]===0));
  const Q=1n<<24n,CAP=1n<<28n,CUT=8n*Q-8192n,DEN=1n<<17n,U64=(1n<<64n)-1n;
  const rneJ=(left,right)=>{const n=7n*(left-CUT)*(right-CUT),m=n<0n?-n:n,q=m/DEN,r=m%DEN,up=2n*r>DEN||(2n*r===DEN&&(q&1n)===1n);const v=q+(up?1n:0n);return n<0n?v:-v;};
  const plan=[];
  const push=(id,category,left,right,extra={})=>plan.push({id,category,left:left.toString(),right:right.toString(),...extra});
  fixture.rows.forEach((r,i)=>{const [l,rr]=r.expected.projections_q24[1];push("saved_"+String(i).padStart(2,"0"),"saved_python_projection",BigInt(l)+8n*Q,BigInt(rr)+8n*Q,{audit_key_id:r.audit_key_id});});
  const grid=[0n,CUT-1n,CUT,CUT+1n,CAP];
  grid.forEach((l,i)=>grid.forEach((r,j)=>push("edge_"+i+"_"+j,"domain_grid",l,r)));
  [65535n,65536n,65537n,196608n].forEach((b,j)=>{for(const sa of [-1n,1n])for(const sb of [-1n,1n])for(const swap of [false,true]){let l=sa,r=sb*b;if(swap)[l,r]=[r,l];push("tie_"+j+"_"+sa+"_"+sb+"_"+Number(swap),"signed_ties_and_neighbors",CUT+l,CUT+r);}});
  const invalid=[[CAP+1n,CUT],[CUT,CAP+1n],[U64,CUT],[CUT,U64],[CAP+1n,CAP+1n],[U64,U64]].map(([l,r],i)=>({id:"bounds_"+String(i).padStart(2,"0"),category:"native_bounds_abort",left:l.toString(),right:r.toString()}));
  const calls=js("CALLS.json"),ref=js("REFERENCE.json"),cmp=js("COMPARISONS.json");
  ck("case_plan_exact",eq(calls.valid,plan)&&eq(calls.invalid,invalid)&&plan.length===145);
  ck("reference_plan",eq(ref.finite_cases,{saved:88,grid:25,signed_rounding:32,bounds:6})&&eq(ref.fixture_pin,fixturePin)&&ref.valid.length===145);
  ck("comparison_count",cmp.all_match===true&&cmp.records.length===151);
  const log=lines("commands/valid.stdout.jsonl"),runtimes=[],ready=log[0],complete=log.at(-1);
  ck("valid_log_shape",log.length===292&&ready.event==="ready"&&ready.batch==="valid"&&complete.event==="complete"&&complete.batch==="valid"&&complete.returned===145);
  let maxAbs=0n;
  for(let i=0;i<plan.length;i++){
    const c=plan[i],l=BigInt(c.left),r=BigInt(c.right),expected=rneJ(l,r),u=(expected+ (1n<<64n))&U64;
    ck("legal_input:"+c.id,l>=0n&&l<=CAP&&r>=0n&&r<=CAP);
    const expectedRef={...c,left:Number(l),right:Number(r),expected:Number(expected)};
    ck("reference_BigInt:"+c.id,eq(ref.valid[i],expectedRef));
    ck("actual_call:"+c.id,eq(log[1+2*i],{event:"call_attempt",case_id:c.id,left_u64:c.left,right_u64:c.right}));
    ck("actual_return:"+c.id,eq(log[2+2*i],{event:"call_return",case_id:c.id,signed_i64:expected.toString(),word_u64:u.toString()}));
    ck("comparison:"+c.id,eq(cmp.records[i],{actual_i64:expected.toString(),case_id:c.id,expected_i64:expected.toString(),passed:true,word_u64:u.toString()}));
    if(i<88) ck("saved_Python_J:"+c.id,BigInt(fixture.rows[i].expected.interaction_q24)===expected);
    const abs=expected<0n?-expected:expected; if(abs>maxAbs)maxAbs=abs;
  }
  ck("exact_max_magnitude",maxAbs===962190118400n);
  const logs={valid:log};
  for(let i=0;i<6;i++){
    const c=invalid[i],l=lines("commands/"+c.id+".stdout.jsonl");logs[c.id]=l;
    ck("abort_log:"+c.id,l.length===2&&l[0].event==="ready"&&l[0].batch===c.id&&eq(l[1],{event:"call_attempt",case_id:c.id,left_u64:c.left,right_u64:c.right}));
    ck("abort_comparison:"+c.id,eq(cmp.records[145+i],{case_id:c.id,expected_signal:"SIGABRT",passed:true}));
  }
  const deadlines=new Set(),pids=new Set();
  let childReads=0;
  const mapLayout = r => r.mappings.map(m=>({...m,start:undefined,end:undefined,length:(BigInt("0x"+m.end)-BigInt("0x"+m.start)).toString()})).sort((x,y)=>JSON.stringify(norm(x)).localeCompare(JSON.stringify(norm(y))));
  for(const b of batches){
    const receipt=js("commands/"+b+".receipt.json"),argv=js("commands/"+b+".argv.json"),rr=logs[b][0];
    ck("receipt:"+b,receipt.batch===b&&receipt.returncode===(b==="valid"?0:-6)&&receipt.timed_out===false&&receipt.first_error===null&&receipt.cleanup_error===null&&receipt.wait_returned===true&&receipt.waitpid_ECHILD===true&&receipt.process_group_absent===true&&receipt.elapsed_seconds>0&&receipt.elapsed_seconds<=(b==="valid"?8:3));
    ck("stderr_empty:"+b,a.originals["commands/"+b+".stderr.bin"]==="");
    ck("argv:"+b,argv.executable===a.request.executable&&argv.cwd===root&&eq(argv.argv.slice(0,10),[a.request.executable,"-I","-S","-B","-u",source+"/native_run.py","--child",b,fp.sha256,byName["CALLS.json"].sha256])&&argv.argv.length===11&&Number.isFinite(Number(argv.argv[10])));
    deadlines.add(argv.argv[10]);pids.add(receipt.pid);
    ck("child_source:"+b,eq(rr.source,ins.source)&&eq(rr.elf,target));
    ck("child_host_safety:"+b,rr.dumpable===0&&rr.host_control_prctl_calls===2&&eq(rr.rlimit_core,[0,0])&&eq(rr.rlimit_stack,[8388608,-1]));
    ck("child_entry:"+b,rr.entry.symbol==="k256_j"&&rr.entry.signature==="uint64_t(uint64_t,uint64_t)"&&rr.entry.virtual_address===5319&&/^0x[0-9a-f]+$/.test(rr.entry.address_hex));
    const rt=rr.runtime,files=rt.files,tm=rt.mappings.filter(m=>m.path===target.path);
    runtimes.push(rt);
    ck("runtime_shape:"+b,Object.keys(files).length===95&&Object.keys(rt.origins).length===78&&rt.mappings.length===66&&rt.observed_file_bytes===28289455);
    ck("runtime_files_same:"+b,eq(files,ready.runtime.files)&&eq(rt.origins,ready.runtime.origins)&&eq(mapLayout(rt),mapLayout(ready.runtime)));
    ck("runtime_subject:"+b,eq(files[target.path],target)&&eq(files[ins.parent.python.path],ins.parent.python));
    ck("runtime_no_z3:"+b,!Object.keys(files).some(p=>/\/z3\/|libz3/.test(p))&&!Object.keys(rt.origins).some(n=>n==="z3"||n.startsWith("z3.")));
    ck("target_RX:"+b,tm.length===3&&tm.every(m=>m.inode===target.metadata[1]&&m.device==="08:05"&&!m.permissions.includes("w"))&&tm.filter(m=>m.permissions==="r-xp").length===1);
    const rx=tm.find(m=>m.permissions==="r-xp");
    ck("native_address_binding:"+b,!!rx&&BigInt(rr.entry.address_hex)===BigInt("0x"+rx.start)+5319n-BigInt("0x"+rx.offset));
    const used=b==="valid"?complete.managed_read_bytes:rr.managed_read_bytes;
    ck("child_read_bound:"+b,used>0&&used<=134217728);
    childReads+=used;
  }
  ck("seven_children",pids.size===7&&deadlines.size===1);
  ck("valid_runtime_before_after",eq(ready.runtime.files,complete.runtime.files)&&eq(ready.runtime.origins,complete.runtime.origins)&&eq(mapLayout(ready.runtime),mapLayout(complete.runtime)));
  const final=js("RUNTIME_FINAL.json");
  ck("final_runtime",final.child_count===7&&final.scope==="actual_loader_and_ctypes_runtime"&&eq(final.files_after,ready.runtime.files)&&final.child_explicit_read_bytes===childReads&&childReads===227192046);
  for(const [p,f] of Object.entries(final.files_after)) ck("runtime_file_identity:"+p,p===f.path&&f.metadata.length===9&&f.metadata.every(x=>typeof x==="string"&&/^\d+$/.test(x))&&f.metadata[6]===String(f.bytes)&&/^[0-9a-f]{64}$/.test(f.sha256));
  ck("result_pass",result.passed===true&&result.first_error===null&&eq(result.late_errors,[])&&result.target_ELF_executed===true&&eq(result.elf_pin,elfPin)&&result.source_freeze_sha256===fp.sha256);
  ck("counts_exact",eq(result.counts,{bounds_aborts:6,native_attempts:151,native_returns:145})&&eq(result.completed_batches,batches)&&eq(result.command_state,{last_batch:"bounds_05",launch_attempts:7,launched:7}));
  ck("managed_budget",result.managed_parent_reads_before_final_outputs===46457618&&childReads+result.managed_parent_reads_before_final_outputs===273649664&&273649664<=a.budget.managed_aggregate_read_bound_bytes&&result.elapsed_before_final_outputs<60&&total+12038<a.budget.old_total_output_cap_bytes&&mf.members.every(m=>m.bytes<=1048576));
  ck("scope_non_F32",result.scope==="finite actual execution of the original K256 shared ELF; not a whole actor or Cell run");
  ck("E64_lookup_original",hashEq(a.e64,{bytes:3102,sha256:"d4875dee094436c35c924bb19d51cd6ddaacbcc80353d35725451300bdf1c63f"}));
  return {schema:"hepta.hia.k256-native-independent-actual-review.v1",passed:checks.every(x=>x.passed),checks,checks_count:checks.length,failed_checks:checks.filter(x=>!x.passed),observed:{run_output_files:37,run_output_bytes:556770,materialization_bytes:6094,normal_returns:145,bounds_aborts:6,native_attempts:151,child_processes:7,runtime_files:95,module_origins:78,file_mappings:66,explicit_managed_read_bytes:273649664,maximum_observed_abs_J:maxAbs.toString(),elapsed_before_final_outputs:result.elapsed_before_final_outputs},scope:{target_ELF_actually_executed:true,new_solver_queries:0,new_model_forwards:0,new_fit:0,F32_conversion_calls:0,whole_actor_executed:false,Cell_executed:false,all_possible_inputs_tested:false,private_E64_archive_acquired:false},notes:["This checker reads retained artifacts only and performs exact BigInt reference arithmetic; it never loads the ELF.","Runtime equality joins the complete original child/final file-hash records. It is not a second host sweep.","Remote read_multiple_files reports independent_file, atomic_snapshot=false. Full per-file pins and the final manifest identity are retained.","The earlier 181-obligation proof and this finite native execution remain distinct evidence."]};
}
