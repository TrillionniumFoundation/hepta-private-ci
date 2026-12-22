const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { execFileSync } = require("node:child_process");
const { isDeepStrictEqual } = require("node:util");

const [yamlPackage, root, beforeRef, ...paths] = process.argv.slice(2);
if (!yamlPackage || !root || !beforeRef || paths.length === 0) {
  throw new Error("usage: node verify_yaml_semantics.cjs YAML_PACKAGE ROOT BEFORE_REF PATH...");
}
const YAML = require(yamlPackage);
const parserVersion = require(path.join(yamlPackage, "package.json")).version;
const canonical = (value) => {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.keys(value).sort().map((key) => [key, canonical(value[key])]),
    );
  }
  return value;
};
const sha256 = (bytes) => crypto.createHash("sha256").update(bytes).digest("hex");
const gitBlob = (bytes) => crypto.createHash("sha1")
  .update(Buffer.from("blob " + bytes.length + "\0")).update(bytes).digest("hex");
const parse = (text, label) => {
  const document = YAML.parseDocument(text, { version: "1.2", uniqueKeys: true });
  if (document.errors.length || document.warnings.length) {
    throw new Error(label + ": " + [...document.errors, ...document.warnings].join("\n"));
  }
  const value = document.toJS();
  if (!Object.prototype.hasOwnProperty.call(value, "on")) {
    throw new Error(label + ": GitHub workflow 'on' must remain a string key");
  }
  return value;
};

const files = [];
for (const relative of paths) {
  const before = execFileSync("git", ["show", beforeRef + ":" + relative], { cwd: root });
  const after = fs.readFileSync(path.join(root, relative));
  const beforeValue = parse(before.toString("utf8"), relative + " before");
  const afterValue = parse(after.toString("utf8"), relative + " after");
  if (!isDeepStrictEqual(beforeValue, afterValue)) {
    throw new Error(relative + ": parsed YAML semantics changed");
  }
  const beforeSemantic = sha256(JSON.stringify(canonical(beforeValue)));
  const afterSemantic = sha256(JSON.stringify(canonical(afterValue)));
  const jobs = Object.fromEntries(Object.entries(afterValue.jobs).map(([name, job]) => [
    name,
    {
      if: job.if ?? null,
      runs_on: job["runs-on"] ?? null,
      timeout_minutes: job["timeout-minutes"] ?? null,
      strategy: job.strategy ?? null,
      checkout_refs: job.steps?.filter((step) => step.uses?.startsWith("actions/checkout@"))
        .map((step) => ({ path: step.with?.path ?? null, ref: step.with?.ref ?? null })) ?? [],
    },
  ]));
  files.push({
    path: relative,
    before: { bytes: before.length, git_blob: gitBlob(before), sha256: sha256(before) },
    after: { bytes: after.length, git_blob: gitBlob(after), sha256: sha256(after) },
    yaml_semantics_equal: true,
    before_semantic_sha256: beforeSemantic,
    after_semantic_sha256: afterSemantic,
    jobs,
  });
}
process.stdout.write(JSON.stringify({
  schema_version: 1,
  before_ref: beforeRef,
  yaml_version: "1.2",
  parser_package: "yaml",
  parser_version: parserVersion,
  duplicate_keys_rejected: true,
  entire_parsed_document_compared: true,
  files,
}, null, 2) + "\n");
