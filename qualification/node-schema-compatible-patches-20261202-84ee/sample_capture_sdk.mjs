import { writeFileSync } from "node:fs";

const capture = { realAgentExecution: false, events: [] };

export class Codex {
  constructor(...args) {
    capture.events.push({ method: "constructor", args });
  }

  startThread(...args) {
    capture.events.push({ method: "startThread", args });
    return {
      async run(...args) {
        capture.events.push({ method: "run", args });
        writeFileSync(
          process.env.HEPTA_SCHEMA_CAPTURE_PATH,
          `${JSON.stringify(capture, null, 2)}\n`,
        );
        return { finalResponse: "Offline sample call captured; no model executed." };
      },
    };
  }
}
