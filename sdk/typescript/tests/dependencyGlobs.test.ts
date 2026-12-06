import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";

import { describe, expect, it } from "@jest/globals";

const moduleRequire = createRequire(import.meta.url);
const sucraseRequire = createRequire(moduleRequire.resolve("sucrase/package.json"));
// Resolve the build tool's actual default entrypoint, including bundled code.
const glob: {
  escape: (input: string) => string;
  globSync: (pattern: string, options: { cwd: string }) => string[];
} = sucraseRequire("glob");
const globRequire = createRequire(sucraseRequire.resolve("glob/package.json"));
const minimatch: {
  escape: (input: string) => string;
  minimatch: (input: string, pattern: string) => boolean;
} = globRequire("minimatch");

describe("SDK build dependency literal glob matching", () => {
  // GHSA-c859-jr93-m5j4: literal names must not become negation or comments.
  it.each(["!literal", "#literal"])("matches only the escaped literal %s", (literal) => {
    expect({
      same: minimatch.minimatch(literal, minimatch.escape(literal)),
      other: minimatch.minimatch("foreign", minimatch.escape(literal)),
    }).toEqual({ same: true, other: false });
  });

  it.each(["!literal", "#literal"])(
    "escapes %s in the installed glob implementation",
    (literal) => {
      expect({
        same: minimatch.minimatch(literal, glob.escape(literal)),
        other: minimatch.minimatch("foreign", glob.escape(literal)),
      }).toEqual({ same: true, other: false });
    },
  );

  it.each(["!literal", "#literal"])("escapes %s through the glob ESM export", (literal) => {
    const result = spawnSync(
      process.execPath,
      [
        "--input-type=module",
        "--eval",
        `import { escape } from "glob";
         import { minimatch } from "minimatch";
         const literal = process.argv[1];
         console.log(JSON.stringify({
           same: minimatch(literal, escape(literal)),
           other: minimatch("foreign", escape(literal)),
         }));`,
        literal,
      ],
      {
        cwd: path.dirname(moduleRequire.resolve("sucrase/package.json")),
        encoding: "utf8",
        timeout: 10_000,
      },
    );
    expect(result.error).toBeUndefined();
    expect(result.status).toBe(0);
    expect(result.stderr).toBe("");
    expect(JSON.parse(result.stdout)).toEqual({ same: true, other: false });
  });

  it.each(["!literal", "#literal"])(
    "preserves literal %s through the installed glob entrypoint",
    (literal) => {
      const directory = mkdtempSync(path.join(os.tmpdir(), "codex-glob-literal-"));
      try {
        writeFileSync(path.join(directory, literal), "literal");
        writeFileSync(path.join(directory, "foreign"), "unrelated");
        expect(glob.globSync(glob.escape(literal), { cwd: directory })).toEqual([literal]);
      } finally {
        rmSync(directory, { recursive: true, force: true });
      }
    },
  );
});
