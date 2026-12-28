# Editable feedback owner: isolated compilation V2

V1 and its unexecuted compile plan are retained. This version supersedes only
compiler waiting and actual supervisor binding; no Rust or owner function changed.

This is a prospective compilation protocol. It is not a model qualification,
an owner execution, a test run, or permission to use a source.

## Exact source layers

The native API is the complete three-crate Git source at
`08e013ee3bb077a906c60fa9c4798ada5dadbebc`:
`hepta-neuron`, `hepta-types`, and `hepta-infer-core`.
All ordinary tracked files are copied. No reduction of a crate's Rust source
is permitted. The source receipt lists every Git blob and content digest.

Six new wrapper files and the two unchanged shared files come from
`02f076b5e348c1974af9ed8ee6f29d9100a7917d`.
Their original repository paths are preserved, including the relative module
paths. The isolated neuron Cargo manifest receives only one explicit binary
registration. The original manifest and exact appended text are retained.
This leaf overlay does not modify the original source tree.

The existing three-member workspace and 27-package lock templates are copied
at their previously bound exact digests. Preparation additionally compares
workspace declarations/profiles and every external package's source, version,
and checksum against the API commit. Support files are the original
rust-toolchain.toml, rustfmt.toml, and clippy.toml. The compilation helper is natural_compile_execution_v1.py at commit
36c67d771996091d5a9f3251a7ed8774c0dc7408, SHA256
e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75.
Source-only preparation retains its original helper separately; it never
launches Cargo or the new binary.

## One compile request

Only the frozen START_COMMAND.json may start the outer runner. Its single
child runs compile_leaf_v1.py. The child issues exactly one Cargo request:

```text
/Users/qianqi/.cargo/bin/cargo build --offline --locked --release -p codex-hepta-neuron --bin hepta-editable-feedback-builder
```

The working directory is the isolated leaf's codex-rs directory. The target
directory is a new output/compiled/target. The actual frozen toolchain is
selected from rust-toolchain.toml. Cargo is offline, incremental compilation
is disabled, jobs=2, and Rust compiler wrapper/flag overrides are empty.
The complete explicit environment is retained in the plan and actual command.

The Cargo observation budget is 600 seconds and the outer-owned wrapper
budget is 660 seconds. Crossing either budget records failure, then continues
waiting for the same exact PID to terminate naturally. The helper has no
TERM/KILL or other signal operation, timeout restart, or Popen poll/wait reaper.
An exception after launch also waits naturally if exact-PID waitability is
still known. Lost waitability is explicitly unresolved; no success or retry
is inferred. Output collection and failure records remain retained.

The public tool rejected explicit timeout_seconds=0 in a separate verified
source-inspection workflow. This START therefore omits the optional timeout
field. Omission is not assumed sufficient: before any Cargo request the exec-
replaced outer Python process reads its actual runtime request, child PID and
supervisor source. The actual request must have missing/None timeout or exact
integer zero, no selected HIA worker deadline, and the exact frozen command
and environment. A nonzero server default refuses locally without compiling.

The actual supervisor must be 47,411 bytes with SHA256
0af32c1592056e9e8eae1ad6b6a20e78dfd5d44fd22a35cc0fa53fedc736710f,
whose reviewed ordinary deadline branch evaluates to None for that request.
The original runner/request/child files are persisted. Explicit cancellation,
host failure and unrelated external signals remain possible; no immunity is
claimed. The entry command uses exec so actual child PID equals this verifier.

Any budget excess, compilation error, unconfirmed child termination, missing
persistence, source change, or late wrapper failure remains failed. There is
no retry, fallback, test execution, or invocation of the resulting binary.

## Bindings and original evidence

Before and after compilation, the child checks every actual leaf input
including the Cargo registration, templates, and execution helper.
Unreadable or changed paths remain failures and are recorded. The outer
runner checks its complete Python/protocol/manifest inputs independently.

A successful BUILD.json binds the API commit, wrapper commit, source
manifest, source-before/source-after, exact Cargo PID/wait4 usage, raw stdout
and stderr, and the actual executable bytes. BUILD_PIN.json is emitted only
after that receipt has been persisted. An accepted compilation also requires
the outer FINISH to pass: an inner result or pin by itself does not erase a
later wrapper failure.

BuildPin is a content binding. It does not grant source authority, owner
adoption, permission to replay an origin, or qualification of the later
finite owner controls. A failed attempt is never relabeled successful after
editing a script.

## Cost boundaries

The Cargo command's exact owned PID provides wait4 CPU and raw maximum RSS.
The outer-owned Python child includes source verification, Cargo waiting,
result collection, BUILD and BUILD_PIN persistence, and its actual return.
Its CPU and elapsed duration are retained separately from the Cargo values;
they are nested observations and must not be added as independent work.

The outer runner also records its own CPU and wall interval before final
receipt publication. That interval excludes its final FINISH write and
stdout acknowledgement. The durable execution runtime retains the outer
command's actual terminal state and original output. No internal partial
timer is represented as complete end-to-end invocation cost.

Preparation and source archival are separate source-only costs. This
protocol performs zero RawPredictQ12 calls, zero Cell updates, zero HIA
calls, zero test controls, and zero risk reservations or rewards. Compilation
may execute Cargo/rustc build machinery; that is not a prediction.

## Subsequent gate

The later four-transition owner control will bind this actual BuildPin only
after review of the complete owner/harness closure and its separate finite
call budgets. Neither successful compilation nor a private native issuance
counts as owner publication. Existing L01 and eight extractor controls are
not rerun.
