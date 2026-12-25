# Historical temporal holdout preflight checks

Source commit: 94b92481d4bfc481caccb269b1cf329501ed581d
Source branch: fix/pon-holdout-preflight-20261012

The original workflow is preserved byte for byte outside GitHub's active workflow directory. Its original parent 106400a5ffc7ef969dbe0812c1cda869323b59e1 is already reachable from review base e30a28d50b20d0bfda258c123279c09b87ace2a0.

The current temporal product owner already validates the frozen plan and both complete canonical execution-plan digests before provider contact and durable consumption. The existing implementation is retained without repeating those checks.

The source adds four real locked-file owner regressions: all sixteen candidate fields, all sixteen baseline fields, a correctly rehashed unregistered replacement, and consume-before-provider rejection followed by cold recovery. All four passed against the existing original-owner single-consumption entry on aarch64 macOS, with zero skips or retries. The original replay-compatible entry remains unchanged. The initial unadapted 3-pass/1-fail run and the later qualified run are recorded separately in MANIFEST.json.

The archived workflow binds the original Hepta/Chain source and merge tuple across its four architecture/source lanes, retains its original full baselines, and adds complete intelligence-eval plus the explicit four-test selector. These historical pinned sources and workflow commands are preserved as provenance.

The existing archive associated with source 90ac is unchanged. MANIFEST.json binds the original Git objects, file bytes and current production implementation. The archived workflow was not executed. MANIFEST.json records the separate current native regression result, the reviewed scoped Clippy change and final formatting; it makes no Linux or Windows execution claim.
