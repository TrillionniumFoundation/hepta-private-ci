// Reproducible readback review. Pass parsed original evidence and source texts.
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
export function reviewNativeGate(payload, hash) {
 const checks=[]; const check=(id,ok)=>{checks.push({id,passed:!!ok});if(!ok)throw new Error(id);};
 check("sha256_empty_known_answer",hash("").hex==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
 check("sha256_abc_known_answer",hash("abc").hex==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
 const {full,crate,before,after,archiveManifest,oldRunner,strictRunner}=payload;
 const allFiles=[...full.original_execution_files,...full.original_qualification_files,...crate.original_files];
 for(let i=0;i<allFiles.length;i++){const f=allFiles[i], actual=hash(f.text);check("original_file_"+i+"_full_eof",f.eof===true);check("original_file_"+i+"_bytes",actual.bytes===f.size);check("original_file_"+i+"_sha256",actual.hex===f.sha256);}
 const fget=(arr,suffix)=>{const rows=arr.filter(f=>f.path.endsWith(suffix)); if(rows.length!==1)throw Error("file uniqueness "+suffix); return rows[0];};
 const ci=JSON.parse(fget(full.original_execution_files,"/CI_RECEIPT.json").text);
 const cex=JSON.parse(crate.original_files[0].text);
 const old=JSON.parse(fget(full.original_qualification_files,"/qualification/receipts/RUN_RECEIPT.json").text);
 const proofless=JSON.parse(fget(full.original_qualification_files,"/charpoly/receipts/RUN_RECEIPT.json").text);
 const binary="6fd1153f7a8c304b68380b1ce00dbc69845b9ef00c632d952d918f08c4249764";
 check("crate_source_matches",cex.source_commit===full.source_commit&&cex.source_tree===full.source_tree);
 const crateCommand=cex.commands.find(c=>c.name==="crate-tests");
 check("actual_scoped_just_test_pass",crateCommand.exit_code===0&&JSON.stringify(crateCommand.argv)===JSON.stringify(["just","test","--locked","-p","codex-hepta-neuron"]));
 const crateLog=fget(crate.original_files,"/crate-tests.stderr");
 check("crate_command_log_binding",crateCommand.stderr_sha256===crateLog.sha256);
 check("crate_372_and_zero_skipped",/372 tests run: 372 passed, 0 skipped/.test(crateLog.text));
 check("example_10_and_zero_skipped",/10 tests run: 10 passed, 0 skipped/.test(fget(full.original_qualification_files,"/example-unit-tests.stderr").text));
 check("helper_original_failed_preserved",ci.passed===false&&ci.source_mutations_review_required===true&&ci.error==="post-test source changes require review; patch and full files retained");
 check("example_and_both_fixture_gates_pass",ci.example_unit_tests_passed===true&&ci.fixtures_passed===true&&ci.charpoly_fixtures_passed===true);
 check("post_test_fix_fmt_pass",ci.just_fix_exit_code===0&&ci.just_fmt_exit_code===0);
 check("single_post_test_source",JSON.stringify(ci.source_changes)===JSON.stringify(["codex-rs/hepta-neuron/src/head_charpoly_psd_math.rs"]));
 check("binary_ci_before_after",ci.binary_sha256===binary&&ci.binary_sha256_after_fixtures===binary);
 const fixtureCounts={};
 for(const [label,r,pos,neg] of [["legacy",old,5,6],["charpoly",proofless,5,8]]) {
  check(label+"_binary_binding",r.binary_sha256_before===binary&&r.binary_sha256_after===binary&&r.binary_unchanged===true);
  check(label+"_source_binding",r.source_commit_claim===full.source_commit);
  check(label+"_all_passed",r.all_passed===true);
  check(label+"_manifest_binding",archiveManifest.actual_input_pins.includes(r.manifest_sha256));
  const positives=r.receipts.filter(i=>i.expected_exit===0),negatives=r.receipts.filter(i=>i.expected_exit===1);
  check(label+"_counts",positives.length===pos&&negatives.length===neg&&r.receipts.length===pos+neg);
  for(const item of r.receipts)check(label+"_"+item.input,item.passed===true&&item.returncode===item.expected_exit&&(!item.checks||Object.values(item.checks).every(x=>x===true)));
  fixtureCounts[label]={positive:pos,negative:neg,total:pos+neg};
 }
 check("old_runner_unchanged_during_run",hash(oldRunner).hex===proofless.runner_sha256&&hash(oldRunner).hex===ci.charpoly_runner_sha256);
 const oldPart='if "stderr_contains" in item:\n                    checks["expected_rejection_stage"] = item["stderr_contains"]';
 const newPart='rejection_stage = item.get("stderr_contains")\n                if item.get("purpose") in {"forbidden_exact_witness", "forbidden_null_transform"}:\n                    rejection_stage = "charpoly profile does not accept PSD witness fields"\n                if rejection_stage:\n                    checks["expected_rejection_stage"] = rejection_stage';
 check("strict_runner_only_adds_two_rejection_stage_checks",oldRunner.split(oldPart).length===2&&strictRunner===oldRunner.replace(oldPart,newPart));
 for(const input of ["reject_forbidden_exact_witness.json","reject_forbidden_null_transform.json"]){
  const item=proofless.receipts.find(r=>r.input===input);
  check(input+"_additional_rejection_stage_readback",item.returncode===1&&item.stderr==='Error: "charpoly profile does not accept PSD witness fields"\n'&&item.stdout_sha256===hash("").hex);
 }
 const oldExpr="width * entry_exponent + width + (width * ceil_log_width + 1) / 2";
 const newExpr="width * entry_exponent + width + (width * ceil_log_width).div_ceil(2)";
 check("only_exact_source_replacement",before.split(oldExpr).length===2&&after===before.replace(oldExpr,newExpr));
 check("source_bounds_precede_bound_computation",after.includes("const MAX_WIDTH: usize = 65;")&&after.includes("if !(1..=MAX_WIDTH).contains(&width) || gram.len() != width * width"));
 check("postfix_raw_source_matches_git_blob_content",fget(full.original_qualification_files,"/post-test-source/codex-rs/hepta-neuron/src/head_charpoly_psd_math.rs").text===after);
 const patch=fget(full.original_qualification_files,"/post-test-source.patch");
 check("patch_binding",patch.sha256===ci.source_patch_sha256);
 check("archive_matches_source_and_binary",archiveManifest.tested_source_commit===full.source_commit&&archiveManifest.tested_binary_sha256===binary);
 check("archive_manifest_unique_names",new Set(archiveManifest.files.map(f=>f.file)).size===archiveManifest.files.length);
 return {
  schema:"hepta.pft.native-post-fix-root-acceptance.v1",
  accepted:true,
  disposition:"Actual pinned native tests and fixtures passed; the sole post-test source replacement is accepted by bounded integer equivalence review. Historical helper failure remains unchanged.",
  tested_source_commit:full.source_commit,tested_source_tree:full.source_tree,tested_binary_sha256:binary,
  tested_core_source_blob:"4bf405a217fe01df126c82915f977169a3301953",accepted_core_source_blob:"714b98c23691bf6acee5dbca2af4f38326854dfa",
  equivalence:{old_expression:oldExpr,new_expression:newExpr,domain:"width is u32 after validation in 1..=65; ceil_log_width <= 7; product <=455; product+1 <=456, no unsigned overflow; (k+1)/2=ceil(k/2)",tests_after_fix_repeated:false},
  actual_test_counts:{crate:372,explicit_example:10,skipped:0,fixtures:fixtureCounts},
  historical_helper_result_rewritten:false,
  strict_runner_review:{old_blob:"be894e479da5817f299e5fcb59e7f6ea82327c84",accepted_blob:"396c9d968a5a4dc4bf7a6c43e0eab1a1991de270",new_runner_executed:false,two_additional_predicates_verified_from_original_receipts:true},
  raw_original_files_verified:allFiles.length,
  output_archive:{git_blob:"beff42cfed8e2daf01fd16c22df99ebe0e22fbba",sha256:"a3ec4c6ec8b17f3da523725a08e4349464101249c34947ab2b98eb6301c6d6bf",bytes:208487,manifest_blob:"1229a2ac118ba3483545290458d655c1d435abd3",listed_payload_files:archiveManifest.files.length,listed_payload_bytes:archiveManifest.files.reduce((n,f)=>n+f.bytes,0),archive_binary_digest_rechecked_by_root:false},
  timing_scope:{release_paired_core_benchmark_is_separate:true,debug_process_single_observation_width64_seconds:{legacy:old.receipts.find(r=>r.input==="pythia_width_64.json").elapsed_ns/1e9,charpoly:proofless.receipts.find(r=>r.input==="pythia_width_64.json").elapsed_ns/1e9},end_to_end_speedup_established:false},
  scope:{github_workflow_pass_claimed:false,new_model_forward:false,task_quality_measured:false,physical_decentralization_measured:false,receiver_psd_verification_establishes_source_truth:false},
  independent_review_execution:"functions JavaScript V8, original Git blobs read back; not a native test rerun",
  checks_passed:checks.length,checks
 };
}
export function verifyNativeGate(payload) { return reviewNativeGate(payload, sha256); }
