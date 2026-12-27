import {test} from 'node:test';
import assert from 'node:assert/strict';
import {holdOwnerResponse} from '../tools/hold-owner-route-response.mjs';

// Ordinary in-memory route contract only: no browser, CDP, network or faults.
test('owner route preserves the verified response and settles its owned handle once', async () => {
  const pattern = '**/api/hepta/owner-status';
  const records = [], fetched = [], fulfilled = [], removed = [];
  const request = {id: 17};
  const observation = {
    schema: 'hepta.owner-lease-observation.v1', observation: {status: 'not_attached'},
  };
  const response = {status: () => 200, json: async () => observation};
  let registered;
  const page = {
    async route(value, handler) {
      assert.equal(records.length, 1);
      assert.equal(value, pattern);
      registered = handler;
    },
    async unroute(value, handler) {
      assert.equal(value, pattern);
      assert.equal(handler, registered);
      removed.push(handler);
    },
  };
  const route = {
    request: () => request,
    async fetch(options) {
      assert.deepEqual(options, {timeout: 5000});
      fetched.push(request);
      return response;
    },
    async fulfill(options) {
      assert.deepEqual(Object.keys(options), ['response']);
      assert.equal(options.response, response);
      fulfilled.push(response);
    },
    async abort() { assert.fail('ordinary route must not be aborted'); },
  };
  const held = await holdOwnerResponse(page, pattern, value => {
    assert.equal(value, request);
    return value.id;
  }, 'ordinary', {
    verifyResponse: async value => {
      assert.equal(value, response);
      assert.equal(value.status(), 200);
      assert.deepEqual(await value.json(), observation);
    },
    onRecord: record => records.push(record),
  });
  const handling = registered(route);
  await held.ready;
  assert.equal(held.requestId, request.id);
  assert.equal(fetched.length, 1);
  assert.equal(fulfilled.length, 0);
  const first = held.finish();
  assert.equal(held.finish(), first);
  const record = await first;
  await handling;
  assert.equal(record, records[0]);
  assert.equal(record.name, 'ordinary');
  assert.equal(record.mode, 'hold actual gateway response bytes');
  assert.equal(record.lateFulfillReturned, true);
  assert.equal(record.error, undefined);
  assert.equal(record.stageOverflow, 0);
  assert.equal(fulfilled.length, 1);
  assert.equal(removed.length, 1);
  assert.equal(await held.finish(), record);
  assert.equal(removed.length, 1);
  assert.ok(record.stages.every(stage => stage.state === 'completed' && stage.operationSettled === true));
});
