"use strict";
const fs = require("node:fs");
const path = require("node:path");
const { audit } = require("./record_audit.js");
const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, "INPUTS.json"), "utf8"));
if (process.argv.length !== 3) throw new Error("Usage: node run_audit.cjs /absolute/path/to/pinned-openwsp-checkout");
if (manifest.source_commit !== "8d09276736034f6874bb40e7019247c9541a5551" || manifest.repository !== "openwsp/openwsp") throw new Error("Pinned source identity");
const root = path.resolve(process.argv[2]);
const inputs = manifest.files.map(pin => {
  const filename = path.resolve(root, pin.path);
  if (!filename.startsWith(root + path.sep)) throw new Error("Input outside checkout");
  const bytes = fs.readFileSync(filename);
  if (bytes.length !== pin.bytes || bytes.some(b => b > 127)) throw new Error("Exact ASCII input byte count");
  return { ...pin, raw: bytes.toString("ascii") };
});
process.stdout.write(JSON.stringify(audit(inputs), null, 2) + "\n");
