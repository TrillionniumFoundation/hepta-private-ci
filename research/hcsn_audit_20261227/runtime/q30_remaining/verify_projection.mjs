/** Compare exact original receipt bytes with a public JSON projection.
 * Only pointers, types, public leaf values and whole-object digests are emitted.
 * Numeric JSON tokens remain strings internally, preserving large integer IDs.
 * This tool neither fetches originals nor recreates missing receipt payloads.
 */
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";

const digest = bytes => createHash("sha256").update(bytes).digest("hex");

function parseExact(source) {
  let position = 0;
  const whitespace = () => {
    while (position < source.length && /[ \t\r\n]/.test(source[position])) position++;
  };
  function value() {
    whitespace();
    const start = position, first = source[position];
    if (first === '"') {
      position++;
      while (position < source.length) {
        if (source[position] === "\\") { position += 2; continue; }
        if (source[position++] === '"') {
          return { kind: "string", value: JSON.parse(source.slice(start, position)),
                   start, end: position };
        }
      }
      throw new Error("unterminated JSON string");
    }
    if (first === "{" || first === "[") {
      const object = first === "{", closing = object ? "}" : "]";
      position++; whitespace();
      const entries = [], keys = new Set();
      const result = () => ({ kind: object ? "object" : "array",
                              entries, start, end: position });
      if (source[position] === closing) { position++; return result(); }
      while (true) {
        if (object) {
          const key = value();
          if (key.kind !== "string" || keys.has(key.value)) {
            throw new Error("invalid or duplicate JSON object key");
          }
          keys.add(key.value); whitespace();
          if (source[position++] !== ":") throw new Error("JSON colon required");
          entries.push([key.value, value()]);
        } else entries.push(value());
        whitespace();
        if (source[position] === closing) { position++; return result(); }
        if (source[position++] !== ",") throw new Error("JSON comma required");
      }
    }
    for (const [word, parsed] of [["true", true], ["false", false], ["null", null]]) {
      if (source.startsWith(word, position)) {
        position += word.length;
        return { kind: word === "null" ? "null" : "boolean",
                 value: parsed, start, end: position };
      }
    }
    const token = source.slice(position).match(
      /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/);
    if (!token) throw new Error("invalid JSON value");
    position += token[0].length;
    return { kind: "number", value: token[0], start, end: position };
  }
  const result = value(); whitespace();
  if (position !== source.length) throw new Error("trailing JSON content");
  return result;
}

export function compareBytes(originalBytes, publicBytes, expectedOriginalSha256) {
  const actualHash = digest(originalBytes);
  if (actualHash !== expectedOriginalSha256) {
    throw new Error("original bytes do not match the expected historical identity");
  }
  const original = originalBytes.toString("utf8"), published = publicBytes.toString("utf8");
  if (!Buffer.from(original, "utf8").equals(originalBytes) ||
      !Buffer.from(published, "utf8").equals(publicBytes)) {
    throw new Error("strict complete UTF-8 receipt required");
  }
  const changes = [], replacements = [];
  let sameShape = true, unchangedLeaves = 0;
  const escape = key => key.replaceAll("~", "~0").replaceAll("/", "~1");
  function walk(left, right, pointer) {
    if (left.kind !== right.kind) {
      sameShape = false;
      changes.push({ pointer, original_type: left.kind, public_type: right.kind,
                     category: "type_changed" });
      return;
    }
    if (left.kind === "object") {
      const a = new Map(left.entries), b = new Map(right.entries);
      if (a.size !== b.size || [...a.keys()].some(key => !b.has(key))) {
        sameShape = false;
        changes.push({ pointer, category: "object_keys_changed" });
        return;
      }
      for (const [key, node] of a) walk(node, b.get(key), pointer + "/" + escape(key));
      return;
    }
    if (left.kind === "array") {
      if (left.entries.length !== right.entries.length) {
        sameShape = false;
        changes.push({ pointer, category: "array_length_changed" });
        return;
      }
      left.entries.forEach((node, index) => walk(node, right.entries[index],
                                                pointer + "/" + index));
      return;
    }
    if (left.value === right.value) { unchangedLeaves++; return; }
    changes.push({ pointer, original_type: left.kind, public_type: right.kind,
                   public_value: right.value,
                   public_value_encoding: right.kind === "number"
                     ? "exact JSON number token" : "JSON value" });
    replacements.push({ start: left.start, end: left.end,
                        text: published.slice(right.start, right.end) });
  }
  walk(parseExact(original), parseExact(published), "");
  let projected = original;
  for (const change of replacements.sort((a, b) => b.start - a.start)) {
    projected = projected.slice(0, change.start) + change.text + projected.slice(change.end);
  }
  return {
    original: { bytes: originalBytes.length, sha256: actualHash },
    public: { bytes: publicBytes.length, sha256: digest(publicBytes) },
    all_object_keys_and_list_lengths_equal: sameShape,
    unchanged_leaf_count: unchangedLeaves,
    changes,
    exact_public_bytes_after_leaf_replacement:
      sameShape && Buffer.from(projected, "utf8").equals(publicBytes),
    private_original_values_in_output: false,
    scope: "Changed leaf values require interpretation; equality does not prove they are paths."
  };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [originalPath, publicPath, expectedSha] = process.argv.slice(2);
  if (!originalPath || !publicPath || !/^[0-9a-f]{64}$/.test(expectedSha ?? "")) {
    process.stderr.write("usage: node verify_projection.mjs ORIGINAL PUBLIC EXPECTED_ORIGINAL_SHA256\n");
    process.exitCode = 2;
  } else {
    try {
      const report = compareBytes(readFileSync(originalPath), readFileSync(publicPath), expectedSha);
      process.stdout.write(JSON.stringify(report, null, 2) + "\n");
    } catch {
      // Do not leak input paths, private bytes or parser excerpts through errors.
      process.stderr.write("verification failed: original identity, UTF-8, JSON or file access is invalid\n");
      process.exitCode = 1;
    }
  }
}

