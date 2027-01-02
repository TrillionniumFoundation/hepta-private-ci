# Root review: retry failed selected-plugin metadata reads

Source packet: 0e54e94d5daf037d3641456e286e32f6b5794676.
Parent: 5425929c115f710c4e4b8f2662a6fb856a4b10a6.
Status: source reviewed; four new Rust tests remain UNRUN.

The actual fallback contributor previously converted failed component reads
to empty vectors and persisted that partial result in its thread cache.
This change preserves current successful sibling contributions and only
publishes a cache entry after both component Results are successful.
Successful no-plugin and successful empty-component results still freeze.
The existing lock-local second lookup preserves a concurrent successful
winner; no mutex crosses an await and no retry task or new authority is added.

Root read the complete patch, changed module, all four real contributor/file
regressions, both component providers, both relevant config parsers,
crate dependencies and normal validation plan. Explicit MCP file absence is
an Err while default .mcp.json absence is Ok(empty); the two regression
paths deliberately retain that distinction. Per-server parse warnings inside
a successful top-level parse retain their existing semantics.

All 53 packet members and the complete 1,645,800-byte packet were independently
verified against their retained SHA-256 and Git blob identities (9909d7, exit 0).
This is byte verification and source review, not a Rust compiler result.
The ordinary original integration tests are unchanged. Normal
just test --locked -p codex-mcp-extension and subsequent scoped FIX/FMT
remain required on this exact complete source tree. Existing CI runs on
older commits cannot qualify this patch.

Repeated failures can produce repeated normal reads. The successful sibling
may change before the first fully successful publication; this does not
provide a shared multi-file filesystem transaction or a refreshed snapshot
after a complete successful cache entry has already frozen.
