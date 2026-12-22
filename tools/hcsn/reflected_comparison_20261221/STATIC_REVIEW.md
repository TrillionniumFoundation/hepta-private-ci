# Static review before the matched comparison

Status: preparation review only, 2026-12-21. No compiler, native scientific
executable, model forward, finite-difference evaluation or training job was
launched for this review. Python AST and JSON parsing are syntax checks only.
The final source package, executable ABI check and runtime execution remain
separate steps owned by the root task.

Revision: an additional pre-execution host-contract review found two issues
outside the initial native/owner API review: raising the inherited file hard
limit and detaching native stages from the outer runner's process group. Both
were corrected before scientific execution. The original preparation freeze
remains in Git history; this review now includes that correction. See
[HOST_CONTRACT_REVIEW.md](HOST_CONTRACT_REVIEW.md) for exact external evidence.

## Scope and conclusion

Reviewed the comparison entry, coordinates, retained batch handling, preflight,
candidates, training and records modules, the Direct target/collocation/solver
modules, and the execution protocol, owner, bootstrap and package builder.
No unresolved static execution blocker was found in this scope. This is not
a prediction of successful compilation, numerical qualification, endpoint
quality, cloud collection or a quality-matched speed advantage.

The exact files compiled into the executable must still be identified by the
builder's source manifest. This document does not substitute for that manifest
or claim that an arbitrary later checkout was reviewed.

## Coordinates and common comparison

- The four upper cells use the same eight effective coefficients each. The
  shared mutable raw support is exactly 32 coordinates; the other 134,
  including the 90 readout coordinates, are checked against the shared input
  initializer. Each arm independently starts from that initializer.
- For a gain mapped by softplus, dividing its raw cotangent by sigmoid(raw)
  gives the effective-coordinate derivative. The shared gain floor is 1e-8.
  Installation skips unchanged gains, so a zero edit does not introduce an
  inverse-softplus round-trip change. Installed effective gains are checked
  again; an illegal candidate is rejected without clipping.
- The 64 new preflight comparisons use two central-difference steps on each
  of the 32 effective coordinates of real fit example 17. Their saved plus
  and minus scalars, parameters and frozen-coordinate checks support later
  arithmetic auditing. No development input enters this preflight.
- Both search arms use the same full-vector infinity cap, eight signed scales,
  actual batch CE/correctness acceptance rule and tie order. Every legal
  candidate is evaluated and retained even when later rejected or unselected.
  Plain BP is a separate capped, gain-constrained effective-coordinate update
  with no search or extra candidate forward; its query budget is different.
- The BP baseline reuses its linearization's primal. Direct consumes the
  driver's retained primals. This avoids a hidden duplicate current-batch
  forward while retaining the actual costs of direction construction.

## Direct equations and evidence

The head target uses the fixed head and the analytic output CE residual.
Its common feature cap and one beta per example apply to the whole target
vector. It is therefore body-BP/JVP/VJP-free direction construction, not a
claim that no derivative information occurs anywhere in the method.

The current round coefficients are the ridge anchor. With standardized design
X/s and coefficient beta=s*c, the normal equations use the mean Gram plus
the identity and the mean RHS plus s*c_current. The two gain lower bounds
are transformed into the same standardized coordinates. All four active
sets, their solves, physical coefficients and KKT residuals are retained;
there is no post-solve clipping disguised as a constrained solution.

The forced path uses the old forced state to compute each step's observations,
the new reflected law, unchanged lower velocities and explicit lower-state
and mean/final feature checks. Its target feasibility is not asserted to
guarantee an improvement of the free recurrent model. That improvement is
measured only by the common free-forward search.

Q_ROWS.f64le retains every valid pair (q0, delta_q) in example/time/upper order.
COLLOCATION_ROWS.f64le retains each design8/drive row in the same order.
EVIDENCE_ROWS.json defines widths, counts and valid-prefix semantics. These
files make it possible to reconstruct the global beta restriction and full
Gram/RHS from saved numerical rows. Failed prefix rows are not padded into a
fictional complete trajectory. An attempted constraint can be counted before
it passes the condition required to retain a numerical row.

Declared infeasibility writes an unusable direction and explicit unattempted
candidate records, then continues the fixed batch schedule. An invariant or
unexpected execution/I/O failure aborts after preserving available evidence.
The outer receipt does not replace a missing unfinished operation with zero.

## Owner, bootstrap and packaging

The scientific protocol is independent of the host route. A separately sealed
RUN_PLAN binds the parent archive and source package by immutable public
commit URL, exact size and SHA256. The source package manifest binds the
binary, owner, protocol and full required source snapshot, without archive
self-reference. The bootstrap uses only the standard library and extracts
only the three explicitly permitted parent input members.

The owner verifies source/input identities, uses five sequential processes of
the same binary, and binds the exact preflight marker plus initializer bytes
before all later stages. A successful stage requires matching completed
SUMMARY/WORK receipts, explicit null in_flight and exit zero. Each attempted
stage has a started receipt before launch. Unknown suffix work stays unknown.

Actual CPU model, affinity and rlimits are recorded. Each requested limit is
an upper bound reduced to any lower inherited hard limit; before/after values
are retained for AS, CPU, FSIZE and NOFILE. The at-most2 GiB RLIMIT_AS is
per process and inherited by a child; it is not a cgroup aggregate memory cap.
The monotonic deadline originates in bootstrap and reserves time for archive
creation. A native stage stays in the runner-owned user process group and has
no compiler or descendant process in its API. The execv handoff replaces only
the user child in the reviewed runner, preserving the parent's finalization.
The result archive includes all actual candidate evidence and the exact three
input files used; original and staged inputs and package files are rehashed
after execution. A receipt-only fallback explicitly says the complete raw
artifact remains solely in the cloud runtime and may not survive release.

Static review found two build-evidence gaps, repaired before compilation:
compiler exceptions now retain elapsed wall/child CPU and actual exit or
unknown status in a finally block, with cleanup restricted to the owned
compiler process group; packaging now has a separate failure/timing receipt
outside the archive. These changes do not alter the scientific algorithm or
rewrite an already sealed build receipt.

## Interpretation limits

The initializer is a numeric warm start from the absorbing model. The fit
panel overlaps the training schedule; development was exposed by earlier
research. Endpoint evaluation is fixed at 24 rounds, with one shared initial
and one final development evaluation per arm. This protocol does not establish
independent test generalization, from-scratch training, full-parameter learning
without BP, multimodal superiority or HIA acceleration. The native reference
BP computes frozen-coordinate and input cotangents too, so its measured time
is not a lower bound for an optimized upper32-only implementation. Timing is
one fixed execution order, not a repeated randomized host benchmark.
