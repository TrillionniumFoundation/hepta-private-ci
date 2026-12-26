"use strict";
const marker = "nonlinear_r3:execution_started";
if (load(marker) !== undefined) throw new Error("single_execution_already_started");
const {pin} = Function(load("byte_hash_helper") + ";return{pin};")();
const expected = [
  {
    "name": "ndu_rational_v1.js",
    "blob_sha": "8a735bd822d2e6f08fecffc31048d6222daf7d9f",
    "bytes": 5263,
    "sha256": "b0634db81a743c3ea5f288007eafdfec43267ed00f5a6d57dc678d061e20f32f",
    "lines": 102,
    "reused": true
  },
  {
    "name": "nonlinear_continuation_r3.js",
    "blob_sha": "728868ba040afb3057ba9f57a5305ed80b8bc9a4",
    "bytes": 10422,
    "sha256": "8274589bbd2711657b7d73ecc982bfe0c3dcdeae8a2a8aba5197a8083f07ea6c",
    "lines": 199
  },
  {
    "name": "nonlinear_continuation_cases_r3.js",
    "blob_sha": "d846bc0d72b517565a572f710b3f00921350daf4",
    "bytes": 7282,
    "sha256": "f3d15f195271c755ce3a3de3be3eae99e3abe07063623bec3d154c0961af6a93",
    "lines": 136
  },
  {
    "name": "FIXED_INPUTS.json",
    "blob_sha": "84003d415d4a9e1b0e32f85354fdde628d42b41a",
    "bytes": 28068,
    "sha256": "e44a2d219971d5688acbd93c31664c29d133068687d2f8b0de44e09b8f6dc77b",
    "lines": 1134
  }
];
const texts = {};
for (const e of expected) {
  const s = load("nonlinear_r3:new:" + e.name), p = pin(s);
  if (p.bytes !== e.bytes || p.sha256 !== e.sha256) throw new Error("source_pin_" + e.name);
  texts[e.name] = s;
}
const input = JSON.parse(texts["FIXED_INPUTS.json"]);
const inputCanonical = JSON.stringify(input);
const start = Date.now();
store(marker, {epoch:"NONLINEAR_FIXED_R3",started_ms:start,source_pins:expected,
  authorization:"Root explicitly permits one frozen pure-V8 fixed r3 experiment; no model/host/H/ref"});
let result;
try {
  const run = Function(texts["ndu_rational_v1.js"] + "\n" +
    texts["nonlinear_continuation_r3.js"] + "\n" +
    texts["nonlinear_continuation_cases_r3.js"] + "\nreturn runNonlinearContinuationR3Fixed;")();
  result = run(input);
} catch (error) {
  result = {schema:"hepta.pen-nonlinear-continuation.outer-error.r3",complete:false,
    first_error:{code:"outer_execution_error",message:String(error && error.message || error)}};
}
const elapsed = Date.now() - start;
const resultText = JSON.stringify(result) + "\n";
store("nonlinear_r3:actual:RESULT.json",resultText);
const after = expected.map(e => ({name:e.name,...pin(load("nonlinear_r3:new:" + e.name))}));
const inputUnchanged = JSON.stringify(input) === inputCanonical;
const sourcesUnchanged = expected.every((e,i) => after[i].bytes === e.bytes && after[i].sha256 === e.sha256);
const resultPin = pin(resultText);
const invocation = {
  schema:"hepta.pen-nonlinear-continuation.invocation.r3",
  epoch:"NONLINEAR_FIXED_R3",attempts:1,candidate_entry_calls:1,
  sources:expected,sources_after:after,sources_unchanged:sourcesUnchanged,
  input_object_unchanged:inputUnchanged,result:resultPin,
  result_within_1048576_bytes:resultPin.bytes<=1048576,
  observed_elapsed_ms:elapsed,hard_wall_timer:false,
  accepted_fixed_diagnostics:result.complete===true && inputUnchanged && sourcesUnchanged && resultPin.bytes<=1048576,
  models:0,H:0,host:0,HIA:0,ref_writes:0,old_r2_calls:0,
  physical_price:null,no_automatic_retry:true
};
store("nonlinear_r3:actual:INVOCATION.json",JSON.stringify(invocation,null,2)+"\n");
text({result_pin:resultPin,complete:result.complete,first_error:result.first_error,
  summary:result.summary||null,elapsed_ms_observed:elapsed,accepted_fixed_diagnostics:invocation.accepted_fixed_diagnostics});
