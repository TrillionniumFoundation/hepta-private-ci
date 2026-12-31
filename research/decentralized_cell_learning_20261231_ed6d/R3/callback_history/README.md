# Ordinary MCP callback-history publication

The final six Rust files are published at `e939fd249d8ecef67492aa97ed8513358523fc69`, following `e572fee03d2ebd4297c6ae05d0379614519681ba`, on `feature/hepta-ordinary-mcp-trace-20261231-ed6d` (PR #8913). The source base was `b3b23882307b27cf3c343dc3ac80190b40ab0c89`.

`CALLBACK_PUBLICATION_READBACK.json` records a fresh remote ref read and exact body/blob equality for all six files. The earlier target-ref receipt inside the evidence ZIP is a historical pre-publication read; it is not the current branch head.

The qualified behavior snapshot passed all 64 adapter library tests with no skips. Subsequent scoped `just fix` and `just fmt` completed. Per repository instructions, no tests were rerun after formatting; the independent review verifies every tested/final file and the complete formatting-only patch. Qualification applies to the combined final implementation, not to the intermediate split commit.

`CALLBACK_HISTORY_DELIVERABLE.zip` preserves 31 original source, manifest, review and execution-evidence entries. Its SHA-256 is `a6fbc13d354dfe4ae6542bc34952df9df4efd98ac3874b60ff0d0816522e71d6`. No new test result is inferred from packaging.

The sidecar describes observer invocation order. Transport delivery order, model-input ownership and decision-cohort binding remain unknown. The new typed causal-policy accessor refuses missing model-input bindings; existing raw APIs still exist. This is a library-level opt-in implementation, not production installation, actual training, adoption, or mainline merge.
