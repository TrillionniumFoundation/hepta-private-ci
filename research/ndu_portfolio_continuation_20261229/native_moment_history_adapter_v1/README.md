# Observable history adapter for the native moment-NDU solver

The canonical Rust crate now exposes `solve_research_moment_history_controlled_v1` for a declared two-decision task. The adapter preserves each action/observation history as a separate state and uses the existing stochastic finite-NDU solver to return a complete recursive policy. Its assembly and numerical solve share one work counter, deadline and cancellation token.

The fixed crate test run completed **130 tests, 130 passed, 0 skipped**, including **seven new history tests**. The required scoped lint subsequently completed without changing any of the six tested source files. These are finite interface and regression results. Natural observation laws, physical execution, encoder/decoder quality and complete event costs remain outside this result.

## Canonical changes

The six current files are under `codex-rs/hepta-bellman-operator/src/`:

| File | Change |
|---|---|
| `stochastic_finite_ndu.rs` | Extract the existing solver body into an internal shared-counter entry; the existing public entry still begins at zero. |
| `research_moment_history_types.rs` | Typed task, action, observation, terminal and returned policy structures. |
| `research_moment_graph_input.rs` | Validate finite menus, complete outcome rows, semantic bindings and bounded identifiers. |
| `research_moment_graph.rs` | Assemble the history graph and invoke the original solver with the consumed work prefix. |
| `research_moment_graph_tests.rs` | Seven analytic and admission regressions. |
| `lib.rs` | Private module declarations and explicit public exports. |

The two previously existing files were compared with the current main branch before publication. Their original bytes still matched the reviewed base. The four new file paths were absent. No Cargo dependency or unrelated source change is included.

## Model and mathematical scope

There are exactly two decision layers and a terminal layer, with one supplied time increment per slot. Local menus contain at most four entries. The admitted representation has at most 145 nodes, 68 actions and 144 outcomes; terminal-layer validation includes zero-count outcomes. The same observation label in different histories does not merge their states. Each numerical law and semantic label contributes to the retained identity binding.

Rates and terminal losses use the existing tick convention. The solver applies the time increment to a rate once. This adapter does not perform a physical-to-tick or rational-to-count conversion, so any such upstream approximation still requires its own error accounting. Logical work units do not measure host instructions or physical fees.

The information example pays a first-slot fee and then chooses different output actions after two visible observations. Its exact finite root value is `-1/8`, compared with `-9/32` for the blind alternative. A separate half-time-step example has root value `-7/12`, detecting a duplicated time factor. These are analytic regression fixtures, not measured natural-data quality gains. Full derivations and restrictions remain in [the original method](source_v1/SOURCE_METHOD_V1.md).

## Actual validation

| Stage | Retained outcome |
|---|---|
| Original source review | 28 source, mathematical and interface checks; frozen proposals and patches retained. |
| `just fmt` | Four formatting-only diffs and two unchanged files; original source-only and not-yet-tested labels remain unchanged. |
| `just test -p codex-hepta-bellman-operator` | One test invocation, exit 0, 130 passed, 0 skipped. |
| Independent actual review | 18 semantic checks and 152 metadata checks, without compiling or testing again. |
| `just fix -p codex-hepta-bellman-operator --locked` | One actual lint invocation, exit 0, six source files unchanged, no additional test invocation. |

The original test checkout was based on `50e89500d0c1b33963646dd19b5f794614865ff4`. The changed files were working-tree modifications at that time, not part of that base commit. The six published canonical files equal the independently reviewed formatted files that were tested and later linted.

The new test source contains twelve adapter calls, five returning and seven rejecting, plus one direct call to the old solver for the shared-counter comparison. The test log supplies named-test outcomes, not a separate per-call execution trace; the source-level call count is kept distinct from observed test counts.

The test log records 52.44 seconds of compilation and 0.753 seconds of nextest execution. The supervised tree took 53.645270312 seconds, and the complete test wrapper took 53.908601991 seconds. The later lint tree took 19.762998826 seconds; its complete wrapper took 22.535979985 seconds. These nested measurements are not added together.

Both jobs retained authoritative success and complete descendant cleanup through ECHILD. Before/after resource records show the supervisor in its own 2 GiB cgroup with a one-CPU quota and a 16 GiB process address-space limit. The cgroup `memory.current` values are observations, not a measured peak. There is no separate continuous membership trace for the child. The fixed tree/outer limits were 540/600 seconds.

## Failures and revisions preserved

The independent actual reader V1 compared differently shaped before/after metadata as whole objects and reported a mismatch. Its source and failed report remain under `reviews/actual_v1/`. V2 changes only that schema alignment, keeps the complete identity comparison, and passes 152 checks. This reader correction did not rerun Rust tests.

The first lint preparation attempted to clone an existing partial repository and failed while Git tried to obtain a missing promisor object. Its H job failed with exit 1, the clone returned 128, and **lint/test calls were both zero**. The separate V2 preparation copied the already materialized checkout and its Git metadata into a bounded independent directory, verifying the copied bytes and leaving the tested checkout unchanged. The actual lint then ran once and made no source edits. The original failure, the versioned wrapper and the precise preparation change remain in this package.

The unused `imbl` patch warning from the original commands and Clippy's two existing duplicate-module warnings remain in the original logs. No dependency update or unrelated warning cleanup was performed.

## Evidence layout and exclusions

`PUBLICATION_MANIFEST_V1.json` maps every included file to its original path, byte length and SHA256. Canonical files are not duplicated as a second current-source tree in this evidence directory. The original unformatted proposals remain as historical source artifacts.

- `source_v1/`: original proposals, baseline files, patches, method, freeze and source review.
- `format/`: exact format freeze, six diffs and formatter outputs.
- `actual_test/`: original test command, identities, supervision, resources and complete logs.
- `reviews/`: both versions of the independent actual reader, reports and correction.
- `lint_source_v1/`, `lint_source_v2/`, `actual_lint/`: failed preparation, revised isolated preparation, successful lint and unchanged-source evidence.

Private H status fields and session control are excluded. The full 2,125,748-byte isolated-checkout copy manifest remains at its original ROG path with SHA256 `d7169ab6b592b5c575069377fc709b869ca0aa80ac0f55fe09da1d4bd27db2dd`; the public lint readback explicitly identifies it as an external original whose identity was read, rather than claiming this package contains its complete bytes.

This adapter supplies a finite planner interface. It does not authenticate real observations, reserve or reconcile physical execution fees, drive HCSN or an encoder/decoder, acknowledge a delivered output, or enable a production policy. Existing negative natural-data results and unknown runs remain unchanged.
