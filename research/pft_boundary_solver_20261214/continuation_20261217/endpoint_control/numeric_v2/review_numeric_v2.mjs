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
export function reviewNumericV2(payload,hash) {
 const checks=[];const check=(id,ok)=>{checks.push({id,passed:!!ok});if(!ok)throw Error(id);};
 const canonical=x=>JSON.stringify(x,(_,v)=>v&&typeof v==="object"&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 const {wrapper,manifestText,receiptText,boundaryText,sources}=payload;
 const manifest=JSON.parse(manifestText),receipt=JSON.parse(receiptText),boundary=JSON.parse(boundaryText);
 for(let i=0;i<wrapper.original_files.length;i++){const f=wrapper.original_files[i],h=hash(f.text);check("original_"+i+"_eof",f.eof===true);check("original_"+i+"_bytes",h.bytes===f.size);check("original_"+i+"_sha256",h.hex===f.sha256);}
 const get=suffix=>wrapper.original_files.find(f=>f.path.endsWith(suffix));
 check("receipt_byte_equality",get("/RECEIPT.json").text===receiptText);
 check("boundary_byte_equality",get("/BOUNDARY_RESULTS.json").text===boundaryText);
 check("manifest_sha256",receipt.source_manifest_sha256===hash(manifestText).hex);
 const execution=JSON.parse(get("/execution_result.json").text),stdout=JSON.parse(get("/qualifier.stdout").text);
 check("execution_success",execution.exit_code===0&&stdout.passed===true);
 check("execution_output_binding",execution.stdout_sha256===get("/qualifier.stdout").sha256&&execution.stderr_sha256===get("/qualifier.stderr").sha256);
 check("test_log_binding",get("/test.log").sha256===receipt.test_log_sha256);
 check("boundary_results_binding",hash(boundaryText).hex===receipt.boundary_results_sha256);
 check("39_tests_zero_fail_error_skip",receipt.passed===true&&receipt.tests_run===39&&receipt.failures===0&&receipt.errors===0&&receipt.skipped===0&&stdout.tests_run===39);
 check("actual_log_39_success",get("/test.log").text.split("\n").filter(x=>/^test_.* \.\.\. ok$/.test(x)).length===39&&get("/test.log").text.includes("Ran 39 tests"));
 check("seven_sources_unchanged",Object.keys(receipt.source_before).length===7&&canonical(receipt.source_before)===canonical(receipt.source_after));
 for(const pin of manifest.sources){const body=sources[pin.path];check(pin.path+"_provided",typeof body==="string");const h=hash(body),record=receipt.source_before[pin.path];check(pin.path+"_length",h.bytes===record.bytes);check(pin.path+"_hash",h.hex===record.sha256);check(pin.path+"_source_pin",pin.git_blob===record.git_blob&&canonical(record)===canonical(execution.sources[pin.path]));}
 check("retained_original_test_count",["test_endpoint_controls.py","test_shared_affine.py","shared_affine/test_shared_affine_moments.py"].map(n=>(sources[n].match(/\n    def test_/g)||[]).length).reduce((a,b)=>a+b,0)===23);
 check("new_boundary_tests_count",(sources["test_stable_endpoint_boundaries.py"].match(/\n    def test_/g)||[]).length===16);
 for(const row of boundary.filter(r=>r.case==="observed_shared_pure_contraction"))check("contraction_"+row.scale,row.flow_at_end[0]===row.scale&&row.control_at_end[0]<0);
 const tiny=boundary.find(r=>r.case==="observed_energy_ordering"&&r.horizon===1e-308),huge=boundary.find(r=>r.case==="observed_energy_ordering"&&r.horizon===1e308);
 check("finite_nonzero_extreme_energy",["homogeneous_1_to_2","single_affine_0_to_1","shared_scale_2"].every(k=>Number.isFinite(tiny[k])&&tiny[k]>0&&Number.isFinite(huge[k])&&huge[k]>0));
 check("old_intermediate_overflow_finite_flow",boundary.find(r=>r.case==="observed_intermediate_sinh_overflow").full_flow_at_end.every(Number.isFinite));
 check("mathematical_reachability_not_confused_with_numeric_range",boundary.filter(r=>r.label?.startsWith("exact positive slope")).length===2&&boundary.filter(r=>r.label?.startsWith("exact positive slope")).every(r=>r.status==="raised"&&r.exception==="NumericalRangeError"));
 check("scope_truth",receipt.new_llm_forward_executed===false&&receipt.native_crate_validation_claimed===false&&receipt.physical_nodes_training_measured===false&&receipt.historical_weights_recovered===false);
 return {schema:"hepta.endpoint-numeric-v2.root-readback.v1",accepted:true,checks_passed:checks.length,checks,
  source_manifest_blob:wrapper.source_manifest_git_blob,
  actual_execution:{host:wrapper.host,job_id:wrapper.job_id,tests:39,original_tests:23,targeted_boundary_tests:16,failures:0,errors:0,skipped:0,source_files_before_after_unchanged:7},
  independent_review_execution:"functions JavaScript V8 readback; no Python/Rust tests repeated",
  mathematical_review:{energy:"exponent-separated finite product/quotient",shared_flow:"positive sinh-ratio sum in logarithmic arithmetic",shared_control:"exact binary64 Fraction theta0; tanh/sech constant-speed field",single_affine:"log-sinh/log-cosh full flow; no overflowing intermediate sinh",range:"explicit NumericalRangeError; distinct transformed endpoints collapsing to same coordinate rejected",retained_approximation:"64-eps near-collinear angular convention; binary64 reference, not exact-real coverage"},
  v1_failures_preserved:true,v1_original_receipts_preserved:true,new_llm_forward:false,training_speedup_claim:false};
}
export function verifyNumericV2(payload) { return reviewNumericV2(payload, sha256); }
