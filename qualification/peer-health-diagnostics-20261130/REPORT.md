# Peer health failure diagnostics

## Change and boundary

This test-only change records the failing stage, actual process and generation state, one independently bounded health observation, and at most 32 KiB from the daemon log when the existing peer-health assertion fails. It covers both the peer restart path and daemon recovery/adoption path. A later successful diagnostic read does not turn the original failed assertion into a pass. Production supervisor logic, process identity checks, health deadlines, and acceptance conditions are unchanged.

The change improves diagnosis of an observed macOS peer-health failure. It is not evidence that the original macOS failure was reproduced or fixed.

## Actual native evidence

The exact parent is `7e1bba017888db783166a525d664d9de10936e88`. A fresh CLI and agentd build completed successfully. The original `supervisord_product_e2e` target then completed through `just test`: **2 passed, 0 skipped**. This includes the five-agent restart and adoption scenario. Both source files were unchanged throughout the build and tests.

The required scoped `just fix -p codex-hepta-agentd --test supervisord_product_e2e --locked --offline` completed successfully, followed by `just fmt`. Both diagnostic source files remained byte-identical to the tested files. Clippy also suggested edits to two unrelated pre-existing files; both suggestions and original parent bytes are retained in the archive, and those files were restored exactly. No tests ran after fix/format.

The first caller acknowledgement for fix/format was lost. The exact original request and idempotency key were reconciled against the persistent native session: `reused=true`, `exit_code=0`, and complete output. It was not launched again under a new identity.

## Evidence

- `SOURCE_MANIFEST.json`: exact parent and both tested/final source identities.
- `RESULTS.json`: complete command, duration, return code, and raw stream identities for build, test, fix, and format.
- `EVIDENCE.tar.xz` and `FILES.json`: lossless original logs, launch receipts, executed runners, original/final sources, and collateral restoration evidence. Every archive member was reopened and compared byte for byte.
- `implementation.patch`: the two-file change.

These Linux results do not substitute for the new macOS or full workspace CI runs. No learning-quality, cross-user adoption, useful-work, or model-effect claim follows from this diagnostic fixture.
