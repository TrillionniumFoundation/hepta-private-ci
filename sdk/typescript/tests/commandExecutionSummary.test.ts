import type { CommandExecutionItem } from "../src/items";
import { commandExecutionSummary } from "../samples/helpers";

describe("streaming sample command completion", () => {
  test.each([0, -1, 1])("preserves observed exit code %s even with failed status", (exitCode) => {
    const item: CommandExecutionItem = {
      id: "command",
      type: "command_execution",
      command: "fixture",
      aggregated_output: "",
      status: "failed",
      exit_code: exitCode,
    };

    expect(commandExecutionSummary(item)).toBe(`Command fixture failed. Exit code ${exitCode}.`);
  });

  test.each([null, undefined])("reports an unconfirmed failed exit for %s", (exitCode) => {
    const item: CommandExecutionItem = {
      id: "command",
      type: "command_execution",
      command: "fixture",
      aggregated_output: "",
      status: "failed",
      ...(exitCode === undefined ? {} : { exit_code: exitCode }),
    };

    expect(commandExecutionSummary(item)).toBe("Command fixture failed. Exit unconfirmed.");
  });

  test.each(["in_progress", "completed"] as const)(
    "preserves the existing missing-code text for %s",
    (status) => {
      const item: CommandExecutionItem = {
        id: "command",
        type: "command_execution",
        command: "fixture",
        aggregated_output: "",
        status,
      };

      expect(commandExecutionSummary(item)).toBe(`Command fixture ${status}.`);
    },
  );
});
