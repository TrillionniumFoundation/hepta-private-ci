import {
  canonicalOrigin,
  digest,
  positiveInteger,
  requireRecord,
} from "./runtime-contract.js";
import { canonicalWorkerJson, workerPayloadDigest } from "./worker-protocol.js";

const SNAPSHOT_SCHEMA = "hepta.browser.observation-snapshot.v1";
const MAX_SEMANTIC_OBSERVATION_BYTES = 262_144;
const SEMANTIC_FIELDS = [
  "observationRevision",
  "physicalDocumentDigest",
  "semanticDigest",
  "semanticObservation",
];
const UTF8 = new TextEncoder();

function freezeTree(value) {
  if (value !== null && typeof value === "object") {
    for (const child of Object.values(value)) freezeTree(child);
    Object.freeze(value);
  }
  return value;
}

export function normalizePageObservation(observed, state, observationBudget) {
  const pageGeneration = positiveInteger(observed.pageGeneration, "pageGeneration");
  const documentDigest = digest(observed.documentDigest, "documentDigest");
  const origin = canonicalOrigin(observed.origin);
  const semantic = SEMANTIC_FIELDS.some((name) => Object.hasOwn(observed, name));
  if (!semantic) {
    if (state.observationRevision > 0) {
      throw new TypeError("semantic observation cannot downgrade to a legacy observation");
    }
    if (pageGeneration <= state.pageGeneration) {
      throw new TypeError("page generation did not advance");
    }
    return Object.freeze({ pageGeneration, documentDigest, origin });
  }
  if (pageGeneration < state.pageGeneration) {
    throw new TypeError("physical page generation regressed");
  }
  if (origin !== observed.origin) {
    throw new TypeError("semantic observation origin must be canonical");
  }
  const observationRevision = positiveInteger(
    observed.observationRevision,
    "observationRevision",
  );
  if (observationRevision <= state.observationRevision) {
    throw new TypeError("observation revision did not advance");
  }
  const physicalDocumentDigest = digest(
    observed.physicalDocumentDigest,
    "physicalDocumentDigest",
  );
  if (
    pageGeneration === state.pageGeneration &&
    state.physicalDocumentDigest !== null &&
    physicalDocumentDigest !== state.physicalDocumentDigest
  ) {
    throw new TypeError("physical document changed without a page generation");
  }
  requireRecord(observed.semanticObservation, "semanticObservation");
  const encoded = canonicalWorkerJson(observed.semanticObservation);
  if (
    UTF8.encode(encoded).byteLength >
    Math.min(observationBudget, MAX_SEMANTIC_OBSERVATION_BYTES)
  ) {
    throw new TypeError("semanticObservation exceeds the admitted observation budget");
  }
  const semanticObservation = freezeTree(JSON.parse(encoded));
  const semanticDigest = digest(observed.semanticDigest, "semanticDigest");
  if (workerPayloadDigest(semanticObservation) !== semanticDigest) {
    throw new TypeError("semantic observation digest mismatch");
  }
  if (
    workerPayloadDigest({
      schema: SNAPSHOT_SCHEMA,
      origin,
      pageGeneration,
      physicalDocumentDigest,
      observationRevision,
      semanticDigest,
    }) !== documentDigest
  ) {
    throw new TypeError("observation snapshot document digest mismatch");
  }
  return Object.freeze({
    pageGeneration,
    documentDigest,
    origin,
    physicalDocumentDigest,
    observationRevision,
    semanticDigest,
    semanticObservation,
  });
}
