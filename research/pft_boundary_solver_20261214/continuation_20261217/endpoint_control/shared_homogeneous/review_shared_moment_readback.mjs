function sha256(text){
 const bytes=[];
 for(const c of text){const n=c.codePointAt(0);if(n<128)bytes.push(n);else if(n<2048)bytes.push(192|(n>>6),128|(n&63));else if(n<65536)bytes.push(224|(n>>12),128|((n>>6)&63),128|(n&63));else bytes.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));}
 const length=bytes.length,bits=length*8;
 bytes.push(128);while(bytes.length%64!==56)bytes.push(0);
 for(const word of [Math.floor(bits/4294967296),bits>>>0])for(let k=3;k>=0;k--)bytes.push((word>>>(8*k))&255);
 const constants="428a2f98 71374491 b5c0fbcf e9b5dba5 3956c25b 59f111f1 923f82a4 ab1c5ed5 d807aa98 12835b01 243185be 550c7dc3 72be5d74 80deb1fe 9bdc06a7 c19bf174 e49b69c1 efbe4786 0fc19dc6 240ca1cc 2de92c6f 4a7484aa 5cb0a9dc 76f988da 983e5152 a831c66d b00327c8 bf597fc7 c6e00bf3 d5a79147 06ca6351 14292967 27b70a85 2e1b2138 4d2c6dfc 53380d13 650a7354 766a0abb 81c2c92e 92722c85 a2bfe8a1 a81a664b c24b8b70 c76c51a3 d192e819 d6990624 f40e3585 106aa070 19a4c116 1e376c08 2748774c 34b0bcb5 391c0cb3 4ed8aa4a 5b9cca4f 682e6ff3 748f82ee 78a5636f 84c87814 8cc70208 90befffa a4506ceb bef9a3f7 c67178f2".split(" ").map(s=>parseInt(s,16));
 const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],rot=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let off=0;off<bytes.length;off+=64){const w=new Array(64);for(let i=0;i<16;i++)w[i]=((bytes[off+4*i]<<24)|(bytes[off+4*i+1]<<16)|(bytes[off+4*i+2]<<8)|bytes[off+4*i+3])>>>0;for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2];w[i]=(w[i-16]+(rot(a,7)^rot(a,18)^(a>>>3))+w[i-7]+(rot(b,17)^rot(b,19)^(b>>>10)))>>>0;}
 let [a,b,c,d,e,f,g,h]=H;
 for(let i=0;i<64;i++){const t1=(h+(rot(e,6)^rot(e,11)^rot(e,25))+((e&f)^(~e&g))+constants[i]+w[i])>>>0,t2=((rot(a,2)^rot(a,13)^rot(a,22))+((a&b)^(a&c)^(b&c)))>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}
 const values=[a,b,c,d,e,f,g,h];for(let i=0;i<8;i++)H[i]=(H[i]+values[i])>>>0;}
 return {bytes:length,hex:H.map(x=>x.toString(16).padStart(8,"0")).join("")};
}
export function reviewSharedMomentReadback(payload, hash) {
 const checks=[];const check=(id,ok)=>{checks.push({id,passed:!!ok});if(!ok)throw Error(id);};
 const canonical=x=>JSON.stringify(x,(_,v)=>v&&typeof v==="object"&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 const {freeze,wrapper,receiptText,sources}=payload;const receipt=JSON.parse(receiptText);
 for(let i=0;i<wrapper.original_files.length;i++){const f=wrapper.original_files[i],h=hash(f.text);check("raw_"+i+"_complete",f.eof===true);check("raw_"+i+"_bytes",h.bytes===f.size);check("raw_"+i+"_digest",h.hex===f.sha256);}
 check("receipt_original_byte_equality",wrapper.original_files.find(f=>f.path.endsWith("/SHARED_MOMENT_REFERENCE_RECEIPT.json")).text===receiptText);
 const execution=JSON.parse(wrapper.original_files.find(f=>f.path.endsWith("/execution_result.json")).text);
 const stdout=JSON.parse(wrapper.original_files.find(f=>f.path.endsWith("/runner.stdout")).text);
 check("exit_zero",execution.exit_code===0&&execution.passed===true);
 check("nested_receipt_equal",canonical(execution.receipt)===canonical(receipt));
 check("receipt_digest_bound",execution.receipt_sha256===hash(receiptText).hex&&freeze.execution.receipt.sha256===hash(receiptText).hex&&stdout.receipt_sha256===hash(receiptText).hex);
 check("12_tests_no_skip",receipt.tests_run===12&&receipt.failures===0&&receipt.errors===0&&receipt.skipped===0&&receipt.all_passed===true);
 check("source_pins_and_unchanged",receipt.pinned_source_blobs_match===true&&receipt.sources_unchanged===true&&canonical(receipt.sources_before)===canonical(receipt.sources_after));
 for(const [name,body] of Object.entries(sources)) {const h=hash(body),record=receipt.sources_before[name],frozen=freeze.implementation.find(f=>f.filename===name);check(name+"_bytes",h.bytes===record.bytes&&h.bytes===frozen.bytes);check(name+"_sha256",h.hex===record.sha256&&h.hex===frozen.sha256);check(name+"_blob_binding",record.git_blob_sha===frozen.git_blob_sha);}
 const evidence=receipt.independent_test_evidence;check("stdout_evidence_equal",canonical(stdout.evidence)===canonical(evidence));
 check("6561_cases",evidence.exhaustive_2x2.pair_cases===6561&&Object.values(evidence.exhaustive_2x2.verdict_counts).reduce((a,b)=>a+b,0)===6561&&evidence.exhaustive_2x2.all_raw_endpoint_witnesses_checked===true);
 check("72_merge_decisions",evidence.matrix_shard_merge.complete_decisions_checked===72&&evidence.matrix_shard_merge.raw_row_endpoint_checks_per_decision===22&&evidence.matrix_shard_merge.inputs_unchanged===true);
 check("target_energy_required_counterexample",canonical(evidence.same_S_B_different_e.residuals)===canonical(["0","2"])&&evidence.same_S_B_different_e.different_verdicts===true);
 check("no_model_training_claim",receipt.scope.real_model_training_executed===false&&receipt.scope.general_minimum_energy_computed===false&&receipt.scope.sample_identity_or_overlap_verified===false);
 return {schema:"hepta.shared-moment-reference.root-readback.v1",passed:true,checks_passed:checks.length,checks,
  test_execution:"Original Mac Python 3.14.3 arm64 execution, 12 unit tests; no rerun by this review",
  root_review_execution:"functions JavaScript V8 independent digest and receipt binding",
  source_math_review:{pseudoinverse:"C+^T(C+ S C+^T)^-1 C+, with four exact Moore-Penrose identities",reachability:"genuine paired rows; residual=0; rank(B)=rank(S); full-rank endpoint determinant positive; otherwise extend with positive orientation",witness:"FS=B; tr(FSF^T)-2<F,B>+e=0; det(F)>0",oracle_independence:"2x2 raw column determinants and stacked-row minors do not call S/B/e diagnosis; returned witnesses checked against raw rows"},
  verified_evidence:evidence,source_truth_authenticated:false,sample_overlap_verified:false,general_energy_optimum_computed:false,real_model_training_executed:false};
}
export function verifySharedMomentReadback(payload) { return reviewSharedMomentReadback(payload, sha256); }
