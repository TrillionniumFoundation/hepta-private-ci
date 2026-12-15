import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import {
  sha,
  TASK_COLUMNS,
} from "../frozen-task-patch-adapter-20261201-fadf/task_schema.mjs";
import { selectTasks } from "./select_tasks.mjs";

const [input, decoder, output] = process.argv.slice(2);
if (!input || !decoder || !output || process.argv.length !== 5)
  throw Error(
    "usage: node prepare_tasks.mjs ORIGINAL_PARQUET DECODER_PACKAGE NEW_OUTPUT",
  );
const pinUrl = new URL(
  "../frozen-task-patch-adapter-20261201-fadf/READ_PINS.json",
  import.meta.url,
);
const pinBytes = fs.readFileSync(pinUrl);
const pins = JSON.parse(pinBytes);
for (const [name, expected] of Object.entries(pins.decoder_files)) {
  const raw = fs.readFileSync(path.join(decoder, name));
  if (raw.length !== expected.bytes || sha(raw) !== expected.sha256)
    throw Error(`decoder identity: ${name}`);
}
const raw = fs.readFileSync(input);
if (raw.length !== pins.source.bytes || sha(raw) !== pins.source.sha256)
  throw Error("original fixed task file identity");
const { parquetMetadataAsync, parquetReadObjects } = await import(
  pathToFileURL(path.join(decoder, "src/node.js"))
);
const file = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength);
const metadata = await parquetMetadataAsync(file);
if (Number(metadata.num_rows) !== 2438)
  throw Error("original metadata denominator");
const environmentPresent = metadata.schema.some(
  (entry) => entry.name === "environment_setup_commit",
);
const columns = environmentPresent
  ? [...TASK_COLUMNS, "environment_setup_commit"]
  : TASK_COLUMNS;
const rows = await parquetReadObjects({ file, columns });
if (rows.length !== 2438) throw Error("complete physical row denominator");
const report = selectTasks(rows, sha(raw), environmentPresent);
report.source = pins.source;
report.columns_decoded = columns;
report.input_schema = metadata.schema.map(
  ({ name, type, repetition_type }) => ({ name, type, repetition_type }),
);
report.source_pins_sha256 = sha(pinBytes);
report.reader_sha256 = sha(fs.readFileSync(new URL(import.meta.url)));
report.selector_sha256 = sha(
  fs.readFileSync(new URL("./select_tasks.mjs", import.meta.url)),
);
report.original_schema_sha256 = sha(
  fs.readFileSync(
    new URL(
      "../frozen-task-patch-adapter-20261201-fadf/task_schema.mjs",
      import.meta.url,
    ),
  ),
);
report.runtime = {
  node: process.version,
  executable_sha256: sha(fs.readFileSync(process.execPath)),
};
report.scope =
  "Deterministic preparation only; official functions and generated scripts have not executed";
fs.writeFileSync(output, `${JSON.stringify(report, null, 2)}\n`, {
  flag: "wx",
});
console.log(
  JSON.stringify(
    {
      ...report,
      repositories: report.repositories.map(({ selected, ...group }) => ({
        ...group,
        selected: selected && {
          physical_row: selected.physical_row,
          instance_id: selected.instance_id,
          generator_input_sha256: selected.generator_input_sha256,
          environment: selected.environment,
        },
      })),
      row_metadata: undefined,
    },
    null,
    2,
  ),
);
