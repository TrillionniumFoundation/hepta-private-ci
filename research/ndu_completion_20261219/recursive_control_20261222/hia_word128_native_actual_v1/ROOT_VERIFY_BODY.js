function verifyWord128ActualRoot(actual, frozen, h) {
  const results=[], failures=[];
  const check=(name,pass)=>{results.push({name,pass:!!pass});if(!pass)failures.push(name);};
  const stable=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?
    "["+x.map(stable).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
  const equal=(a,b)=>stable(a)===stable(b);
  const bytes=f=>f.encoding==="base64"?h.unb64(f.content):h.utf8(f.content);
  const sameBytes=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
  const files=new Map(actual.files.map(f=>[f.name,f]));
  const sources=new Map(frozen.members.map(f=>[f.name,f]));
  const json=n=>h.losslessJSON(files.get(n).content);
  const src=n=>h.losslessJSON(sources.get(n).content);
  const raw=n=>h.unwrap(json(n));
  const root="/home/qian-qi/.cache/ndu-hia-word128-native-282018-v1";
  check("actual-members-unique",files.size===127&&actual.files.length===127);
  check("source-members-unique",sources.size===33&&frozen.members.length===33);
  for(const [prefix,list] of [["actual",actual.files],["source",frozen.members]]) {
    for(const f of list) {
      const data=bytes(f);
      check(prefix+"-encoding:"+f.name,f.encoding==="utf-8"||f.encoding==="base64");
      check(prefix+"-bytes:"+f.name,data.length===f.bytes);
      check(prefix+"-sha256:"+f.name,h.sha256(data)===f.sha256);
    }
  }
  check("original-root-acceptance-not-rewritten",actual.Root_final_acceptance===null);
  check("source-bundle-pin",actual.source_bundle.bytes===2585941&&
    actual.source_bundle.sha256==="6e43247c9b2e1ce6d277a73a0b8dad4c73fa867824db6f5006026cec057dbdc2"&&
    actual.source_bundle.git_blob==="474284513b683ab09b870b0e2c6cb9a29ca2cae3");
  const manifest=json("MANIFEST.json");
  check("manifest-126",manifest.files.length===126);
  for(const item of manifest.files) {
    const f=files.get(item.name);
    check("manifest:"+item.name,!!f&&f.bytes===item.bytes&&f.sha256===item.sha256);
  }
  const ids={
    materialize:["1a2bac43501-49c7-3745","7c29debf4456fa8e544090ba0b2a8039e6d536ac0915705372b5bffa44dad9eb"],
    emit:["1a2bac7fec4-49c7-37b6","d521a1e7b300641a145eba5e1cc33812714d32de66dfece69ddb93a205077295"],
    native:["1a2baccde36-49c7-3850","deeb26df3889a3a0ebf11a060ab8fa5ce10a1f64f50c68f5c97d6f03415d5946"]
  };
  const policy=src("POLICY.json");
  for(const stage of Object.keys(ids)) {
    const start=raw("H/"+stage+"/H_START.original.json");
    const status=raw("H/"+stage+"/H_STATUS.original.json");
    const request=json("requests/"+stage.toUpperCase()+"_REQUEST.json");
    check("H-identity:"+stage,start.job.id===ids[stage][0]&&status.job_id===ids[stage][0]&&
      start.job.request_digest===ids[stage][1]&&start.job.host==="rog");
    check("H-start:"+stage,start.reused===false&&start.launch.ok===true&&start.job.launch_error===null);
    check("H-terminal:"+stage,status.exit_code===0&&status.state==="succeeded"&&
      status.output_complete&&status.output_durable&&status.terminal_publication_confirmed&&
      !status.cancelled&&!status.timed_out&&!status.automatic_retry);
    check("H-argv:"+stage,equal(start.job.args,request.args)&&start.job.executable===request.executable&&
      start.job.cwd===request.cwd&&start.job.idempotency_key===request.idempotency_key);
    check("H-request-domain:"+stage,request.host==="rog"&&request.cwd===(stage==="materialize"?"/home/qian-qi/.cache":root)&&
      request.executable==="/usr/bin/python3.14"&&Object.keys(request.env).length===0&&
      request.cpu_quota_percent===100&&request.nice===10&&
      request.timeout_seconds===({materialize:60,emit:180,native:60})[stage]);
    const reads=actual.files.filter(f=>f.name.startsWith("H/"+stage+"/H_READ_")).sort((a,b)=>a.name.localeCompare(b.name));
    for(const stream of ["stdout","stderr"]) {
      let offset=0;const chunks=[];
      for(const f of reads) {
        const r=h.unwrap(h.losslessJSON(f.content)),v=r[stream],part=h.unhex(v.bytes_hex);
        check("H-read-offset:"+f.name+":"+stream,r.job_id===ids[stage][0]&&v.offset===offset&&
          v.next_offset===offset+part.length);
        offset+=part.length;chunks.push(part);
      }
      const full=bytes(files.get("H/"+stage+"/"+stream+".bin"));
      const joined=new Uint8Array(offset);let cursor=0;
      for(const part of chunks){joined.set(part,cursor);cursor+=part.length;}
      const last=h.unwrap(h.losslessJSON(reads.at(-1).content))[stream];
      check("H-full-stream:"+stage+":"+stream,sameBytes(joined,full)&&last.eof===true&&
        last.size===full.length&&status.log_bytes[stream].seen===full.length&&
        status.log_bytes[stream].stored===full.length&&status.log_synced[stream]===true&&
        status.log_truncated[stream]===false&&status.log_errors[stream]===null);
    }
  }
  check("materialize-request-frozen",files.get("requests/MATERIALIZE_REQUEST.json").content===sources.get("MATERIALIZE_REQUEST.json").content);
  for(const [next,previous] of [["emit","materialize"],["native","emit"]]) {
    const name=next+"/PRECEDING_H_ACCEPTANCE.json",accept=json(name),request=json("requests/"+next.toUpperCase()+"_REQUEST.json");
    const originalStart=raw("H/"+previous+"/H_START.original.json");
    const exceptFingerprint=x=>{const y={...x,job:{...x.job}};delete y.job.request_fingerprint;return y;};
    check("preceding-fingerprint-exact:"+next,accept.start.job.request_fingerprint===originalStart.job.request_fingerprint);
    check("preceding-stdin:"+next,equal(h.losslessJSON(request.stdin),accept)&&accept.phase===previous&&
      accept.stage_accepted===true&&accept.request_digest===ids[previous][1]&&
      equal(exceptFingerprint(accept.start),exceptFingerprint(originalStart))&&
      equal(accept.status,raw("H/"+previous+"/H_STATUS.original.json")));
  }
  const freeze=src("EXECUTION_FREEZE.json"),materialized=json("materialize/MATERIALIZATION_RECEIPT.json");
  check("materialization-complete",materialized.complete&&materialized.first_error===null&&
    materialized.source_count===90&&materialized.compiled_new_python===6&&
    materialized.HIA_imports===0&&materialized.target_calls===0&&materialized.emissions===0);
  check("materialization-parent-unchanged",equal(materialized.parent_before,materialized.parent_after));
  check("materialization-runtime-unchanged",equal(materialized.runtime_before,materialized.runtime_after));
  check("materialization-stdout-equals-receipt",sameBytes(bytes(files.get("H/materialize/stdout.bin")),bytes(files.get("materialize/MATERIALIZATION_RECEIPT.json"))));
  const emit=json("emit/RESULT.json"),native=json("native/RESULT.json");
  const selectorCheck=(name,before,after)=>check(name,Object.keys(before).length===43&&
    Object.values(before).every(v=>v===null)&&equal(before,after));
  selectorCheck("materialization-selectors",materialized.selectors_before,materialized.selectors_after);
  for(const [stage,result] of [["emit",emit],["native",native]]) {
    check("stage-complete:"+stage,result.complete&&result.first_error===null&&result.phase===stage);
    check("stage-source-stable:"+stage,equal(result.source_before,result.source_after)&&result.source_before.length===90);
    for(const f of freeze.files) {
      const observed=result.source_before.find(o=>o.path===root+"/source_v1/"+f.path);
      check("frozen-source:"+stage+":"+f.path,!!observed&&observed.bytes===f.bytes&&observed.sha256===f.sha256);
    }
    check("runtime-observed-stable:"+stage,equal(result.runtime_observed_before,result.runtime_observed_after)&&result.runtime_observed_before.length===98);
    selectorCheck("stage-selectors:"+stage,result.selectors_before,result.selectors_after);
    check("not-other-science:"+stage,result.encoder_forwards===0&&result.teacher_calls===0&&
      result.fits===0&&result.flow_calls===0&&result.solver_queries===0&&
      result.whole_language_or_backend_refinement_proved===false&&result.old_181_proof_applies===false);
    const out=json(stage+"/OUTPUT_MANIFEST.json");
    check("output-count:"+stage,out.files.length===(stage==="emit"?19:11));
    for(const row of out.files) {
      const f=files.get(stage+"/"+row.name);
      check("output-pin:"+stage+":"+row.name,!!f&&f.bytes===row.bytes&&f.sha256===row.sha256&&row.complete===true);
    }
    const summary=h.losslessJSON(h.unutf8(bytes(files.get("H/"+stage+"/stdout.bin"))));
    check("stdout-result-pin:"+stage,summary.complete&&summary.phase===stage&&summary.result.bytes===files.get(stage+"/RESULT.json").bytes&&summary.result.sha256===files.get(stage+"/RESULT.json").sha256);
  }
  check("same-source-across-stages",equal(emit.source_after,native.source_before));
  const emission=json("emit/EMISSION.json"),build=json("emit/BUILD_RECEIPT.json"),comparison=json("native/COMPARISON.json");
  check("embedded-emission",equal(emit.emission,emission));
  check("embedded-native",equal(native.native,comparison));
  check("core-same-structure",equal(src("source_v1/limb/WORD128_CORE.json"),json("emit/CORE_CANONICAL.json")));
  check("build-core-pin",build.core_sha256===files.get("emit/CORE_CANONICAL.json").sha256&&build.input_sha256===build.core_sha256);
  check("actual-direct-backend",build.ok&&build.claims.direct_machine_code===true&&
    build.claims.external_linker_used===true&&build.claims.c_codegen_used===false&&
    build.claims.rust_codegen_used===false&&build.claims.llvm_codegen_used===false&&
    build.claims.fallback_used===false&&build.claims.backend_refinement_proved===false);
  check("actual-emit-compile",emission.complete&&emission.first_error===null&&
    emission.emit_api_attempts===1&&emission.emit_api_returns===1&&
    emission.compile_api_attempts===1&&emission.compile_api_returns===1&&emission.native_target_executions===0);
  check("build-ELF-pin",build.artifact_bytes===34208&&build.artifact_sha256===files.get("emit/WORD128.so").sha256&&build.artifact_sha256==="4ee079485cc5a153ab6d4290c46c4d485ba003b299ba40821f4773e66ac54e32");
  check("build-machine-text-pin",build.machine_text_bytes===files.get("emit/WORD128_MACHINE_TEXT.bin").bytes&&build.machine_text_sha256===files.get("emit/WORD128_MACHINE_TEXT.bin").sha256&&build.object_sha256===files.get("emit/WORD128_OBJECT.o").sha256);
  check("native-target-identity",equal(comparison.elf_before,comparison.elf_after)&&comparison.elf_before.sha256===build.artifact_sha256&&comparison.elf_before.bytes===34208);
  check("entry-inventory",equal(comparison.inventory.dynamic_exports,["ndu_word128_limb16_v1"])&&equal(comparison.inventory.unresolved_imports,["abort"])&&comparison.inventory.machine===62);
  check("two-linker-commands",emission.command_log.length===2&&emission.command_log.every(c=>c.returncode===0&&c.status==="completed"&&c.stdout_complete&&c.stderr_complete));
  for(let i=0;i<2;i++) {
    check("command-identity:"+i,equal(json("emit/COMMAND_"+i+".json"),emission.command_log[i]));
    for(const stream of ["stdout","stderr"])check("command-stream:"+i+":"+stream,
      sameBytes(h.unhex(emission.command_log[i][stream+"_hex"]),bytes(files.get("emit/COMMAND_"+i+"_"+stream+".bin"))));
  }
  const transport=new Map();
  for(const f of actual.files.filter(f=>f.name.startsWith("transport/"))) {
    const row=h.unwrap(h.losslessJSON(f.content)),stage=f.name.split("/")[1];
    if(typeof row.data_base64==="string") {
      const data=h.unb64(row.data_base64),key=stage+"/"+row.path.split("/").at(-1);
      check("transport-chunk-pin:"+f.name,data.length===row.next_offset-row.offset&&h.sha256(data)===row.chunk_sha256);
      if(!transport.has(key))transport.set(key,[]);
      transport.get(key).push({row,data});
    } else if(Array.isArray(row.files)) {
      check("transport-text-not-truncated:"+f.name,row.truncated===false);
      for(const rf of row.files) {
        const key=stage+"/"+rf.path.split("/").at(-1),target=files.get(key),data=h.utf8(rf.text);
        check("transport-text:"+f.name+":"+key,!!target&&rf.eof===true&&rf.size===data.length&&
          rf.sha256===h.sha256(data)&&sameBytes(data,bytes(target)));
      }
    } else check("transport-known-shape:"+f.name,false);
  }
  for(const [key,chunks] of transport) {
    chunks.sort((a,b)=>a.row.offset-b.row.offset);let offset=0;const target=files.get(key);
    const joined=new Uint8Array(chunks.at(-1).row.next_offset);
    for(const c of chunks) {
      check("transport-contiguous:"+key+":"+c.row.offset,c.row.offset===offset&&c.row.size===target.bytes&&c.row.version===chunks[0].row.version);
      joined.set(c.data,offset);offset+=c.data.length;
    }
    check("transport-complete:"+key,chunks.at(-1).row.eof===true&&offset===target.bytes&&sameBytes(joined,bytes(target)));
  }
  const B=1n<<16n,L=1n<<128n;
  const values=[0n,1n,2n,65535n,65536n,(1n<<32n)-1n,1n<<48n,(1n<<64n)-1n,1n<<64n,(1n<<90n)-1n,(1n<<124n)-1n,L-1n];
  const denominators=[1n,2n,65535n,65536n,65537n,1n<<38n,40n*(1n<<38n),(1n<<64n)-1n,(1n<<88n)-1n,(1n<<90n)-1n];
  const limbs=x=>Array.from({length:8},(_,i)=>Number((x>>(16n*BigInt(i)))&65535n));
  const put=(data,word,x)=>{for(let k=0;k<8;k++){data[word*8+k]=Number(x&255n);x>>=8n;}};
  const get=(data,word)=>{let x=0n;for(let k=7;k>=0;k--)x=(x<<8n)|BigInt(data[word*8+k]);return x;};
  const frame=(op,a,b)=>{const data=new Uint8Array(520).fill(0xa5);put(data,0,BigInt(op));for(let i=0;i<8;i++){put(data,i+1,BigInt(limbs(a)[i]));put(data,i+9,BigInt(limbs(b)[i]));}return data;};
  const hex=data=>Array.from(data,x=>x.toString(16).padStart(2,"0")).join("");
  const expected=[];
  for(let op=0;op<4;op++) {
    const right=op<2?values:denominators;
    for(let i=0;i<values.length;i++)for(let j=0;j<right.length;j++) {
      const a=values[i],b=right[j];let q=op===0?a+b:op===1?a*b:a/b,r=op<2?0n:a%b;
      if(op===3&&r)q++;
      const status=q>=L?"15":"0";
      expected.push({family:"arithmetic",input_hex:hex(frame(op,a,b)),length:520,
        name:"op"+op+"_"+String(i).padStart(2,"0")+"_"+String(j).padStart(2,"0"),
        pointer:"live",quotient:status==="0"?limbs(q):null,remainder:status==="0"?limbs(r):null,status});
    }
  }
  function reject(name,data,status,length=520,pointer="live") {
    expected.push({family:"rejection",input_hex:hex(data),length,name,pointer,quotient:null,remainder:null,status:String(status)});
  }
  const ordinary=frame(0,1n,1n);
  reject("bad_operation",frame(4,1n,1n),11);
  for(let i=0;i<16;i++){const x=ordinary.slice();put(x,i+1,65536n);reject("bad_limb_"+String(i).padStart(2,"0"),x,12);}
  {const x=ordinary.slice();put(x,16,(1n<<64n)-1n);reject("bad_limb_u64_max",x,12);}
  for(const op of [2,3])reject("zero_divisor_op"+op,frame(op,1n,0n),13);
  for(const p of [90,96,112])reject("divisor_2pow"+p,frame(2,1n,1n<<BigInt(p)),14);
  reject("short_512",ordinary,10,512);reject("empty_live",ordinary,10,0);
  {const x=new Uint8Array(528).fill(0xa5);x.set(ordinary);reject("extent_528",x,1n<<32n,528);}
  reject("null_nonempty",ordinary,2n<<32n,520,"null");reject("null_empty",ordinary,10,0,"null");
  const cases=json("native/CASES.json"),journal=files.get("native/NATIVE_JOURNAL.jsonl").content.trimEnd().split("\n").map(h.losslessJSON);
  check("fixed-cases-exact",equal(cases.cases,expected)&&cases.arithmetic===528&&cases.rejections===28);
  check("journal-shape",journal.length===1115&&journal[0].kind==="load_attempt"&&journal[1].kind==="loaded"&&journal.at(-1).kind==="complete");
  check("journal-target",journal[0].elf.sha256===build.artifact_sha256&&journal[0].cases===556&&journal[0].entry==="ndu_word128_limb16_v1");
  check("journal-pin",comparison.journal.bytes===files.get("native/NATIVE_JOURNAL.jsonl").bytes&&comparison.journal.sha256===files.get("native/NATIVE_JOURNAL.jsonl").sha256&&comparison.journal.events===1115);
  let success=0,overflow=0,rejections=0,overflowScratch=0,maxQ=0n;const histogram={};
  for(let i=0;i<expected.length;i++) {
    const c=expected[i],attempt=journal[2+2*i],ret=journal[3+2*i],reported=comparison.calls[i];
    const before=h.unhex(c.input_hex),memory=h.unhex(ret.memory_hex),after=memory.slice(16,-16),status=ret.status_word;
    check("native-attempt:"+i,attempt.kind==="attempt"&&attempt.index===i&&attempt.name===c.name&&attempt.input_hex===c.input_hex&&attempt.length===c.length&&attempt.pointer===c.pointer);
    check("native-return:"+i,ret.kind==="return"&&ret.index===i&&status===c.status);
    check("native-canaries:"+i,memory.length===before.length+32&&memory.slice(0,16).every(x=>x===0x6d)&&memory.slice(-16).every(x=>x===0x6d));
    const inputSame=sameBytes(after.slice(0,136),before.slice(0,136));
    const frameSame=sameBytes(after,before),publicSame=sameBytes(after.slice(136,264),before.slice(136,264));
    check("native-input-and-tail:"+i,inputSame&&sameBytes(after.slice(520),before.slice(520)));
    check("native-reported-flags:"+i,reported.index===i&&reported.name===c.name&&reported.family===c.family&&reported.returned===true&&
      reported.expected_status===c.status&&reported.status_word===status&&reported.canaries_unchanged===true&&
      reported.input_unchanged===inputSame&&reported.entire_frame_unchanged===frameSame&&reported.public_result_unchanged===publicSame);
    histogram[status]=(histogram[status]||0)+1;
    if(status==="0") {
      success++;const q=Array.from({length:8},(_,j)=>get(after,17+j)),r=Array.from({length:8},(_,j)=>get(after,25+j));
      check("native-full-quotient:"+i,q.every((x,j)=>x>=0n&&x<B&&x===BigInt(c.quotient[j]))&&equal(reported.quotient,c.quotient));
      check("native-full-remainder:"+i,r.every((x,j)=>x>=0n&&x<B&&x===BigInt(c.remainder[j]))&&equal(reported.remainder,c.remainder));
      const Q=q.reduce((v,x,j)=>v+(x<<(16n*BigInt(j))),0n);if(Q>maxQ)maxQ=Q;
    } else {
      check("native-public-uncommitted:"+i,publicSame);
      if(c.family==="rejection"){rejections++;check("native-frontdoor-no-write:"+i,frameSame);}
      else {overflow++;if(!sameBytes(after.slice(264),before.slice(264)))overflowScratch++;}
    }
  }
  check("actual-native-counts",success===465&&overflow===63&&rejections===28&&overflowScratch===63&&maxQ===L-1n);
  check("native-single-load-complete",comparison.complete&&comparison.first_error===null&&comparison.target_load_attempts===1&&comparison.target_load_returns===1&&
    comparison.native_attempts===556&&comparison.native_returns===556&&comparison.comparisons===556&&comparison.actual_core_evaluator_calls===0&&
    comparison.old_181_proof_applies===false&&comparison.universal_refinement_proved===false);
  return {schema:"hepta.hia.word128-native.root-retained-review.v1",passed:failures.length===0,checks:results.length,failures,
    qualification:{native_arithmetic_and_recorded_stage_contract:failures.every(x=>x.startsWith("preceding-fingerprint-exact:")),
      complete_metadata_fidelity:!failures.some(x=>x.startsWith("preceding-fingerprint-exact:"))},
    observed:{success,overflow,rejections,overflow_scratch_changed:overflowScratch,maxQ:maxQ.toString(),histogram},
    scope:{new_native_calls:0,new_H_runs:0,prior_181_or_539_entries:0,verification:"independent inspection of retained original bytes and exact BigInt oracle",universal_backend_refinement:false,Riccati_composition:false},
    results};
}
