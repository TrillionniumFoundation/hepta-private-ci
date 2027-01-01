"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const crypto = require("node:crypto");
const { decodeHiaResponseEnvelopeV1, HiaTransportOutcomeUnknown } = require("./response_envelope_guard.js");

const actualBytes = fs.readFileSync(__dirname + "/FIRST_RPC_RESPONSE_V1.json");
assert.equal(actualBytes.length, 218);
assert.equal(crypto.createHash("sha256").update(actualBytes).digest("hex"),
  "2ee6a387ec2ddf31d94d2e8600bbc98c63e33e930a7935976b5766a6f33816ce");
const actual = JSON.parse(actualBytes.toString("utf8"));
const cases = [
  ["saved_actual_timeout", actual, "MCP_TOOL_ERROR"],
  ["error_over_structured_payload", {isError:true, structuredContent:{ok:true}}, "MCP_TOOL_ERROR"],
  ["plain_non_json", {content:[{type:"text",text:"MCP request timed out"}]}, "MCP_JSON_TEXT_INVALID"],
  ["ambiguous_text", {content:[{type:"text",text:"{}"},{type:"text",text:"{}"}]}, "MCP_JSON_TEXT_MISSING_OR_AMBIGUOUS"],
  ["missing_text", {content:[]}, "MCP_JSON_TEXT_MISSING_OR_AMBIGUOUS"],
  ["array_payload", {structuredContent:[]}, "MCP_PAYLOAD_NOT_OBJECT"],
  ["null_payload", {structuredContent:null}, "MCP_PAYLOAD_NOT_OBJECT"],
  ["boolean_payload", {content:[{type:"text",text:"true"}]}, "MCP_PAYLOAD_NOT_OBJECT"],
  ["bad_error_flag", {isError:"false",structuredContent:{}}, "MCP_ERROR_FLAG_INVALID"],
  ["non_object_envelope", null, "MCP_ENVELOPE_NOT_OBJECT"],
];
const results = [];
for (const [name, raw, reason] of cases) {
  const before = JSON.stringify(raw);
  let continuationCalls = 0;
  let caught = null;
  try { decodeHiaResponseEnvelopeV1(raw); continuationCalls += 1; }
  catch (error) { caught = error; }
  assert(caught instanceof HiaTransportOutcomeUnknown);
  assert.equal(caught.reason, reason);
  assert.equal(caught.serverOutcome, "UNKNOWN");
  assert.equal(caught.retryAllowed, false);
  assert.equal(continuationCalls, 0);
  assert.equal(JSON.stringify(raw), before);
  results.push({name,reason,passed:true,continuation_calls:continuationCalls});
}
for (const [name, envelope, expected] of [
  ["structured_object", {isError:false,structuredContent:{contract:"test",outcome:"pending"}}, {contract:"test",outcome:"pending"}],
  ["json_text_object", {content:[{type:"text",text:'{"contract":"test","outcome":"rejected"}'}]}, {contract:"test",outcome:"rejected"}],
]) {
  const before = JSON.stringify(envelope);
  assert.deepEqual(decodeHiaResponseEnvelopeV1(envelope), expected);
  assert.equal(JSON.stringify(envelope), before);
  results.push({name,passed:true,application_acceptance_claimed:false});
}
console.log(JSON.stringify({schema:"pft.hia-response-envelope.controls.v1",cases:results,
  total:results.length,passed:results.length,actual_saved_envelope_cases:1,
  new_tool_calls:0,new_server_operations:0,original_state_modified:false,
  application_schema_validation_executed:false,scope:"Envelope decoding and fail-stop controls only"},null,2));
