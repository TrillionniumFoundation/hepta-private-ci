# Native Bellman oracle adapter and validation status

## Current executed status

The real Rust driver compiled successfully on the configured `desktop` runtime
host with pinned Rust `1.96.0` (`ac68faa20`, LLVM 22.1.2). The independently
enumerated policy fixtures then passed **35 models / 1,224 cells**, with no
mismatches and a maximum absolute value difference of
`1.5265566588595902e-16` at the declared `2e-12` absolute/relative tolerance.
The comparison covers feasibility, selected action, immediate cost and value.
The same binary also passed 12 protocol checks, including oversize/invalid
input rejection, complete valid output and nonzero exit on a closed stdout pipe;
see NATIVE_PROTOCOL_RESULTS.json.
The formatted driver has **130 lines** and imports the actual solver; it does
not contain another Bellman implementation.

The durable runtime job is `1a27806046d-10ced-1c68b`, completed with exit 0 and
complete durable output. `DIFFERENTIAL_RESULTS.json` contains the executed
comparison; `DIFFERENTIAL_ATTEMPTS.json` preserves the initial blocked attempt.
`FORMATTED_MANIFEST.json` records the input/output hashes of all five formatted
Rust files. The solver hash at this execution is
`dc4aa49722d0e759ceb362167825c777d5c9e180bfbef557771fa074e79fe7d8`.

A separate attempt to compile the solver unit tests with bare `rustc --test`
failed because `pretty_assertions` is an external Cargo dev dependency. No unit
test pass is inferred from that attempt. The normal crate gate subsequently passed in a complete isolated Cargo
workspace: `just test --locked --offline -p codex-hepta-ndu` ran 166 tests,
166 passed and 0 skipped, including 6 generation-control unit tests and the
new typed generation-control feedback integration test. `just fmt` also
returned exit 0 with unchanged source hashes. The offline flag only selected
existing dependency cache data; the repository nextest wrapper, package scope,
lockfile and source were unchanged. `RUST_GATE_RESULTS.json` records the result
and hashes; `RUST_GATE_TEST_LOG.txt` retains the log with host home paths redacted.

The required scoped just fix --locked --offline -p codex-hepta-ndu also
returned exit 0. All transferred source hashes, Cargo manifests and lockfile
remained unchanged; see RUST_FIX_RESULTS.json and RUST_FIX_DIFF_AUDIT.json.
No tests were rerun after fix, as required by AGENTS.md. The redundant cold-cache
fetch attempt was cancelled through its owned Runtime job after the cached
standard gate passed; its cancelled terminal state is retained in the history.

## Historical status at preparation (retained)

Before formatting, `native_control.rs` was a 111-line, standard-library-only stdin/TSV adapter. It
imports `codex-rs/hepta-ndu/src/generation_control.rs` using an explicit relative
`#[path]` and calls `solve_generation_control_v1`; it contains no second Bellman
implementation. It opens no caller-selected files and launches no commands.

At initial preparation, the container had no `rustc`, `cargo` or `rustup`. A bounded connection
attempt to the official Rust 1.96.0 distribution manifest timed out. Therefore
**the adapter had not then been compiled or run, and no native differential
comparison or Rust test pass was claimed**. Source inspection confirmed the
relative import exists and the driver is below 150 lines; that does not prove
Rust compilation or numerical agreement.

The repository pins Rust `1.96.0` with `clippy`, `rustfmt` and `rust-src`.
Task-local `just 1.59.0` was copied to `/tmp/ndu-tools-3179/bin/just`; that did
not supply the missing compiler or `cargo-nextest`. Executor resets subsequently
removed temporary files. A later local Rust 1.96.0 compilation returned exit 0,
but its binary was lost before comparison. The durable remote execution above
is the retained native comparison evidence.

## Input protocol

Read one complete model from standard input, followed by EOF. Input is UTF-8,
at most 1,048,576 bytes. Fields are separated by whitespace; line placement is
only for readability. There are no comments, filenames, expressions or commands.

```text
N B H eta
emit_utility emit_units K
cost_units utility_charge M
next_state probability
... remaining outcomes, refinements and states in order ...
```

- `N`: number of states, 1–256. State IDs are their zero-based input order.
- `B`: integer budget, 0–4096; `H`: integer refinement horizon, 0–32.
- `eta = 0`: expected-value profile. Nonzero eta is passed to the solver's
  entropic profile and must satisfy its current finite risk-aversion contract.
- For each of the `N` states, provide its emit utility, emit cost and `K`, the
  number of refinements (0–8).
- For each refinement, provide its immediate cost, utility charge and `M`, the
  number of outcomes (1–16).
- For each outcome, provide the successor state ID followed by probability.
- An extra token, missing field, invalid numeric field, invalid UTF-8 or an input
  above the byte bound is rejected. Semantic and work limits are checked by the
  imported solver, including probabilities, utilities and continuation budgets.

The driver reserves bounded vectors before calling the solver. It reads at most
the input cap plus one byte so an oversized input does not cause an unbounded
allocation. The solver's work limit also bounds the number of emitted rows.

Example: two states, budget 3, one refinement step, expected value. State 0 can
emit utility 0 or pay one unit to reach state 1, whose emission costs one unit
and has utility 0.8. This input is an example, not an executed native result.

```text
2 3 1 0
0 1 1
1 0 1
1 1
0.8 1 0
```

## Output protocol

On successful solution, standard output is a TSV table with this exact header:

```text
steps	budget	state	action	value	cost_units
```

Rows cover all `steps = 0..H`, then `budget = 0..B`, then `state = 0..N-1`, in
ascending nested-loop order. The fields are:

| Field | Meaning |
| --- | --- |
| `steps` | Remaining refinement steps |
| `budget` | Current available integer budget |
| `state` | Zero-based state ID |
| `action` | `emit`, `refine:<zero-based-index>`, or `infeasible` |
| `value` | Scientific notation with 17 significant decimal digits (`.16e` in Rust), or `NA` |
| `cost_units` | Immediate cost of the selected action, or `NA` |

`cost_units` is **not** expected total future cost. An infeasible query has no
action value and is represented by `infeasible`, `NA`, `NA`; it is not assigned
an artificial zero utility. Exact ties follow the imported solver's emit-first,
then refinement input order. The driver does not alter tie handling.

Invalid input or solver rejection produces a bounded diagnostic on standard
error and exits 2. Input validation and solving happen before the TSV header is
written. A stdout failure also exits 2; a consumer must require exit 0 and the
complete expected row count, not accept a partial pipe as a successful result.

## Reproducible compilation when the pinned toolchain is available

Run from the repository root. Use a task-specific temporary output directory:

```sh
mkdir -p /tmp/ndu-native-3179
rustup run 1.96.0 rustc --version --verbose
rustup run 1.96.0 rustc --edition=2024 -C opt-level=2 -C overflow-checks=yes \
  experiments/multimodal_output_portfolio/control_20261214/native_control.rs \
  -o /tmp/ndu-native-3179/native_control
/tmp/ndu-native-3179/native_control < /absolute/path/to/model.txt
```

The input redirect is supplied by the invoking shell; the adapter itself never
accepts a file path. Pin and record the actual driver, solver, fixture and binary
hashes alongside compiler identity and the complete comparison result. Recompile
after changes to the imported solver; an old binary does not test a new source.

The separate Python oracle should serialize precisely the protocol above and
compare every table row: feasibility, chosen action, value with an explicit
floating-point tolerance, and immediate selected cost. A success from only the
Python reference does not establish native agreement. Include malformed-input,
oversize-input and stdout-completeness checks once the binary exists.

## Repository gates

The crate package is `codex-hepta-ndu`. The standard gate is the repository's
`just test -p codex-hepta-ndu`, not a replacement `cargo test` invocation. From
`codex-rs`, the normal formatting and scoped testing commands are:

```sh
just fmt
just test --locked -p codex-hepta-ndu
```

The local initial gate attempts failed for missing Rust tooling; their results
remain historical evidence. The pinned remote toolchain now supplies those
tools; the complete-workspace gate passed as recorded in RUST_GATE_RESULTS.json. The successful
standalone driver comparison supplements this gate; it does not establish model
sufficiency or full multimodal training quality.
