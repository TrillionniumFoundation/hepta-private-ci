# Retained-tree common-reference evaluation v1

## Scope and immutable inputs

This is a new numerical diagnostic on four already completed N2 trees: the
original base and all three fixed parameter endpoints. No encoder, physical
rollout, head, codec, target read, derivative, training update, recompilation or
policy selection is performed.

The base source is commit 96918b6537ec8251308bec2578cca77eeae5a943; the endpoint
source is e139aa0fad580285bd70b843691b594236b22029. Their successful originals and
the endpoint resource-recovery result were published in
099f1a6410d4b04d7535d02dd65da89828c4e5a9. INPUTS.json fixes both roots, normal
job IDs, every admitted metadata file, both aggregate SHA256 values, and the
four tree/owner/objective identities.

The original selected index and complete menu are preserved verbatim.
Reference outcomes never replace them. The earlier first-order gradient-norm
diagnostic is not an input to this computation.

The inherited reader scans the complete two aggregates and decodes four
specified complete Objective captures. They also contain inert owner, input
and physical arrays. Their byte reads and decoding are expressly included; we
do not claim that only scalar bytes were read. Captured classes remain inert
data. No old Tree, state, owner or adapter is reconstructed or called. No target
or eval file is admitted.

## Saved law, cubic and node aggregation

At each internal node/action/row retain the saved raw weights (q,p), increment
words (xm,xp), current fee, original coefficients and child ordering. The
already-qualified native binary recomputes population mean nu, covariance C,
cross moment B and Z=B/C. Its convention remains Increment at one reference
second. No square root or state-to-coefficient map is regenerated; C is never
forced to one.

For the exact real interpretation of the saved words, let
pbar=p/(p+q), qbar=q/(p+q), d=xp-xm. Positive q,p and nonzero d give

    nu=qbar*vm+pbar*vp,
    C=pbar*qbar*d^2, B=pbar*qbar*d*(vp-vm),
    Z=(vp-vm)/d.

The native floating-point estimator approximates this map. Its existing
finite/rank/conditioning/residual admissions are preserved; the exact Fraction
guards below do not enclose the full native IEEE graph.

Both profiles use the original cubic routine and arithmetic order:

    (1+rho)*y+kappa*y^3 = nu-A*tanh(Z)^2,
    action_value=y-current_fee.

The first profile uses every stored original coefficient triple. The second
uses (rho,kappa,A)=(3/32,1/32,3/16) everywhere. Root fixed these dyadic constants
before reference evaluation. They lie within the old boxes but are only a
common reporting scale, not physical preference calibration.

Each node applies the original log-sum-exp action CE at eta=4. Each owner's
policy and log_policy words remain unchanged in its pair; this is not a policy
mean or substitution of the baseline policy. The original F64 log weights need
not be an exactly normalized real law. We retain their original arithmetic
without silent normalization.

## Costs and the independent M diagnostic

Emit is G-9/2000. Current Refine is 18/2000, subtracted outside its own cubic
once. Children already include later choices and costs. At the root, subtract
the independently saved base-init/setup/copy fee words and the declared extra
initial fees (1/2000,2/2000), each once. The pinned independent old fee check
supplies the base amounts; they are not inferred by adding back a fee to an
already net value.

Saved M already contains original path-specific base/emit/refine fees. Its
separate diagnostic preserves log_reach+log_policy_Emit and M, then subtracts
only the extra initial fee after its physical-path CE. This is computed once
per tree, because the replacement C0 coefficients do not affect it. It is not
new hard generation, a quality evaluation or an independent feasibility proof.

All 160 new native and cubic calls, CE work and retention are charged and
reported as diagnostic computation. Their CPU/I/O work is not called zero.
They are not retroactively added to the old policy tariffs, nor labelled as
hardware-calibrated deployment cost.


## Reproduction precedes reference evaluation

Complete all four original-coefficient profiles first. Compare every stored
node value, action value, posterior, numerical native primal field, cubic
value/net/residual/denominator, root/context tilt, physical mass and independent
moment result: 109 complete comparison records per tree, 436 total.

Each comparison retains actual and original words, bit-equality, absolute
error and the prefrozen absolute tolerance 2e-12 (relative tolerance zero).
Returns are saved before checks. Any failed original comparison stops before
the reference phase. New request/conditioning/receipt digests identify new
work and need not equal the old digests; numerical words are explicitly compared.

Reference values have no required improvement sign. Legitimate negative results
are retained. Original reproduction, reference numbers and entire-box
monotonicity are separate reported outcomes.

## Exact entire-box sufficient condition

Use the exact rational comparison box I=[-7/20,1], width R=27/20, which contains
the admitted F64 child box [-.35,1]. For fixed positive real pbar,qbar and fixed
d!=0,

    H=F^{-1}(qbar*vm+pbar*vp-A*tanh(Z)^2)-fee,
    F'(y)=1+rho+3*kappa*y^2>0.

Writing f(z)=tanh(z)*sech(z)^2, the child numerators are
qbar+2*A*f(Z)/d and pbar-2*A*f(Z)/d. Since
|f(Z)|<=|Z|<=R/|d|, both are strictly positive over the whole box if

    min(pbar,qbar)*d^2 > 2*A*R.

The code reports this exact Fraction condition for each original triple and
the fixed reference, and also the stronger common coefficient-box condition
using Amax=1/4. There are 80 distinct retained scalar locations. A false
sufficient gate means that this certificate is unproved, not that the policy
or control problem is infeasible. Actual children are admitted against the
original F64 box before each new solve.

The real root exists uniquely because rho>=1/20 and kappa>=0. Under the whole
box monotonicity condition the derivative sum of H is
1/(1+rho+3*kappa*y^2)<=20/21. With fixed state, coefficients, law and policy,
this is a Bellman contraction bound; it is not convergence of parameter
training or a claim of full neural-policy optimality.

For completeness, constant children at the lower/upper endpoints give
H>=-1/3-9/1000 and H<=20/21-9/1000. Emit lies in
[-9/2000,1991/2000]. A normalized action CE therefore maps I into I with
lower margin 23/3000 and upper margin 9/2000. If the *real*
M=sum(exp(saved log_policy)) lies in [99/100,101/100], its extra shift
-log(M)/4 still leaves margins at least 31/6000 and 391/198000, using
log(1+x)<=x. This is a conditional real-law statement, not a new
outward certificate for a NumPy exponential sum. The program does not claim
to certify that transcendental mass condition from ordinary F64 observations.

These invariance statements concern pre-entry node values. Root
base/setup/copy/extra deductions remain separate; they need not map the same
interval into itself. Nor may they be moved through a non-cash-invariant cubic.

The fixed-evaluator perturbation theorem already published in 433 is reused
as context; this program supplies retained numerical values and coefficient
differences rather than another general theorem or a whole-network enclosure.

## Interpretation and finite work

For each owner report reproduced J_psi, source-saved J_psi and J_ref.
Compare each endpoint with the baseline on the corresponding same scale.
Differences of returned binary64 words are retained as exact fractions.
The difference between the two gains is not an additive causal effect of
driver parameters or an actor-only intervention. Policy/state/continuation
changes still interact. Positive J_ref gain would still concern the frozen
retained trees and continuous leaf extension, not new hard quality,
unseen-data performance or deployment success.

One native session issues HELLO once, LINEARIZE 160 and QUIT once.
No VJP, FD, compile or old-test replay is permitted. Eight profiles give 168
node action CE reductions and eight recursive context reductions. Four
moment-path and four moment-context reductions give 184 total. Eighty exact
coefficient gates, four original comparisons and four paired reports complete
the 445 named-wrapper matrix. Event/capture IDs are not function counts.
Complete actual requests, returns, native protocol bytes, old-input identities,
failure prefixes, both process streams, source-after records and the archive
are retained. Authority is DENY_ALL.

The new compact diagnostic keeps the frozen ROG Python 3.14/NumPy 2.3.5 identity.
It has 120 seconds cooperative child work, 128 seconds child wait, 240 seconds
normal service, one CPU, 2 GiB service memory and 1.5 GiB child address space.
Records are capped at 128 MiB, the complete archive at 256 MiB, and the new
profile requires 1 GiB free output/archive headroom. It does not revise the
historical endpoint's 3 GiB gate, source, scientific matrix or failures.
