import { createRequire } from "node:module";

import { describe, expect, it } from "@jest/globals";

const moduleRequire = createRequire(import.meta.url);
const tsJestRequire = createRequire(moduleRequire.resolve("ts-jest/package.json"));
const handlebars: {
  compile: (
    input: unknown,
  ) => (context?: Record<string, unknown>, options?: Record<string, unknown>) => string;
} = tsJestRequire("handlebars");
const sdkRequire = createRequire(
  moduleRequire.resolve("@modelcontextprotocol/sdk/server/index.js"),
);
const expressRequire = createRequire(sdkRequire.resolve("express/package.json"));
const proxyAddr: {
  compile: (subnet: string) => (address: string) => boolean;
} = expressRequire("proxy-addr");

describe("SDK development dependency security", () => {
  // GHSA-8r5x-fm3f-whwj: untrusted AST values must not become JavaScript.
  it("rejects an untrusted AST before emitting executable block parameter code", () => {
    const marker = "hepta-untrusted-ast-was-executed";
    const loc = { start: { line: 1, column: 0 } };
    const ast = {
      type: "Program",
      loc,
      body: [
        {
          type: "BlockStatement",
          path: {
            type: "PathExpression",
            data: false,
            depth: 0,
            parts: ["missingHelper"],
            original: "missingHelper",
            loc,
          },
          params: [],
          program: {
            type: "Program",
            blockParams: { length: `(() => { throw new Error("${marker}"); })()` },
            body: [],
            loc,
          },
          openStrip: { open: false, close: false },
          inverseStrip: { open: false, close: false },
          closeStrip: { open: false, close: false },
          loc,
        },
      ],
    };

    let observed: unknown;
    try {
      handlebars.compile(ast)({});
    } catch (error) {
      observed = error;
    }
    expect(observed).toEqual(
      expect.objectContaining({ message: expect.stringMatching(/^Invalid AST:/) }),
    );
    expect((observed as Error).message).not.toContain(marker);
  });

  // GHSA-p8wg-vrv2-v86f: an own property on a prototype is still denied.
  it("keeps the Function constructor denied on an accessible prototype object", () => {
    const render = handlebars.compile('{{lookup (lookup fn "__proto__") "constructor"}}');
    expect(render({ fn: () => "context function" }, { allowProtoMethodsByDefault: true })).toBe("");
  });

  // GHSA-jqcg-44mw-7w3h: IPv6 trust must not accidentally include every IPv4 hop.
  it("does not trust an IPv4 client through an IPv6 prefix that omits the mapped marker", () => {
    expect({
      shortMappedPrefix: proxyAddr.compile("::ffff:10.0.0.0/8")("203.0.113.9"),
      unrelatedIpv6Prefix: proxyAddr.compile("::/1")("203.0.113.9"),
      correctMappedPrefix: proxyAddr.compile("::ffff:10.0.0.0/104")("10.2.3.4"),
    }).toEqual({
      shortMappedPrefix: false,
      unrelatedIpv6Prefix: false,
      correctMappedPrefix: true,
    });
  });
});
