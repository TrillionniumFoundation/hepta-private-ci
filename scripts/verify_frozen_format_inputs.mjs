import { createHash } from "node:crypto";
import { lstatSync, readFileSync, realpathSync } from "node:fs";
import { dirname, isAbsolute, join, posix, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const archive = "research/wsp_grpo_fcs_public_aggregate_20261221_0b80";
const manifestPath = archive + "/PINNED_SOURCE_IDENTITIES.json";
const manifestSha256 =
  "2882be0e4f567726aa0a5048a7f05ce39efb153089e67be29362f0f4982c7ad7";
export const frozenFormatInput = archive + "/vendor/docs/static/js/data.js";

function regularBytes(root, relative) {
  if (
    isAbsolute(relative) ||
    relative.includes("\\") ||
    posix.normalize(relative) !== relative ||
    relative.split("/").some((part) => !part || part === "." || part === "..")
  ) {
    throw new Error("Invalid frozen input path: " + relative);
  }
  let current = root;
  const components = relative.split("/");
  for (const [index, component] of components.entries()) {
    current = join(current, component);
    const metadata = lstatSync(current);
    if (metadata.isSymbolicLink()) {
      throw new Error("Frozen input uses a symbolic link: " + relative);
    }
    if (
      index === components.length - 1
        ? !metadata.isFile()
        : !metadata.isDirectory()
    ) {
      throw new Error("Frozen input has an unexpected file type: " + relative);
    }
  }
  return readFileSync(current);
}

function sha256(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

export function verifyFrozenFormatInputs(repositoryRoot) {
  const root = realpathSync(repositoryRoot);
  const manifestBytes = regularBytes(root, manifestPath);
  if (sha256(manifestBytes) !== manifestSha256) {
    throw new Error("Frozen source manifest differs from its reviewed bytes");
  }
  const manifest = JSON.parse(manifestBytes.toString("utf8"));
  if (
    manifest.repository !== "Day333/wsp-vs-grpo" ||
    manifest.commit !== "a9cfdb72605d3ad4230113fa683582ed620ce9b9" ||
    manifest.files.length !== 16
  ) {
    throw new Error("Unexpected frozen source identity");
  }
  let reviewedFormattingInput = false;
  for (const entry of manifest.files) {
    const relative = archive + "/vendor/" + entry.path;
    const bytes = regularBytes(root, relative);
    const blob = createHash("sha1")
      .update("blob " + bytes.length + "\0")
      .update(bytes)
      .digest("hex");
    if (
      bytes.length !== entry.bytes ||
      sha256(bytes) !== entry.sha256 ||
      blob !== entry.git_blob
    ) {
      throw new Error("Frozen source bytes changed: " + relative);
    }
    reviewedFormattingInput ||= relative === frozenFormatInput;
  }
  const ignoreRules = regularBytes(root, ".prettierignore")
    .toString("utf8")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line && !line.startsWith("#"));
  if (
    !reviewedFormattingInput ||
    ignoreRules.filter((line) => line === frozenFormatInput).length !== 1
  ) {
    throw new Error(
      "The frozen formatting input must have one exact ignore rule",
    );
  }
  return manifest.files.length;
}

if (
  process.argv[1] &&
  resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  try {
    const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
    const count = verifyFrozenFormatInputs(root);
    console.log(
      "Verified exact bytes of " + count + " frozen upstream inputs.",
    );
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
