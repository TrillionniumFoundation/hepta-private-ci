import path from "node:path";

import type { CommandExecutionItem } from "@openai/codex-sdk";

export function codexPathOverride() {
  return (
    process.env.CODEX_EXECUTABLE ??
    path.join(process.cwd(), "..", "..", "codex-rs", "target", "debug", "codex")
  );
}

/** Render observed numeric exits without inventing a code for an observation failure. */
export function commandExecutionSummary(item: CommandExecutionItem): string {
  const exitText =
    typeof item.exit_code === "number"
      ? ` Exit code ${item.exit_code}.`
      : item.status === "failed"
        ? " Exit unconfirmed."
        : "";
  return `Command ${item.command} ${item.status}.${exitText}`;
}
