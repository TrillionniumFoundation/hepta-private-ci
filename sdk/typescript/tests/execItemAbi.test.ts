import { readFileSync } from "node:fs";
import path from "node:path";

import type {
  CollabAgentState,
  CollabAgentStatus,
  CollabTool,
  CollabToolCallItem,
  CollabToolCallStatus,
  CommandExecutionItem,
  FileChangeItem,
  McpToolCallItem,
  ThreadItem,
} from "../src/index";

// Compare the public SDK types with the checked-out serde producer. These tests
// do not substitute a mock Codex executable for the SDK's native integration tests.
const producer = readFileSync(
  path.resolve(process.cwd(), "../../codex-rs/exec/src/exec_events.rs"),
  "utf8",
);
const mapping = readFileSync(
  path.resolve(process.cwd(), "../../codex-rs/exec/src/event_processor_with_jsonl_output.rs"),
  "utf8",
);

function rustDefinition(kind: "enum" | "struct", name: string) {
  const definition = producer.match(
    new RegExp(`((?:#\\[[^\\n]+\\]\\n)+)pub ${kind} ${name} \\{\\n([\\s\\S]*?)\\n\\}`, "u"),
  );
  if (!definition?.[1] || !definition[2]) {
    throw new Error(`Cannot find the complete Rust ${kind} ${name}`);
  }
  expect(definition[1]).toMatch(/\bSerialize\b/u);
  return { attributes: definition[1], body: definition[2] };
}

function serializedVariants(name: string): string[] {
  const { attributes, body } = rustDefinition("enum", name);
  expect(attributes).toContain('#[serde(rename_all = "snake_case")]');
  return body
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "" && line !== "#[default]")
    .map((line) => {
      const variant = /^([A-Z][A-Za-z0-9]*),$/u.exec(line)?.[1];
      if (!variant) {
        throw new Error(`Review the changed serde variant in ${name}: ${line}`);
      }
      return variant.replace(/([a-z0-9])([A-Z])/gu, "$1_$2").toLowerCase();
    });
}

function serializedFields(name: string): Record<string, string> {
  const { attributes, body } = rustDefinition("struct", name);
  expect(attributes).not.toContain("#[serde(");
  const fields: Record<string, string> = {};
  for (const line of body.split("\n").map((entry) => entry.trim())) {
    if (line === "" || line.startsWith("///") || line === "#[serde(default)]") {
      continue;
    }
    const field = /^pub ([a-z_]+): (.+),$/u.exec(line);
    if (!field?.[1] || !field[2]) {
      throw new Error(`Review the changed serde field in ${name}: ${line}`);
    }
    fields[field[1]] = field[2];
  }
  return fields;
}

describe("SDK item ABI matches the Rust JSONL producer", () => {
  it("accepts every serialized command status, including declined", () => {
    const statuses: Record<CommandExecutionItem["status"], true> = {
      in_progress: true,
      completed: true,
      failed: true,
      declined: true,
    };
    expect(serializedVariants("CommandExecutionStatus")).toEqual(Object.keys(statuses));
    expect(mapping).toMatch(
      /CommandExecutionStatus::Declined\s*=>\s*ExecCommandExecutionStatus::Declined/u,
    );
  });

  it("accepts in-progress file changes emitted by the actual item mapper", () => {
    const statuses: Record<FileChangeItem["status"], true> = {
      in_progress: true,
      completed: true,
      failed: true,
    };
    expect(serializedVariants("PatchApplyStatus")).toEqual(Object.keys(statuses));
    expect(mapping).toMatch(
      /PatchApplyStatus::InProgress\s*=>\s*ExecPatchApplyStatus::InProgress/u,
    );
  });

  it("exposes the serialized collaboration item and all of its typed states", () => {
    const tools: Record<CollabTool, true> = {
      spawn_agent: true,
      send_input: true,
      wait: true,
      close_agent: true,
    };
    const statuses: Record<CollabToolCallStatus, true> = {
      in_progress: true,
      completed: true,
      failed: true,
    };
    const agentStatuses: Record<CollabAgentStatus, true> = {
      pending_init: true,
      running: true,
      interrupted: true,
      completed: true,
      errored: true,
      shutdown: true,
      not_found: true,
    };
    const fields: Record<keyof Omit<CollabToolCallItem, "id" | "type">, string> = {
      tool: "CollabTool",
      sender_thread_id: "String",
      receiver_thread_ids: "Vec<String>",
      prompt: "Option<String>",
      agents_states: "HashMap<String, CollabAgentState>",
      status: "CollabToolCallStatus",
    };
    const stateFields: Record<keyof CollabAgentState, string> = {
      status: "CollabAgentStatus",
      message: "Option<String>",
    };
    const nullablePrompt: Pick<CollabToolCallItem, "prompt"> = { prompt: null };
    const nullableMessage: Pick<CollabAgentState, "message"> = { message: null };
    const tag: Extract<ThreadItem, { type: "collab_tool_call" }>["type"] = "collab_tool_call";

    expect(serializedVariants("CollabTool")).toEqual(Object.keys(tools));
    expect(serializedVariants("CollabToolCallStatus")).toEqual(Object.keys(statuses));
    expect(serializedVariants("CollabAgentStatus")).toEqual(Object.keys(agentStatuses));
    expect(serializedFields("CollabToolCallItem")).toEqual(fields);
    expect(serializedFields("CollabAgentState")).toEqual(stateFields);
    expect(
      Object.entries(fields)
        .filter(([, type]) => type.startsWith("Option<"))
        .map(([field]) => field),
    ).toEqual(Object.keys(nullablePrompt));
    expect(
      Object.entries(stateFields)
        .filter(([, type]) => type.startsWith("Option<"))
        .map(([field]) => field),
    ).toEqual(Object.keys(nullableMessage));

    const details = rustDefinition("enum", "ThreadItemDetails");
    expect(details.attributes).toContain('#[serde(tag = "type", rename_all = "snake_case")]');
    expect(details.body).toContain("CollabToolCall(CollabToolCallItem),");
    expect(mapping).toMatch(/ThreadItemDetails::CollabToolCall\(\s*CollabToolCallItem\s*\{/u);
    expect(tag).toBe("CollabToolCall".replace(/([a-z])([A-Z])/gu, "$1_$2").toLowerCase());
  });

  it("accepts null MCP result and error fields that serde does not omit", () => {
    const nullablePayload: Pick<McpToolCallItem, "result" | "error"> = {
      result: null,
      error: null,
    };
    const fields = serializedFields("McpToolCallItem");
    expect(
      Object.entries(fields)
        .filter(([, type]) => type.startsWith("Option<"))
        .map(([field]) => field),
    ).toEqual(Object.keys(nullablePayload));
    expect(fields.result).toBe("Option<McpToolCallItemResult>");
    expect(fields.error).toBe("Option<McpToolCallItemError>");
    expect(mapping).toMatch(/ThreadItemDetails::McpToolCall\(\s*McpToolCallItem\s*\{/u);
  });
});
