// Pure retained-result checker. No tool calls, Core, VM or native execution.
// data(label) supplies the complete original UTF-8 artifact, not a summary.
function checkQ16Variable24V2R1Retained(state, plan, workload, data) {
  "use strict";
  const canonical=v=>v&&typeof v==="object"?(Array.isArray(v)?v.map(canonical):
    Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])]))):v;
  const same=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
  const checks=[],counts={reference_batches:0,reference_calls:0,native_batches:0,native_calls:0};
  const check=(name,ok)=>{checks.push({name,passed:!!ok});if(!ok){const e=new Error(name);e.name="RetainedResultRejected";throw e;}};
  const load=(label,ref)=>{
    const text=data(label);
    check(label+":whole_sha",typeof text==="string"&&sha256Utf8(text)===ref.sha256);
    return JSON.parse(text);
  };
  const result={schema:"pft.q16.variable24.retained-checks.v2r1",status:"entered",checks,counts,
    finite_only:true,valid_counts_tested:[1,2,12],N64_execution:false,allocation_failure_observed:false,
    generation_observation_scope:"two exact u32 arguments and fixed matching/mismatching header bytes",universal_machine_refinement:false,optimization_speedup_claim:false,
    server_cpu_seconds:null,server_peak_rss_bytes:null};
  try {
    check("chain_terminal",state.status==="CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT"
      &&state.steps.length===8&&state.steps.every(x=>x.validated===true));
    check("pinned_request_and_workload",sha256Utf8(JSON.stringify(plan,null,2)+"\n")==="aad273baa4872eb3ab59ba6daca1d8699570096b7bfa9a475cd6ca1b277ed32c"
      &&sha256Utf8(JSON.stringify(workload)+"\n")==="003585eee1ea904518e0f55e9e598981b0383675793cdf012a41255dd52d4bfd"
      &&state.preflight_passed===true&&state.plan_sha256==="aad273baa4872eb3ab59ba6daca1d8699570096b7bfa9a475cd6ca1b277ed32c");
    const r=state.results,ctx=r.context.context,candidate=r.candidate.candidate,emitted=r.emit.native_artifact;
    check("fixed_workload",workload.cases.length===24&&workload.warmup_iterations===0&&workload.repetitions===1);
    const core=load("core_verification_receipt",r.verify_core.verification_receipt);
    const enc=load("encoding_verification_receipt",r.verify_encoding.verification_receipt);
    for(const [name,a,expected,args] of [
      ["core",core,r.verify_core,state.steps.find(x=>x.step==="verify_core").arguments],
      ["encoding",enc,r.verify_encoding,state.steps.find(x=>x.step==="verify_encoding").arguments]]) {
      check(name+":receipt",a.schema==="hepta.hia.agent.verification.v1"
        &&same(a.context,ctx)&&same(a.candidate,candidate)&&a.candidate_core_sha256===plan.canonical_sha256
        &&same(a.validation_profile,plan.profiles.validation)&&same(a.subject,args.subject)
        &&same(a.checks,expected.checks)&&same(a.installation,plan.installation));
      for(const c of expected.checks) {
        const assumptions=load(name+"_assumptions",c.assumptions_artifact);
        const evidence=load(name+"_evidence",c.evidence_artifact);
        check(name+":assumptions",same(assumptions.subject,c.subject)
          &&same(assumptions.checker,c.checker)&&same(assumptions.profile,c.profile));
        const copy={...c};delete copy.assumptions_artifact;delete copy.evidence_artifact;
        check(name+":evidence_binding",same(evidence.proof_binding,copy));
        if(name==="core")check("core:canonical",evidence.canonical_bytes===String(plan.canonical_bytes)
          &&evidence.core_sha256===plan.canonical_sha256&&evidence.input_sha256===plan.canonical_sha256);
        else {
          check("encoding:complete_native_rederivation",evidence.method==="complete_native_rederivation"
            &&evidence.actual_sha256===emitted.sha256&&evidence.rederived_sha256===emitted.sha256
            &&evidence.bytes_equal===true&&evidence.object_identity_equal===true
            &&evidence.no_llvm_or_external_assembler===true);
          result.encoding_rebuild=evidence.native_build;
        }
      }
    }
    const build=load("build_receipt",r.emit.build_receipt);
    check("both_build_object_identities",result.encoding_rebuild.object_sha256===build.object_sha256
      &&result.encoding_rebuild.artifact_sha256===emitted.sha256
      &&result.encoding_rebuild.core_sha256===plan.canonical_sha256);
    result.first_build=build.native_build;
    const evaluation=load("evaluation_receipt",r.evaluate.evaluation_receipt);
    const measures=load("measurements",r.evaluate.measurements);
    const ledger=load("full_cost_ledger",r.evaluate.full_cost_ledger);
    const evargs=state.steps.find(x=>x.step==="evaluate").arguments;
    check("evaluation:bindings",evaluation.schema==="hepta.hia.agent.evaluation.v1"
      &&same(evaluation.context,ctx)&&same(evaluation.installation,plan.installation)
      &&same(evaluation.baseline_artifact,emitted)&&same(evaluation.candidate_artifact,emitted)
      &&evaluation.baseline_core_sha256===plan.canonical_sha256
      &&evaluation.candidate_core_sha256===plan.canonical_sha256
      &&same(evaluation.build_receipt,r.emit.build_receipt)
      &&same(evaluation.verification_receipts,evargs.verification_receipts)
      &&same(evaluation.measurements,r.evaluate.measurements)
      &&same(evaluation.full_cost_ledger,r.evaluate.full_cost_ledger)
      &&evaluation.report_complete===true&&evaluation.planned_workload_complete===true
      &&evaluation.termination_confirmed===true&&evaluation.outcome==="unchanged"&&evaluation.adopted===false);
    check("measurements:bindings",measures.schema==="hepta.hia.agent.measurements.v1"
      &&same(measures.context,ctx)&&same(measures.workload,r.workload_artifact.artifact)
      &&same(measures.objective,plan.reused_artifacts.objective_artifact)
      &&same(measures.baseline_artifact,emitted)&&same(measures.candidate_artifact,emitted)
      &&measures.metric==="artifact_bytes"&&measures.baseline_value===String(build.native_build.artifact_bytes)
      &&measures.baseline_value===measures.candidate_value&&measures.improvement_ratio===0
      &&measures.planned_cases===24&&measures.planned_workload_complete===true
      &&measures.outcome==="unchanged"&&measures.universal_equivalence_or_native_refinement_proved===false);
    check("combined_rows",Array.isArray(measures.observations)&&measures.observations.length===24);
    for(const role of ["baseline","candidate"]) {
      const ref=measures.reference_runs[role],native=measures.native_runs[role].normal;
      check(role+":reference_terminal",ref.status==="returned"&&ref.started===true
        &&ref.termination_confirmed===true&&ref.returncode===0);
      check(role+":native_terminal",native.status==="returned"&&native.started===true
        &&native.termination_confirmed===true&&native.returncode===0
        &&Array.isArray(measures.native_runs[role].traps)&&measures.native_runs[role].traps.length===0);
      for(const [kind,run,sha] of [["reference",ref,plan.canonical_sha256],["native",native,emitted.sha256]]) {
        const report=run.report;
        check(role+":"+kind+":counts",report.schema==="hepta.hia.agent."+kind+"-observation.v1"
          &&report.artifact_sha256===sha&&report.complete===true&&report.planned_cases===24
          &&report.completed_cases===24&&report.warmup===0&&report.repetitions===1
          &&Array.isArray(report.observations)&&report.observations.length===24);
        if(kind==="reference") {
          check(role+":VM_only",report.native_code_executed===false);counts.reference_batches++;
        } else {
          check(role+":measured_calls",report.measured_calls===24);counts.native_batches++;
        }
        for(let i=0;i<24;i++) {
          const actual=report.observations[i],wanted=workload.cases[i].expected;
          check(role+":"+kind+":"+i,actual.status==="returned"&&same(actual.values,wanted.values)
            &&same(actual.buffers,wanted.buffers)
            &&(kind!=="native"||actual.mismatch===false));
          check(role+":"+kind+":combined:"+i,
            same(actual,measures.observations[i][role+(kind==="native"?"_native":"_vm")]));
          if(kind==="native")counts.native_calls++;else {
            counts.reference_calls++;
            const ledger=actual.ledger,resource=ledger?.resources;
            // Independent source-path accounting; these are not VM-generated expectations.
            const allocated=[1,1,1,1,1,1,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0][i],loans=[256,257,267,256,129,256,256,0,0,0,0,127,0,0,0,0,0,0,0,0,0,0,0,0][i];
            const externalBytes=wanted.buffers.reduce((n,b)=>n+b.byte_length,0);
            check(role+":reference:owned_cleanup:"+i,ledger?.program_sha256===plan.canonical_sha256
              &&ledger.input_sha256===plan.canonical_sha256&&ledger.function==="q16_cell_index_bounded_v2"
              &&ledger.status==="returned"&&same(ledger.values,wanted.values)
              &&Number.isSafeInteger(ledger.steps)&&ledger.steps>0&&ledger.steps<=10000000
              &&resource?.allocation_attempts===allocated&&resource.allocations===allocated&&resource.frees===allocated
              &&resource.owners_created===allocated&&resource.owners_dropped===allocated
              &&resource.live_owners===0&&resource.live_bytes===0&&resource.peak_bytes===1024*allocated
              &&resource.live_local_loans===0&&resource.loans_started===loans&&resource.loans_ended===loans
              &&resource.live_chains===0&&resource.live_chain_nodes===0
              &&same(ledger.external_buffers,{profile:"hepta.hia.agent.borrowed-byte-snapshots.v1",
                byte_length:externalBytes,distinct_roots:2,included_in_core_heap_ledger:false}));
          }
        }
      }
    }
    for(let i=0;i<24;i++) {
      const row=measures.observations[i],w=workload.cases[i];
      check("input:"+i,row.index===i&&row.function===w.function&&same(row.arguments,w.arguments));
      check("VM_resource_observables:"+i,row.baseline_vm.ledger?.resources!==undefined
        &&same(row.baseline_vm.ledger.resources,row.candidate_vm.ledger?.resources));
    }
    check("complete_48_48",counts.reference_calls===48&&counts.native_calls===48
      &&counts.reference_batches===2&&counts.native_batches===2);
    result.private_cost_ledger={artifact:r.evaluate.full_cost_ledger,whole_sha_verified:true,
      schema:ledger?.schema??null,top_level_keys:Object.keys(ledger).sort(),
      full_raw_publication_allowed:false,experiment_attribution_pending:true};
    // The data provider retains the complete original ledger privately. Never
    // copy unrelated global history into this result or a public Git object.
    result.cost_scope="Full returned ledger SHA checked through private data provider; exact experiment attribution and complete custody remain separately reviewed. Null CPU/RSS is not zero.";
    result.status="FIXED_VARIABLE24_FUNCTIONAL_OBSERVATIONS_VERIFIED";
    result.binary_artifact_custody_requirement="Before full delivery, separately retain and SHA-check both object and final ELF; this JSON checker does not decode ELF or prove its semantics.";
  } catch(e) {
    result.status="FAILED";result.error={name:String(e?.name||"Error"),message:String(e?.message||e)};
  }
  return result;
}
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
