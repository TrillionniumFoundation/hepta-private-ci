# Independent review: paired global-data objective

This review is of the new candidate only. No Torch module was imported by the
reviewer, no generator or provider task was executed, and no original study or
candidate source was edited. The operational outer/collector is reviewed in a
separate addendum when its source is available. This document does not grant
an execution gate or assert that the native qualification has passed.

## Reviewed source identities

The complete original three modules were read, then their preserved pre-change
copies were compared against the following revised modules:

| File | SHA-256 |
|---|---|
| `paired_global_objective_v1.py` | `4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9` |
| `paired_global_multiplier_v1.py` | `e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700` |
| `qualify_paired_global_v1.py` | `037aca85a72e21bc25a8c51412d116ed13ec02b1dd7b8954e01570caba1c3b2e` |

The original observed identities were c465ee26…, 152cff83…, and da8a645e…;
those versions attempted `.sum()` on an inactive native score that is None.
Their preserved originals and diff are under
`preexecution_review/issue-001-no-grad-score-none/`. This was found before
scientific execution. The revised source preserves None in native artifacts,
uses detached zero placeholders only inside the partial-gradient arithmetic,
and adds an explicitly counted inactive replay. It does not manufacture a
zero native log probability or substitute a training path for a normalizer.

## 1. Training and forward-only sampled kernels have the same ideal law

Both inherited dual-Hepta forward paths first sample

\[
E=x+\mu\Delta+\sigma\sqrt{\Delta}\,Z,
\quad
B(E)=\exp\{-2(b-x)(b-E)_+/(\sigma^2\Delta)\},
\]

then take `H = (U < B(E))` and `V = reset` on hit, `V = E` otherwise. Thus the
survivor density is the endpoint Gaussian density multiplied by `1-B(E)` below
the barrier, and the remaining mass is the reset atom. The training custom
autograd function changes the derivative representation, not these forward
draws: it uses a global-H score and conditional-survivor transport for the same
joint law of (H,V). The unreset hit endpoint is retained for auditing and is
not consumed by the subsequent generator computation.

The source operations for d, scale, mean, endpoint, clamped bridge probability,
hit and reset/endpoint selection occur in the same order in
`sampled_hepta_torch_logmass_v4.py::_BridgeImplicit.forward` and
`sampled_hepta_inference_v3.py::sample_interval_forward`. In the ordinary arm,
the actual H/endpoint branch is already shared; only score calculations differ.
The diagnostic global hit probability is not fed back into content, voltage,
adaptation or event updates. It may be computed differently without changing
the represented ideal content law.

This is not a proof that all training draws are numerically executable. The
training transport has extra domain/tail/finite-arithmetic guards. If one fails,
the complete attempted population must remain failed, without replacement.
Conditioning an analysis on only accepted draws would in general change its
law and break the unconditional exchangeability argument below. The candidate
appropriately does not claim all-tail validity, full native second moments, or
unconditional binary64 unbiasedness from successful finite examples.

The new no-grad replay pre-registers strict content/innovation/media bit
equality on the chosen native cases. It compares every complete pre-state and
core RNG, final content state, raw latents, full text laws, fixed/pathwise media
values, raw-Gaussian score values, final RNG and actual media bytes. It compares
ten trace fields used in the actual forward transition. The two derived
trace/log-mass receipt hashes and the expected score/transport diagnostics are
excluded. Whole GENERATION payload hashes are not required to match because
one honestly stores `whole_H_log_mass=None`.

The revised code also checks that the inactive PAYOFF contains no CV, no
surrogate, and no active X graph. Any content bit mismatch must fail the
original task; the pre-registered gate must not be relaxed after observation.
The reviewer has not executed this replay.

## 2. The target/data expectation is in the correct place

The new target is

\[
q=\mathbb E_{(x,T)}\mathbb E_{Y_1,Y_2\mid x}[(5-S)/6],\quad
S=k(Y_1,T)+k(Y_2,T)-k(Y_1,Y_2),\quad H=1/q.
\]

Each NORMALIZER X is obtained by drawing a complete data case and two fresh
conditionally independent generator paths. It is not a new pair at the old
fixed target. D and NORMALIZER have distinct data streams as well as distinct
core/emission streams. Naturally repeated cases and outputs remain allowed.
Generation seed construction excludes the data case, target, score and current
model values; complete objective identity still binds the fixed data law,
model, source, codec and runtime. This separates noninterference from receipt
identity rather than weakening the latter.

The declared data law is a finite empirical population with uniform replacement
sampling. Properness is relative to its conditional distribution and the model
class; it is not a statement that this small population captures natural media.
With a fixed characteristic joint kernel, the global expected proper score
and H have the same ordering. Freezing kernel parameters is necessary. The
code checks the registered bandwidths and does not make kernel parameters
generator parameters.

`stable_text_terms` first takes the complete two-output proper score and then
applies its affine reciprocal transformation. It never uses `1/E[G]` in place
of `E[1/G]`. Integrating text before evaluating X is legitimate specifically
because X is affine in S. Each normalizer group's conditional text average
still has the required expectation q, and independence across groups preserves
the product moments used by A. This reasoning would not license arbitrary
Rao–Blackwell substitutions inside a nonlinear recursive utility.

## 3. Text integration and complete two-sided gradient

For each text head, target equality uses p[target] and an explicit sum of all
off-target probabilities. Pair equality uses the full diagonal of
`p_left[:,None]*p_right[None,:]`; inequality uses the full off-diagonal.
Conditional independence of the two text heads is the actual registered
emission law, so their factors multiply after conditioning on the complete
core/media path. Unconditional dependence through the common native state is
not discarded.

Both sides of every pair kernel remain differentiable when active. The focused
oracle builds all 1071 squared text outcomes and compares the complete 160
logit coordinates. Its rare-support fixture separately requires the tiny
off-target gradients to be nonzero and relatively accurate, even when `1-p`
or `1-dot(p_left,p_right)` rounds to zero. It appropriately does not demand a
nonzero dominant softmax coordinate after floating cancellation.

The inherited media control variate has the form

\[
C-P_f+P_p+
\sum_i\operatorname{sg}(\alpha_i^C-b_i)L_i^H+
\sum_i\operatorname{sg}(\alpha_i^C-\alpha_i^{P_f})L_i^G.
\]

Here the canonical score C and proxy P are distinct quantities. P_f and P_p
use the same raw Gaussian draw; only the legal parameter attachment differs.
The direct text derivatives of their identical fixed/pathwise text factors
cancel, while the raw Gaussian pathwise correction supplies the missing
continuous derivative. Subtracting this proxy from a quantized-cell score
would be a different, generally invalid estimator; the code does not do that.

For K=2, the complete per-particle H coefficient is `a_i-b_12`; the other
particle's target term is an own-excluded baseline. For larger K the code uses
the symmetric U-statistic coefficient

\[
\alpha_i=\frac2K\left[a_i-\frac1{K-1}\sum_{j\ne i}b_{ij}\right].
\]

The additional leave-one-particle-out baseline depends on the other paths and
the fixed data case, and is detached. Shared parameters do not invalidate
conditional independence; differentiating that baseline would invalidate the
simple score identity. The whole-H score for an active path includes every
native step/layer. The inherited conditional transport remains necessary;
ordinary pathwise differentiation through a realized hit alone is incomplete.

The old smooth proxy's compact text algebra is acceptable as a control variate
under its regularity assumptions; it is not asserted to be the new canonical
rare-support formula. Fixed/pathwise proxy agreement is checked with a declared
floating tolerance, not an exact rounding certificate.

## 4. K8/r2 partial graphs are valid under explicit conditions

Condition on a data case. Let the eight complete paths be conditionally iid,
with the same fixed parameter vector. The U-statistic and its estimator are
symmetric in their path slots. Its derivative decomposes into eight slot
contributions. Each slot has the same expectation, so differentiating two
preselected slots and multiplying the whole partial derivative by 8/2 recovers
the expected full derivative.

The implementation meets the required structural conditions: active indices
are fixed before sampling; every path is separately encoded inside its own
grad/no-grad context; inactive text laws, raw media and core states are actual
reference draws but carry no parameter graph; data and external kernel are
parameter-independent. Active text/direct, Gaussian and core-score terms are
all included before multiplying by four. Scaling only the H score would be
insufficient. Reusing a live encoded prefix for inactive paths could violate
the claimed graph separation; this implementation does not do that.

A baseline graph uses the same selected D data cases for a controlled comparison,
but independent generation streams. This is intentional and is not the D/A
normalizer-independence claim. The partial-graph reference is not admitted as
the registered paired D packet for the root multiplier.

Equal forward/graph counts do not imply equal CPU time or equal data coverage.
The K8 reference performs more pair-kernel arithmetic and has different data
case usage. The qualification makes no optimization or variance-benefit claim.

## 5. Independent finite multiplier

The new normalizer uses the correct product estimator

\[
A_{12}=\sum_{n=0}^{12}(n+1)\prod_{j=1}^n(1-X_j),
\qquad G_{12}=-A_{12}D.
\]

With independent complete-data X_j and D, its ideal expectation is the ascent
gradient of `sum(n=0..13)(1-q)^n`. The sign is correct; a minimizing optimizer
would receive the opposite sign, `A12*D`. The multiplier is detached and None
gradients remain None. No optimizer is called in this candidate.

Sample X remains in [1/2,1], while the population q is in [2/3,1] because the
expected proper score cannot exceed the target kernel self-similarity bound 1.
The q interval gives coefficient relative tail `29/3^14`, primitive relative
value gap `1/3^14`, and absolute value gap `1/(2*3^13)`. The source fractions
29/4782969, 1/4782969 and 1/3188646 are correct. These are scalar population
bounds, not a relative error guarantee for every coordinate of the full neural
gradient, and the finite primitive is not a normalized CE or recursive NDU.

The packet admission binds whole retained file sets and byte hashes, original
result identity, the complete global-data condition, model/source/environment,
roles, counts, independent stream identities, and returned X/D. Distinct seeds
are an operational ownership check; finite-PRNG probabilistic independence is
explicitly not certified. The negative header tampering test is an integrity
test, not an executed experiment using shared data.

## 6. Native population and remaining gate

Per ancestor, the revised planned qualification is D8 + N24 + reference32 +
target-only replay2 + no-grad replay2 = 68 complete generator paths, 204 native
transitions at fixed H3 and 272 actual media files. Only the declared D and
reference active paths contribute to their estimator graphs; the two replay
groups are excluded from population estimates. All four ancestors would give
272 paths, 816 transitions and 1088 media files, plus the separate components.
These are planned counts, not observed execution results.

No blocking mathematical or source issue remains in the three reviewed
revisions within their explicitly conditional first-order scope. This statement
is limited to static review. A final immutable source/protocol and the new
outer/collector, complete environment gate, actual native qualification,
unchanged-model/RNG checks and full retained export are still required.

## 7. Final pre-seal module update and outer review

The author subsequently strengthened the returned-D negative fixture: instead
of adding one, which can round away for a sufficiently large value, it changes
the selected finite coordinate to zero when nonzero and to one otherwise.
The original 037aca85… qualifier bytes and the old ef12b8ea… outer bytes were
preserved and their identities independently rechecked. The only other changes
are the corresponding qualifier pin and directory fsync for durable claims and
JSON creation. No target, population, random stream or estimator changed.

The final reviewed qualifier SHA is
`ffb2b8b88b73e80f6e847d5cd538c9d9b8254fc17d94dab7a52af70f3c6b4c36`.
The final reviewed `run_paired_global_qualification_v1.py` SHA is
`9c139116e436b58d0a15ac14beb89c646ab2968444b0f4b73b59d4492ebea590`.
Objective and multiplier retain the full identities listed above. The complete
outer was read, and the later durability/pin diff was checked separately.

The outer accepts only the exact observed 18-field Kaggle profile, the new
probe-file identity, the sealed population, all four scientific source files,
the original base archive and source identities, and the pinned ancestor
manifest. It uses an independent environment admission instead of an old
study's runtime gate. Ancestor construction explicitly calls the frozen loader
and generator-only configuration; no optimizer is called.

Per ancestor it recomputes counts from actual role/replay results, counts all
retained native trace files, and requires 54 training-representation plus 150
inference-representation layer records per depth. It checks complete model
execution identity, unchanged accumulated None gradients and global RNG. The
actual scientific tree includes all native paths, media and intentional
negative fixtures; its inventory and original TASK are sealed after execution.
Source-set admission excludes bytecode caches, whereas scientific-result
inventory admission checks the complete declared file set without such an
exclusion. The new distribution archive must retain its own predeclared source
member set; this review does not authorize arbitrary source additions.

The pure-stdlib collector hashes every original scientific member, verifies
profile/source/protocol/ancestor identities, all five distinct logical parts,
actual counts and four media populations, rejects any FAILED prefix, and
requires the focused no-grad, target-replay and six packet-negative gates.
It does not import Torch or invoke generator computation when collecting.

Raw output is a fresh task-owned directory under /tmp, separate from immutable
source/input roots. Actual provider dispatch, original-key ownership, runtime
resource caps and complete compressed export remain external operational gates.
The collector deliberately reports only
`scientific_files_qualified_pending_official_ledger_admission`, with
`overall_execution_qualification=false`. This is necessary: five selected
successful files alone cannot exclude additional failed/UNKNOWN attempts or
substituted provider keys. Final operational admission must reconcile the
complete original attempted-task ledger and all required retained bytes.

No new blocking issue was found in this outer or the narrow final changes.
This is still a static review of a pre-seal candidate, not a scientific pass,
provider authorization, or a claim that the final protocol/archive already
exists or has been executed.
