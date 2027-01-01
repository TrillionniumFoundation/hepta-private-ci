"use strict";

// Decode only a returned MCP envelope. This function never calls a tool,
// retries an operation, assigns an artifact reference or resolves a server job.
class HiaTransportOutcomeUnknown extends Error {
  constructor(reason) {
    super(reason);
    this.name = "HiaTransportOutcomeUnknown";
    this.reason = reason;
    this.serverOutcome = "UNKNOWN";
    this.retryAllowed = false;
  }
}

function decodeHiaResponseEnvelopeV1(raw) {
  const object = x => x !== null && typeof x === "object" && !Array.isArray(x);
  const unknown = reason => { throw new HiaTransportOutcomeUnknown(reason); };
  if (!object(raw)) unknown("MCP_ENVELOPE_NOT_OBJECT");
  // An MCP error is not a typed application rejection. Even an accompanying
  // structured payload cannot turn the failed transport into a success here.
  if (raw.isError === true) unknown("MCP_TOOL_ERROR");
  if (raw.isError !== undefined && typeof raw.isError !== "boolean") {
    unknown("MCP_ERROR_FLAG_INVALID");
  }
  let value;
  if (Object.prototype.hasOwnProperty.call(raw, "structuredContent")) {
    value = raw.structuredContent;
  } else {
    const texts = Array.isArray(raw.content)
      ? raw.content.filter(x => object(x) && x.type === "text") : [];
    if (texts.length !== 1 || typeof texts[0].text !== "string") {
      unknown("MCP_JSON_TEXT_MISSING_OR_AMBIGUOUS");
    }
    try { value = JSON.parse(texts[0].text); }
    catch (_) { unknown("MCP_JSON_TEXT_INVALID"); }
  }
  if (!object(value)) unknown("MCP_PAYLOAD_NOT_OBJECT");
  // The existing application-level contract, identity and outcome checks remain
  // mandatory. A decoded object alone does not establish success or authority.
  return value;
}

module.exports = { decodeHiaResponseEnvelopeV1, HiaTransportOutcomeUnknown };
