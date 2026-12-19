import {
  digest,
  positiveInteger,
  requireRecord,
  stableId,
} from "./runtime-contract.js";

// This function is fed only by the host's matched in-memory/durable entry.
// It never admits a new identity or manufactures a FinalUse witness.
export function retainedOperationObservation(value) {
  const stored = requireRecord(value, "stored Browser operation");
  if (stored.kind !== "BrowserStoredOperationV1") {
    throw new TypeError("stored Browser operation kind is unsupported");
  }
  const record = Object.freeze({
    kind: "BrowserStoredOperationV1",
    profileId: stableId(stored.profileId, "stored profileId"),
    principalId: stableId(stored.principalId, "stored principalId"),
    profileGeneration: positiveInteger(
      stored.profileGeneration,
      "stored profileGeneration",
    ),
    operationId: stableId(stored.operationId, "stored operationId"),
    requestDigest: digest(stored.requestDigest, "stored requestDigest"),
    finalPayloadDigest: digest(
      stored.finalPayloadDigest,
      "stored finalPayloadDigest",
    ),
    semanticDigest: digest(stored.semanticDigest, "stored semanticDigest"),
    authorityEpoch: positiveInteger(
      stored.authorityEpoch,
      "stored authorityEpoch",
    ),
    verifiedUseTokenWitnessDigest: digest(
      stored.verifiedUseTokenWitnessDigest,
      "stored verifiedUseTokenWitnessDigest",
    ),
  });
  const receipt = requireRecord(stored.receipt, "stored Browser receipt");
  if (
    receipt.kind !== "BrowserEffectObservationV1" ||
    receipt.profileId !== record.profileId ||
    receipt.operationId !== record.operationId ||
    receipt.semanticDigest !== record.semanticDigest
  ) {
    throw new TypeError(
      "stored Browser receipt does not bind the original operation",
    );
  }
  if (receipt.terminalObserved === true) {
    if (receipt.status !== "succeeded" && receipt.status !== "failed") {
      throw new TypeError("stored Browser terminal status is invalid");
    }
    digest(receipt.outcomeDigest, "stored outcomeDigest");
  } else if (
    receipt.terminalObserved !== false ||
    receipt.status !== "indeterminate" ||
    receipt.outcomeDigest !== null
  ) {
    throw new TypeError("stored Browser pending observation is invalid");
  }
  for (const field of [
    "networkAuthority",
    "filesystemAuthority",
    "credentialExportAuthority",
  ]) {
    if (receipt[field] !== false) {
      throw new TypeError("stored Browser observation cannot grant authority");
    }
  }
  return Object.freeze({ record, receipt });
}
