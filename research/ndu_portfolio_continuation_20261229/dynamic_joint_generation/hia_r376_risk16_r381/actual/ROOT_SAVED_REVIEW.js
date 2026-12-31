(function verifySavedRisk16(h, source, actual, owner, worker) {
  const sm=Object.fromEntries(source.map(x=>[x.path,x])), am=Object.fromEntries(actual.map(x=>[x.path,x]));
  const read=p=>JSON.parse(am[p].content), sr=p=>JSON.parse(sm[p].content);
  const canonical=x=>Array.isArray(x)?"["+x.map(canonical).join(",")+"]":x&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}":JSON.stringify(x);
  let checks=0; const check=(b,k)=>{checks++;if(!b)throw Error(k);};
  const eq=(x,y)=>canonical(x)===canonical(y), pin=(m)=>{const b=m.content===null?h.un64(m.base64):h.utf8(m.content);check(b.length===m.bytes&&h.sha256(b)===m.sha256,"member "+m.path);};
  source.forEach(pin);actual.forEach(pin);
  check(eq(read("actual/WORKER.stdout"),worker),"worker stdout exact JSON");
  const terminal=read("records/LOCAL_EXEC_TERMINAL.original.json");
  check(terminal.exit_code===0&&terminal.chunk_id==="071f9c","terminal");
  check(eq(JSON.parse(terminal.output),owner),"owner stdout exact JSON");
  check(read("records/LOCAL_EXEC_INITIAL.original.json").session_id===58580,"unique original session");
  for(const x of [owner,worker]){check(x.passed===true&&x.first_error===null&&x.cleanup_errors.length===0,"completion");check(eq(x.tool_before,x.tool_after),"tool unchanged");}
  check(owner.worker_returncode===0&&!owner.worker_terminal_unknown&&!owner.timeout&&owner.worker_launch_attempts===1,"owner completion");
  check(worker.mismatches.length===0&&worker.blocked_import_attempts.length===0&&worker.native_invocation_attempts===32&&worker.native_calls_completed===32,"32 native");
  check(worker.native_completed_integer_isqrt===20&&worker.native_isqrt_source_steps_for_successes===640,"20 completed roots and frozen 32 source steps");
  check(worker.reference_isqrt_completed===20&&owner.saved_row_reference_isqrt_completed===20,"40 host reference roots");
  check(worker.model_calls===0&&worker.H_inverse_calls===0&&worker.SMT_calls===0&&owner.normal_remote_requests===0,"scope");
  check(owner.old_remote_unknown_job_untouched&&!worker.old_remote_unknown_request_touched,"unknown unchanged");
  check(owner.source_freeze_sha256===sm["SOURCE_FREEZE.json"].sha256,"freeze");
  const freeze=sr("SOURCE_FREEZE.json");
  const qbefore=read("actual/QUALIFICATION_SOURCE_BEFORE.json");
  check(eq(qbefore,freeze.files)&&eq(qbefore,read("actual/QUALIFICATION_SOURCE_AFTER.json")),"8 actual qualification pins");
  for(const [p,v]of Object.entries(qbefore))check(sm[p].bytes===v.bytes&&sm[p].sha256===v.sha256,"sourcefile "+p);
  for(const p of ["actual/SOURCE_AFTER.json","actual/WORKER_SOURCE_AFTER.json","actual/WORKER_SOURCE_BEFORE.json"])check(am[p].content===am["actual/SOURCE_BEFORE.json"].content,"287 full snapshot "+p);
  const manifest=read("actual/SOURCE_BEFORE.json"),repo=sr("REPOSITORY_SOURCE_PINS.json");
  check(manifest.file_count===287&&Object.keys(manifest.files).length===287,"287 source count");
  for(const [p,v]of Object.entries(manifest.files)){const p0=repo.files[p];check(p0&&p0.bytes===v.bytes&&p0.sha256===v.sha256,"repository source pin "+p);}
  for(const side of ["BEFORE","AFTER"]){check(am["actual/GIT_"+side+".head.stdout"].content==="a2bc7dd6d479ca667098b83bc4c9fcce87e92580\n","git head");check(am["actual/GIT_"+side+".status.stdout"].content===""&&am["actual/GIT_"+side+".head.stderr"].content===""&&am["actual/GIT_"+side+".status.stderr"].content==="","git clean");}
  check(am["actual/CORE.json"].content===sm["review/AUTHORED_CORE_LITERAL.source.json"].content,"full Core literal");
  check(worker.core_sha256===am["actual/CORE.json"].sha256&&worker.machine.object_sha256===am["actual/joint_risk16_r376_d1024.o"].sha256,"Core/object");
  const links=read("actual/LINK_COMMANDS.json");check(links.length===2,"2 ld");
  for(const x of links)check(x.returncode===0&&x.status==="completed"&&x.stdout_complete&&x.stderr_complete&&x.stdout_hex.length===2*x.stdout_total_bytes&&x.stderr_hex.length===2*x.stderr_total_bytes,"original linker streams");
  const workload=sr("workload.json"),rows=am["actual/ROWS.jsonl"].content.trimEnd().split("\n").map(JSON.parse);
  check(rows.length===32&&workload.cases.length===32&&eq(rows,worker.completed_rows),"rows full join");
  const little=n=>{let v=BigInt(n),out="";check(v>=0n&&v<(1n<<64n),"u64 output");for(let i=0;i<8;i++){out+=Number(v&255n).toString(16).padStart(2,"0");v>>=8n;}return out;};
  const unpack=hex=>{const out=[];for(let p=0;p<hex.length;p+=16){let v=0n;for(let i=7;i>=0;i--)v=(v<<8n)+BigInt("0x"+hex.slice(p+2*i,p+2*i+2));out.push(v.toString());}return out;};
  const summaries=[],D=1024n,D3=D**3n,D6=D**6n;let valid=0,coreRejected=0,abiRejected=0;
  for(let i=0;i<32;i++){
    const r=rows[i],c=workload.cases[i],u=r.original_words.map(BigInt),p=u.slice(0,16),alpha=u.slice(16,20),cost=u.slice(84);
    check(r.index===i&&r.case_id===c.id&&eq(r.original_words,c.words)&&u.length===100,"frozen row "+i);
    const geom=Object.fromEntries(["source_length","destination_length","source_offset","destination_offset","alias_destination"].map(k=>[k,c[k]]));check(eq(r.geometry,geom),"geometry");
    const at=16+c.source_offset,outAt=16+(c.alias_destination?0:c.destination_offset);
    const sourceHex="53".repeat(at)+u.map(little).join("")+(c.source_length===801?"00":"")+"73".repeat(16);
    const outputHex="44".repeat(outAt)+"a5".repeat(192)+"64".repeat(16);
    check(r.source_before_hex===sourceHex&&r.source_after_hex===sourceHex&&r.destination_allocation_before_hex===outputHex,"input bytes and canaries");
    let status=0n;
    if(c.alias_destination)status=4n<<32n;
    else if(c.source_length>800)status=1n<<32n;
    else if(c.source_length<800||c.destination_length<192)status=10n;
    else if(u.slice(0,20).some(v=>v<0n||v>D)||u.slice(20).some(v=>v<0n||v>192n))status=11n;
    else if(p.reduce((a,b)=>a+b,0n)!==D||alpha.reduce((a,b)=>a+b,0n)!==D)status=12n;
    check(status===BigInt(r.actual_status)&&status===BigInt(c.expected_status)&&BigInt(r.abi_status)===(status>>32n)&&BigInt(r.core_status)===(status&0xffffffffn),"status");
    let expectedOut=outputHex,metrics=null;
    if(status===0n){
      valid++;
      const T=p.map((_,j)=>alpha.reduce((z,a,k)=>z+a*u[20+4*j+k],0n)+D*cost[j]);
      const M1=p.reduce((z,v,j)=>z+v*T[j],0n),M2=p.reduce((z,v,j)=>z+v*T[j]*T[j],0n);
      let V=0n;for(let j=0;j<16;j++)for(let k=j+1;k<16;k++)V+=p[j]*p[k]*(T[j]-T[k])**2n;
      check(V===D*M2-M1*M1,"independent pairwise variance");
      const N=D6+256n*V,k=BigInt(r.actual_destination_words[20]);
      check(k*k<=N&&(k+1n)*(k+1n)>N,"saved-root square bracket");
      check(N>=D6&&N<=10n*D6&&N<1n<<64n,"u64 radicand bound");
      const A=128n*M1+k-D3,expected=[...T,M1,M2,V,N,k,A+1n,A,8n*D3];
      check(eq(expected.map(String),r.actual_destination_words)&&eq(expected.map(String),r.expected_native_words),"24 exact outputs");
      check(A>=0n&&A<51n*D3,"nonnegative interval magnitude");
      expectedOut="44".repeat(outAt)+expected.map(little).join("")+"64".repeat(16);
      check(BigInt(r.risk_interval_encoding.lower_negative_magnitude)===A+1n&&BigInt(r.risk_interval_encoding.upper_negative_magnitude)===A&&BigInt(r.risk_interval_encoding.positive_denominator)===8n*D3,"interval output");
      metrics={M1:String(M1),M2:String(M2),variance_numerator:String(V),radicand:String(N),saved_floor_root:String(k),lower_negative_magnitude:String(A+1n),upper_negative_magnitude:String(A),denominator:String(8n*D3)};
    }else if(status>=1n<<32n)abiRejected++;else coreRejected++;
    check(r.destination_allocation_after_hex===expectedOut,"output bytes canaries");
    const readable=c.alias_destination?sourceHex.slice(2*(at+8),2*(at+8+192)):expectedOut.slice(2*outAt,2*(outAt+192));
    check(eq(unpack(readable),r.actual_destination_words),"actual destination full bytes");
    check(r.equal&&r.source_unchanged&&r.destination_matches_exact_expected&&r.native_success_return===(status===0n),"row recorded flags");
    check(r.observed_pointer_mod8.source===c.source_offset%8&&r.observed_pointer_mod8.destination===(c.alias_destination?(c.source_offset+8)%8:c.destination_offset%8),"observed pointer residues");
    summaries.push({index:i,case_id:r.case_id,status:String(status),passed:true,...(metrics?{exact:metrics}:{})});
  }
  check(valid===20&&coreRejected===10&&abiRejected===2,"case partition");
  const origin=summaries[0].exact,M=BigInt(origin.M1),V=BigInt(origin.variance_numerator),N=BigInt(origin.radicand);
  check(-16n*M*32n===-123n*D3,"original mean -123/32");
  check(256n*V*1024n===2767n*D6,"original variance 2767/1024");
  check(N*1024n===3791n*D6,"original radicand 3791/1024");
  const old=worker.r376_native_result_join.saved_original_rhs_score;
  const oldD=1n<<BigInt(old.denominator_power_of_two),den=BigInt(origin.denominator);
  check(-BigInt(origin.lower_negative_magnitude)*oldD<=BigInt(old.lower_integer)*den&&-BigInt(origin.upper_negative_magnitude)*oldD>=BigInt(old.upper_integer)*den,"full P160 enclosure");
  check(BigInt(summaries.find(x=>x.case_id==="maximum_payoff_span_variance").exact.radicand)===10n*D6&&10n*D6>(1n<<63n),"actual unsigned above signed64 range");
  return {schema:"hepta.r381.risk16.root-saved-byte-and-rational-review.v1",passed:true,checks,source_members:source.length,actual_members:actual.length,native_original_session:58580,native_original_terminal:"071f9c",source_commit:repo.commit,native_calls:32,successful_rows:valid,Core_rejections:coreRejected,ABI_rejections:abiRejected,source_isqrt_steps_not_instruction_trace:640,original_worker_host_isqrt:20,original_owner_host_isqrt:20,root_new_isqrt:0,root_new_model_forward:0,root_new_native_call:0,root_new_H_inverse:0,methods:["all complete source/actual member hashes","exact frozen row inputs and ABI return","pairwise squared-difference variance independently of centered reference","saved floor-root two-sided integer-square bracket","all 24 u64 outputs, source bytes, destination bytes and canaries","original 16-event mean/variance/radicand cross multiplication","original P160 interval full containment"],rows:summaries,scope:"Finite frozen 32-case original-unit R376 risk primitive. No dynamic-optimal-policy, H inversion, whole neural training, compiler semantic-refinement or universal memory-safety theorem."};
})
