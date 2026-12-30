import assert from "node:assert/strict";
import {
  appendFile,
  mkdtemp,
  open,
  readFile,
  rm,
  truncate,
  utimes,
  writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

import { FileBrowserOperationJournal } from "../src/journal.js";

async function fixture(t, payload = "") {
  const root = await mkdtemp(join(tmpdir(), "hepta-journal-bounded-read-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const path = join(root, "operations.jsonl");
  const record = {
    profileId: "profile.1",
    generation: 1,
    operationId: "operation.1",
    requestDigest: "1".repeat(64),
    semanticDigest: "2".repeat(64),
    status: "indeterminate",
    terminalObserved: false,
    outcomeDigest: null,
    payload,
  };
  const journal = new FileBrowserOperationJournal(path);
  await journal.recordDispatch(record);
  const bytes = await readFile(path);
  const probe = await open(path, "r");
  const prototype = Object.getPrototypeOf(probe);
  await probe.close();
  return { path, record, bytes, prototype, journal };
}

function mutateAfterInitialStat(t, prototype, mutation) {
  const stat = prototype.stat;
  let mutated = false;
  t.mock.method(prototype, "stat", async function (...args) {
    const info = await stat.apply(this, args);
    if (!mutated && info.isFile()) {
      mutated = true;
      await mutation();
    }
    return info;
  });
}

test("bounded journal reads preserve a large record across short reads", async (t) => {
  const { record, prototype, journal } = await fixture(t, "x".repeat(150_000));
  const read = prototype.read;
  let reads = 0;
  t.mock.method(prototype, "read", async function (buffer, offset, length, position) {
    reads += 1;
    assert.ok(length <= 64 * 1024);
    return read.call(this, buffer, offset, Math.min(length, 2_560), position);
  });
  assert.deepEqual(
    await journal.getOperation("profile.1", 1, "operation.1"),
    record,
  );
  assert.ok(reads > 1);
});

test("journal replay rejects valid records appended after its initial size check", async (t) => {
  const { path, bytes, prototype, journal } = await fixture(t);
  mutateAfterInitialStat(t, prototype, () => appendFile(path, bytes));
  await assert.rejects(
    journal.getOperation("profile.1", 1, "operation.1"),
    /changed during bounded reading/,
  );
  assert.deepEqual(await readFile(path), Buffer.concat([bytes, bytes]));
});

test("journal replay rejects a file truncated after its initial size check", async (t) => {
  const { path, prototype, journal } = await fixture(t);
  mutateAfterInitialStat(t, prototype, () => truncate(path, 0));
  await assert.rejects(
    journal.listOperations("profile.1", 1),
    /changed during bounded reading/,
  );
  assert.equal((await readFile(path)).length, 0);
});

test("journal replay rejects a same-size rewrite observed through retained-handle metadata", async (t) => {
  const { path, bytes, prototype, journal } = await fixture(t);
  mutateAfterInitialStat(t, prototype, async () => {
    await writeFile(path, bytes);
    await utimes(path, 20, 20);
  });
  await assert.rejects(
    journal.getOperation("profile.1", 1, "operation.1"),
    /changed during bounded reading/,
  );
  assert.deepEqual(await readFile(path), bytes);
});

test("an endlessly growing journal reader stops after one overflow byte", async (t) => {
  const { bytes, prototype, journal } = await fixture(t);
  let returned = 0;
  t.mock.method(prototype, "read", async function (buffer, offset, length, position) {
    assert.equal(position, returned);
    assert.ok(length > 0 && length <= 64 * 1024);
    buffer.fill(0, offset, offset + length);
    returned += length;
    return { bytesRead: length, buffer };
  });
  await assert.rejects(
    journal.listOperations("profile.1", 1),
    /changed during bounded reading/,
  );
  assert.equal(returned, bytes.length + 1);
});

test("a journal beyond the existing capacity limit is rejected before reading", async (t) => {
  const { path, prototype, journal } = await fixture(t);
  await truncate(path, 64 * 1024 * 1024 + 1);
  let reads = 0;
  t.mock.method(prototype, "read", async function () {
    reads += 1;
    throw new Error("oversized journal must not be read");
  });
  await assert.rejects(
    journal.listOperations("profile.1", 1),
    /not a bounded regular file/,
  );
  assert.equal(reads, 0);
});

test("a bounded read failure is preserved when closing the same handle also fails", async (t) => {
  const { prototype, journal } = await fixture(t);
  const primary = Object.assign(new Error("injected bounded read failure"), {
    code: "EIO",
  });
  let closes = 0;
  t.mock.method(prototype, "read", async function () {
    const close = this.close;
    t.mock.method(this, "close", async function () {
      await close.call(this);
      closes += 1;
      throw new Error("injected close failure");
    });
    throw primary;
  });
  await assert.rejects(
    journal.getOperation("profile.1", 1, "operation.1"),
    (error) => error === primary,
  );
  assert.equal(closes, 1);
});
