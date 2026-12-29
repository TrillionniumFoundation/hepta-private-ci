# Executable state-dependent routing bound

BOUND.md gives the conditional proof. PROTOCOL.json was committed before this
implementation at d31fff39593b0bd3826d87ab7e14a6a7217d0f23 and remains unchanged.
The core source is state_router.py in the existing HIA-renewal source directory,
but the router implemented here runs on the host. The local map evaluations in
this experiment use exact_integer_step; no native ELF is called.

The four prepared HCSN maps use their actual normalized boundary/ready fractions
and Q24 coefficients. A two-port row reads its owning Cell's ready fraction to
compute affine logits. Fixed support, a positive temperature, bounded exact
parameters, the local physical domain and the common 27/32 gain bound are all
checked. Probability rounding is published only when rigorous exponential
interval endpoints select the same nearest-half-up word.

## Independent oracle and preregistered finite checks

The implementation bounds exp(a) using positive Taylor terms and a geometric
tail. The independent oracle instead bounds exp(-a) with alternating series:
after reducing a to [0,1], its even partial sum of degree 48 is an upper bound
and the following odd partial sum is a lower bound. Positive interval squaring
reconstructs the original argument. It computes both logits independently,
performs its own probability rounding, and evaluates the continuous HCSN image
directly at the probability interval endpoints.

The qualifier retains every host evaluation request and returned value before
performing oracle checks. It checks 256 box vertices and 1024 cube edges,
evaluates the admitted bias edit against the same vertices, and verifies the
eight registered admission/refusal cases. Interior evaluations check actual
common-shift and co-scaled-temperature invariance. Nine decreasing separations
retain both low-temperature local-expansion and hard-top1 discontinuity examples.
Finite samples validate the implementation; the analytic gain proof supplies
the global statement. Before/after cache statistics distinguish each output\'s
selected interval order from actual Taylor/oracle recomputations. Measured cost
includes the cached execution; no uncached-cost estimate is substituted.
Attempted groups and completed-output counts are separate. If a group raises,
its unobserved internal evaluation count is explicitly null, not a fabricated total.

The physical error allowance is 5/(4Q), including probability quantization,
host mixer rounding and local-map rounding. The aggregate edit budget is
3276775/12884901888 under the explicitly conditional H=4, D=P_age=2, E=1/16
tracking assumptions. This experiment does not execute a scheduler or establish
those timing assumptions for a live owner.

## Reproduction and evidence boundary

Run from a clean checkout of the frozen qualifier commit:

    python3 -m tools.hcsn.direct_stem_20261227.hia_renewal.qualify_state_router \
      --source-commit FULL_FROZEN_COMMIT --output NEW_DIRECTORY

The qualifier checks the exact original preregistration through Git, records
loaded source hashes, and uses a fresh directory. Its bounded journal is checked
against frozen byte counts and the original inode, including the final path
identity. Any scientific or storage failure retains a failure receipt and the
actual completed prefix; it does not report successful completion.

The new objects implement pure advisory functional admission. The caller owns
the real completed-transition clock and pending state. Production ownership,
old-feature/old-value execution, HIA softmax, learned feature bounds, semantic
utility, online birth, distributed coverage and reward adoption remain separate
work. Operator-context changes are not reported as dense-weight training.
