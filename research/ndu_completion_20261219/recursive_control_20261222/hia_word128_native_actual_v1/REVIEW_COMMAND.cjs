const fs = require("node:fs");
const path = require("node:path");
const read = name => fs.readFileSync(path.join(__dirname, name), "utf8");
const h = Function(read("HELPERS_BODY.js"))();
function assemble(manifestName) {
  const manifest = JSON.parse(read(manifestName));
  const text = manifest.parts.map(part => {
    const text = read(part.path);
    if (h.utf8(text).length !== part.bytes || h.sha256(text) !== part.sha256)
      throw new Error("part mismatch: " + part.path);
    return text;
  }).join("");
  if (h.utf8(text).length !== manifest.original.bytes ||
      h.sha256(text) !== manifest.original.sha256) throw new Error("whole bundle mismatch");
  return JSON.parse(text);
}
const verify = Function(read("ROOT_VERIFY_BODY.js") + "\nreturn verifyWord128ActualRoot;")();
const result = verify(assemble("TRANSPORT.json"), assemble("SOURCE_TRANSPORT.json"), h);
process.stdout.write(JSON.stringify(result, null, 2) + "\n");
process.exitCode = result.passed ? 0 : 1;
