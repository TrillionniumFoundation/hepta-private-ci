# Registered hybrid state-router execution

This runner implements NATIVE_PROTOCOL.json at protocol commit
062a93a145c9dc7fd1fd40042a7a7f68ecd238b8.
The fixed four-Cell experiment is separate from fixed-matrix scale evidence,
the previous host cube check and any subsequent Cell-birth extension.

## Scope and exact work

The host computes two-port softmax intervals, exact-complement Q24 routing
weights and half-up peer mixing. The reused HIA ELF computes only the actual
two-state local renewal. No new native code is generated. Local coefficients
remain the four frozen prepare/quantize profiles; manual row-0 bias switches
change function versions, not trained foundation weights or inferred teacher states.

| Case | Transitions | Cell updates | Native scalar calls | Fixed-point host local evaluations |
| --- | ---: | ---: | ---: | ---: |
| Integer reference, serial H=4 | 256 | 256 | 0 | 1024 |
| Integer reference, atomic B=2, H=2 | 128 | 256 | 0 | 1024 |
| Native, serial H=4 | 256 | 256 | 512 | 1024 |
| Native, atomic B=2, H=2 | 128 | 256 | 512 | 1024 |
| Separate native B=2 failed-batch probe | 0 published | 1 returned, then second worker unavailable | 2 | 0 |

The primary totals are 1024 native scalar calls and 4096 fixed-point host local
evaluations. Independent trajectory checking additionally calls the host integer
local evaluator 1024 times across the four main cases. The two reference backends
add 512 such evaluations. These three categories total 5632 function calls; 4096
is not a count of all host local work. Owner inline rounding formulas and other
arithmetic are retained in measured phase costs outside this function-call count.
The two extra failed-batch native scalar calls are separately reported.
Each main case has 64 real updates per Cell and 64 manually scheduled nonzero
bias edits. Batch workers execute sequentially and publish once; this does not
measure physical parallelism. The two schedulers have different read/version
histories, so equal Cell-update counts do not establish identical workloads.

Each endpoint uses exactly 128 synchronous Picard steps from the fixed midpoint.
A separate alternating-series oracle computes the continuous image at the
returned center. Its residual yields radius r/(1-alpha), with alpha=27/32.
A radius above 1/65536 fails the case; iterations and tolerances are not extended.
The eight residual probability evaluations per case perform no extra integer
Cell evaluations. Development fixtures are accounted outside all main totals.

## Clocks, gates and failures

At prestate x^k, current logical function F_k is staged-or-active. Value and
feature reads use their separately registered old-coordinate indices. A positive
parameter age chooses the complete stored F_(k-age). Every worker in a batch
reads the same immutable prebatch histories. Full success publishes x^(k+1).

Every prestate uses the finite envelope B_k, including its initial window.
The qualifier rejects interval-readback inconsistency U_k>B_k+2*radius.
This check does not observe the unknown exact error directly. At the terminal
state it separately requires B_T<=1/16 and independently enclosed U_T<=1/16.
The terminal function is F_(T-1); no extra edit, generation or update is created.
Poststate distance to p_k is labelled as a diagnostic with distinct clocks.

The API can stage equivalent parameters as a new generation. The statement
zero_function_generations_created=false is verified only for this experiment's
bias schedule. Its nonzero function change has a concrete witness: set Cell 0's
feature-ready coordinate to 1/2, the two peer ready coordinates to 1 and 0;
the positive local ready coefficient multiplies a strictly changing logistic
probability. This does not define general equivalent-candidate API semantics.

Both H-specific aggregate refusal probes anchor drift to active and retain
the first pending endpoint. A backend failure preserves old state, clock,
active/staged functions and histories, publishes poison, and refuses retry.
The separate native probe retains worker 0's two actual scalar returns and
injects worker 1 unavailability before FFI. It is not a native trap test.
A later independent scientific check can fail after state publication; that
actual completed owner state is retained, never rewritten as an unpublished batch.

## Source package and one-shot runner

Build a fresh source package from the reviewed Git commit. FROZEN_SOURCE.json
lists exact byte sizes and SHA256 values for all imported repository Python
files, the native profile/ELF encoding, pinned physical model, source tests and
research notes. Source bytes are checked against Git when packaged and before
and after execution; protocol and repaired NativeReturnPrefix hashes are pinned.
Retain the package, packaging script, full command and durable job record.

On a Linux x86-64 configured host, run the frozen source package once:

```sh
python3 -m tools.hcsn.direct_stem_20261227.hia_renewal.run_state_router_native_suite \
  --source-commit REVIEWED_GIT_COMMIT --output ABSOLUTE_NEW_OUTPUT_DIRECTORY
```

The suite creates five fresh child processes in the table's order. It stops on
the first failed case and preserves the unattempted list. It never retries for
success or substitutes a smaller edit or tolerance. Each child retains logs,
a complete event journal and one repaired native return prefix per worker.

Within each scheduler, SEMANTIC.json compares complete typed states, versions,
admission/refusal decisions, read indices, probability words, mixed states and
returns. Raw journals retain fresh owner labels, timing, paths and host data;
the suite declares owner correspondence and compares full semantic JSON objects.
The focused replay control changes one word in a retained real trace and must
detect the difference without invoking a Cell again.

## Cost interpretation

Each case retains phase wall/CPU costs, per-worker backend intervals including
native-prefix durability, router/mixer costs and independent verification costs.
Journal append costs overlap enclosing phase costs and must not be summed twice.
The suite separately measures complete child processes and captures stdout/stderr,
wrapper CPU and child user/system CPU. No cross-host or training speedup is claimed.

Cache states include hits, misses, current size and capacity before/after fixed
point setup and the main trajectory. Miss deltas count actual interval
recomputations. Selected Taylor orders are retained for every fixed-point output;
the main output-order histogram is separate from cache work. Attempted and returned
groups are distinct, and unfinished internal work is unknown when not observed.
All original failures and elapsed costs belong to the evidence.
