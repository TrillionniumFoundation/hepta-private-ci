// Post-hoc replay adapter; this complete adapter has not been executed.
// Concatenate the four unchanged session helpers before this file.
// Supply exactly seven pinned Uint8Array values keyed by the declared filenames.
function replaySavedPixelMath(fileBytes) {
  const plan = {"schema":"ndu.saved-pixel.math-replay-inputs.v1","source_original_root":"/home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-result-282018167c22-v1/result_v1","expected_file":"EXACT_CHECKS.json","expected_pin":{"bytes":21888,"sha256":"4fca3e7446d0b505b4bd08a88dbc10187f9eb29137f848965941f05dd03e95a8","lines":1},"expected_path":"/home/qian-qi/.cache/ndu-e96-saved-pixel-decomposition-independent-review-282018167c22-v1/actual_v1/EXACT_CHECKS.json","studies":[{"seed":7103,"k":2,"diagnostic":"S7103_k2_DIAGNOSTIC.json","diagnostic_pin":{"bytes":1269739,"sha256":"146bfb877daa32609a64f4356f4c1ddeb6bdb02c7ad484d148db176d118b61d1"},"gzip":"S7103_k2_ROWS.jsonl.gz","gzip_pin":{"bytes":460252,"sha256":"938b9a11966fa2c2afab0b74c017133651bda7255de53507e89e16426dde70ee"},"decoded":{"compressed_bytes":460252,"raw_bytes":2403558,"crc32":"5ff432b5","blocks":1025,"huffman_symbols":529253,"sha256":"47d0bbcf4038951e1071b02ef96a2dbd3052cf0a0869d2d971e81ef9d7565f9f"}},{"seed":8207,"k":3,"diagnostic":"S8207_k3_DIAGNOSTIC.json","diagnostic_pin":{"bytes":1266632,"sha256":"26841b130042d13f91ab26141b1ddac5384229c92f24c31797176767ac871cb7"},"gzip":"S8207_k3_ROWS.jsonl.gz","gzip_pin":{"bytes":457116,"sha256":"2bfec11cfa2a7b73606f18be91cc0ff97b2a85c84c2b6fc0fafd20150c564309"},"decoded":{"compressed_bytes":457116,"raw_bytes":2397394,"crc32":"59d00d50","blocks":1025,"huffman_symbols":525937,"sha256":"8fbb0f44bd6b25bc1dcb1581c14454f6db222714a508f8a3b358aaaf6db77da3"}},{"seed":9301,"k":2,"diagnostic":"S9301_k2_DIAGNOSTIC.json","diagnostic_pin":{"bytes":1265213,"sha256":"ccce86e4d889d776acdb59b33f828b958abff93f61e68574e7cff46d35b24832"},"gzip":"S9301_k2_ROWS.jsonl.gz","gzip_pin":{"bytes":459656,"sha256":"327d2f0b00c228dd3565efdaa559d6054cec5f3d2a261899a577dde14b009238"},"decoded":{"compressed_bytes":459656,"raw_bytes":2402667,"crc32":"e272def3","blocks":1025,"huffman_symbols":528979,"sha256":"7099a3597a63f2b67d4c264a5154bbc249330b2ff40098081041ddae70f86a1f"}}]};
  const names=[plan.expected_file,...plan.studies.flatMap(s=>[s.diagnostic,s.gzip])].sort();
  need(fileBytes&&typeof fileBytes==="object"&&!Array.isArray(fileBytes),"replay_byte_map");
  need(eq(Object.keys(fileBytes).sort(),names),"exact_seven_replay_inputs");
  function checked(name,pin) {
    const bytes=fileBytes[name];
    need(bytes instanceof Uint8Array&&bytes.length===pin.bytes,"replay_input_bytes:"+name);
    need(sha256(bytes)===pin.sha256,"replay_input_sha:"+name);
    return bytes;
  }
  function exactOnly(value) {
    if(value===null||typeof value!=="object")return value;
    if(Array.isArray(value))return value.map(exactOnly);
    return Object.fromEntries(Object.entries(value).filter(([key])=>!key.includes("display"))
      .map(([key,item])=>[key,exactOnly(item)]));
  }
  const expected=losslessJSON(checked(plan.expected_file,plan.expected_pin)).value;
  need(expected.schema==="ndu.saved-pixel.actual-independent-mathematical-review.v1"
    &&Array.isArray(expected.studies)&&expected.studies.length===3,"expected_review_schema");
  const context={losslessJSON,utf8,eq};
  const studies=[];
  for(const s of plan.studies) {
    const diagnostic=losslessJSON(checked(s.diagnostic,s.diagnostic_pin)).value;
    const decoded=inflateGzip(checked(s.gzip,s.gzip_pin),s.decoded.raw_bytes);
    need(sha256(decoded.bytes)===s.decoded.sha256,"decoded_rows_sha");
    const {sha256:rawSHA,...expectedDecode}=s.decoded;
    need(eq(decoded.stats,expectedDecode),"decoded_member_statistics");
    const review=reviewPixelRows(s.seed,s.k,diagnostic,utf8text(decoded.bytes),context);
    const additional=pixelExtraChecks(diagnostic,review);
    const prior=expected.studies.find(x=>x.review.seed===s.seed&&x.review.k===s.k);
    need(prior&&eq(exactOnly({review,additional}),exactOnly(prior)),"exact_replay_comparison");
    studies.push({review,additional,decode:decoded.stats,raw_sha256:rawSHA});
  }
  return {schema:"ndu.saved-pixel.math-replay-return.v1",
    mathematical_comparison_complete:true,studies,
    original_H_reexecuted:false,metadata_audit_reexecuted:false,
    new_NPZ_model_AD_LP_exp_log_calls:0,
    display_numbers_excluded_from_exact_acceptance:true};
}
