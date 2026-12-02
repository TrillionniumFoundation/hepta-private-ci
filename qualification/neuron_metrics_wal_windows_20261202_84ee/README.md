# PR #7938: full-WAL fixture handle lifetime

The only new Rust change in this phase is **5 inserted lines in one existing test**.
The frozen tested source is `4732769e1e921e5dbdddf1512ba7d0e0588c755e`, directly after PR head `0855b1ed0d52b43f0f301e72816e98c225c796ca`.
The starting PR head includes main `5cc8d01c1dd5f5db0b0672222de42b30f725a972`.

## Change

After filling the existing real production-capacity WAL and asserting its recorded sequence, the test drops the writer before independent-handle reads. It then reopens the same WAL with the original scope and generation. After every worker-state assertion, it drops the worker before the final file reads. This releases the exclusive lock for Windows file-handle semantics.

All original assertions, the fixed 64 MiB limit, public durable append construction, production locks, platform coverage, local nextest profile, 60-second case budget and repository retry count remain intact. The three production call-chain files listed below are unchanged by this maintenance phase.

## Observed native results

Local platform: Linux x86_64, Rust/Cargo 1.96.0. These are new executions of the existing tests.

| Phase | Observed result | Command wall seconds |
| --- | --- | ---: |
| Focused full-WAL case | 1 passed, 1 slow, 1 flaky; 106 excluded by the explicit filter | 204.252 |
| Full neuron and infer-worker-host packages | **254 passed, 0 skipped, 1 slow, 1 flaky** | 121.086 |
| Same-source Codex CLI and code-mode host build | Exit 0 | 730.983 |
| Scoped Clippy fix | Clippy exit 0; outside-phase autoedit restored | 381.539 |
| Final format against original PR head | Exit 0; tested input bytes retained | 0.487 |

The focused case first timed out at **60.018 s**, then passed on the existing default retry at **58.831 s**. Its nextest run took **118.857 s**.
The full run first timed out in the same case at **60.012 s**, then passed on the existing default retry at **45.861 s**. Full nextest time was **108.527 s**.

Both commands retain their flaky outcome. No additional focused or full run was used to replace this history.
The real Agentd/AppServer case passed in **8.408 s**, using the CLI built from the same frozen source in the dedicated target. Binary hashes are in [summary.json](summary.json).
No local native tests were run after scoped fix or final format.

## Raw evidence and scope

The recorded local runner captured complete nextest logs. It did not capture optional JUnit files; no XML report is claimed here. The first packaging pass rejected those missing links, which were removed without rerunning tests.

- [Full original package log](raw/full-original-packages.log.gz)
- [Focused original test log, including its first timeout](raw/focused-original-test-after-fixtures.log.gz)
- [Initial compilation failure before the original module fixture was materialized](raw/focused-original-test.log.gz)
- [Same-source CLI and host build log](raw/source-runtime-build.log.gz)
- [Clippy output](raw/scoped-fix.log.gz) and [mechanical diff preserved by the source guard](raw/unexpected-fix-diff.log.gz)
- [Restoration record](raw/outside-phase-clippy-restoration.json.gz)
- [Final format log](raw/final-fmt.log.gz)
- [Concurrent pressure samples](raw/full-original-packages.pressure.jsonl.gz) and [resource-usage scope](raw/full-original-packages-resource-usage.json.gz)
- [Separate static-review scope](raw/separate-static-review.json.gz)
- [Complete tested input hashes](raw/complete-inputs-candidate.json.gz) and [Git blob verification](raw/complete-inputs-git-blobs.json.gz)

The complete CLI/full-package input set contains **10,634 files**: root files, codex-rs, scripts, .github and docs. Each was checked against its Git blob. Earlier 10,207- and 10,320-input checkpoints are retained. The successful full gate and final source have identical input bytes.

The full command has **121** host-pressure samples, captured approximately once per second. Other collaborating desktop Cargo/download/copy work was held until this run ended naturally. The pressure record does not separately time WAL construction, reopen/replay, preflight or postcondition reads; their individual durations and the exact timeout stage remain unobserved.

The first local shared clone exited 128 because a promisor source object could not be fetched. A later whole-tree checkout was intentionally cancelled before source edits; the isolated checkout was materialized from read-only object alternates and normal sparse checkout. The first native command exited 101 because the original module catalogue was absent. Complete docs/configuration inputs were subsequently materialized and verified. An intermediate input verifier compared symlink text with dereferenced file bytes; both representations were then verified consistently. Original logs and recovery records are retained.

Scoped Clippy returned 0 but removed a redundant `.clone()` from a Copy value in an existing inline test in `runtime_codex_quarantine.rs`. The source guard correctly ended its enclosing job with exit **1**. That edit is outside this frozen fixture phase; the exact tested bytes were restored before final format. This correction remains separate from the qualified five-line test change.

## Final selected SHA256

| File | SHA256 |
| --- | --- |
| codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs | 391cc8e49099b59ea468f31643706d47ae7c615b4e080f2bafaa130401dcf49b |
| codex-rs/hepta-neuron/src/metrics.rs | 6740a9d90dabbf5a1472fff0878e330bafad37587f59d45f781200e011ac3742 |
| codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs | 10f58a0d05aea618fc54f14300053b94dd8a3ac7f8cf070a02aa53a9fcea3857 |
| codex-rs/hepta-infer-worker-host/src/neuron_microbatch_tests.rs | 0d6aa88166c3e17d597b68ed677123b18a60a6ab6a863927f0c944a3fcd5f14f |

The first three rows are unchanged production call-chain files; the fourth is the sole changed test. The original PR itself changes two production files and this regression test; the authorizer is an additional unchanged caller recorded for provenance.

## Reproduction entry points

Use a clean checkout of the frozen source and a dedicated target, following its AGENTS.md.
The execution records retain the exact environment, pinned V8 resources and command timings.

```sh
cargo build --locked -p codex-cli --bin codex -p codex-code-mode-host --bin codex-code-mode-host
just test --locked -p codex-hepta-infer-worker-host -E 'test(full_metrics_wal_rejects_batch_before_backend)' --test-threads 2
just test --locked -p codex-hepta-neuron -p codex-hepta-infer-worker-host --test-threads 2
just fix --locked -p codex-hepta-neuron -p codex-hepta-infer-worker-host
just fmt --base 0855b1ed0d52b43f0f301e72816e98c225c796ca
```

Run these from codex-rs with the recorded CARGO_TARGET_DIR and V8 environment. The real fixture uses HEPTA_COGNITIVE_TEST_CODEX_EXE pointing to the source-built CLI. The execution scripts are provenance for this recorded run, including its preparation guards and absolute task paths.

Raw files are losslessly gzip-compressed; [artifact-index.jsonl](artifact-index.jsonl) records original and archive byte counts and SHA256. [SHA256SUMS](SHA256SUMS) covers the committed evidence files.
Windows execution and exact final-head CI remain separate from this Linux run. This evidence establishes existing package/test behavior; external-user verification, production readiness and PoUW/useful-work claims are separate qualifications.
