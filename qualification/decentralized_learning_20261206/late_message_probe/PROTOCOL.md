# Late message causal qualification

This probe is specified before execution. Its case construction follows the
source timing and graph, not selection of a fresh-scoring candidate. It tests
a causal limit absent from the original task: source A's
content arrives after stride 8's last periodic refresh at step 32. It does not fit
heads, assess learned task accuracy, or select any parameters.

Use all six published parent baselines and each template's predeclared program
candidate index 11 (absolute gains 8 and 4, shared bias shift 12). Do not select a
candidate from fresh scores. All parent source/input identities remain pinned.

Sixteen examples differ only in source A's content: plus/minus 1/8 through 1.
A content and marker occupy steps 35..38. B is always 0.25 at steps 16..19.
Query is always A, present at steps 30..39. A source's own state must respond,
but the stride-8 sink's full state must be bitwise identical across these inputs.
The causal reason is that no post-arrival A message crosses the only A→sink edge
before the final state. A head recalibration cannot recover an unobserved value.

Run the unchanged canonical stride-1 and stride-8 runtimes. Independently duplicate
the stride-8 scheduler and require bitwise equality with the canonical full state.
Then add one source-local event rule: on the step after that source's marker rises,
refresh that source's three-number message, unless a periodic refresh already
occurred. The sender uses its own marker only. This reads no target or other
source's private input. The B and A events add refreshes at steps 17 and 36.

Periodic cost is ten edge messages × 12 bytes = 120 logical bytes per episode.
The event schedule adds two edge messages, for 144 logical bytes. Stride 1 uses
80 edge messages, or 960 bytes. These figures exclude network headers and timing.
State/feature sensitivity after adding events is recorded, whether positive or
zero. No nonzero threshold is retroactively chosen and no accuracy claim follows
from mere sensitivity. Full states and input arrays are retained for all cases.

The structural lower bound is separate from this finite probe: if A is uniform
on [-1,1] and independent of all sink-observable information Z, then every
estimator g(Z) has E[(A-g(Z))²] ≥ E[Var(A|Z)] = 1/3. The bound applies to the
late-uncommunicated-input condition, not to the original early-input task.
It does not claim event-triggered communication solves arbitrary delays, losses,
dynamic users, training or closed-loop stability. It motivates explicit message
freshness and deadline dependencies in the circuit execution contract.

The source is published before running. Use one numerical thread, a create-only
output directory, retain failure output, and record whole-process wall/CPU costs.

Before execution, independent source review requested retention of the duplicate
periodic full state and byte-level comparisons including dtype/shape and signed
zero. These evidence-only refinements, plus all four state-invariant summaries,
are included in the final source freeze. No input, candidate, schedule or acceptance
condition was chosen from a probe result; no earlier probe execution occurred.
