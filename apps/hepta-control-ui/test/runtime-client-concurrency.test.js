import assert from "node:assert/strict";
import test from "node:test";
import { RuntimeClient } from "../src/runtime-client.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const endpoint = { endpointId: "runtime.1", protocolVersion: 1, manifestDigest: D1 };
const operation = { operationId: "operation.1", semanticDigest: D3, displayedRevision: 2 };

function deferred() {
  let resolve;
  const promise = new Promise((done) => { resolve = done; });
  return { promise, resolve };
}
function observation() {
  return { authenticated: true, sessionId: "session.1", connectionGeneration: 1, protocolVersion: 1 };
}
function snapshot(revision = 2) {
  return { sessionId: "session.1", connectionGeneration: 1, generation: 1, revision, digest: D2, modules: [] };
}
function acknowledgement(input) {
  return { accepted: true, operationId: input.operationId, semanticDigest: input.semanticDigest };
}
async function connected(overrides = {}) {
  const io = {
    async connect() { return observation(); },
    async request(_method, input) { return acknowledgement(input); },
    async close() {},
    ...overrides,
  };
  const client = new RuntimeClient({ transport: io });
  await client.connect(endpoint);
  client.applySnapshot(snapshot());
  return { client, io };
}

test("concurrent identical submissions reserve once and share the result", async () => {
  const gate = deferred();
  const started = deferred();
  let calls = 0;
  const { client } = await connected({
    async request(_method, input) {
      calls += 1;
      started.resolve();
      await gate.promise;
      return acknowledgement(input);
    },
  });
  const first = client.submitRequest(operation);
  const second = client.submitRequest(operation);
  assert.equal(client.readView().pending, 1);
  await started.promise;
  assert.equal(calls, 1);
  await assert.rejects(client.requestStop(operation), /changed semantics/);
  await assert.rejects(client.submitRequest({ ...operation, semanticDigest: D1 }), /changed semantics/);
  gate.resolve();
  const [one, two] = await Promise.all([first, second]);
  assert.strictEqual(one, two);
  assert.equal(one.status, "pending");
});

test("pending capacity includes attempts whose transport has not completed", async () => {
  const gate = deferred();
  let calls = 0;
  const { client } = await connected({
    async request(_method, input) {
      calls += 1;
      await gate.promise;
      return acknowledgement(input);
    },
  });
  const attempts = Array.from({ length: 1024 }, (_, index) =>
    client.submitRequest({ ...operation, operationId: "operation." + index }),
  );
  assert.equal(client.readView().pending, 1024);
  await assert.rejects(
    client.submitRequest({ ...operation, operationId: "operation.extra" }),
    /capacity is exhausted/,
  );
  assert.equal(calls, 1024);
  gate.resolve();
  await Promise.all(attempts);
});

test("response loss remains tracked and a retry does not redispatch", async () => {
  let calls = 0;
  const { client } = await connected({
    async request() { calls += 1; throw new Error("response lost"); },
  });
  await assert.rejects(client.submitRequest(operation), /response lost/);
  assert.equal(client.readView().pending, 1);
  await assert.rejects(client.submitRequest(operation), /response lost/);
  assert.equal(calls, 1);
  const terminal = client.reconcile({
    ...operation, status: "succeeded", terminalObserved: true, outcomeDigest: D2,
  });
  assert.equal(client.readView().pending, 0);
  assert.strictEqual(await client.submitRequest(operation), terminal);
  assert.equal(calls, 1);
});

test("close clears local connection even if transport cleanup rejects", async () => {
  let calls = 0;
  const { client } = await connected({
    async request() { calls += 1; },
    async close() { throw new Error("cleanup unavailable"); },
  });
  await assert.rejects(client.close(), /cleanup unavailable/);
  assert.throws(() => client.readView(), /not connected/);
  await assert.rejects(client.submitRequest(operation), /not connected/);
  assert.equal(calls, 0);
});

test("a late connection cannot reactivate a closed client", async () => {
  const gate = deferred();
  let cleanup = 0;
  const client = new RuntimeClient({
    transport: {
      async connect() { return gate.promise; },
      async request(_method, input) { return acknowledgement(input); },
      async close() { cleanup += 1; },
    },
  });
  const connecting = client.connect(endpoint);
  await assert.rejects(client.connect(endpoint), /already connected or connecting/);
  await client.close();
  gate.resolve(observation());
  await assert.rejects(connecting, /closed before adoption/);
  assert.equal(cleanup, 1);
  assert.throws(() => client.readView(), /not connected/);
  await client.connect(endpoint);
  assert.equal(client.readView().stale, true);
});

test("closing before dispatch releases the reservation without a request", async () => {
  let calls = 0;
  const { client } = await connected({
    async request(_method, input) { calls += 1; return acknowledgement(input); },
  });
  const attempt = client.submitRequest(operation);
  const closing = client.close();
  await assert.rejects(attempt, /changed before request dispatch/);
  await closing;
  assert.equal(calls, 0);
  await client.connect(endpoint);
  assert.equal(client.readView().pending, 0);
});

test("a changed snapshot before dispatch requires a new reviewed request", async () => {
  let calls = 0;
  const { client } = await connected({
    async request(_method, input) { calls += 1; return acknowledgement(input); },
  });
  const attempt = client.submitRequest(operation);
  client.applySnapshot(snapshot(3));
  await assert.rejects(attempt, /changed before request dispatch/);
  assert.equal(calls, 0);
  assert.equal(client.readView().pending, 0);
});

test("a response arriving after close retains the unresolved operation", async () => {
  const gate = deferred();
  const started = deferred();
  const { client } = await connected({
    async request(_method, input) {
      started.resolve();
      await gate.promise;
      return acknowledgement(input);
    },
  });
  const attempt = client.submitRequest(operation);
  await started.promise;
  await client.close();
  gate.resolve();
  await assert.rejects(attempt, /session changed during request/);
  await client.connect(endpoint);
  client.applySnapshot(snapshot());
  assert.equal(client.readView().pending, 1);
  client.reconcile({ ...operation, status: "failed", terminalObserved: true, outcomeDigest: D2 });
  assert.equal(client.readView().pending, 0);
});

test("terminal reconciliation wins over a later acknowledgement and stays stable", async () => {
  const gate = deferred();
  const started = deferred();
  let calls = 0;
  const { client } = await connected({
    async request(_method, input) {
      calls += 1;
      started.resolve();
      await gate.promise;
      return acknowledgement(input);
    },
  });
  const attempt = client.submitRequest(operation);
  await started.promise;
  const observed = { ...operation, status: "succeeded", terminalObserved: true, outcomeDigest: D2 };
  const terminal = client.reconcile(observed);
  gate.resolve();
  assert.strictEqual(await attempt, terminal);
  assert.equal(client.readView().pending, 0);
  assert.strictEqual(client.reconcile(observed), terminal);
  assert.strictEqual(await client.submitRequest(operation), terminal);
  assert.equal(calls, 1);
  assert.throws(() => client.reconcile({ ...observed, status: "failed" }), /terminal operation observation changed/);
});
