# P01 artifact I/O amendment V2 (before execution)

The initial P01 source and PROTOCOL_P01_V1.md remain preserved under the independent review's original-v1 snapshot. No build, test, model call or numerical control had occurred when this amendment was made.

Static review identified an error-reporting defect: if persisting a model artifact failed and recording that error also failed, the event helper's panic could hide the original artifact error.

Only that failure branch changes. The code attempts to emit the original artifact error directly on stderr, calls the Result-returning journal record function, emits a separately identified secondary journal error if needed, and finally panics with the original artifact error. It does not use the panicking event helper on that branch. Complete I/O failure can still prevent retention; no durable-write guarantee is invented.

All normal events, eight labels, feature/anchor/generation rules, floating and integer guard values, predictions, objectives and expected losses are unchanged. This is a source correction before the first invocation, not a passed failure-injection experiment.

The actual run remains the single exact P01 test through the original just test recipe, with a new three-crate leaf and target, locked/offline dependencies, one test thread and zero retries. Its final source freeze must include this amendment and the original/error delta bindings.
