import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { inspectRows, sha, TASK_COLUMNS } from "./task_schema.mjs";

const [input, decoder, output] = process.argv.slice(2);
if (!input || !decoder || !output || process.argv.length !== 5) {
  throw Error(
    "usage: node read_task_schema.mjs ORIGINAL_PARQUET DECODER_PACKAGE NEW_OUTPUT",
  );
}
const pinBytes = fs.readFileSync(new URL("./READ_PINS.json", import.meta.url));
const pins = JSON.parse(pinBytes);
for (const [name, expected] of Object.entries(pins.decoder_files)) {
  const raw = fs.readFileSync(path.join(decoder, name));
  if (raw.length !== expected.bytes || sha(raw) !== expected.sha256)
    throw Error(`decoder identity: ${name}`);
}
const raw = fs.readFileSync(input);
if (raw.length !== pins.source.bytes || sha(raw) !== pins.source.sha256) {
  throw Error("original fixed task file identity");
}
const { parquetMetadataAsync, parquetReadObjects } = await import(
  pathToFileURL(path.join(decoder, "src/node.js"))
);
// Decode the same bytes just hashed, never a second path-opened input.
const file = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength);
const metadata = await parquetMetadataAsync(file);
if (Number(metadata.num_rows) !== 2438)
  throw Error("original metadata row denominator");
const rows = await parquetReadObjects({ file, columns: TASK_COLUMNS });
if (rows.length !== 2438) throw Error("complete physical row denominator");
const report = inspectRows(rows, sha(raw));
report.schema = "hepta.frozen-task-test-schema-readback.v1";
report.source = pins.source;
report.scope =
  "All fixed task rows; strict test-list schema only; no selection or evaluation";
report.gold_patch_column_decoded = false;
report.original_test_labels_read = true;
report.decoder_pins_sha256 = sha(pinBytes);
report.reader_sha256 = sha(fs.readFileSync(new URL(import.meta.url)));
report.schema_reader_sha256 = sha(
  fs.readFileSync(new URL("./task_schema.mjs", import.meta.url)),
);
report.runtime = {
  node: process.version,
  executable_sha256: sha(fs.readFileSync(process.execPath)),
};
fs.writeFileSync(output, `${JSON.stringify(report, null, 2)}\n`, {
  flag: "wx",
});
console.log(JSON.stringify({ ...report, records: undefined }, null, 2));
