import fs from "node:fs";
import crypto from "node:crypto";
import {
  parquetMetadataAsync,
  parquetReadObjects,
} from "./decoder/package/src/node.js";

const root = new URL("./", import.meta.url);
const sha = (value) => crypto.createHash("sha256").update(value).digest("hex");
const requireValue = (ok, reason) => {
  if (!ok) throw Error(reason);
};
async function read(name, bytes, digest, columns) {
  const path = new URL(`${name}.parquet`, root);
  const raw = fs.readFileSync(path);
  requireValue(
    raw.length === bytes && sha(raw) === digest,
    "original input identity",
  );
  const file = raw.buffer.slice(
    raw.byteOffset,
    raw.byteOffset + raw.byteLength,
  );
  const metadata = await parquetMetadataAsync(file);
  const rows = await parquetReadObjects({ file, columns });
  requireValue(
    rows.length === Number(metadata.num_rows),
    "complete row denominator",
  );
  return { rows, metadata };
}
const gym = await read(
  "gym",
  43644473,
  "60569cea74bb281f7a5579467436a2bc1932c6e0c5f2f7fa0d084392abd9ad97",
  ["instance_id", "repo", "base_commit", "version", "problem_statement"],
);
const sft = await read(
  "sft",
  10379409,
  "ea4bf37de020e165c5210bedddeef523d8834a89a35a8c65fec24f76f0eae4f1",
  ["messages"],
);
const tasksByDescription = new Map();
for (const [physical_row, task] of gym.rows.entries()) {
  for (const field of [
    "instance_id",
    "repo",
    "base_commit",
    "version",
    "problem_statement",
  ])
    requireValue(
      typeof task[field] === "string" && task[field].length > 0,
      `task ${field}`,
    );
  const prior = tasksByDescription.get(task.problem_statement) ?? [];
  prior.push({ physical_row, ...task });
  tasksByDescription.set(task.problem_statement, prior);
}
const roleCounts = {};
const pairs = sft.rows.map((row, physical_row) => {
  requireValue(
    Object.keys(row).join() === "messages" && Array.isArray(row.messages),
    "trace schema",
  );
  for (const message of row.messages) {
    requireValue(
      Object.keys(message).sort().join() === "content,role",
      "message schema",
    );
    requireValue(
      typeof message.role === "string" && typeof message.content === "string",
      "message types",
    );
    roleCounts[message.role] = (roleCounts[message.role] ?? 0) + 1;
  }
  const userIndex = row.messages.findIndex((m) => m.role === "user");
  requireValue(userIndex >= 0, "missing first user message");
  const text = row.messages[userIndex].content;
  const open = "<pr_description>\n";
  const close = "\n</pr_description>";
  const start = text.indexOf(open);
  const end = text.indexOf(close, start + open.length);
  const uniqueFrame =
    start >= 0 &&
    end >= start + open.length &&
    text.indexOf(open, start + open.length) === -1 &&
    text.indexOf(close, end + close.length) === -1;
  const description = uniqueFrame ? text.slice(start + open.length, end) : null;
  const matches =
    description === null ? [] : (tasksByDescription.get(description) ?? []);
  const locator =
    text.match(/^<uploaded_files>\n([^\n]+)\n<\/uploaded_files>/)?.[1] ?? null;
  return {
    physical_row,
    first_user_index: userIndex,
    message_count: row.messages.length,
    decoded_messages_json_sha256: sha(JSON.stringify(row.messages)),
    first_user_utf8_sha256: sha(text),
    unique_literal_frame: uniqueFrame,
    description_utf8_sha256: description === null ? null : sha(description),
    description_matches: matches.map((task) => ({
      task_physical_row: task.physical_row,
      instance_id: task.instance_id,
      repo: task.repo,
      base_commit: task.base_commit,
      version: task.version,
      workspace_locator_matches:
        locator ===
        `/workspace/${task.repo.replace("/", "__")}__${task.version}`,
      matched_instance_id_literal_in_first_user: text.includes(
        task.instance_id,
      ),
      matched_base_commit_literal_in_first_user: text.includes(
        task.base_commit,
      ),
    })),
  };
});
const exact = pairs.filter((p) => p.description_matches.length === 1);
const verifiedLocator = exact.filter(
  (p) => p.description_matches[0].workspace_locator_matches,
);
const result = {
  scope:
    "exploratory fixed-file identity and literal task join, no task evaluation",
  scientific_execution_permitted: false,
  admitted_rows: 0,
  model_calls: 0,
  task_executions: 0,
  dataset_rows: gym.rows.length,
  trace_rows: sft.rows.length,
  distinct_task_ids: new Set(gym.rows.map((x) => x.instance_id)).size,
  distinct_task_descriptions: tasksByDescription.size,
  duplicate_task_description_group_sizes: [...tasksByDescription.values()]
    .filter((x) => x.length > 1)
    .map((x) => x.length),
  exact_unique_description_matches: exact.length,
  exact_unique_description_and_locator_matches: verifiedLocator.length,
  zero_description_matches: pairs.filter(
    (p) => p.description_matches.length === 0,
  ).length,
  multiple_description_matches: pairs.filter(
    (p) => p.description_matches.length > 1,
  ).length,
  distinct_joined_task_ids: new Set(
    verifiedLocator.map((p) => p.description_matches[0].instance_id),
  ).size,
  explicit_matched_task_id_in_first_user: exact.filter(
    (p) => p.description_matches[0].matched_instance_id_literal_in_first_user,
  ).length,
  explicit_matched_base_commit_in_first_user: exact.filter(
    (p) => p.description_matches[0].matched_base_commit_literal_in_first_user,
  ).length,
  messages_by_role: roleCounts,
  pairs,
};
fs.writeFileSync(
  new URL("JOIN_READBACK.json", root),
  JSON.stringify(result, null, 2) + "\n",
  { flag: "wx" },
);
console.log(JSON.stringify({ ...result, pairs: undefined }, null, 2));
