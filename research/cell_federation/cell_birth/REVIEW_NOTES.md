# Mathematical cross-review and reference scope

The initial theorem and finite numerical protocol were committed in
09250cd85a5834ebb6a7e4cac021d0ae21cacc66 before reference implementation.
An internal mathematical cross-review by /root/hcsn_circuit confirmed the
common mixed-read domain, contraction, drift metric, fixed-point displacement,
H/D/P recurrence, finite block envelope and the separate Q24 rounding allowance.

The review identified a real retirement omission: a constant function version
does not immediately make the stored state equal to the anchor. The revised
THEORY.md keeps coverage until an actual current-version anchor/reset update
is successfully published, records its real cost, and retains the independent
reader-quiescence requirement. The previous theorem remains in Git history.

The reference helper checks only numeric retirement prerequisites. Its result
does not prove an actual owner publication, receipt, epoch fence or reader
quiescence. Development tests include the old stored-state counterexample and
an old-parameter update that still fails the anchor condition. These tests are
separate from the unchanged 441-evaluation main birth protocol.

The reference solver tracks numerator/denominator sizes of explicit rational
values in Gaussian elimination, including elimination products. Python integer,
GCD, allocation and interpreter-internal temporaries are not measured by those
bit-size fields. Submitted inputs retain the 128-bit cap; computed exact values
are not clipped to it. No timing comparison with BP is made.

The main protocol counts 441 named endpoint/blended function evaluations,
or 1764 scalar row evaluations, plus separately recorded blend comparison
arithmetic, exact linear solves, gain checks and continuity checks. All such
work is included in the observed reference-process phase costs.

## Second independent reviews before any main experiment

The HCSN review identified a constant nonanchor row as a missing activation case.
Coverage now begins when an effective row ceases to be the constant anchor map;
the alpha=0, U=0, V=d counterexample and alpha^0 convention are explicit.

The Chain review checked all seven original source files and the 441/1764 work
counts. It found that pair comparisons were computed before their request was
journaled, and failed phases lacked partial timing. The comparison now runs
inside the recorded operation, and an active phase records complete=false and
partial wall/CPU in finally. Two focused journal controls are defined to exercise actual
comparison failure and successful exact return. Main matrix inputs, counts,
thresholds and the prospective PROTOCOL.json remain byte-identical. The original
11 reference tests and their source snapshot are retained; no main experiment
was executed under the superseded qualifier.
