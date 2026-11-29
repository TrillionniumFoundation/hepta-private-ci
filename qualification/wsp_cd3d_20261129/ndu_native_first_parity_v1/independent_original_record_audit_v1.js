function auditExistingNduRecords(files, manifest, fixtureText, archiveBytes, utf8, sha, shaBytes) {
  "use strict";
  const failures = [], checks = [];
  const require = (condition, what) => { if (!condition) failures.push(what); };
  const equal = (a,b) => {
    if (typeof a !== typeof b || Array.isArray(a) !== Array.isArray(b)) return false;
    if (a === null || b === null || typeof a !== "object") return a === b;
    const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();
    return ka.length===kb.length&&ka.every((k,i)=>k===kb[i]&&equal(a[k],b[k]));
  };
  const base="ndu-native-recovery-v1/", batch=base+"batch/";
  const pin = (path) => ({bytes:utf8(files[path]).length,sha256:sha(files[path])});
  const json = path => JSON.parse(files[path]);
  const frozen=JSON.parse(fixtureText), result=json(batch+"RESULT.json"), outer=json(base+"OUTER_PROCESS.json"),
    claim=json(batch+"CONTROL_CLAIM.json"), outerClaim=json(base+"OUTER_CLAIM.json"),
    reuse=json(base+"REUSE_PREPARATION.json");
  const key="ndu-conditional-rust-python-parity-v2-20261129-cd3d";
  require(manifest.files.length===355&&Object.keys(files).length===355,"exact355members");
  require(new Set(manifest.files.map(f=>f.path)).size===355,"unique-member-paths");
  require(equal(Object.keys(files).sort(),manifest.files.map(f=>f.path).sort()),"complete-member-set");
  for (const f of manifest.files) require(equal(pin(f.path),{bytes:f.bytes,sha256:f.sha256}),"member-sha:"+f.path);
  const total=manifest.files.reduce((s,f)=>s+f.bytes,0);
  require(total===422825&&manifest.uncompressed_bytes===total,"uncompressed-total");
  require(archiveBytes.length===244690&&shaBytes(archiveBytes)==="4a16277ebad2ad74cfc2e673a196fdeffbf341318e6eb07ff18c0556d87dee72","whole-original-archive-pin");
  // Independently check ZIP directory names, lengths and CRCs against all original member bytes.
  // This checks custody metadata; it does not claim an additional independent DEFLATE decoder.
  const u16=i=>archiveBytes[i]+256*archiveBytes[i+1];
  const u32=i=>(archiveBytes[i]+256*archiveBytes[i+1]+65536*archiveBytes[i+2]+16777216*archiveBytes[i+3])>>>0;
  const crc = bytes => {let c=0xffffffff;for(const b of bytes){c^=b;for(let k=0;k<8;k++)c=(c>>>1)^((c&1)?0xedb88320:0);}return(c^0xffffffff)>>>0;};
  let eocd=-1;for(let i=archiveBytes.length-22;i>=Math.max(0,archiveBytes.length-65557);i--)if(u32(i)===0x06054b50){eocd=i;break;}
  require(eocd>=0,"zip-eocd");
  const centralNames=[];
  if(eocd>=0){
    require(u16(eocd+4)===0&&u16(eocd+6)===0&&u16(eocd+8)===355&&u16(eocd+10)===355,"zip-single-disk355");
    require(eocd+22+u16(eocd+20)===archiveBytes.length,"zip-eof");
    let p=u32(eocd+16);const end=p+u32(eocd+12);
    for(let n=0;n<355;n++){
      require(u32(p)===0x02014b50,"zip-central-header:"+n);
      const nl=u16(p+28),el=u16(p+30),cl=u16(p+32);
      const name=String.fromCharCode(...archiveBytes.slice(p+46,p+46+nl));centralNames.push(name);
      require(Object.hasOwn(files,name),"zip-declared-member:"+name);
      if(Object.hasOwn(files,name)){const bytes=utf8(files[name]);require(bytes.length===u32(p+24),"zip-size:"+name);require(crc(bytes)===u32(p+16),"zip-crc:"+name);}
      require((u16(p+8)&1)===0&&[0,8].includes(u16(p+10)),"zip-unencrypted-known-compression:"+name);
      p+=46+nl+el+cl;
    }
    require(p===end&&end===eocd,"zip-directory-bounds");
    require(equal(centralNames.slice().sort(),Object.keys(files).sort()),"zip-directory-exact-set");
  }
  require(sha(fixtureText)==="00ab2bacba512aa9ee286408afd6d81a20cd3cc479944734267741c7234e84a9"&&utf8(fixtureText).length===30598,"frozen-fixture-source-pin");
  require(files[batch+"FIXTURES.json"]===fixtureText,"actual-frozen-fixture-bytes");
  require(frozen.cases.length===32&&frozen.raw_input_total_bytes===71363,"fixture-count-and-bytes");
  require(equal(claim.fixture_manifest,pin(batch+"FIXTURES.json")),"claim-fixture-pin");
  require(claim.harness.sha256==="816d873ff30badcf5a2b5401e78bdb628ea0c539e907fc5eb76f9bc66a1a75f3"&&claim.harness.bytes===24334,"harness-v2-pin");
  require(claim.oracle.sha256==="a5004b35fd2ca35935828a9d010dabf49d1bfefa9b73efe0524c2f604be307f5"&&claim.oracle.bytes===13083,"oracle-original-pin");
  require(claim.rust.sha256==="5b99d933a7269975fdfd242b985b44bc3e554aafdecce6f804bc392d3bc77348"&&claim.rust.bytes===632056,"old-native-elf-pin");
  require(claim.python.sha256==="e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"&&claim.python.bytes===8020928,"actual-python-pin");
  require(claim.maximum_attempts===64&&claim.batch_wall_seconds===120,"batch-reservation");
  const statuses={},rows=[],pids=[],attempts=[];let cpu=0,maxWall=0,maxCumulativeRss=0,inputBytes=0,byteIdenticalPairs=0,reasonDifferences=0,opsPerLanguage=0;
  const scanNumbers=(x,path)=>{if(typeof x==="number")require(Number.isSafeInteger(x),path+":safe-integer");else if(x&&typeof x==="object")for(const [k,v] of Object.entries(x))scanNumbers(v,path+"."+k);};
  frozen.cases.forEach((c,i)=>{
    const dir=batch+c.id+"/";
    const expectedInput=c.input.encoding==="utf8"?c.input.text:c.input.character.repeat(c.input.count);
    require(files[dir+"INPUT.bin"]===expectedInput,c.id+":literal-input");
    require(equal(pin(dir+"INPUT.bin"),{bytes:c.input_bytes,sha256:c.input_sha256}),c.id+":fixed-input-pin");
    inputBytes+=c.input_bytes;
    const out={};
    for(const [j,lang] of ["python","rust"].entries()){
      const intent=json(dir+lang+".INTENT.json"),p=json(dir+lang+".PROCESS.json");
      const stdout=files[dir+lang+".stdout.bin"],stderr=files[dir+lang+".stderr.bin"];
      out[lang]=JSON.parse(stdout);scanNumbers(out[lang],c.id+"."+lang);
      const ordinal=2*i+j+1;attempts.push(p.attempt_number);pids.push(p.pid);
      require(p.attempt_number===ordinal&&intent.attempt_number===ordinal,c.id+":"+lang+":attempt-order");
      require(p.case_id===c.id&&intent.case_id===c.id&&p.language===lang&&intent.language===lang,c.id+":"+lang+":identity");
      require(p.run_key===key&&intent.run_key===key,c.id+":"+lang+":run-key");
      require(p.launched===true&&p.reaped===true&&p.returncode===0&&p.timeout===false&&p.process_passed===true,c.id+":"+lang+":terminal");
      require(p.launch_or_supervision_error===null&&p.reap_error===null,c.id+":"+lang+":no-supervision-error");
      require(equal(p.intent,pin(dir+lang+".INTENT.json")),c.id+":"+lang+":intent-pin");
      require(equal(intent.stdin,pin(dir+"INPUT.bin")),c.id+":"+lang+":stdin-pin");
      for(const channel of ["stdout","stderr"]){
        const f=lang+"."+channel+".bin",actual=pin(dir+f);
        require(p[channel].filename===f&&p[channel].bytes===actual.bytes&&p[channel].sha256===actual.sha256,c.id+":"+lang+":"+channel+"-pin");
      }
      require(stderr==="",c.id+":"+lang+":empty-stderr");
      require(stdout.endsWith("\n")&&stdout.trim().split("\n").length===1,c.id+":"+lang+":single-json-line");
      require(intent.nonrefundable_attempt_charged===true&&intent.executable_set_id_or_file_capability===false,c.id+":"+lang+":admission");
      require(equal(intent.limits,{address_space_bytes:134217728,cpu_seconds:5,each_output_bytes:1048577,wall_seconds:5}),c.id+":"+lang+":limits");
      const executable=lang==="python"?claim.python:claim.rust;
      require(equal(intent.executable,executable),c.id+":"+lang+":executable-pin");
      const argv=lang==="python"?[claim.python.path,"-I","-B",claim.harness.path,"oracle-child","--oracle-source",claim.oracle.path]:[claim.rust.path];
      require(equal(intent.argv,argv),c.id+":"+lang+":argv");
      const childCpu=p.direct_children_cpu_user_delta_seconds+p.direct_children_cpu_system_delta_seconds;
      require(Number.isFinite(p.wall_seconds)&&p.wall_seconds>=0&&p.wall_seconds<=5,c.id+":"+lang+":wall");
      require(Number.isFinite(childCpu)&&childCpu>=0&&childCpu<=5,c.id+":"+lang+":cpu");
      require(Number.isSafeInteger(p.children_maxrss_so_far_kib)&&p.children_maxrss_so_far_kib<=131072,c.id+":"+lang+":cumulative-rss-bound");
      cpu+=childCpu;maxWall=Math.max(maxWall,p.wall_seconds);maxCumulativeRss=Math.max(maxCumulativeRss,p.children_maxrss_so_far_kib);
      for(const name of ["model_forward_count","training_steps","checkpoint_mutation_count"])require(p[name]===0&&intent[name]===0&&out[lang][name]===0,c.id+":"+lang+":"+name);
      require(out[lang].status===c.expected_status&&out[lang].schema==="hepta.ndu.conditional_compile_result.v1",c.id+":"+lang+":expected-status");
      require(out[lang].checkpoint_edit_authorized===false&&out[lang].stochastic_fbsde_global_qualified===false,c.id+":"+lang+":authority-false");
      for(const [k,v] of Object.entries(c.assert_fields))require(Object.hasOwn(out[lang],k)&&equal(out[lang][k],v),c.id+":"+lang+":anchor-"+k);
      for(const k of c.absent_fields)require(!Object.hasOwn(out[lang],k),c.id+":"+lang+":absent-"+k);
      if(c.expected_status==="DENY")require(c.allowed_reason_codes[lang].includes(out[lang].reason),c.id+":"+lang+":predeclared-reason-class");
      else{
        require(out[lang].input_bytes===c.input_bytes&&out[lang].input_sha256===c.input_sha256,c.id+":"+lang+":output-input-pin");
        require(out[lang].source_commit==="b3fdc981568ab9ce122d2fb569372651e0b4b314",c.id+":"+lang+":canonical-source");
        for(const k of ["shared_parameter_head_solved","source_law_and_observer_verified","external_efficacy_claimed"])require(out[lang][k]===false,c.id+":"+lang+":"+k);
        require(out[lang].actual_checkpoint_tensor_binding==="UNAVAILABLE",c.id+":"+lang+":no-checkpoint");
      }
    }
    const p=out.python,r=out.rust,originalReasons={python:p.reason??null,rust:r.reason??null};
    const cp={...p},cr={...r};
    if(c.expected_status==="DENY"){delete cp.reason;delete cr.reason;if(p.reason!==r.reason)reasonDifferences++;}
    require(equal(cp,cr),c.id+":all-fields-type-sensitive-parity");
    if(files[dir+"python.stdout.bin"]===files[dir+"rust.stdout.bin"])byteIdenticalPairs++;
    if(Number.isSafeInteger(p.exact_arithmetic_operations))opsPerLanguage+=p.exact_arithmetic_operations;
    statuses[c.expected_status]=(statuses[c.expected_status]||0)+1;
    const comparison=json(dir+"COMPARISON.json");
    require(comparison.id===c.id&&comparison.passed===true&&equal(comparison.all_field_difference,{count:0,first_paths:[]}),c.id+":comparison-receipt");
    require(equal(comparison.original_reason_strings,originalReasons),c.id+":preserved-reasons");
    require(comparison.deny_reason_text_compared_by_predeclared_class===(c.expected_status==="DENY"),c.id+":reason-policy");
    require(comparison.expected_reason_class===(c.expected_reason_class??null),c.id+":reason-class-name");
    for(const lang of ["python","rust"])require(equal(comparison.process_receipts[lang],pin(dir+lang+".PROCESS.json")),c.id+":"+lang+":comparison-process-pin");
    const agg=result.cases[i],aggWithoutPin={...agg};delete aggWithoutPin.comparison_file;
    require(equal(agg.comparison_file,pin(dir+"COMPARISON.json"))&&equal(aggWithoutPin,comparison),c.id+":aggregate-exact-receipt");
    rows.push({id:c.id,status:p.status,input_bytes:c.input_bytes,input_sha256:c.input_sha256,python_stdout:pin(dir+"python.stdout.bin"),rust_stdout:pin(dir+"rust.stdout.bin"),all_fields_equal_except_predeclared_reason:true,exact_arithmetic_operations:p.exact_arithmetic_operations??null,reason_class:c.expected_reason_class??null,original_reason_strings:originalReasons,anchors_checked:Object.keys(c.assert_fields),absence_checked:c.absent_fields});
  });
  require(inputBytes===71363&&new Set(pids).size===64&&equal(attempts,Array.from({length:64},(_,i)=>i+1)),"exact64-unique-launches-ordered");
  require(result.completed_cases===32&&result.planned_cases===32&&result.process_attempts_charged===64&&result.unused_process_attempts_not_retried===0&&result.passed===true,"result-counts");
  require(result.run_key===key&&claim.run_key===key&&outer.run_key===key&&outerClaim.run_key===key,"all-run-keys");
  require(result.wall_seconds_including_preflight_and_evidence<=120,"batch-wall");
  require(outer.passed===true&&outer.reaped===true&&outer.returncode===0&&outer.timeout===false&&outer.individual_process_receipts_verified===64,"outer-terminal");
  require(outer.exception===null&&outer.cleanup_error===null&&outer.validation_error===null,"outer-no-errors");
  require(outer.outer_wall_seconds<=130&&outer.outer_wall_seconds>=result.wall_seconds_including_preflight_and_evidence,"outer-wall");
  require(equal(outer.batch_result,pin(batch+"RESULT.json"))&&equal(outer.outer_claim,pin(base+"OUTER_CLAIM.json")),"outer-result-claim-pins");
  require(equal(outer.original_reuse_preparation,pin(base+"REUSE_PREPARATION.json")),"outer-reuse-pin");
  require(equal(outer.stdout,pin(base+"OUTER.stdout"))&&equal(outer.stderr,pin(base+"OUTER.stderr")),"outer-stream-pins");
  require(outerClaim.native.sha256===claim.rust.sha256&&outerClaim.native.bytes===claim.rust.bytes&&outerClaim.native.path===claim.rust.path,"outer-inner-elf-bind");
  require(outerClaim.source.head==="cdd5f18c9f9e9f5d0d4f54aa7380bf0e2cd4f1c7"&&outerClaim.source.tree==="0c451fde255b8b0240388724e1331abd776a9ce8","original-head-tree");
  require(outer.recovery_wrapper_binding.source_head_from_frozen_workflow==="a73b2b606efd1ed02fe6ad52e256ab92b78887ef"&&outer.recovery_wrapper_binding.wrapper.sha256==="ff8fc092509b945fa174bd43db0ccd44decf3ad11715ce718ac78644ab8b5b46","separate-recovery-source");
  require(equal(reuse.compiled_source,outerClaim.source)&&equal(reuse.wrapper_binding,outer.recovery_wrapper_binding),"reuse-source-binding");
  require(equal(outerClaim.build_manifest,pin(base+"build/BUILD_MANIFEST.json"))&&equal(reuse.original_build_manifest,pin(base+"build/BUILD_MANIFEST.json")),"old-manifest-pin");
  require(reuse.original_native_descriptor.sha256===claim.rust.sha256&&reuse.relocated_native.sha256===claim.rust.sha256&&reuse.native_build_invocations===0&&outer.new_compilation_claimed===false,"no-recompile-old-elf");
  let metadataCpu=0,metadataWall=0;
  for(let n=1;n<=3;n++){
    const prefix=base+"source-identity/"+String(n).padStart(2,"0");
    const p=json(prefix+".PROCESS.json");
    require(p.passed===true&&p.returncode===0&&p.reaped===true&&p.timeout===false&&p.exception===null&&p.cleanup_error===null,"identity-terminal:"+n);
    require(equal(p.stdout,pin(prefix+".stdout"))&&equal(p.stderr,pin(prefix+".stderr")),"identity-streams:"+n);
    require(equal(outerClaim.source_identity_process_receipts[n-1],{bytes:pin(prefix+".PROCESS.json").bytes,ordinal:n,sha256:pin(prefix+".PROCESS.json").sha256}),"identity-process-pin:"+n);
    require(p.wall_seconds<=10&&p.address_space_bytes===268435456,"identity-budget:"+n);
    metadataCpu+=p.user_cpu_delta_seconds+p.system_cpu_delta_seconds;metadataWall+=p.wall_seconds;
  }
  require(files[base+"source-identity/01.stdout"]===outerClaim.source.head+"\n"&&files[base+"source-identity/02.stdout"]===""&&files[base+"source-identity/03.stdout"]===outerClaim.source.tree+"\n","actual-clean-head-tree");
  require(equal(json(base+"source-identity/02.PROCESS.json").actual_argv,["/usr/bin/git","-c","core.preloadIndex=false","status","--porcelain","--untracked-files=all"]),"minimal-status-repair-only");
  checks.push("355 complete member hashes and byte sizes", "whole original ZIP SHA plus 355-entry central directory/CRC", "32 exact frozen raw inputs including 65537-byte rejection", "64 unique ordered charged child intents, process/stream/executable pins and terminal states", "all valid JSON fields and types including exact operation counts", "14 predefined mathematical anchor sets and field absence", "18 predefined rejection classes with both raw reason strings preserved", "old ELF and compile source separated from recovery wrapper", "source identity preflight and aggregate receipts linked to actual files");
  return {schema:"hepta.ndu.independent-original-receipt-audit.v1",status:failures.length?"FAIL":"PASS_EXISTING_FINITE_NATIVE_PARITY_RECORDS",passed:failures.length===0,failures,checks,file_count:355,uncompressed_bytes:total,archive_bytes:archiveBytes.length,fixture_cases:32,valid_math_cases:14,rejection_cases:18,child_processes:64,byte_identical_stdout_pairs:byteIdenticalPairs,predeclared_reason_only_differences:reasonDifferences,status_counts:statuses,exact_arithmetic_operations_per_language:opsPerLanguage,rows,process_cost:{sum_64_child_cpu_seconds:cpu,max_single_child_wall_seconds:maxWall,cumulative_child_maxrss_kib:maxCumulativeRss,batch_wall_seconds:result.wall_seconds_including_preflight_and_evidence,complete_outer_wall_seconds:outer.outer_wall_seconds,outer_waited_descendant_cpu_seconds:outer.direct_waited_child_user_seconds+outer.direct_waited_child_system_seconds,outer_cumulative_waited_maxrss_kib:outer.children_maxrss_kib,source_identity_cpu_seconds:metadataCpu,source_identity_wall_seconds:metadataWall,accounting:"Nested inclusive totals must not be added together. The child RSS fields are cumulative maxima, not additive/per-child resident memory."},audit_execution:{new_native_or_oracle_calls:0,new_mathematical_solver_calls:0,model_forwards:0,training_steps:0,checkpoint_mutations:0,operations:"Read, hash and compare already-produced bytes and JSON only; mathematical expectations are the original frozen fixture anchors."},boundaries:{source_law_and_observer_verified:false,shared_parameter_head_solved:false,checkpoint_tensor_binding:"UNAVAILABLE",checkpoint_edit_authorized:false,stochastic_fbsde_global_qualified:false,external_model_efficacy_verified:false,dedicated_native_ndu_mcp_route_qualified:false,full_repository_ci:"SEPARATE_GATE"}};
}