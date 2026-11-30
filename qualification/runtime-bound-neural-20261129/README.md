# Runtime-bound append with the actual six-package environment

The explicit `append_runtime_bound` profile completed a fresh engineering
qualification on the retained ROG environment. The actual runtime inventory
contains **19,962 files and 1,342,848,370 bytes**. Two separate append processes
restored the independently pinned state, and a third process cold-loaded the
resulting bound Predictor. They completed **12 actual neural generation calls**
using the original 1,224-parameter GPT-2 plus LoRA Cells. The second append
regenerated zero old training rows. No packages were installed and no Cell
weights were trained or edited.

This closes the missing real-environment execution check for this new profile.
It does not establish a complete native-loader or driver closure, a useful-work
reward, scientific improvement, or foundation-model capability. The two authored
development inputs still produce one success and one failure. There is no
independent held-out example and no speed comparison in this qualification.

## Exact source and new execution budget

The executed source is a 37-file frozen subset of candidate
`7c85a33292d97e74d63d0490f4a32bc4641e1263` (PR #7503), with numeric-parent commit
`375bde01066030660722408881a5ad6ce1fede84` (PR #7502). Every indexed source file
was matched to the published candidate's Git blob identity; the result is in
`GITHUB_FROZEN_SOURCE_MATCH.json`. The frozen source-manifest SHA-256 is
`fffaecb619f249af643b137619d45a583277e77968d4e5b6ad839a1fc1b8ee37`.

`qualification-source.tar.gz` contains those exact source bytes, their frozen
manifest, the original model archive, and the executed harness and preregistered
plan. Its SHA-256 is
`cca474f1cad12fa865ae042ef4ca648f1d404e44bd945fa842ea931d358eee7b`.
The code epoch was not changed during or after the run. Existing states from
the earlier unbound implementation were not relabeled or migrated.

The new budget was 12 generation calls, a requested 100% CPU quota, one model
thread, a 4 GiB memory limit and a 600-second process timeout. The host was
shared with unrelated work. The model tensors were checked to reside on CPU;
the run did not modify device visibility settings. In particular, it did not
reuse the earlier failed `HIP_VISIBLE_DEVICES=-1` override. Model loading was
offline. The exact executable was the retained
`/home/qian-qi/work/cell-router-481716a03823/env/bin/python`.

The host-recorded run interval was 2026-11-30 00:03:49.588952 to
00:04:52.170015 UTC. There were four distinct child PIDs: inventory, first
append, second append, and prediction. The final durable process receipt reports
exit code zero with complete, untruncated output. The later read-only postcheck
and packaging job also completed with exit code zero.

## Actual runtime coverage and state capacity

| Installed distribution | Version | RECORD files |
| --- | --- | ---: |
| NumPy | 2.5.2 | 1,062 |
| Torch | 2.13.0+rocm10.0.0 | 13,982 |
| Transformers | 4.57.3 | 4,464 |
| PEFT | 0.18.0 | 374 |
| tokenizers | 0.22.2 | 47 |
| safetensors | 0.8.0 | 24 |

The six RECORD inventories total 19,953 files. The declared directory roots
include nine additional files, so the actual closed inventory of those declared
roots contains 19,962 files. It includes the installed package directories,
metadata, `numpy.libs`, and recorded entry scripts. The existing descriptor-based
artifact verifier checked all 21 roots and required every recorded installed
file to be present. These were the installed distributions used by the retained
environment, not substitute copies in an unrelated directory.

The canonical manifest is **3,990,447 bytes** and has SHA-256
`19fa03750e06afb4a42df9382b79c4909330ef278857a5a735b46bf356a79313`.
The first and second persisted bundle states are respectively **3,999,562** and
**4,000,539 bytes**, below the existing 8 MiB state limit. This is evidence that
this actual environment fits the limit; larger inventories remain bounded by
the same admission limit.

The manifest was snapshotted and checked against installed distributions before
model work. The actual profile then checked the runtime around fitting and
Predictor loading. An additional whole-runtime check after all 12 generations
passed with the same manifest. Interpreter version and executable hash are part
of the binding. Caller-supplied manifest, state and bundle pins are retained
separately from the objects they identify.

`runtime_closure_complete` remains false. RECORD coverage and declared directory
bytes do not attest all transitive imports, already imported objects, shared
library mappings, import hooks, operating-system libraries, ROCm driver state
or host state. The checks do not prevent all change-and-restore races or make
mutable storage immutable. The profile checks fit/load boundaries rather than
rehashing the runtime on each prediction. The legacy unbound `append` profile
is unchanged and remains outside this stronger binding scope.

## Original model bytes, actual calls and task failure

The model archive is the retained
`CONSUMER_CIRCUIT_ORIGINALS.zip`, SHA-256
`08640f268030dbb74b97cc63f1631e510848c99b8522231314b1f2a9b5c83099`.
All 14 copied material files match that archive exactly after the run. The
architecture is the existing one-layer, one-head GPT-2 with width eight,
vocabulary eight and 24 positions. Each original loader returns 1,224
parameters including its existing adapter. The two loaded parameter hashes
are distinct and each is stable across all three neural child processes.

The instrumentation calls the original `coding_sft.load_predictor` and the
returned original `predict`; it records results and enforces the call budget.
It does not replace generation, logits, model weights or answers. Each generation
has an output limit of one token. The retained `ACTUAL_CALLS.json` files and
graph/prediction records contain all 12 measured outputs and token sequences.
The word “generation” here counts original `predict` calls, not every internal
layer operation. There are six actual model loads in total.

Only the 18-coefficient linear prompt router is updated: eight fixed lexical
features plus a unit bias for each of two graphs. The ridge is 0.375;
output-token and model-call penalties are 0.125 and 0.25. No gradient or other
update to either Cell's neural weights occurs. This run therefore cannot compare
direct weight editing with backpropagation.

The newly authored rows are `test-1401` and `test-1402`. Their records explicitly
declare synthetic development provenance and authorization. They do not
consume old E1–E6 sample or execution budgets. Prediction uses these same two
training rows, so its result is a development check, not a generalization test.

| Input | Required value | Connected graph | Disconnected graph | Bound Predictor |
| --- | ---: | --- | --- | --- |
| `train` | 1 | `1`, passes | `0`, fails | `1`, passes |
| `keep` | 1 | `0`, fails | `0`, fails | `0`, fails |

The second row's failure is retained. Neither runtime binding nor incremental
router fitting repairs that task. No quality improvement is inferred.

## Measured costs

| Separate child | Generation calls | Model loads | Outer wall seconds | Child CPU seconds |
| --- | ---: | ---: | ---: | ---: |
| Inventory and installed coverage | 0 | 0 | 11.501519 | 5.908948 |
| First append | 4 | 2 | 16.583792 | 16.316817 |
| Second append | 4 | 2 | 20.454503 | 20.327668 |
| Cold bound Predictor | 4 | 2 | 14.039117 | 13.751291 |
| Qualification wrapper | **12** | **6** | **62.580919** | **56.304724 summed child CPU** |

The wrapper wall interval includes source checks, initial inventory generation,
installed-file coverage, the repeated full runtime checks, model loading,
generation, state serialization, all four child interpreter startups/exits,
and orchestration. The CPU column sums process CPU from the child processes,
including their threads; it excludes the small wrapper CPU cost. The bound
Predictor's own loading interval was 10.834365 seconds. “Cold” means a fresh
interpreter and fresh model construction; the operating-system file cache was
not flushed, and earlier runtime hashing can warm it.

Separate retained costs are the final whole-runtime/model postcheck
(2.984228 wall / 2.971687 CPU seconds), evidence compression
(4.922291 wall / 4.913713 CPU seconds), and source-capsule staging body
(0.009806 wall / 0.008709 CPU seconds). These body intervals exclude their
interpreter startup and transport overhead. Read-only environment discovery,
tool/network round trips, source transfer and evidence downloading are outside
the qualification wrapper interval and are retained as separate tool receipts.
There is no claim that 62.58 seconds is the latency of the entire audit session.

The large declared-byte reads add real cost. There is no unbound performance
control, randomized ordering, replication, dedicated hardware, or same-quality
training comparison in this new qualification. No speed advantage is claimed.

## Independent evidence audit and reproduction

`audit_evidence.py` uses Python and NumPy, without importing the tested router
or loading a neural model. It verifies the full source/evidence archive hashes,
all 76 indexed raw files, the 37 published source identities, all 14 original
model material files, the runtime manifest, reconstructed execution binding,
independent caller pins, state chain, call order and count, measured answers,
CPU parameter-load receipts, and cost totals. It independently reconstructs
features and utilities, checks Gram/RHS/YTY, and solves augmented least squares.
The maximum coefficient difference is **2.220446049250313e-16**. `AUDIT.json`
retains the successful result. This audit executes zero new generations.

The complete raw archive is retained as three contiguous binary pieces to keep
each publication blob below 512,000 bytes. Concatenate them in numeric order;
the resulting `raw-evidence.tar.xz` is 891,292 bytes with SHA-256
`ef5ac75ca937c8a2f0d0af1f6f479122b70ed3de91c4ecfb642b1ad7d0685525`.
`PACK_RECEIPT.json` contains each piece's byte count and SHA-256. Their raw
contents were not rewritten for publication. The audit helper reads the pieces
directly:

```sh
python audit_evidence.py --output /absolute/new-audit-result.json
```

Keep the three pieces, `qualification-source.tar.gz`, and
`GITHUB_FROZEN_SOURCE_MATCH.json` beside the helper. The source capsule and raw
archive contain the exact host-specific invocation, material paths, budget,
caller pins and output guards. They are execution records, not instructions to
overwrite an old run. A new execution needs a distinct directory and an
independently qualified runtime; modifying source or declared runtime bytes
creates a different execution identity.
