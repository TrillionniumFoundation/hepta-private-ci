// Exercise the production UI value bridge with an in-memory denial-only port.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const { createAuthorityFreeAgentdBridge } = await import(pathToFileURL(process.argv[2]).href);
const inputs = JSON.parse(readFileSync(0, "utf8"));
const sha = (x) => createHash("sha256").update(JSON.stringify(x)).digest("hex");
let rejected = 0;
let mismatches = 0;
let forwarded = 0;
for (const [i, record] of inputs.entries()) {
  const digest = sha(record);
  const moduleId = "local.synthetic.cell";
  const generation = record.generation;
  const bridge = createAuthorityFreeAgentdBridge({
    readRuntime() {
      return { moduleId, generation, lifecycle: "unavailable", revision: 1,
        stateDigest: digest, ready: false, authorityGranted: false, directStoreWrite: false };
    },
    submitProposal(p) {
      ++forwarded;
      assert.equal(p.action, "request_reconcile");
      assert.equal(sha(p.payload), p.payloadDigest);
      assert.equal(p.payloadDigest, digest);
      assert.equal(p.payload.uncalibrated, true);
      assert.equal(p.payload.abstain, true);
      assert.ok(Object.isFrozen(p.payload));
      return {
        scopeId: p.scopeId, operationId: p.operationId, payloadDigest: digest,
        status: "rejected", observedResourceRevision: 1, observedBodyGeneration: generation,
        observedAuthorityEpoch: 1, message: "OFFLINE_FIXTURE_DENY_ALL",
      };
    },
  });
  const request = {
    scopeId: "offline.deny", operationId: "probe." + i, subjectId: moduleId,
    clientRequestId: "local." + i, payloadDigest: digest, payload: record,
    expectedResourceRevision: 1, expectedBodyGeneration: generation,
    expectedAuthorityEpoch: 1, action: "request_reconcile",
  };
  const view = bridge.readRuntime({ moduleId, expectedGeneration: generation });
  assert.ok(!view.authorityGranted && !view.directStoreWrite && !view.ready);
  assert.throws(() => bridge.readRuntime({ moduleId, expectedGeneration: generation+1 }), /stale/);
  assert.throws(() => bridge.submitProposal({ ...request, finalUse: false }), /forbidden/);
  mismatches += 2;
  const receipt = bridge.submitProposal(request);
  assert.equal(receipt.status, "rejected");
  assert.equal(receipt.exposesDeliveryIdentity, false);
  ++rejected;
}
assert.equal(forwarded, rejected);
console.log(JSON.stringify({ forwarded_to_denial_fixture: forwarded, rejected,
  preflight_refusals: mismatches, external_dispatches: 0, receipts_published: 0 }));
