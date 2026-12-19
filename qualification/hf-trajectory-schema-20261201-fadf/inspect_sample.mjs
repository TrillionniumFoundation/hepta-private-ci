import fs from "node:fs";
import crypto from "node:crypto";
import {
  parquetMetadataAsync,
  parquetReadObjects,
} from "./decoder/package/src/node.js";

const root = new URL("./", import.meta.url);
const inputs = [
  [
    "gym",
    43644473,
    "60569cea74bb281f7a5579467436a2bc1932c6e0c5f2f7fa0d084392abd9ad97",
  ],
  [
    "sft",
    10379409,
    "ea4bf37de020e165c5210bedddeef523d8834a89a35a8c65fec24f76f0eae4f1",
  ],
];
const sha = (bytes) => crypto.createHash("sha256").update(bytes).digest("hex");
const result = {
  scope: "schema and first three physical rows; no execution or admission",
  scientific_execution_permitted: false,
  task_executions: 0,
  model_calls: 0,
  admitted_rows: 0,
  files: [],
};
for (const [name, bytes, digest] of inputs) {
  const path = new URL(`${name}.parquet`, root);
  const raw = fs.readFileSync(path);
  if (raw.length !== bytes || sha(raw) !== digest)
    throw Error("input identity");
  const file = raw.buffer.slice(
    raw.byteOffset,
    raw.byteOffset + raw.byteLength,
  );
  const metadata = await parquetMetadataAsync(file);
  const options = { file, rowStart: 0, rowEnd: 3 };
  if (name === "gym")
    options.columns = [
      "instance_id",
      "repo",
      "base_commit",
      "problem_statement",
    ];
  const rows = await parquetReadObjects(options);
  const record = {
    name,
    bytes,
    sha256: digest,
    num_rows: Number(metadata.num_rows),
    row_groups: metadata.row_groups.length,
    schema: metadata.schema,
    codecs: [
      ...new Set(
        metadata.row_groups.flatMap((group) =>
          group.columns.map((c) => c.meta_data.codec),
        ),
      ),
    ],
    inspected_rows: rows.map((row, index) => {
      if (name === "gym")
        return {
          physical_row: index,
          keys: Object.keys(row),
          instance_id: row.instance_id,
          repo: row.repo,
          base_commit: row.base_commit,
          problem_bytes: Buffer.byteLength(row.problem_statement),
          problem_sha256: sha(row.problem_statement),
        };
      return {
        physical_row: index,
        keys: Object.keys(row),
        messages: row.messages.map((message, message_index) => ({
          message_index,
          keys: Object.keys(message),
          role: message.role,
          content_bytes: Buffer.byteLength(message.content),
          content_sha256: sha(message.content),
        })),
        first_user_content_prefix: row.messages
          .find((m) => m.role === "user")
          ?.content.slice(0, 1024),
        first_user_content_suffix: row.messages
          .find((m) => m.role === "user")
          ?.content.slice(-512),
      };
    }),
  };
  result.files.push(record);
}
const text = JSON.stringify(result, null, 2) + "\n";
fs.writeFileSync(new URL("SAMPLE_READBACK.json", root), text, { flag: "wx" });
console.log(text);
