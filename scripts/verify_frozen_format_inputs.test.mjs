import assert from "node:assert/strict";
import {
  copyFileSync,
  lstatSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  renameSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import {
  frozenFormatInput,
  verifyFrozenFormatInputs,
} from "./verify_frozen_format_inputs.mjs";

const repository = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const archive = "research/wsp_grpo_fcs_public_aggregate_20261221_0b80";
const manifestPath = archive + "/PINNED_SOURCE_IDENTITIES.json";

function fixture(context) {
  const root = mkdtempSync(join(tmpdir(), "hepta-frozen-format-"));
  context.after(() => rmSync(root, { recursive: true, force: true }));
  const manifest = JSON.parse(
    readFileSync(join(repository, manifestPath), "utf8"),
  );
  for (const path of [
    ".prettierignore",
    manifestPath,
    ...manifest.files.map((entry) => archive + "/vendor/" + entry.path),
  ]) {
    const target = join(root, path);
    mkdirSync(dirname(target), { recursive: true });
    copyFileSync(join(repository, path), target);
  }
  return root;
}

test("all sixteen original upstream inputs pass", (context) => {
  assert.equal(verifyFrozenFormatInputs(fixture(context)), 16);
});

test("same-size data changes fail despite the formatter ignore", (context) => {
  const root = fixture(context);
  const path = join(root, frozenFormatInput);
  const bytes = readFileSync(path);
  bytes[0] = bytes[0] === 47 ? 32 : 47;
  writeFileSync(path, bytes);
  assert.throws(
    () => verifyFrozenFormatInputs(root),
    /Frozen source bytes changed/,
  );
});

test("editing the manifest cannot bless changed input", (context) => {
  const root = fixture(context);
  const path = join(root, manifestPath);
  writeFileSync(path, readFileSync(path, "utf8") + "\n");
  assert.throws(() => verifyFrozenFormatInputs(root), /Frozen source manifest/);
});

test("a missing upstream input fails", (context) => {
  const root = fixture(context);
  rmSync(join(root, frozenFormatInput));
  assert.throws(() => verifyFrozenFormatInputs(root), /ENOENT/);
});

test("a directory link cannot substitute upstream inputs", (context) => {
  const root = fixture(context);
  const docs = join(root, archive, "vendor/docs");
  const moved = join(root, "moved-docs");
  renameSync(docs, moved);
  symlinkSync(moved, docs, process.platform === "win32" ? "junction" : "dir");
  assert.equal(lstatSync(docs).isSymbolicLink(), true);
  assert.throws(() => verifyFrozenFormatInputs(root), /symbolic link/);
});

test("the formatter exception must identify the single guarded input", (context) => {
  const root = fixture(context);
  const path = join(root, ".prettierignore");
  writeFileSync(
    path,
    readFileSync(path, "utf8").replace(frozenFormatInput, ""),
  );
  assert.throws(() => verifyFrozenFormatInputs(root), /one exact ignore rule/);
});
