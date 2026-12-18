# Retained writer rotation diagnostic

Both original commits remain in the merge history. The five final source files are retained as deterministic gzip data with exact decoded blob and SHA-256 bindings in source-retention.json.

The diagnostic was built for the frozen source recorded in its manifest. Its runner requires that source plus exactly its five carrier files. The current source has additional changes, so the old runner and workflow are archived without altering their checks.

This retention change does not execute the diagnostic, change active Rust source, change test deadlines or retries, or establish a runtime or performance result. Existing active qualification remains required.
